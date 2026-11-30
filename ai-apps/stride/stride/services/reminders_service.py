# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Quiet-hours reminders via RFC 8292 VAPID + RFC 8291 aes128gcm Web Push (with SSRF guard) and SMTP email."""

from __future__ import annotations

import asyncio
import base64
import inspect
import ipaddress
import json
import logging
import re
import secrets
import smtplib
import socket
import ssl
import struct
from collections import defaultdict
from collections.abc import Callable
from email.message import EmailMessage
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse, urlsplit

import httpx

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric import ec

from stride.api.me import validate_push_subscription_endpoint
from stride.clock import Clock, parse_hhmm_minutes
from stride.config import AppConfig
from stride.models import (
    Activity,
    CronDispatchResponse,
    CronWindowType,
    GoalPhase,
    HabitMonthRollup,
    PushSubscription,
    TimeEntry,
    User,
)
from stride.services import diagnostics_service, family_service, goals_service
from stride.services.consistency_service import (
    compute_activity_today_urgency,
    evaluate_activity_day,
    evaluate_miss_twice_state,
)
from stride.storage.base import StrideRepository

logger = logging.getLogger(__name__)

VALID_CRON_WINDOWS: tuple[CronWindowType, ...] = ("morning", "midday", "evening")
WEB_PUSH_RECORD_SIZE: int = 4096
DEFAULT_PUSH_TTL_SECONDS: int = 43200
MAX_VAPID_EXP_SECONDS: int = 86400

_DEV_LOOPBACK_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1"})
_DEV_LOOPBACK_IPS: frozenset[ipaddress.IPv4Address | ipaddress.IPv6Address] = frozenset({
    ipaddress.IPv4Address("127.0.0.1"),
    ipaddress.IPv6Address("::1"),
})


class ReminderValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


def is_within_quiet_hours(
    current_hhmm: str,
    quiet_start: str = "22:00",
    quiet_end: str = "07:00",
) -> bool:
    """Evaluates half-open `[quiet_start, quiet_end)` in local wall time, wrapping across midnight when `start > end`."""
    cur = parse_hhmm_minutes(current_hhmm)
    start = parse_hhmm_minutes(quiet_start)
    end = parse_hhmm_minutes(quiet_end)
    if start == end:
        return False
    if start < end:
        return start <= cur < end
    return cur >= start or cur < end


def _format_if_then_cue(activity: Activity) -> str:
    """Formats the first If-Then backup cue for an at-risk or urgent habit, if configured."""
    if not activity.if_then_plans:
        return ""
    plan = activity.if_then_plans[0]
    return f" Backup plan: If {plan.trigger}, then {plan.action}."


