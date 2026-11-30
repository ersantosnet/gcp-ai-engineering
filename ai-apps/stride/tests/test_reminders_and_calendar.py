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
"""M3 tests for OIDC cron reminders, quiet hours, RFC 8292/8291 VAPID Web Push + SSRF, SMTP, and RFC 5545 calendar."""

from __future__ import annotations

import base64
import json
import secrets
import socket
import struct
from email.message import EmailMessage
from typing import Any, Self
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from stride.api import cron as cron_api
from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import PushSubscription
from stride.security import CSRF_HEADER_NAME, OAuthVerificationError
from stride.services.reminders_service import (
    WEB_PUSH_RECORD_SIZE,
    build_vapid_authorization_header,
    dispatch_cron_window,
    encrypt_rfc8291_web_push,
    is_within_quiet_hours,
    load_vapid_keypair,
    send_smtp_email,
    send_web_push_vapid,
    validate_push_delivery_ssrf,
)
from stride.storage.base import StrideRepository
from stride.storage.sqlite_repo import SQLiteRepository

CRON_AUDIENCE = "https://stride.example.run.app/api/cron"
CRON_SA_EMAIL = "stride-scheduler@example-project.iam.gserviceaccount.com"
VALID_OIDC_TOKEN = "valid-cron-oidc-jwt"


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m3-cron-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m3-cron-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "cron_oidc_audience": CRON_AUDIENCE,
        "cron_service_account_email": CRON_SA_EMAIL,
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


def _make_oidc_verifier(clock: FixedClock) -> Any:
    def verifier(token: str, expected_audience: str | None = None) -> dict[str, Any]:
        _ = expected_audience
        now_ts = int(clock.timestamp())
        if token == VALID_OIDC_TOKEN:
            return {
                "iss": "https://accounts.google.com",
                "aud": CRON_AUDIENCE,
                "email": CRON_SA_EMAIL,
                "email_verified": True,
                "exp": now_ts + 3600,
            }
        if token == "wrong-aud-token":
            return {
                "iss": "https://accounts.google.com",
                "aud": "https://wrong.example.app",
                "email": CRON_SA_EMAIL,
                "email_verified": True,
                "exp": now_ts + 3600,
            }
        if token == "wrong-sa-token":
            return {
                "iss": "https://accounts.google.com",
                "aud": CRON_AUDIENCE,
                "email": "attacker@example-project.iam.gserviceaccount.com",
                "email_verified": True,
                "exp": now_ts + 3600,
            }
        if token == "expired-token":
            return {
                "iss": "https://accounts.google.com",
                "aud": CRON_AUDIENCE,
                "email": CRON_SA_EMAIL,
                "email_verified": True,
                "exp": now_ts - 600,
            }
        raise OAuthVerificationError("Invalid OIDC token.")

    return verifier


class _AuthActor:
    """TestClient wrapper maintaining session cookie and X-CSRF-Token header."""

    def __init__(
        self,
        app: Any,
        *,
        user_id: str = "user_ana",
        email: str = "ana@example.com",
        name: str = "Ana",
        timezone_name: str = "UTC",
    ) -> None:
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/auth/dev-login",
            json={
                "user_id": user_id,
                "email": email,
                "name": name,
                "timezone": timezone_name,
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        self.user_id: str = body["user"]["user_id"]
        self.csrf_token: str = body["csrf_token"]

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.client.get(path, **kwargs)

    def post(self, path: str, json: dict[str, Any] | None = None) -> Any:
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers={CSRF_HEADER_NAME: self.csrf_token},
        )

    def category_map(self) -> dict[str, dict[str, Any]]:
        res = self.get("/api/me")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"]}


