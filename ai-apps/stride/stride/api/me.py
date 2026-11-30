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
"""Me screen routes: points/level/PRs, 7d & 30d consistency, settings, categories, push, export, and account deletion."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Sequence
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import ValidationError

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import (
    get_clock,
    get_config,
    get_repo,
    get_security_manager,
    require_current_user,
    require_session,
)
from stride.models import (
    Category,
    CategoryResponse,
    CategoryUpsertRequest,
    DeleteAccountRequest,
    DeleteAccountResponse,
    GoalPhase,
    MeResponse,
    PushSubscription,
    PushSubscriptionRequest,
    PushSubscriptionResponse,
    ReminderChannelType,
    SessionRecord,
    User,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
    new_id,
)
from stride.security import SessionAndSecurityManager
from stride.services.consistency_service import (
    build_30_day_chain,
    compute_activity_consistency,
    compute_activity_streak,
    compute_consistency_7d_delta_pct,
    compute_discipline_score,
)
from stride.services.scoring_service import (
    compute_level,
    compute_personal_records,
    compute_postpone_reason_breakdown,
    serialize_personal_records_with_aliases,
)
from stride.storage.base import StrideRepository

router = APIRouter(prefix="/api/me", tags=["me"], route_class=FiniteSafeAPIRoute)


@router.get("")
def get_me(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> dict[str, Any]:
    """Returns profile, sharing, points/level/ledger check, 7d & 30d consistency, streaks, PRs, and v2 settings."""
    all_cats = repo.list_categories(user.user_id, include_archived=True)
    if not all_cats:
        repo.initialize_user_defaults(user.user_id)

    today_local = clock.today_local(user.timezone)
    categories = repo.list_categories(user.user_id, include_archived=False)
    activities = repo.list_activities(user.user_id, include_archived=False)
    active_goals = repo.list_goals(user.user_id, status="active")
    goal_phases_by_goal: dict[str, Sequence[GoalPhase]] = {
        g.goal_id: g.phases for g in active_goals
    }
    month_rollups = repo.list_habit_month_rollups(user.user_id)
    active_entries = repo.list_time_entries(
        user.user_id,
        end_date=today_local,
        include_undone=False,
    )
    score_events = repo.list_score_events(user.user_id)

    consistency_7d = [
        compute_activity_consistency(act, active_entries, today_local, window_days=7)
        for act in activities
    ]
    consistency_30d = [
        compute_activity_consistency(act, active_entries, today_local, window_days=30)
        for act in activities
    ]
    streak_source = month_rollups if month_rollups else active_entries
    streaks = [
        compute_activity_streak(
            act,
            streak_source,
            today_local,
            streak_freezes_available=user.streak_freezes_available,
            goal_phases=goal_phases_by_goal.get(act.goal_id, ()) if act.goal_id else (),
        )
        for act in activities
    ]
    discipline_score, formula_display = compute_discipline_score(
        activities,
        active_entries,
        today_local,
        month_rollups=(month_rollups if month_rollups else None),
        goal_phases_by_goal=goal_phases_by_goal,
    )

    total_points = repo.sum_score_points(user.user_id)
    score_events_total_check = sum(int(ev.points) for ev in score_events)
    level, next_level_points = compute_level(total_points)
    prs = compute_personal_records(repo, clock, user, today_local=today_local)
    postpone_breakdown = compute_postpone_reason_breakdown(repo, user.user_id)
    chain_30d = build_30_day_chain(activities, active_entries, today_local)
    consistency_7d_delta_pct = compute_consistency_7d_delta_pct(
        activities,
        active_entries,
        today_local,
    )

    validated = MeResponse(
        user=user.to_public(),
        sharing=user.sharing.model_copy(),
        total_points=total_points,
        level=level,
        next_level_points=next_level_points,
        discipline_score=discipline_score,
        formula_display=formula_display,
        consistency_7d=consistency_7d,
        consistency_30d=consistency_30d,
        streaks=streaks,
        personal_records=prs,
        postpone_reason_breakdown=postpone_breakdown,
        categories=categories,
        score_events_total_check=score_events_total_check,
        chain_30d=chain_30d,
        consistency_7d_delta_pct=consistency_7d_delta_pct,
        weekly_capacity_hours=user.weekly_capacity_hours,
        drift_alert_threshold_pct=int(user.drift_alert_threshold_pct),
        weekly_accountability_digest=bool(user.weekly_accountability_digest),
        ai_planner_enabled=bool(config.enable_ai_planner),
    )
    payload = validated.model_dump()
    payload["personal_records"] = serialize_personal_records_with_aliases(prs)
    return payload


@router.post("/settings", response_model=UserSettingsResponse)
def post_me_settings(
    payload: UserSettingsUpdateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
) -> UserSettingsResponse:
    """Updates user preferences (timezone, capacity, drift threshold, digest, tone, theme, reminders) and sharing."""
    merged_data = user.model_dump()
    scalar_fields = (
        "name",
        "timezone",
        "drift_alert_threshold_pct",
        "weekly_accountability_digest",
        "tone",
        "theme",
        "sound_enabled",
        "motion_enabled",
        "quiet_hours_start",
        "quiet_hours_end",
        "streak_freezes_available",
    )
    for field_name in scalar_fields:
        incoming_val = getattr(payload, field_name)
        if incoming_val is not None:
            merged_data[field_name] = incoming_val

    # Distinguish omitted `weekly_capacity_hours` (preserve) vs explicit `null` (clear to None)
    if "weekly_capacity_hours" in payload.model_fields_set:
        merged_data["weekly_capacity_hours"] = payload.weekly_capacity_hours

    if payload.reminder_channels is not None:
        dedup_channels: list[ReminderChannelType] = []
        for ch in payload.reminder_channels:
            if ch not in dedup_channels:
                dedup_channels.append(ch)
        merged_data["reminder_channels"] = dedup_channels

    merged_sharing = payload.merge_into_sharing(user.sharing)
    merged_data["sharing"] = merged_sharing.model_dump()

    try:
        updated_user = User.model_validate(merged_data)
        saved_user = repo.upsert_user(updated_user)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return UserSettingsResponse(
        user=saved_user.to_public(),
        sharing=saved_user.sharing,
    )


@router.post("/categories", response_model=CategoryResponse)
def post_me_categories(
    payload: CategoryUpsertRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> CategoryResponse:
    """Creates or updates a user-owned Life Area `Category` (`404` if cross-tenant)."""
    if payload.category_id is not None:
        existing = repo.get_category(user.user_id, payload.category_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Category not found.")
        updated = existing.model_copy(
            update={
                "name": payload.name,
                "color": payload.color,
                "icon": payload.icon,
                "sort_order": (
                    payload.sort_order
                    if payload.sort_order is not None
                    else existing.sort_order
                ),
                "archived": payload.archived,
            }
        )
        saved = repo.upsert_category(user.user_id, updated)
        return CategoryResponse(category=saved)

    all_cats = repo.list_categories(user.user_id, include_archived=True)
    next_sort = (
        payload.sort_order
        if payload.sort_order is not None
        else min(1000, max((int(c.sort_order) for c in all_cats), default=-1) + 1)
    )
    created = Category(
        category_id=new_id("cat"),
        user_id=user.user_id,
        name=payload.name,
        color=payload.color,
        icon=payload.icon,
        sort_order=next_sort,
        archived=payload.archived,
        created_at=clock.now_utc_iso(),
    )
    saved = repo.upsert_category(user.user_id, created)
    return CategoryResponse(category=saved)


_DEV_PUSH_HTTP_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "testserver"})
_BLOCKED_PUSH_HOSTS: frozenset[str] = frozenset({
    "metadata",
    "metadata.google.internal",
    "instance-data",
})
_BLOCKED_PUSH_SUFFIXES: tuple[str, ...] = (
    ".internal",
    ".local",
    ".localhost",
    ".home.arpa",
    ".lan",
)
_LOOPBACK_ALLOWED_IPS: frozenset[ipaddress.IPv4Address | ipaddress.IPv6Address] = frozenset({
    ipaddress.IPv4Address("127.0.0.1"),
    ipaddress.IPv6Address("::1"),
})
_DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def validate_push_subscription_endpoint(raw_endpoint: str, *, app_env: str) -> str:
    """Validates Web Push `endpoint` URL hostname and IP-literal SSRF safety without live DNS."""
    cleaned = raw_endpoint.strip()
    if not cleaned or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValueError("Invalid Web Push endpoint URL.")
    if "\\" in cleaned:
        raise ValueError("Backslashes are not permitted in Web Push endpoint URL.")

    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    is_prod = app_env.strip().lower() == "production"

    if scheme not in ("https", "http"):
        raise ValueError("Web Push endpoint must use https://.")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("Web Push endpoint must not include userinfo credentials.")

    port = parsed.port
    if port == 0:
        raise ValueError("Web Push endpoint port cannot be 0.")

    raw_host = parsed.hostname
    if not raw_host:
        raise ValueError("Web Push endpoint must include a non-empty hostname.")
    if "%" in raw_host:
        raise ValueError("IPv6 zone identifiers are not permitted in Web Push endpoints.")

    host_lower = raw_host.lower()
    if scheme == "http" and (is_prod or host_lower not in _DEV_PUSH_HTTP_HOSTS):
        raise ValueError("Web Push endpoint must use https://.")

    host = host_lower.rstrip(".")
    if not host or ".." in host_lower:
        raise ValueError("Web Push endpoint must include a valid hostname.")

    has_ipv6_brackets = "[" in parsed.netloc or "]" in parsed.netloc
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        if has_ipv6_brackets or ":" in host:
            raise ValueError("Invalid IPv6 literal in Web Push endpoint.") from None

    if ip_obj is not None:
        if not is_prod and ip_obj in _LOOPBACK_ALLOWED_IPS:
            return cleaned
        eff_ip = getattr(ip_obj, "ipv4_mapped", None) or ip_obj
        if (
            not eff_ip.is_global
            or eff_ip.is_private
            or eff_ip.is_loopback
            or eff_ip.is_link_local
            or eff_ip.is_multicast
            or eff_ip.is_reserved
            or eff_ip.is_unspecified
        ):
            raise ValueError("Non-global IP literals are not permitted for Web Push endpoints.")
        return cleaned

    if host in ("localhost", "testserver"):
        if is_prod:
            raise ValueError(f"Local host {host!r} is not permitted in production.")
        return cleaned

    if host in _BLOCKED_PUSH_HOSTS or any(host.endswith(suf) for suf in _BLOCKED_PUSH_SUFFIXES):
        raise ValueError("Internal or local-network hostnames are not permitted.")

    labels = host.split(".")
    if len(labels) < 2 or len(host) > 253:
        raise ValueError("Web Push endpoint hostname must be a fully qualified domain name.")

    if labels[-1].isdigit() or all(
        lbl.isdigit()
        or (lbl.startswith("0x") and len(lbl) > 2 and all(c in "0123456789abcdef" for c in lbl[2:]))
        for lbl in labels
    ):
        raise ValueError("Numeric or non-canonical IP encodings are not permitted.")

    if not all(_DNS_LABEL_RE.match(lbl) for lbl in labels):
        raise ValueError("Invalid hostname label in Web Push endpoint.")

    return cleaned


@router.post("/push-subscriptions", response_model=PushSubscriptionResponse)
def post_me_push_subscriptions(
    payload: PushSubscriptionRequest,
    request: Request,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> PushSubscriptionResponse:
    """Registers or updates an RFC 8030 / RFC 8291 Web Push subscription for the authenticated user."""
    user_agent = (request.headers.get("user-agent") or "").strip()[:256]
    try:
        validated_endpoint = validate_push_subscription_endpoint(
            payload.endpoint,
            app_env=config.app_env,
        )
        sub = PushSubscription(
            user_id=user.user_id,
            endpoint=validated_endpoint,
            p256dh=payload.keys.p256dh,
            auth=payload.keys.auth,
            user_agent=user_agent,
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    saved = repo.upsert_push_subscription(user.user_id, sub)
    return PushSubscriptionResponse(subscription_id=saved.subscription_id)


@router.get("/export")
def get_me_export(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
) -> dict[str, Any]:
    """Exports the complete tenant-scoped JSON data bundle with masked user email."""
    bundle = repo.export_user_data(user.user_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="User data not found.")
    return bundle


@router.post("/delete-account", response_model=DeleteAccountResponse)
def post_me_delete_account(
    _payload: DeleteAccountRequest,
    response: Response,
    session: Annotated[SessionRecord, Depends(require_session)],
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> DeleteAccountResponse:
    """Cascades erasure across all user tenant data, revokes every active session, and clears cookies."""
    security.revoke_all_user_sessions(user.user_id)
    security.revoke_session_by_hash(session.session_hash)
    repo.delete_user_account(user.user_id)
    security.clear_session_cookie(response)
    return DeleteAccountResponse(status="deleted")