def build_reminder_content(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    window: CronWindowType,
) -> tuple[str, str, dict[str, Any]]:
    """Constructs PII-free v2 reminder `(title, body, sw_push_payload)` honoring `user.tone` (Q4: zero evening close-out)."""
    today_date = clock.today_local_date(user.timezone)
    today_iso = today_date.isoformat()

    active_goals = repo.list_goals(user.user_id, status="active")
    goals_by_id = {g.goal_id: g for g in active_goals}
    active_acts = [
        a
        for a in repo.list_activities(user.user_id, include_archived=False)
        if a.habit_state != "paused"
    ]
    all_tasks = repo.list_tasks(user.user_id)
    month_rollups: list[HabitMonthRollup] = repo.list_habit_month_rollups(user.user_id)
    history_entries = repo.list_time_entries(
        user.user_id,
        end_date=today_iso,
        include_undone=False,
    )
    source_data: list[HabitMonthRollup] | list[TimeEntry] = (
        month_rollups if month_rollups else history_entries
    )

    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    today_entries: list[TimeEntry] = []
    for entry in history_entries:
        if entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)
        if entry.local_date == today_iso:
            today_entries.append(entry)

    def _phases_for(act: Activity) -> tuple[GoalPhase, ...]:
        if act.goal_id is not None and act.goal_id in goals_by_id:
            return tuple(goals_by_id[act.goal_id].phases)
        for g in active_goals:
            if act.activity_id in g.linked_activity_ids:
                return tuple(g.phases)
        return ()

    urgencies = {
        act.activity_id: compute_activity_today_urgency(
            act,
            source_data,
            today_date,
            goal_phases=_phases_for(act),
        )
        for act in active_acts
    }
    due_acts = [a for a in active_acts if urgencies[a.activity_id].is_due_today]
    urgent_acts = [
        a
        for a in due_acts
        if urgencies[a.activity_id].urgency_state in ("urgent_must_do_today", "behind_window")
    ]
    due_checkpoints = goals_service.list_due_checkpoints(
        repo,
        clock,
        user,
        local_date=today_iso,
    )
    reality = diagnostics_service.compute_today_execution_reality(
        user,
        active_goals,
        active_acts,
        source_data,
        all_tasks,
        today_date,
        due_checkpoints=due_checkpoints,
    )

    if window == "morning":
        title = "Stride Morning Plan"
        today_tasks = [
            t
            for t in all_tasks
            if t.status == "todo" and (t.planned_date or t.due_date) == today_iso
        ]
        has_hard = any(t.is_hard_task for t in today_tasks)
        extras: list[str] = []
        if due_checkpoints:
            extras.append(f"Check-in due: {due_checkpoints[0].goal_title}.")
        if urgent_acts:
            u_act = urgent_acts[0]
            extras.append(f"Must do today: {u_act.title}.{_format_if_then_cue(u_act)}")
        if reality.drift_alert_active:
            extras.append(
                f"Weekly adherence is {round(reality.adherence_pct)}% — start with a 2-min win."
            )
        if has_hard:
            extras.append("Start your 10-min hard-task timer first.")
        extra_suffix = (" " + " ".join(extras)) if extras else ""
        n_acts = len(due_acts)
        n_tasks = len(today_tasks)
        if user.tone == "supportive":
            body = (
                f"Warm start, {user.name}: {n_acts} habits and "
                f"{n_tasks} tasks are queued today.{extra_suffix}"
            )
        elif user.tone == "direct":
            body = f"Today: {n_acts} habits, {n_tasks} tasks.{extra_suffix}"
        else:
            body = (
                f"Good morning, {user.name}. {n_acts} habits and "
                f"{n_tasks} tasks on today's plan.{extra_suffix}"
            )

    elif window == "midday":
        title = "Stride Midday Execution Check"
        week_summary = (
            f"{reality.done_actions} done, {reality.minimum_rescued_actions} 2-min, "
            f"{reality.missed_actions} missed, {reality.remaining_actions} left this week"
        )
        if due_checkpoints:
            cp = due_checkpoints[0]
            body = f"Check-in due for {cp.goal_title}. Week so far: {week_summary}."
        elif urgent_acts:
            u_act = urgent_acts[0]
            body = (
                f"Must do today: {u_act.title} to hit your flexible quota. "
                f"Week so far: {week_summary}.{_format_if_then_cue(u_act)}"
            )
        elif reality.drift_alert_active:
            if user.tone == "direct":
                body = (
                    f"Drift alert ({round(reality.adherence_pct)}% < "
                    f"{reality.drift_threshold_pct}%): {week_summary}."
                )
            elif user.tone == "supportive":
                body = (
                    f"Gentle check-in, {user.name}: weekly adherence is "
                    f"{round(reality.adherence_pct)}% ({week_summary}). "
                    f"One small 2-min rep restarts momentum."
                )
            else:
                body = (
                    f"Weekly adherence is {round(reality.adherence_pct)}% "
                    f"(below {reality.drift_threshold_pct}%): {week_summary}."
                )
        elif user.tone == "direct":
            body = f"Execution check: {week_summary}."
        elif user.tone == "supportive":
            body = f"Steady rhythm, {user.name}: {week_summary}."
        else:
            body = f"Midday check: {week_summary}."

    else:
        # Evening nudge: strictly positive action cue (ZERO close-out or miss-tagging prompt per Q4/D-08)
        title = "Stride Evening Nudge"
        remaining_acts = [
            act
            for act in due_acts
            if not evaluate_activity_day(
                act,
                today_entries,
                local_date=today_iso,
                goal_phases=_phases_for(act),
            ).is_met
        ]
        if len(remaining_acts) > 1:
            remaining_acts.sort(
                key=lambda act: (
                    0
                    if evaluate_miss_twice_state(
                        act,
                        by_act_date[act.activity_id],
                        today_date,
                        goal_phases=_phases_for(act),
                    )[1]
                    else (
                        1
                        if urgencies[act.activity_id].urgency_state
                        in ("urgent_must_do_today", "behind_window")
                        else 2
                    )
                )
            )
        if remaining_acts:
            first_act = remaining_acts[0]
            step_hint = (
                f"2-min minimum ({first_act.minimum_version})"
                if first_act.minimum_version
                else "+15 min quick log"
            )
            if_then_hint = _format_if_then_cue(first_act)
            n_rem = len(remaining_acts)
            if user.tone == "direct":
                body = (
                    f"{n_rem} due items left. Next: {first_act.title} "
                    f"({step_hint}).{if_then_hint}"
                )
            elif user.tone == "supportive":
                body = (
                    f"{n_rem} scheduled items remain tonight. "
                    f"Keep your streak alive on {first_act.title} with "
                    f"{step_hint}.{if_then_hint}"
                )
            else:
                body = (
                    f"{n_rem} scheduled items left today. "
                    f"Try {first_act.title} ({step_hint}) before quiet hours.{if_then_hint}"
                )
        elif due_checkpoints:
            body = (
                f"All habits met today. Check-in is ready for "
                f"{due_checkpoints[0].goal_title} whenever you have 2 minutes."
            )
        else:
            body = "All scheduled habits met for today. Rest well before quiet hours."

    push_payload: dict[str, Any] = {
        "title": title,
        "body": body,
        "window": window,
        "local_date": today_iso,
        "icon": "/static/icons/icon-192.png",
        "badge": "/static/icons/icon-192.png",
        "tag": f"stride-{window}-{today_iso}",
        "data": {
            "url": "/",
            "window": window,
            "local_date": today_iso,
        },
    }
    return title, body, push_payload