def test_cron_oidc_auth_401_precedes_invalid_window_422_and_accepts_three_windows(
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-16T12:00:00Z")
    pushes: list[dict[str, Any]] = []
    emails: list[dict[str, Any]] = []
    app = create_app(
        config=_make_config(),
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        push_sender=lambda **kw: pushes.append(kw) or True,
        email_sender=lambda **kw: emails.append(kw) or True,
    )
    client = TestClient(app)

    # Even on an invalid window ("midnight"), missing or invalid OIDC MUST return 401 before 422!
    assert client.post("/api/cron/midnight").status_code == 401
    assert client.post("/api/cron/morning").status_code == 401
    assert (
        client.post("/api/cron/morning", headers={"Authorization": "Basic Zm9vOmJhcg=="}).status_code
        == 401
    )
    assert client.post("/api/cron/morning", headers={"Authorization": "Bearer "}).status_code == 401
    for bad_tok in ("wrong-aud-token", "wrong-sa-token", "expired-token", "garbage"):
        assert (
            client.post(
                "/api/cron/morning",
                headers={"Authorization": f"Bearer {bad_tok}"},
            ).status_code
            == 401
        )
    assert pushes == [] and emails == []

    # With valid OIDC, invalid windows return 422 and valid windows return 200
    auth_hdr = {"Authorization": f"Bearer {VALID_OIDC_TOKEN}"}
    for bad_win in ("midnight", "afternoon", "unknown"):
        assert client.post(f"/api/cron/{bad_win}", headers=auth_hdr).status_code == 422

    for valid_win in ("morning", "midday", "evening"):
        res = client.post(f"/api/cron/{valid_win}", headers=auth_hdr)
        assert res.status_code == 200, res.text
        assert res.json()["window"] == valid_win


def test_quiet_hours_midnight_wrap_boundaries_2200_2300_0659_vs_0700_0800(
    repo: StrideRepository,
) -> None:
    assert is_within_quiet_hours("22:00", "22:00", "22:00") is False

    clock = FixedClock("2026-11-16T12:00:00Z")
    pushes: list[dict[str, Any]] = []
    emails: list[dict[str, Any]] = []
    app = create_app(
        config=_make_config(),
        repo=repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        push_sender=lambda **kw: pushes.append(kw) or True,
        email_sender=lambda **kw: emails.append(kw) or True,
    )
    ana = _AuthActor(app, timezone_name="UTC")
    assert (
        ana.post(
            "/api/me/settings",
            json={
                "timezone": "UTC",
                "quiet_hours_start": "22:00",
                "quiet_hours_end": "07:00",
                "reminder_channels": ["web_push", "email"],
            },
        ).status_code
        == 200
    )
    assert (
        ana.post(
            "/api/me/push-subscriptions",
            json={
                "endpoint": "https://push.example.com/sub/ana-qh",
                "keys": {"p256dh": "synthetic-p256-key", "auth": "synthetic-auth"},
            },
        ).status_code
        == 200
    )

    client = TestClient(app)
    auth_hdr = {"Authorization": f"Bearer {VALID_OIDC_TOKEN}"}

    for suppressed_hhmm in ("22:00", "23:00", "06:59"):
        pushes.clear()
        emails.clear()
        clock.set_utc(f"2026-11-16T{suppressed_hhmm}:00Z")
        body = client.post("/api/cron/evening", headers=auth_hdr).json()
        assert body["suppressed_quiet_hours_count"] == 1
        assert body["dispatched_count"] == 0
        assert pushes == [] and emails == []

    for active_hhmm in ("07:00", "08:00"):
        pushes.clear()
        emails.clear()
        clock.set_utc(f"2026-11-17T{active_hhmm}:00Z")
        body = client.post("/api/cron/morning", headers=auth_hdr).json()
        assert body["suppressed_quiet_hours_count"] == 0
        assert body["dispatched_count"] == 2
        assert len(pushes) == 1 and len(emails) == 1
        assert emails[0]["to_email"] == "ana@example.com"


def test_quiet_hours_same_day_window_and_multi_timezone_household_dispatch(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-23T02:00:00Z")
    emails: list[dict[str, Any]] = []
    app = create_app(
        config=_make_config(),
        repo=repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        email_sender=lambda **kw: emails.append(kw) or True,
    )
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    ken = _AuthActor(app, user_id="user_ken", email="ken@example.com", name="Ken")

    ana.post(
        "/api/me/settings",
        json={
            "timezone": "America/Sao_Paulo",
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
            "reminder_channels": ["email"],
        },
    )
    ken.post(
        "/api/me/settings",
        json={
            "timezone": "Asia/Tokyo",
            "quiet_hours_start": "13:00",
            "quiet_hours_end": "15:00",
            "reminder_channels": ["email"],
        },
    )

    client = TestClient(app)
    auth_hdr = {"Authorization": f"Bearer {VALID_OIDC_TOKEN}"}

    # 02:00Z == 23:00 BRT (quiet) and 11:00 JST (active)
    run1 = client.post("/api/cron/morning", headers=auth_hdr).json()
    assert run1["processed_users"] == 2
    assert run1["suppressed_quiet_hours_count"] == 1
    assert run1["dispatched_count"] == 1
    assert [e["to_email"] for e in emails] == ["ken@example.com"]

    # 05:00Z == 02:00 BRT (quiet) and 14:00 JST (quiet inside 13:00-15:00)
    emails.clear()
    clock.set_utc("2026-11-23T05:00:00Z")
    run2 = client.post("/api/cron/midday", headers=auth_hdr).json()
    assert run2["processed_users"] == 2
    assert run2["suppressed_quiet_hours_count"] == 2
    assert run2["dispatched_count"] == 0
    assert emails == []


def test_real_rfc8292_vapid_es256_jwt_and_rfc8291_aes128gcm_roundtrip_decryption(
    repo: StrideRepository,
) -> None:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from joserfc import jwt
    from joserfc.jwk import ECKey

    # 1. Generate real P-256 VAPID keypair (testing both raw 32B base64url scalar and PKCS#8 PEM)
    vapid_priv = ec.generate_private_key(ec.SECP256R1())
    raw_scalar_b64u = _b64u_encode(
        vapid_priv.private_numbers().private_value.to_bytes(32, "big")
    )
    pem_priv = vapid_priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")

    _, pub_from_raw = load_vapid_keypair(raw_scalar_b64u)
    _, pub_from_pem = load_vapid_keypair(pem_priv)
    assert pub_from_raw == pub_from_pem
    assert len(_b64u_decode(pub_from_raw)) == 65

    # Verify RFC 8292 VAPID Authorization header JWT signature and claims
    auth_hdr, pub_b64u = build_vapid_authorization_header(
        endpoint="https://push.example.com/v1/send/abc",
        vapid_subject="mailto:stride@example.com",
        vapid_private_key=raw_scalar_b64u,
        now_ts=1_760_000_000,
        ttl_seconds=3600,
    )
    assert auth_hdr.startswith("vapid t=") and f", k={pub_b64u}" in auth_hdr
    jwt_token = auth_hdr.split("vapid t=", 1)[1].split(", k=", 1)[0]
    decoded = jwt.decode(jwt_token, ECKey.import_key(pem_priv.encode("utf-8")))
    assert decoded.claims["aud"] == "https://push.example.com"
    assert decoded.claims["sub"] == "mailto:stride@example.com"
    assert decoded.claims["exp"] == 1_760_003_600

    # 2. Generate real User-Agent P-256 keypair + 16B auth secret and decrypt RFC 8291 packet
    ua_priv = ec.generate_private_key(ec.SECP256R1())
    ua_pub_bytes = ua_priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    p256dh_b64u = _b64u_encode(ua_pub_bytes)
    auth_secret = secrets.token_bytes(16)
    auth_b64u = _b64u_encode(auth_secret)

    original_json = {"title": "Stride Morning Plan", "body": "2 activities due", "window": "morning"}
    plaintext = json.dumps(original_json, separators=(",", ":")).encode("utf-8")
    wire_bytes = encrypt_rfc8291_web_push(
        plaintext=plaintext,
        p256dh_b64u=p256dh_b64u,
        auth_b64u=auth_b64u,
    )

    # Parse 86-byte RFC 8188 header on the User-Agent side and decrypt
    assert len(wire_bytes) > 86
    salt = wire_bytes[:16]
    (rs,) = struct.unpack(">I", wire_bytes[16:20])
    idlen = wire_bytes[20]
    assert rs == 4096 and idlen == 65
    as_pub_bytes = wire_bytes[21 : 21 + idlen]
    ciphertext = wire_bytes[21 + idlen :]

    as_pub_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub_bytes)
    shared_ecdh = ua_priv.exchange(ec.ECDH(), as_pub_key)
    ikm = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=auth_secret,
        info=b"WebPush: info\x00" + ua_pub_bytes + as_pub_bytes,
    ).derive(shared_ecdh)
    cek = HKDF(
        algorithm=hashes.SHA256(),
        length=16,
        salt=salt,
        info=b"Content-Encoding: aes128gcm\x00",
    ).derive(ikm)
    nonce = HKDF(
        algorithm=hashes.SHA256(),
        length=12,
        salt=salt,
        info=b"Content-Encoding: nonce\x00",
    ).derive(ikm)
    decrypted_padded = AESGCM(cek).decrypt(nonce, ciphertext, None)
    assert decrypted_padded.endswith(b"\x02")
    assert json.loads(decrypted_padded[:-1].decode("utf-8")) == original_json

    # 3. End-to-end real send_web_push_vapid via httpx.MockTransport + 410 Gone auto-cleanup
    clock = FixedClock("2026-11-16T08:00:00Z")
    cfg = _make_config(
        enable_web_push=True,
        vapid_private_key=raw_scalar_b64u,
        vapid_public_key=pub_from_raw,
        vapid_subject="mailto:stride@example.com",
    )
    app = create_app(config=cfg, repo=repo, clock=clock)
    ana = _AuthActor(app, timezone_name="UTC")
    sub_ok_id = ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/live/ok",
            "keys": {"p256dh": p256dh_b64u, "auth": auth_b64u},
        },
    ).json()["subscription_id"]
    sub_gone_id = ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/live/gone",
            "keys": {"p256dh": p256dh_b64u, "auth": auth_b64u},
        },
    ).json()["subscription_id"]
    assert sub_ok_id != sub_gone_id

    captured_requests: list[httpx.Request] = []

    def mock_handler(req: httpx.Request) -> httpx.Response:
        captured_requests.append(req)
        if str(req.url).endswith("/gone"):
            return httpx.Response(410)
        return httpx.Response(201)

    def public_dns(_host: str, port: int, _family: int = 0, _socktype: int = 0) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("142.250.190.78", port))]

    with httpx.Client(transport=httpx.MockTransport(mock_handler)) as mock_http:
        result = dispatch_cron_window(
            repo=repo,
            clock=clock,
            config=cfg,
            window="morning",
            http_client=mock_http,
            dns_resolver=public_dns,
        )

    assert result.dispatched_count == 1
    assert len(captured_requests) == 2
    assert captured_requests[0].headers["Content-Encoding"] == "aes128gcm"
    assert captured_requests[0].headers["Authorization"].startswith("vapid t=")
    remaining_ids = [s.subscription_id for s in repo.list_push_subscriptions(ana.user_id)]
    assert remaining_ids == [sub_ok_id]