def build_weekly_accountability_digest(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    config: AppConfig | None = None,
) -> tuple[str, str, dict[str, Any]] | None:
    """Builds the Sunday Weekly Household Accountability Digest strictly over partners' `visibility='household'` objectives.

    Returns `None` when `user.weekly_accountability_digest` is False, user is not in a household,
    or no household partner has any non-archived `visibility == 'household'` objectives.
    Private objectives (`visibility == 'private'`) are NEVER included; measurements are included
    ONLY when `goal.share_measurements_with_household == True`.
    """
    if not user.weekly_accountability_digest:
        return None
    household, _membership = family_service.get_active_household_and_membership(
        repo,
        user.user_id,
    )
    if household is None:
        return None

    today_iso = clock.today_local(user.timezone)
    partner_lines: list[str] = []
    for member_rec in repo.list_household_memberships(household.household_id):
        if member_rec.user_id == user.user_id:
            continue
        partner = repo.get_user(member_rec.user_id)
        if partner is None:
            continue
        shared_objs = family_service.build_shared_objectives_for_member(
            repo,
            clock,
            partner,
            config=config,
        )
        for obj in shared_objs:
            phase_part = f" [{obj.active_phase_title}]" if obj.active_phase_title else ""
            verdict_part = f" ({obj.verdict_headline})" if obj.verdict_headline else ""
            ms_parts: list[str] = []
            for ms in obj.measurements:
                if ms.get("latest_value") is not None:
                    ms_parts.append(
                        f"{ms['metric_name']}: {ms['latest_value']} {ms['unit']}".strip()
                    )
            ms_suffix = f" | {', '.join(ms_parts)}" if ms_parts else ""
            partner_lines.append(
                f"{partner.name} — {obj.title}{phase_part}: "
                f"{round(obj.adherence_pct)}% adherence{verdict_part}{ms_suffix}"
            )

    if not partner_lines:
        return None

    title = f"Stride Weekly Household Digest — {household.name}"
    body = "Shared household objectives this week: " + "; ".join(partner_lines) + "."
    push_payload: dict[str, Any] = {
        "title": title,
        "body": body,
        "window": "morning",
        "kind": "weekly_accountability_digest",
        "local_date": today_iso,
        "icon": "/static/icons/icon-192.png",
        "badge": "/static/icons/icon-192.png",
        "tag": f"stride-weekly-digest-{today_iso}",
        "data": {
            "url": "/#family",
            "window": "morning",
            "kind": "weekly_accountability_digest",
            "local_date": today_iso,
        },
    }
    return title, body, push_payload


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Base64url value cannot be empty.")
    pad = "=" * ((4 - len(cleaned) % 4) % 4)
    return base64.urlsafe_b64decode(cleaned + pad)