def test_delivery_time_web_push_ssrf_blocks_private_metadata_and_loopback_dns_rebinding() -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    def resolver_for(ip_str: str) -> Any:
        family = socket.AF_INET6 if ":" in ip_str else socket.AF_INET
        return lambda host, port, fam=0, typ=0: [
            (family, socket.SOCK_STREAM, 6, "", (ip_str, port))
        ]

    # Global public IP succeeds in both development and production
    for env_name in ("development", "production"):
        assert (
            validate_push_delivery_ssrf(
                "https://push.example.com/sub/1",
                app_env=env_name,
                dns_resolver=resolver_for("142.250.190.78"),
            )
            == "https://push.example.com/sub/1"
        )

    # DNS-rebinding of an external FQDN to metadata, RFC1918 private, link-local, or loopback is BLOCKED in ALL envs
    for rebound_ip in (
        "169.254.169.254",
        "10.0.0.5",
        "172.16.10.4",
        "192.168.1.1",
        "127.0.0.1",
        "::1",
        "::ffff:169.254.169.254",
        "fe80::1",
    ):
        for env_name in ("development", "production"):
            with pytest.raises(ValueError, match="Blocked non-global resolved IP"):
                validate_push_delivery_ssrf(
                    "https://rebind.attacker.example/push",
                    app_env=env_name,
                    dns_resolver=resolver_for(rebound_ip),
                )

    # Localhost allowed in development, strictly blocked in production
    assert (
        validate_push_delivery_ssrf(
            "http://localhost:8089/push",
            app_env="development",
            dns_resolver=resolver_for("127.0.0.1"),
        )
        == "http://localhost:8089/push"
    )
    with pytest.raises(ValueError):
        validate_push_delivery_ssrf(
            "http://localhost:8089/push",
            app_env="production",
            dns_resolver=resolver_for("127.0.0.1"),
        )

    # Verify send_web_push_vapid blocks rebound IP BEFORE making any HTTP request
    vapid_priv = ec.generate_private_key(ec.SECP256R1())
    raw_scalar = _b64u_encode(vapid_priv.private_numbers().private_value.to_bytes(32, "big"))
    ua_pub = _b64u_encode(
        ec.generate_private_key(ec.SECP256R1())
        .public_key()
        .public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    )
    sub = PushSubscription(
        user_id="user_ana",
        endpoint="https://rebind.attacker.example/push",
        p256dh=ua_pub,
        auth=_b64u_encode(secrets.token_bytes(16)),
    )
    http_called = False

    def fail_if_called(_req: httpx.Request) -> httpx.Response:
        nonlocal http_called
        http_called = True
        return httpx.Response(201)

    with (
        httpx.Client(transport=httpx.MockTransport(fail_if_called)) as client,
        pytest.raises(ValueError, match="Blocked non-global resolved IP"),
    ):
        send_web_push_vapid(
            subscription=sub,
            payload={"title": "Test"},
            config=_make_config(
                app_env="production",
                local_dev_auth=False,
                session_secret_key=secrets.token_hex(32),
                csrf_secret_key=secrets.token_hex(32),
                enable_web_push=True,
                vapid_private_key=raw_scalar,
            ),
            now_ts=1_760_000_000,
            http_client=client,
            dns_resolver=resolver_for("169.254.169.254"),
        )
    assert http_called is False


def test_real_smtplib_tls_and_plain_email_delivery_and_header_sanitization(
    sqlite_repo: SQLiteRepository,
) -> None:
    smtp_events: list[str] = []
    sent_messages: list[EmailMessage] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
            smtp_events.append(f"connect:{host}:{port}:{timeout}")

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_exc: object) -> None:
            smtp_events.append("close")

        def ehlo(self) -> None:
            smtp_events.append("ehlo")

        def starttls(self, context: Any = None) -> None:
            assert context is not None
            smtp_events.append("starttls")

        def login(self, username: str, password: str) -> None:
            smtp_events.append(f"login:{username}:{len(password)}")

        def send_message(self, msg: EmailMessage) -> None:
            sent_messages.append(msg)
            smtp_events.append("send_message")

    cfg = _make_config(
        enable_smtp_email=True,
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="mailer",
        smtp_password="secret-smtp-password",
        smtp_from_email="stride@example.com",
        smtp_use_tls=True,
    )
    send_smtp_email(
        to_email="ana@example.com\r\nBcc:evil@example.com",
        subject="Morning\r\nInjected:1",
        body="Body text",
        config=cfg,
        smtp_cls=FakeSMTP,
    )
    assert "starttls" in smtp_events
    assert "login:mailer:20" in smtp_events
    assert len(sent_messages) == 1
    assert "\r" not in str(sent_messages[0]["To"]) and "\n" not in str(sent_messages[0]["To"])
    assert "\r" not in str(sent_messages[0]["Subject"])

    # Verify partial push endpoint failure does not abort real SMTP delivery in dispatch_cron_window
    clock = FixedClock("2026-11-16T08:00:00Z")
    app = create_app(config=cfg, repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app, timezone_name="UTC")
    ana.post("/api/me/settings", json={"reminder_channels": ["web_push", "email"]})
    ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/broken",
            "keys": {"p256dh": "k1", "auth": "a1"},
        },
    )
    ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/healthy",
            "keys": {"p256dh": "k2", "auth": "a2"},
        },
    )

    def flaky_push(**kw: Any) -> bool:
        if "broken" in kw["endpoint"]:
            raise RuntimeError("Simulated push relay outage")
        return True

    sent_messages.clear()
    res = dispatch_cron_window(
        repo=sqlite_repo,
        clock=clock,
        config=cfg,
        window="morning",
        push_sender=flaky_push,
        email_sender=None,
        smtp_cls=FakeSMTP,
    )
    assert res.dispatched_count == 2  # 1 healthy push + 1 real SMTP email
    assert len(sent_messages) == 1