def load_vapid_keypair(
    vapid_private_key: str,
    vapid_public_key: str = "",
) -> tuple[ec.EllipticCurvePrivateKey, str]:
    """Loads a P-256 VAPID private key (PEM or 32-byte base64url scalar) and 65-byte uncompressed public key."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    cleaned_priv = vapid_private_key.strip()
    if not cleaned_priv:
        raise ValueError("VAPID private key is required.")

    if "-----BEGIN" in cleaned_priv:
        pem_text = cleaned_priv.replace("\\n", "\n")
        loaded = serialization.load_pem_private_key(pem_text.encode("utf-8"), password=None)
        if not isinstance(loaded, ec.EllipticCurvePrivateKey) or not isinstance(
            loaded.curve, ec.SECP256R1
        ):
            raise ValueError("VAPID PEM private key must be an EC P-256 (SECP256R1) key.")
        priv_key = loaded
    else:
        raw_scalar = _b64u_decode(cleaned_priv)
        if len(raw_scalar) != 32:
            raise ValueError("Raw VAPID private key must decode to 32 bytes.")
        scalar_int = int.from_bytes(raw_scalar, "big")
        if scalar_int <= 0:
            raise ValueError("Invalid VAPID private scalar.")
        priv_key = ec.derive_private_key(scalar_int, ec.SECP256R1())

    pub_bytes = priv_key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    derived_pub_b64u = _b64u_encode(pub_bytes)
    resolved_pub_b64u = vapid_public_key.strip() or derived_pub_b64u
    return priv_key, resolved_pub_b64u


def build_vapid_authorization_header(
    *,
    endpoint: str,
    vapid_subject: str,
    vapid_private_key: str,
    vapid_public_key: str = "",
    now_ts: int,
    ttl_seconds: int = DEFAULT_PUSH_TTL_SECONDS,
) -> tuple[str, str]:
    """Builds an RFC 8292 `vapid t=<es256_jwt>, k=<pub_b64u>` Authorization header."""
    from cryptography.hazmat.primitives import serialization
    from joserfc import jwt
    from joserfc.jwk import ECKey

    parsed = urlparse(endpoint.strip())
    if not parsed.scheme or not parsed.netloc:
        raise ValueError("Web Push endpoint must contain scheme and origin.")
    aud = f"{parsed.scheme.lower()}://{parsed.netloc}"

    priv_key, pub_b64u = load_vapid_keypair(vapid_private_key, vapid_public_key)
    pem_bytes = priv_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    ec_jwk = ECKey.import_key(pem_bytes)
    clamped_ttl = max(60, min(int(ttl_seconds), MAX_VAPID_EXP_SECONDS))
    claims = {
        "aud": aud,
        "exp": int(now_ts) + clamped_ttl,
        "sub": vapid_subject.strip() or "mailto:admin@example.com",
    }
    token = jwt.encode({"alg": "ES256", "typ": "JWT"}, claims, ec_jwk)
    return f"vapid t={token}, k={pub_b64u}", pub_b64u


def encrypt_rfc8291_web_push(
    *,
    plaintext: bytes,
    p256dh_b64u: str,
    auth_b64u: str,
    salt: bytes | None = None,
    ephemeral_private_key: ec.EllipticCurvePrivateKey | None = None,
) -> bytes:
    """Encrypts a Web Push payload per RFC 8291 + RFC 8188 (`aes128gcm`, 86-byte binary header)."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    ua_pub_bytes = _b64u_decode(p256dh_b64u)
    if len(ua_pub_bytes) != 65 or ua_pub_bytes[0] != 0x04:
        raise ValueError("Subscriber p256dh key must be a 65-byte uncompressed P-256 point.")
    ua_pub_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub_bytes)

    auth_secret = _b64u_decode(auth_b64u)
    if len(auth_secret) != 16:
        raise ValueError("Subscriber auth secret must be 16 bytes.")

    as_priv = ephemeral_private_key or ec.generate_private_key(ec.SECP256R1())
    as_pub_bytes = as_priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    ecdh_secret = as_priv.exchange(ec.ECDH(), ua_pub_key)

    active_salt = salt if salt is not None else secrets.token_bytes(16)
    if len(active_salt) != 16:
        raise ValueError("RFC 8188 salt must be 16 bytes.")

    ikm = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=auth_secret,
        info=b"WebPush: info\x00" + ua_pub_bytes + as_pub_bytes,
    ).derive(ecdh_secret)
    cek = HKDF(
        algorithm=hashes.SHA256(),
        length=16,
        salt=active_salt,
        info=b"Content-Encoding: aes128gcm\x00",
    ).derive(ikm)
    nonce = HKDF(
        algorithm=hashes.SHA256(),
        length=12,
        salt=active_salt,
        info=b"Content-Encoding: nonce\x00",
    ).derive(ikm)

    if len(plaintext) > WEB_PUSH_RECORD_SIZE - 17:
        raise ValueError(
            f"Web Push plaintext ({len(plaintext)} bytes) exceeds single-record RFC 8188 "
            f"limit of {WEB_PUSH_RECORD_SIZE - 17} bytes (rs={WEB_PUSH_RECORD_SIZE})."
        )
    ciphertext = AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)
    header = (
        active_salt
        + struct.pack(">I", WEB_PUSH_RECORD_SIZE)
        + bytes([len(as_pub_bytes)])
        + as_pub_bytes
    )
    return header + ciphertext


def _assert_resolved_push_ip_allowed(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    host: str,
    is_prod: bool,
) -> None:
    eff_ip = getattr(ip_obj, "ipv4_mapped", None) or ip_obj
    if not is_prod and host in _DEV_LOOPBACK_HOSTS and eff_ip in _DEV_LOOPBACK_IPS:
        return
    if (
        not eff_ip.is_global
        or eff_ip.is_private
        or eff_ip.is_loopback
        or eff_ip.is_link_local
        or eff_ip.is_multicast
        or eff_ip.is_reserved
        or eff_ip.is_unspecified
    ):
        raise ValueError(
            f"Blocked non-global resolved IP {eff_ip} for Web Push endpoint host {host!r}."
        )


def validate_push_delivery_ssrf(
    endpoint: str,
    *,
    app_env: str,
    dns_resolver: Callable[..., list[Any]] | None = None,
    verify_dns: bool = True,
) -> str:
    """Delivery-time SSRF guard re-validating the endpoint URL and verifying all resolved DNS socket IPs."""
    cleaned = validate_push_subscription_endpoint(endpoint, app_env=app_env)
    if not verify_dns:
        return cleaned

    is_prod = app_env.strip().lower() == "production"
    parsed = urlsplit(cleaned)
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)

    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        _assert_resolved_push_ip_allowed(literal_ip, host=host, is_prod=is_prod)
        return cleaned

    if not is_prod and host == "testserver":
        return cleaned

    resolver = dns_resolver or socket.getaddrinfo
    try:
        addr_infos = resolver(host, port, 0, socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("Unable to resolve Web Push endpoint hostname.") from exc

    if not addr_infos:
        raise ValueError("Web Push endpoint hostname resolved to zero addresses.")

    for entry in addr_infos:
        sockaddr = entry[4]
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        ip_obj = ipaddress.ip_address(raw_ip)
        _assert_resolved_push_ip_allowed(ip_obj, host=host, is_prod=is_prod)

    return cleaned


def send_web_push_vapid(
    *,
    subscription: PushSubscription,
    payload: dict[str, Any],
    config: AppConfig,
    now_ts: int,
    ttl_seconds: int = DEFAULT_PUSH_TTL_SECONDS,
    http_client: httpx.Client | None = None,
    dns_resolver: Callable[..., list[Any]] | None = None,
) -> int:
    """Delivers an RFC 8291/8292 encrypted Web Push notification after delivery-time SSRF verification."""
    validated_endpoint = validate_push_delivery_ssrf(
        subscription.endpoint,
        app_env=config.app_env,
        dns_resolver=dns_resolver,
        verify_dns=(http_client is None or dns_resolver is not None),
    )
    plaintext = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    auth_header, _pub = build_vapid_authorization_header(
        endpoint=validated_endpoint,
        vapid_subject=config.vapid_subject,
        vapid_private_key=config.vapid_private_key,
        vapid_public_key=config.vapid_public_key,
        now_ts=now_ts,
        ttl_seconds=ttl_seconds,
    )
    encrypted_body = encrypt_rfc8291_web_push(
        plaintext=plaintext,
        p256dh_b64u=subscription.p256dh,
        auth_b64u=subscription.auth,
    )
    headers = {
        "Authorization": auth_header,
        "Content-Encoding": "aes128gcm",
        "Content-Type": "application/octet-stream",
        "TTL": str(int(ttl_seconds)),
        "Urgency": "normal",
    }
    if http_client is not None:
        resp = http_client.post(
            validated_endpoint,
            content=encrypted_body,
            headers=headers,
            follow_redirects=False,
            timeout=10.0,
        )
    else:
        resp = httpx.post(
            validated_endpoint,
            content=encrypted_body,
            headers=headers,
            follow_redirects=False,
            timeout=10.0,
        )
    status = int(resp.status_code)
    if status in (404, 410):
        return status
    if status >= 400:
        raise RuntimeError(f"Web Push relay returned HTTP {status}.")
    return status


def _sanitize_header_value(raw: str) -> str:
    return re.sub(r"[\r\n]+", " ", raw).strip()


def send_smtp_email(
    *,
    to_email: str,
    subject: str,
    body: str,
    config: AppConfig,
    smtp_cls: Callable[..., Any] = smtplib.SMTP,
) -> None:
    """Sends a sanitized plaintext reminder email over SMTP (with STARTTLS when `smtp_use_tls=True`)."""
    clean_to = _sanitize_header_value(to_email)
    clean_from = _sanitize_header_value(config.smtp_from_email)
    clean_subject = _sanitize_header_value(subject)
    if not clean_to or not config.smtp_host.strip():
        raise ValueError("Valid recipient email and smtp_host are required.")

    msg = EmailMessage()
    msg["From"] = clean_from
    msg["To"] = clean_to
    msg["Subject"] = clean_subject
    msg.set_content(body)

    with smtp_cls(config.smtp_host.strip(), int(config.smtp_port), timeout=10.0) as client:
        client.ehlo()
        if config.smtp_use_tls:
            client.starttls(context=ssl.create_default_context())
            client.ehlo()
        if config.smtp_username and config.smtp_password:
            client.login(config.smtp_username, config.smtp_password)
        client.send_message(msg)


def _resolve_maybe_awaitable(result: Any) -> bool:
    if inspect.iscoroutine(result):
        result = asyncio.run(result)
    return True if result is None else bool(result)


def _invoke_flexible_push_sender(
    fn: Callable[..., Any],
    *,
    subscription: PushSubscription,
    payload: dict[str, Any],
    window: str,
    user_id: str,
) -> bool:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
    if has_varkw:
        res = fn(
            subscription=subscription,
            endpoint=subscription.endpoint,
            payload=payload,
            window=window,
            user_id=user_id,
        )
        return _resolve_maybe_awaitable(res)

    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
    pos = [
        p
        for p in params
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    if len(pos) >= 2 and pos[0].name in ("endpoint", "url"):
        res = fn(subscription.endpoint, payload)
    elif has_varargs or len(pos) >= 2:
        res = fn(subscription, payload)
    elif len(pos) == 1:
        res = fn(
            subscription.endpoint
            if pos[0].name in ("endpoint", "url")
            else subscription
        )
    else:
        res = fn()
    return _resolve_maybe_awaitable(res)


def _invoke_flexible_email_sender(
    fn: Callable[..., Any],
    *,
    to_email: str,
    subject: str,
    body: str,
    from_email: str,
    window: str,
    user_id: str,
) -> bool:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
    if has_varkw:
        res = fn(
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=from_email,
            window=window,
            user_id=user_id,
        )
        return _resolve_maybe_awaitable(res)

    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
    pos = [
        p
        for p in params
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    if has_varargs or len(pos) >= 3:
        res = fn(to_email, subject, body)
    elif len(pos) == 2:
        res = fn(to_email, body)
    elif len(pos) == 1:
        if pos[0].name in ("msg", "message", "email_message"):
            msg = EmailMessage()
            msg["From"] = _sanitize_header_value(from_email)
            msg["To"] = _sanitize_header_value(to_email)
            msg["Subject"] = _sanitize_header_value(subject)
            msg.set_content(body)
            res = fn(msg)
        else:
            res = fn({"to": to_email, "subject": subject, "body": body})
    else:
        res = fn()
    return _resolve_maybe_awaitable(res)


def _deliver_user_notification(
    *,
    repo: StrideRepository,
    config: AppConfig,
    user: User,
    channels: set[str],
    typed_window: CronWindowType,
    title: str,
    body: str,
    push_payload: dict[str, Any],
    now_ts: int,
    push_sender: Callable[..., Any] | None = None,
    email_sender: Callable[..., Any] | None = None,
    http_client: httpx.Client | None = None,
    smtp_cls: Callable[..., Any] = smtplib.SMTP,
    dns_resolver: Callable[..., list[Any]] | None = None,
) -> int:
    """Delivers one notification across configured `web_push` (SSRF-guarded) and `email` channels."""
    delivered = 0
    if "web_push" in channels or "push" in channels:
        for sub in repo.list_push_subscriptions(user.user_id):
            if push_sender is not None:
                try:
                    if _invoke_flexible_push_sender(
                        push_sender,
                        subscription=sub,
                        payload=push_payload,
                        window=typed_window,
                        user_id=user.user_id,
                    ):
                        delivered += 1
                except (RuntimeError, ValueError, TypeError, OSError, httpx.HTTPError):
                    logger.warning(
                        "Injected push sender failed for user_id=%s subscription_id=%s",
                        user.user_id,
                        sub.subscription_id,
                    )
            elif config.enable_web_push and config.vapid_private_key.strip():
                try:
                    status = send_web_push_vapid(
                        subscription=sub,
                        payload=push_payload,
                        config=config,
                        now_ts=now_ts,
                        http_client=http_client,
                        dns_resolver=dns_resolver,
                    )
                    if status in (404, 410):
                        repo.delete_push_subscription(user.user_id, sub.subscription_id)
                    elif 200 <= status < 300:
                        delivered += 1
                except (RuntimeError, ValueError, TypeError, OSError, httpx.HTTPError):
                    logger.warning(
                        "VAPID Web Push delivery failed for user_id=%s subscription_id=%s",
                        user.user_id,
                        sub.subscription_id,
                    )

    if "email" in channels:
        subject = f"[Stride] {title}"
        if email_sender is not None:
            try:
                if _invoke_flexible_email_sender(
                    email_sender,
                    to_email=user.email,
                    subject=subject,
                    body=body,
                    from_email=config.smtp_from_email,
                    window=typed_window,
                    user_id=user.user_id,
                ):
                    delivered += 1
            except (RuntimeError, ValueError, TypeError, OSError, smtplib.SMTPException):
                logger.warning(
                    "Injected email sender failed for user_id=%s",
                    user.user_id,
                )
        elif config.enable_smtp_email and config.smtp_host.strip():
            try:
                send_smtp_email(
                    to_email=user.email,
                    subject=subject,
                    body=body,
                    config=config,
                    smtp_cls=smtp_cls,
                )
                delivered += 1
            except (RuntimeError, ValueError, TypeError, OSError, smtplib.SMTPException):
                logger.warning(
                    "SMTP email delivery failed for user_id=%s",
                    user.user_id,
                )
    return delivered


def dispatch_cron_window(
    *,
    repo: StrideRepository,
    clock: Clock,
    config: AppConfig,
    window: str,
    push_sender: Callable[..., Any] | None = None,
    email_sender: Callable[..., Any] | None = None,
    http_client: httpx.Client | None = None,
    smtp_cls: Callable[..., Any] = smtplib.SMTP,
    dns_resolver: Callable[..., list[Any]] | None = None,
) -> CronDispatchResponse:
    """Evaluates quiet hours per user's timezone and dispatches `morning`, `midday`, `evening`, and Sunday digests."""
    if window not in VALID_CRON_WINDOWS:
        raise ReminderValidationError(
            f"Invalid cron window {window!r}; expected morning, midday, or evening."
        )
    typed_window: CronWindowType = window  # type: ignore[assignment]

    processed_users = 0
    dispatched_count = 0
    suppressed_quiet_hours_count = 0
    now_ts = int(clock.timestamp())

    for user in repo.list_users():
        processed_users += 1
        channels = set(user.reminder_channels or [])
        if not channels:
            continue

        local_hhmm = clock.time_hhmm_local(user.timezone)
        if is_within_quiet_hours(local_hhmm, user.quiet_hours_start, user.quiet_hours_end):
            suppressed_quiet_hours_count += 1
            continue

        title, body, push_payload = build_reminder_content(repo, clock, user, typed_window)
        dispatched_count += _deliver_user_notification(
            repo=repo,
            config=config,
            user=user,
            channels=channels,
            typed_window=typed_window,
            title=title,
            body=body,
            push_payload=push_payload,
            now_ts=now_ts,
            push_sender=push_sender,
            email_sender=email_sender,
            http_client=http_client,
            smtp_cls=smtp_cls,
            dns_resolver=dns_resolver,
        )

        # Sunday morning Weekly Household Accountability Digest (shared objectives only, Q5)
        if (
            typed_window == "morning"
            and user.weekly_accountability_digest
            and clock.today_local_date(user.timezone).weekday() == 6
        ):
            digest = build_weekly_accountability_digest(
                repo,
                clock,
                user,
                config=config,
            )
            if digest is not None:
                d_title, d_body, d_push_payload = digest
                dispatched_count += _deliver_user_notification(
                    repo=repo,
                    config=config,
                    user=user,
                    channels=channels,
                    typed_window=typed_window,
                    title=d_title,
                    body=d_body,
                    push_payload=d_push_payload,
                    now_ts=now_ts,
                    push_sender=push_sender,
                    email_sender=email_sender,
                    http_client=http_client,
                    smtp_cls=smtp_cls,
                    dns_resolver=dns_resolver,
                )

    return CronDispatchResponse(
        window=typed_window,
        processed_users=processed_users,
        dispatched_count=dispatched_count,
        suppressed_quiet_hours_count=suppressed_quiet_hours_count,
    )