def test_reminder_copy_morning_midday_pace_catch_up_and_evening_no_pii_leak(
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-16T14:30:00Z")
    pushes: list[dict[str, Any]] = []
    emails: list[dict[str, Any]] = []
    app = create_app(
        config=_make_config(),
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        push_sender=lambda **kw: pushes.append(kw) or True,
        email_sender=lambda **kw: emails.append(kw) or True,
    )
    ana = _AuthActor(app, timezone_name="UTC")
    cat_id = ana.category_map()["Self-improvement"]["category_id"]
    ana.post(
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 60,
            "minimum_version": "10 air squats",
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    ana.post(
        "/api/tasks",
        json={
            "title": "File taxes",
            "category_id": cat_id,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    )
    goal_id = ana.post(
        "/api/goals",
        json={"title": "Health", "why": "Private", "target_date": "2027-01-01"},
    ).json()["goal"]["goal_id"]
    met_id = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Body weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]
    ana.post(f"/api/metrics/{met_id}/measurements", json={"value": 71.2})
    ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/ana-copy",
            "keys": {"p256dh": "k", "auth": "a"},
        },
    )

    client = TestClient(app)
    auth_hdr = {"Authorization": f"Bearer {VALID_OIDC_TOKEN}"}

    for tone in ("supportive", "balanced", "direct"):
        ana.post(
            "/api/me/settings",
            json={"tone": tone, "reminder_channels": ["web_push", "email"]},
        )
        for win in ("morning", "midday", "evening"):
            pushes.clear()
            emails.clear()
            res = client.post(f"/api/cron/{win}", headers=auth_hdr)
            assert res.status_code == 200
            payload = pushes[0]["payload"]
            assert payload["icon"] == "/static/icons/icon-192.png"
            assert payload["data"]["url"] == "/"
            assert "71.2" not in json.dumps(payload)
            assert "71.2" not in emails[0]["body"]
            if win == "midday":
                assert "0/300 min" not in payload["body"]
                assert "Gym" in payload["body"] or "left" in payload["body"].lower()
            if win == "evening":
                assert "10 air squats" in payload["body"]
                body_lower = payload["body"].lower()
                assert "miss reason" not in body_lower
                assert "close out" not in body_lower
                assert "tag why" not in body_lower


def test_calendar_link_snapshot_timezone_conversion_task_and_activity_resolution(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, timezone_name="America/Sao_Paulo")
    cats = ana.category_map()

    # Zero OAuth calendar scope check
    start_res = ana.get("/api/auth/google/start", follow_redirects=False)
    scope_str = parse_qs(urlparse(start_res.headers["location"]).query)["scope"][0]
    assert set(scope_str.split()) == {"openid", "email", "profile"}
    assert "calendar" not in scope_str.lower()

    # Task resolution in America/Sao_Paulo (UTC-3): 09:00 local -> 12:00Z, 45m -> 12:45Z
    task_id = ana.post(
        "/api/tasks",
        json={
            "title": "Architecture Review",
            "category_id": cats["Core work"]["category_id"],
            "planned_date": "2026-11-22",
            "estimated_minutes": 45,
        },
    ).json()["task"]["task_id"]
    t_link = ana.get(f"/api/calendar/link?task_id={task_id}&start_hhmm=09:00")
    assert t_link.status_code == 200, t_link.text
    tq = parse_qs(urlparse(t_link.json()["google_calendar_url"]).query)
    assert tq["action"] == ["TEMPLATE"]
    assert tq["text"] == ["Architecture Review"]
    assert tq["dates"] == ["20261122T120000Z/20261122T124500Z"]
    assert tq["ctz"] == ["America/Sao_Paulo"]

    # Activity resolution inherits title & daily_target + midnight rollover (23:30 local + 60m)
    act_id = ana.post(
        "/api/activities",
        json={
            "title": "Evening Stretch",
            "category_id": cats["Self-improvement"]["category_id"],
            "kind": "duration",
            "daily_target": 60,
        },
    ).json()["activity"]["activity_id"]
    a_link = ana.get(
        f"/api/calendar/link?activity_id={act_id}&date=2026-11-22&start_hhmm=23:30"
    )
    assert a_link.status_code == 200
    aq = parse_qs(urlparse(a_link.json()["google_calendar_url"]).query)
    assert aq["text"] == ["Evening Stretch"]
    assert aq["dates"] == ["20261123T023000Z/20261123T033000Z"]


def test_calendar_ics_rfc5545_snapshot_crlf_escaping_folding_and_headers(
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app, timezone_name="America/Sao_Paulo")

    query = "title=Deep+Work%3A+Plan%2C+Review%3B+Ship&date=2026-11-22&start_hhmm=09:00&minutes=45"
    res1 = ana.get(f"/api/calendar/ics?{query}")
    res2 = ana.get(f"/api/calendar/ics?{query}")
    assert res1.status_code == 200
    assert res1.content == res2.content  # byte-identical snapshot under FixedClock
    assert res1.headers["content-type"] == "text/calendar; charset=utf-8"
    assert 'attachment; filename="stride-deep-work-plan-review-ship-2026-11-22.ics"' == (
        res1.headers["content-disposition"]
    )

    ics = res1.text
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    unfolded = ics.replace("\r\n ", "")
    assert "DTSTAMP:20261122T100000Z\r\n" in unfolded
    assert "DTSTART:20261122T120000Z\r\n" in unfolded
    assert "DTEND:20261122T124500Z\r\n" in unfolded
    assert "SUMMARY:Deep Work: Plan\\, Review\\; Ship\r\n" in unfolded

    # Long multi-byte UTF-8 Unicode title folds cleanly to <= 75 UTF-8 octets per physical line
    long_unicode_title = "Foco Profundo — Revisão Estratégica & Planejamento Semanal 🚀 " * 2
    res_long = ana.get(
        "/api/calendar/ics",
        params={
            "title": long_unicode_title.strip(),
            "date": "2026-11-22",
            "start_hhmm": "10:00",
            "minutes": 60,
        },
    )
    assert res_long.status_code == 200
    for physical_line in res_long.text.split("\r\n"):
        assert len(physical_line.encode("utf-8")) <= 75
    assert f"SUMMARY:{long_unicode_title.strip()}" in res_long.text.replace("\r\n ", "")


def test_calendar_negative_auth_401_cross_tenant_idor_404_and_validation_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    anon = TestClient(app)

    assert (
        anon.get("/api/calendar/link?title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=30").status_code
        == 401
    )
    assert (
        anon.get("/api/calendar/ics?title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=30").status_code
        == 401
    )

    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _AuthActor(app, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_cat = bob.category_map()["Core work"]["category_id"]
    b_task_id = bob.post(
        "/api/tasks",
        json={"title": "Bob private", "category_id": bob_cat, "planned_date": "2026-11-22"},
    ).json()["task"]["task_id"]
    b_act_id = bob.post(
        "/api/activities",
        json={"title": "Bob run", "category_id": bob_cat, "kind": "duration", "daily_target": 30},
    ).json()["activity"]["activity_id"]

    # Cross-tenant and unknown IDs -> 404
    for endpoint in ("/api/calendar/link", "/api/calendar/ics"):
        assert ana.get(f"{endpoint}?task_id={b_task_id}").status_code == 404
        assert ana.get(f"{endpoint}?activity_id={b_act_id}").status_code == 404
        assert ana.get(f"{endpoint}?task_id=tsk_missing").status_code == 404
        assert ana.get(f"{endpoint}?activity_id=act_missing").status_code == 404

    # Malformed date, start_hhmm, minutes, control chars, or missing title -> 422
    bad_queries = (
        "date=2026-11-22&start_hhmm=09:00&minutes=30",
        "title=&date=2026-11-22&start_hhmm=09:00&minutes=30",
        "title=Gym",
        "title=Gym&date=2026-02-30&start_hhmm=09:00&minutes=30",
        "title=Gym&date=2026-11-22&start_hhmm=25:00&minutes=30",
        "title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=-15",
        "title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=0",
        "title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=1441",
        "title=Gym%00Bad&date=2026-11-22&start_hhmm=09:00&minutes=30",
    )
    for q in bad_queries:
        assert ana.get(f"/api/calendar/link?{q}").status_code == 422, q
        assert ana.get(f"/api/calendar/ics?{q}").status_code == 422, q


def test_rfc8291_web_push_single_record_4079_byte_boundary_and_overflow_guard() -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    vapid_priv = ec.generate_private_key(ec.SECP256R1())
    raw_scalar = _b64u_encode(vapid_priv.private_numbers().private_value.to_bytes(32, "big"))
    ua_priv = ec.generate_private_key(ec.SECP256R1())
    ua_pub_bytes = ua_priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    p256dh_b64u = _b64u_encode(ua_pub_bytes)
    auth_b64u = _b64u_encode(secrets.token_bytes(16))

    # Exact single-record capacity: 4096 - 16 (AES-GCM tag) - 1 (0x02 delimiter) = 4079 bytes
    max_plaintext = b"P" * (WEB_PUSH_RECORD_SIZE - 17)
    assert len(max_plaintext) == 4079
    wire_exact = encrypt_rfc8291_web_push(
        plaintext=max_plaintext,
        p256dh_b64u=p256dh_b64u,
        auth_b64u=auth_b64u,
    )
    (rs,) = struct.unpack(">I", wire_exact[16:20])
    assert rs == WEB_PUSH_RECORD_SIZE
    assert len(wire_exact) == 86 + WEB_PUSH_RECORD_SIZE
    assert len(wire_exact[86:]) == WEB_PUSH_RECORD_SIZE

    # Direct callers passing > 4079 bytes raise a clean ValueError instead of overflowing rs=4096
    for overflow_len in (WEB_PUSH_RECORD_SIZE - 16, WEB_PUSH_RECORD_SIZE, 8192):
        with pytest.raises(ValueError, match="4079"):
            encrypt_rfc8291_web_push(
                plaintext=b"P" * overflow_len,
                p256dh_b64u=p256dh_b64u,
                auth_b64u=auth_b64u,
            )

    # Oversized JSON payload in send_web_push_vapid raises ValueError before transmitting HTTP bytes
    sub = PushSubscription(
        user_id="user_ana",
        endpoint="https://push.example.com/sub/oversized",
        p256dh=p256dh_b64u,
        auth=auth_b64u,
    )
    http_sent = False

    def fail_if_sent(_req: httpx.Request) -> httpx.Response:
        nonlocal http_sent
        http_sent = True
        return httpx.Response(201)

    with (
        httpx.Client(transport=httpx.MockTransport(fail_if_sent)) as mock_http,
        pytest.raises(ValueError, match="4079"),
    ):
        send_web_push_vapid(
            subscription=sub,
            payload={"title": "Oversized", "body": "X" * 4100},
            config=_make_config(enable_web_push=True, vapid_private_key=raw_scalar),
            now_ts=1_760_000_000,
            http_client=mock_http,
        )
    assert http_sent is False


def test_cron_and_calendar_finite_safe_route_401_before_422_and_no_500(
    repo: StrideRepository,
) -> None:
    assert cron_api.router.route_class is FiniteSafeAPIRoute
    for route in cron_api.router.routes:
        assert isinstance(route, FiniteSafeAPIRoute)

    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(
        config=_make_config(),
        repo=repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        push_sender=lambda **_kw: True,
        email_sender=lambda **_kw: True,
    )
    anon = TestClient(app, raise_server_exceptions=False)

    nonfinite_bodies = (
        b'{"x": 1e500}',
        b'{"x": -1e500}',
        b'{"x": NaN}',
        b'{"x": Infinity}',
        b'{"x": -Infinity}',
    )

    # 1. Depends(require_cron_oidc) STILL guarantees 401 precedes 422 on /api/cron/{window}
    for raw_body in (b"", *nonfinite_bodies):
        assert (
            anon.post(
                "/api/cron/midnight",
                content=raw_body,
                headers={"Content-Type": "application/json"},
            ).status_code
            == 401
        )
        assert (
            anon.post(
                "/api/cron/midnight",
                content=raw_body,
                headers={"Authorization": "Bearer garbage", "Content-Type": "application/json"},
            ).status_code
            == 401
        )

    # 2. With valid Bearer OIDC, invalid window returns 422 and valid window returns 200 (never 500)
    oidc_json_hdrs = {
        "Authorization": f"Bearer {VALID_OIDC_TOKEN}",
        "Content-Type": "application/json",
    }
    for raw_body in nonfinite_bodies:
        bad_win_res = anon.post("/api/cron/midnight", content=raw_body, headers=oidc_json_hdrs)
        assert bad_win_res.status_code == 422
        ok_win_res = anon.post("/api/cron/morning", content=raw_body, headers=oidc_json_hdrs)
        assert ok_win_res.status_code == 200

    # 3. Calendar routes enforce 401 when unauthenticated and 422 (never 500) on non-finite query inputs
    for bad_minutes in ("1e500", "-1e500", "NaN", "Infinity", "-Infinity"):
        for endpoint in ("/api/calendar/link", "/api/calendar/ics"):
            url = f"{endpoint}?title=Gym&date=2026-11-22&start_hhmm=09:00&minutes={bad_minutes}"
            assert anon.get(url).status_code == 401

    auth_client = TestClient(app, raise_server_exceptions=False)
    login_res = auth_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert login_res.status_code == 200
    for bad_minutes in ("1e500", "-1e500", "NaN", "Infinity", "-Infinity"):
        for endpoint in ("/api/calendar/link", "/api/calendar/ics"):
            res = auth_client.get(
                f"{endpoint}?title=Gym&date=2026-11-22&start_hhmm=09:00&minutes={bad_minutes}"
            )
            assert res.status_code == 422
            assert "detail" in res.json()


def test_sunday_morning_weekly_accountability_digest_privacy_quiet_hours_and_ssrf(
    repo: StrideRepository,
) -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    from stride.models import Membership

    # 2026-11-22 is a Sunday!
    clock = FixedClock("2026-11-22T09:00:00Z")
    pushes: list[dict[str, Any]] = []
    emails: list[dict[str, Any]] = []
    app = create_app(
        config=_make_config(),
        repo=repo,
        clock=clock,
        oidc_verifier=_make_oidc_verifier(clock),
        push_sender=lambda **kw: pushes.append(kw) or True,
        email_sender=lambda **kw: emails.append(kw) or True,
    )
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana", timezone_name="UTC")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com", name="Eri", timezone_name="UTC")

    hh_id = ana.post("/api/family/households", json={"name": "Casa Santos"}).json()["household"]["household_id"]
    repo.upsert_membership(
        Membership(household_id=hh_id, user_id=eri.user_id, role="member", joined_at=clock.now_utc_iso())
    )

    ana.post(
        "/api/me/settings",
        json={
            "timezone": "UTC",
            "reminder_channels": ["web_push", "email"],
            "weekly_accountability_digest": True,
        },
    )
    eri.post(
        "/api/me/settings",
        json={
            "timezone": "UTC",
            "reminder_channels": ["email"],
            "weekly_accountability_digest": False,
        },
    )
    ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/ana-sun",
            "keys": {"p256dh": "k", "auth": "a"},
        },
    )

    # Eri creates 1 household goal WITH measurements, 1 household goal WITHOUT measurements, and 1 private goal
    g_vis = eri.post(
        "/api/goals/plan",
        json={
            "title": "Run Half-Marathon",
            "visibility": "household",
            "share_measurements_with_household": True,
            "metrics": [
                {"name": "Long run", "unit": "km", "direction": "increase", "baseline": 8.0, "target": 21.1}
            ],
            "habits": [
                {
                    "title": "Long Run",
                    "kind": "duration",
                    "daily_target": 40,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 3,
                    "if_then_plans": [
                        {"trigger": "If morning rain hits", "action": "Run 20m on indoor treadmill"}
                    ],
                }
            ],
        },
    ).json()
    eri.post(f"/api/metrics/{g_vis['metrics'][0]['metric_id']}/measurements", json={"value": 10.5})

    g_hid = eri.post(
        "/api/goals/plan",
        json={
            "title": "Spanish B1",
            "visibility": "household",
            "share_measurements_with_household": False,
            "metrics": [
                {"name": "Lessons", "unit": "lessons", "direction": "increase", "baseline": 0.0, "target": 30.0}
            ],
        },
    ).json()
    eri.post(f"/api/metrics/{g_hid['metrics'][0]['metric_id']}/measurements", json={"value": 4.2})

    g_priv = eri.post(
        "/api/goals/plan",
        json={
            "title": "Secret Career Pivot",
            "visibility": "private",
            "share_measurements_with_household": True,
            "metrics": [
                {"name": "Interviews", "unit": "count", "direction": "increase", "baseline": 0.0, "target": 5.0}
            ],
        },
    ).json()
    eri.post(f"/api/metrics/{g_priv['metrics'][0]['metric_id']}/measurements", json={"value": 3.9})

    client = TestClient(app)
    auth_hdr = {"Authorization": f"Bearer {VALID_OIDC_TOKEN}"}

    # 1. Sunday morning -> Ana gets regular nudge + Weekly Household Accountability Digest; Eri opted out of digest
    res_sun = client.post("/api/cron/morning", headers=auth_hdr)
    assert res_sun.status_code == 200
    ana_emails = [e for e in emails if e["to_email"] == "ana@example.com"]
    eri_emails = [e for e in emails if e["to_email"] == "eri@example.com"]
    digest_emails = [e for e in ana_emails if "Accountability Digest" in e["subject"] or "Household" in e["subject"]]
    assert len(digest_emails) == 1
    assert all("Accountability Digest" not in e["subject"] for e in eri_emails)
    digest_body = digest_emails[0]["body"]
    assert "Run Half-Marathon" in digest_body
    assert "Spanish B1" in digest_body
    assert "10.5" in digest_body
    # STRICT PRIVACY: private goal & non-shared measurements NEVER appear in digest!
    assert "Secret Career Pivot" not in digest_body
    assert "3.9" not in digest_body
    assert "4.2" not in digest_body

    # 2. Monday morning -> ZERO Sunday accountability digests dispatched
    pushes.clear()
    emails.clear()
    clock.set_utc("2026-11-23T09:00:00Z")
    res_mon = client.post("/api/cron/morning", headers=auth_hdr)
    assert res_mon.status_code == 200
    assert all("Accountability Digest" not in e["subject"] for e in emails)

    # 3. Sunday morning during Ana's quiet hours (06:00Z inside 22:00-07:00) -> suppressed cleanly
    pushes.clear()
    emails.clear()
    clock.set_utc("2026-11-29T06:00:00Z")
    res_qh = client.post("/api/cron/morning", headers=auth_hdr)
    assert res_qh.status_code == 200
    assert all(e["to_email"] != "ana@example.com" for e in emails)
    assert pushes == []

    # 4. SSRF guard blocks rebound IP for Sunday digest push delivery BEFORE HTTP request
    vapid_priv = ec.generate_private_key(ec.SECP256R1())
    raw_scalar = _b64u_encode(vapid_priv.private_numbers().private_value.to_bytes(32, "big"))
    ua_pub = _b64u_encode(
        ec.generate_private_key(ec.SECP256R1())
        .public_key()
        .public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    )
    ana.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://rebind.attacker.example/sun-digest",
            "keys": {"p256dh": ua_pub, "auth": _b64u_encode(secrets.token_bytes(16))},
        },
    )
    clock.set_utc("2026-11-29T09:00:00Z")
    http_called = False

    def _fail_http(_req: httpx.Request) -> httpx.Response:
        nonlocal http_called
        http_called = True
        return httpx.Response(201)

    with httpx.Client(transport=httpx.MockTransport(_fail_http)) as mock_http:
        dispatch_cron_window(
            repo=repo,
            clock=clock,
            config=_make_config(
                enable_web_push=True,
                vapid_private_key=raw_scalar,
            ),
            window="morning",
            email_sender=lambda **_kw: True,
            http_client=mock_http,
            dns_resolver=lambda host, port, fam=0, typ=0: [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))
            ],
        )
    assert http_called is False
