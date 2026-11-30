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
"""Security, persisted SHA-256 session, CSRF, CSP, rate limit, OAuth PKCE, and OIDC cron tests."""

from __future__ import annotations

import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qs, quote, urljoin, urlparse

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from stride.api.auth import _sanitize_next_path
from stride.clock import FixedClock
from stride.config import _EPHEMERAL_SECRET_CACHE, AppConfig, resolve_secret
from stride.deps import require_cron_oidc, require_current_user
from stride.main import DEFAULT_STATIC_DIR, _maybe_seed_development_data, create_app
from stride.models import Household, HouseholdInvitation, TimeEntry, User
from stride.security import CSRF_HEADER_NAME, OAuthVerificationError
from stride.storage.base import StrideRepository


def _test_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-test-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "test-oauth-client-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "cron_oidc_audience": "https://stride.example.run.app",
        "cron_service_account_email": "stride-scheduler@example-project.iam.gserviceaccount.com",
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


def test_persisted_sha256_session_never_stores_raw_token(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config()
    app1 = create_app(config=cfg, repo=repo, clock=clock)
    client1 = TestClient(app1)

    login_res = client1.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert login_res.status_code == 200
    raw_id = client1.cookies.get("stride_session")
    assert raw_id is not None

    # Raw token is never stored as a session key; only its SHA-256 hex digest exists in storage
    assert repo.get_session(raw_id) is None
    expected_hash = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()
    persisted = repo.get_session(expected_hash)
    assert persisted is not None
    assert persisted.user_id == "user_ana"

    # A brand-new app instance sharing `repo` recognizes the session (Cloud Run scale-to-zero survival)
    app2 = create_app(config=cfg, repo=repo, clock=clock)
    client2 = TestClient(app2)
    client2.cookies.set("stride_session", raw_id)
    sess_res = client2.get("/api/auth/session")
    assert sess_res.status_code == 200
    assert sess_res.json()["authenticated"] is True
    assert sess_res.json()["user"]["user_id"] == "user_ana"


def test_rolling_30_day_session_expiration(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    t0 = clock.timestamp()
    app = create_app(config=_test_config(), repo=repo, clock=clock)
    client = TestClient(app)

    res = client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert res.status_code == 200
    raw_id = client.cookies["stride_session"]
    session_hash = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()
    assert repo.get_session(session_hash).expires_at == pytest.approx(t0 + 2_592_000)  # type: ignore[union-attr]

    # +20 days active visit rolls expiration forward by a fresh 30 days
    clock.advance(days=20)
    r20 = client.get("/api/auth/session")
    assert r20.json()["authenticated"] is True
    assert repo.get_session(session_hash).expires_at == pytest.approx(  # type: ignore[union-attr]
        t0 + 20 * 86400 + 2_592_000
    )

    # Another +20 days (t0 + 40d total, well past initial 30d) stays authenticated due to rolling renewal
    clock.advance(days=20)
    r40 = client.get("/api/auth/session")
    assert r40.json()["authenticated"] is True

    # +31 days idle (t0 + 71d) expires and purges the session record
    clock.advance(days=31)
    r71 = client.get("/api/auth/session")
    assert r71.json()["authenticated"] is False
    assert repo.get_session(session_hash) is None


def test_scheme_aware_cookies_http_vs_https_and_forwarded_proto(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=clock)

    # 1. Plain HTTP issues `stride_session` without `__Host-` or `Secure`
    http_client = TestClient(app, base_url="http://testserver")
    r_http = http_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    set_cookie_http = r_http.headers["set-cookie"]
    assert set_cookie_http.startswith("stride_session=")
    assert "__Host-" not in set_cookie_http
    assert "Secure" not in set_cookie_http
    assert "HttpOnly" in set_cookie_http
    assert "SameSite=lax" in set_cookie_http
    http_raw_token = http_client.cookies["stride_session"]

    # 2. Direct HTTPS issues `__Host-stride_session` with `Secure; HttpOnly; SameSite=lax; Path=/` and no `Domain`
    https_client = TestClient(app, base_url="https://stride.example.com")
    r_https = https_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    set_cookie_https = r_https.headers["set-cookie"]
    assert set_cookie_https.startswith("__Host-stride_session=")
    assert "Secure" in set_cookie_https
    assert "HttpOnly" in set_cookie_https
    assert "SameSite=lax" in set_cookie_https
    assert "Path=/" in set_cookie_https
    assert "Domain=" not in set_cookie_https

    # 3. Reverse proxy (`X-Forwarded-Proto: https`) also issues `__Host-stride_session` with `Secure`
    proxy_client = TestClient(app, base_url="http://127.0.0.1:8086")
    r_proxy = proxy_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
        headers={"X-Forwarded-Proto": "https"},
    )
    assert r_proxy.headers["set-cookie"].startswith("__Host-stride_session=")
    assert "Secure" in r_proxy.headers["set-cookie"]

    # 4. Presenting plain HTTP `stride_session` over HTTPS is rejected (anti-cookie-shadowing)
    shadow_client = TestClient(app, base_url="http://127.0.0.1:8086")
    shadow_client.cookies.set("stride_session", http_raw_token)
    r_shadow = shadow_client.get(
        "/api/auth/session",
        headers={"X-Forwarded-Proto": "https"},
    )
    assert r_shadow.json()["authenticated"] is False


def test_csrf_enforced_on_every_state_changing_post(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=clock)

    @app.post("/api/probe-mutate")
    def probe_mutate(user: Annotated[User, Depends(require_current_user)]) -> dict[str, str]:
        return {"mutated_by": user.user_id}

    # (a) Unauthenticated POST -> 401
    unauth = TestClient(app)
    assert unauth.post("/api/probe-mutate").status_code == 401
    assert unauth.post("/api/auth/logout").status_code == 401

    # Login User A and User B
    client_a = TestClient(app)
    res_a = client_a.post(
        "/api/auth/dev-login",
        json={"user_id": "user_a", "email": "a@example.com", "name": "User A"},
    )
    csrf_a = res_a.json()["csrf_token"]

    client_b = TestClient(app)
    res_b = client_b.post(
        "/api/auth/dev-login",
        json={"user_id": "user_b", "email": "b@example.com", "name": "User B"},
    )
    csrf_b = res_b.json()["csrf_token"]

    # (b) Valid cookie + missing X-CSRF-Token -> 403
    assert client_a.post("/api/probe-mutate").status_code == 403
    assert client_a.post("/api/auth/logout").status_code == 403

    # (c) Valid cookie + tampered X-CSRF-Token -> 403
    assert (
        client_a.post(
            "/api/probe-mutate",
            headers={CSRF_HEADER_NAME: csrf_a[:-4] + "0000"},
        ).status_code
        == 403
    )

    # (d) User A cookie + User B CSRF token -> 403
    assert (
        client_a.post(
            "/api/probe-mutate",
            headers={CSRF_HEADER_NAME: csrf_b},
        ).status_code
        == 403
    )

    # (e) Valid cookie + matching X-CSRF-Token -> 200
    ok = client_a.post("/api/probe-mutate", headers={CSRF_HEADER_NAME: csrf_a})
    assert ok.status_code == 200
    assert ok.json() == {"mutated_by": "user_a"}


def test_strict_csp_and_security_headers_without_unsafe_directives(
    sqlite_repo: StrideRepository,
) -> None:
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=FixedClock("2026-11-22T12:00:00Z"))
    client = TestClient(app)

    r_health = client.get("/api/health")
    r_root = client.get("/")
    r_401 = client.post("/api/auth/logout")
    r_405 = client.delete("/api/health")

    for resp, is_api in ((r_health, True), (r_root, False), (r_401, True), (r_405, True)):
        csp = resp.headers["content-security-policy"]
        assert "unsafe-inline" not in csp
        assert "unsafe-eval" not in csp
        assert "default-src 'self'" in csp
        assert "script-src 'self'" in csp
        assert "style-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "form-action 'self' https://accounts.google.com" in csp
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        if is_api:
            assert resp.headers["cache-control"] == "no-store"


def test_allowed_http_methods_gate_returns_405(sqlite_repo: StrideRepository) -> None:
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=FixedClock("2026-11-22T12:00:00Z"))
    client = TestClient(app)

    for method in ("PUT", "DELETE", "PATCH", "TRACE"):
        resp = client.request(method, "/api/health")
        assert resp.status_code == 405
        assert "content-security-policy" in resp.headers

    assert client.get("/api/health").status_code == 200


def test_sliding_window_rate_limiter_returns_429_and_recovers(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(rate_limit_max_requests=4, rate_limit_window_seconds=60.0)
    app = create_app(config=cfg, repo=sqlite_repo, clock=clock)
    client = TestClient(app)

    for _ in range(4):
        assert client.get("/api/health").status_code == 200

    limited = client.get("/api/health")
    assert limited.status_code == 429
    assert "content-security-policy" in limited.headers

    clock.advance(seconds=61)
    assert client.get("/api/health").status_code == 200


def test_oauth_start_generates_pkce_s256_state_and_nonce(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=clock)
    client = TestClient(app)

    resp = client.get("/api/auth/google/start", follow_redirects=False)
    assert resp.status_code == 302
    location = resp.headers["location"]
    assert location.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "calendar" not in location.lower()

    params = parse_qs(urlparse(location).query)
    assert params["scope"] == ["openid email profile"]
    assert params["code_challenge_method"] == ["S256"]
    state = params["state"][0]
    nonce = params["nonce"][0]
    challenge = params["code_challenge"][0]

    pending = sqlite_repo.get_oauth_state(state)
    assert pending is not None
    assert pending.nonce == nonce
    recomputed = (
        base64.urlsafe_b64encode(hashlib.sha256(pending.code_verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    assert recomputed == challenge


def test_oauth_callback_rejects_missing_mismatch_expired_or_replayed_state_with_400(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config()

    def fake_exchanger(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        return {"id_token": "fake_jwt_1"}

    def fake_id_verifier(token: str, aud: str | None) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": clock.timestamp() + 3600,
            "nonce": current_nonce["val"],
            "sub": "sub_ana",
            "email": "ana@example.com",
            "email_verified": True,
            "name": "Ana",
        }

    current_nonce = {"val": ""}
    app = create_app(
        config=cfg,
        repo=sqlite_repo,
        clock=clock,
        oauth_exchanger=fake_exchanger,
        id_token_verifier=fake_id_verifier,
    )
    client = TestClient(app)

    # (a) Wrong state -> 400
    assert (
        client.get(
            "/api/auth/google/callback?code=abc&state=nonexistent_state_value",
            follow_redirects=False,
        ).status_code
        == 400
    )

    # (b) Missing code -> 400
    assert (
        client.get("/api/auth/google/callback?state=some_state", follow_redirects=False).status_code
        == 400
    )

    # (c) Expired state (> 600s) -> 400
    start_exp = client.get("/api/auth/google/start", follow_redirects=False)
    exp_state = parse_qs(urlparse(start_exp.headers["location"]).query)["state"][0]
    clock.advance(seconds=601)
    assert (
        client.get(
            f"/api/auth/google/callback?code=abc&state={exp_state}",
            follow_redirects=False,
        ).status_code
        == 400
    )

    # (d) Valid state succeeds once (302), then replay returns 400
    start_ok = client.get("/api/auth/google/start", follow_redirects=False)
    q_ok = parse_qs(urlparse(start_ok.headers["location"]).query)
    ok_state = q_ok["state"][0]
    current_nonce["val"] = q_ok["nonce"][0]

    first = client.get(
        f"/api/auth/google/callback?code=valid_code&state={ok_state}",
        follow_redirects=False,
    )
    assert first.status_code == 302

    replay = client.get(
        f"/api/auth/google/callback?code=valid_code&state={ok_state}",
        follow_redirects=False,
    )
    assert replay.status_code == 400


@pytest.mark.parametrize(
    "bad_mutation",
    [
        {"aud": "wrong-client.apps.googleusercontent.com"},
        {"iss": "https://evil.example.com"},
        {"exp_offset": -10},
        {"nonce": "wrong-nonce-value"},
        {"email_verified": False},
    ],
)
def test_oauth_callback_rejects_wrong_aud_wrong_iss_expired_nonce_and_unverified_email_with_401(
    sqlite_repo: StrideRepository,
    bad_mutation: dict[str, Any],
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config()
    active_nonce = {"val": ""}

    def fake_exchanger(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        exp_ts = clock.timestamp() + bad_mutation.get("exp_offset", 3600)
        claims: dict[str, Any] = {
            "iss": "https://accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": exp_ts,
            "nonce": active_nonce["val"],
            "sub": "sub_ana",
            "email": "ana@example.com",
            "email_verified": True,
            "name": "Ana",
        }
        for k, v in bad_mutation.items():
            if k != "exp_offset":
                claims[k] = v
        return claims

    app = create_app(
        config=cfg,
        repo=sqlite_repo,
        clock=clock,
        oauth_exchanger=fake_exchanger,
    )
    client = TestClient(app)
    start = client.get("/api/auth/google/start", follow_redirects=False)
    q = parse_qs(urlparse(start.headers["location"]).query)
    active_nonce["val"] = q["nonce"][0]

    cb = client.get(
        f"/api/auth/google/callback?code=code_1&state={q['state'][0]}",
        follow_redirects=False,
    )
    assert cb.status_code == 401
    assert "set-cookie" not in cb.headers
    assert sqlite_repo.count_users() == 0


def test_oauth_callback_rejects_uninvited_email_with_403_and_creates_no_user(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(bootstrap_admin_emails=("ana@example.com",))
    active_nonce = {"val": ""}

    def fake_exchanger(code: str, verifier: str) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": clock.timestamp() + 3600,
            "nonce": active_nonce["val"],
            "sub": "sub_stranger",
            "email": "stranger@example.com",
            "email_verified": True,
            "name": "Stranger",
        }

    app = create_app(config=cfg, repo=sqlite_repo, clock=clock, oauth_exchanger=fake_exchanger)
    client = TestClient(app)
    start = client.get("/api/auth/google/start", follow_redirects=False)
    q = parse_qs(urlparse(start.headers["location"]).query)
    active_nonce["val"] = q["nonce"][0]

    cb = client.get(
        f"/api/auth/google/callback?code=code_s&state={q['state'][0]}",
        follow_redirects=False,
    )
    assert cb.status_code == 403
    assert sqlite_repo.get_user_by_email("stranger@example.com") is None
    assert sqlite_repo.count_users() == 0


def test_oauth_first_login_bootstrap_admin_seeds_four_categories_and_40_30_20_10_budget(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(bootstrap_admin_emails=("ana@example.com",))
    active_nonce = {"val": ""}

    def fake_exchanger(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        return {
            "iss": "accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": clock.timestamp() + 3600,
            "nonce": active_nonce["val"],
            "sub": "google_sub_ana_001",
            "email": "Ana@Example.com",
            "email_verified": True,
            "name": "Ana Santos",
        }

    app = create_app(config=cfg, repo=repo, clock=clock, oauth_exchanger=fake_exchanger)
    client = TestClient(app)

    start1 = client.get("/api/auth/google/start", follow_redirects=False)
    q1 = parse_qs(urlparse(start1.headers["location"]).query)
    active_nonce["val"] = q1["nonce"][0]

    cb1 = client.get(
        f"/api/auth/google/callback?code=code_ok&state={q1['state'][0]}",
        follow_redirects=False,
    )
    assert cb1.status_code == 302
    assert cb1.headers["location"] == "/"
    assert "stride_session=" in cb1.headers["set-cookie"]

    sess = client.get("/api/auth/session").json()
    assert sess["authenticated"] is True
    assert sess["user"]["email_masked"] == "a***@example.com"
    assert "email" not in sess["user"]
    uid = sess["user"]["user_id"]

    cats = repo.list_categories(uid)
    assert [c.name for c in cats] == [
        "Core work",
        "Housekeeping",
        "Self-improvement",
        "Other",
    ]
    user = repo.get_user(uid)
    assert user is not None
    assert user.weekly_capacity_hours == 15.0
    assert user.drift_alert_threshold_pct == 60
    assert user.weekly_accountability_digest is True

    # Second OAuth login is idempotent (still 4 categories)
    start2 = client.get("/api/auth/google/start", follow_redirects=False)
    q2 = parse_qs(urlparse(start2.headers["location"]).query)
    active_nonce["val"] = q2["nonce"][0]
    cb2 = client.get(
        f"/api/auth/google/callback?code=code_ok_2&state={q2['state'][0]}",
        follow_redirects=False,
    )
    assert cb2.status_code == 302
    assert len(repo.list_categories(uid)) == 4


def test_oauth_first_login_accepts_pending_household_invitation(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(bootstrap_admin_emails=("ana@example.com",))

    sqlite_repo.upsert_household(
        Household(household_id="hh_family", name="Family", created_by_user_id="user_ana")
    )
    sqlite_repo.upsert_invitation(
        HouseholdInvitation(
            invite_id="inv_eri_1",
            household_id="hh_family",
            invited_email_normalized="eri@example.com",
            invited_by_user_id="user_ana",
            role="member",
            status="pending",
        )
    )

    active_nonce = {"val": ""}

    def fake_exchanger(code: str) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": clock.timestamp() + 3600,
            "nonce": active_nonce["val"],
            "sub": "google_sub_eri_99",
            "email": "Eri@Example.com",
            "email_verified": True,
            "name": "Eri",
        }

    app = create_app(config=cfg, repo=sqlite_repo, clock=clock, oauth_exchanger=fake_exchanger)
    client = TestClient(app)
    start = client.get("/api/auth/google/start", follow_redirects=False)
    q = parse_qs(urlparse(start.headers["location"]).query)
    active_nonce["val"] = q["nonce"][0]

    cb = client.get(
        f"/api/auth/google/callback?code=code_eri&state={q['state'][0]}",
        follow_redirects=False,
    )
    assert cb.status_code == 302
    eri_user = sqlite_repo.get_user_by_email("eri@example.com")
    assert eri_user is not None
    assert len(sqlite_repo.list_categories(eri_user.user_id)) == 4

    membership = sqlite_repo.get_membership("hh_family", eri_user.user_id)
    assert membership is not None and membership.role == "member"
    updated_inv = sqlite_repo.get_invitation("inv_eri_1")
    assert updated_inv is not None and updated_inv.status == "accepted"


def test_dev_login_disabled_in_production_and_when_flag_false(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")

    # (a) app_env="production" even if local_dev_auth=True -> 403
    prod_cfg = _test_config(
        app_env="production",
        local_dev_auth=True,
        session_secret_key="a" * 64,
        csrf_secret_key="b" * 64,
    )
    prod_client = TestClient(create_app(config=prod_cfg, repo=sqlite_repo, clock=clock))
    assert (
        prod_client.post("/api/auth/dev-login", json={"user_id": "user_ana"}).status_code == 403
    )
    assert prod_client.get("/api/auth/session").json()["local_dev_auth"] is False
    assert prod_client.get("/api/auth/session").json()["personas"] == []

    # (b) local_dev_auth=False in development -> 403
    disabled_cfg = _test_config(app_env="development", local_dev_auth=False)
    disabled_client = TestClient(create_app(config=disabled_cfg, repo=sqlite_repo, clock=clock))
    assert (
        disabled_client.post("/api/auth/dev-login", json={"user_id": "user_ana"}).status_code == 403
    )
    assert disabled_client.get("/api/auth/session").json()["local_dev_auth"] is False


def test_logout_revokes_session_and_clears_cookies(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=clock)

    @app.post("/api/protected")
    def protected(user: Annotated[User, Depends(require_current_user)]) -> dict[str, str]:
        return {"user_id": user.user_id}

    client = TestClient(app)
    login = client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    csrf = login.json()["csrf_token"]
    old_cookie = client.cookies["stride_session"]
    session_hash = hashlib.sha256(old_cookie.encode("utf-8")).hexdigest()

    out = client.post("/api/auth/logout", headers={CSRF_HEADER_NAME: csrf})
    assert out.status_code == 200
    assert out.json() == {"status": "logged_out"}
    assert sqlite_repo.get_session(session_hash) is None

    # Replaying the captured pre-logout cookie fails authentication
    replay_client = TestClient(app)
    replay_client.cookies.set("stride_session", old_cookie)
    assert (
        replay_client.post("/api/protected", headers={CSRF_HEADER_NAME: csrf}).status_code == 401
    )
    assert replay_client.get("/api/auth/session").json()["authenticated"] is False


def test_cron_oidc_bearer_dependency_enforces_401(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config()

    def fake_oidc_verifier(raw_token: str) -> dict[str, Any]:
        if raw_token == "bad":
            raise OAuthVerificationError("Invalid signature")
        if raw_token == "expired":
            return {
                "iss": "https://accounts.google.com",
                "aud": cfg.cron_oidc_audience,
                "exp": clock.timestamp() - 5,
                "email": cfg.cron_service_account_email,
                "email_verified": True,
            }
        if raw_token == "wrong_sa":
            return {
                "iss": "https://accounts.google.com",
                "aud": cfg.cron_oidc_audience,
                "exp": clock.timestamp() + 300,
                "email": "attacker@example-project.iam.gserviceaccount.com",
                "email_verified": True,
            }
        if raw_token == "valid_oidc_jwt":
            return {
                "iss": "https://accounts.google.com",
                "aud": cfg.cron_oidc_audience,
                "exp": clock.timestamp() + 300,
                "email": cfg.cron_service_account_email,
                "email_verified": True,
            }
        return {}

    app = create_app(
        config=cfg,
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=fake_oidc_verifier,
    )

    @app.post("/api/cron/morning")
    def cron_morning(
        claims: Annotated[dict[str, Any], Depends(require_cron_oidc)],
    ) -> dict[str, Any]:
        return {"window": "morning", "caller": claims["email"]}

    client = TestClient(app)
    assert client.post("/api/cron/morning").status_code == 401
    assert client.post("/api/cron/morning", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.post("/api/cron/morning", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert client.post("/api/cron/morning", headers={"Authorization": "Bearer expired"}).status_code == 401
    assert client.post("/api/cron/morning", headers={"Authorization": "Bearer wrong_sa"}).status_code == 401

    # Valid Bearer OIDC token succeeds WITHOUT a cookie or X-CSRF-Token
    ok = client.post("/api/cron/morning", headers={"Authorization": "Bearer valid_oidc_jwt"})
    assert ok.status_code == 200
    assert ok.json()["window"] == "morning"


def test_production_secret_resolution_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEST_MISSING_PROD_SECRET", raising=False)
    monkeypatch.delenv("TEST_MISSING_PROD_SECRET_FILE", raising=False)
    with pytest.raises(RuntimeError, match="Failing closed"):
        resolve_secret("TEST_MISSING_PROD_SECRET", app_env="production")

    monkeypatch.delenv("SESSION_SECRET_KEY", raising=False)
    monkeypatch.delenv("SESSION_SECRET_FILE", raising=False)
    with pytest.raises(RuntimeError, match="SESSION_SECRET_KEY"):
        AppConfig(app_env="production")


def test_dynamic_app_factory_static_serving_and_dev_seed_guard(
    tmp_path: Path,
    sqlite_repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    static_dir = tmp_path / "static_mock"
    (static_dir / "css").mkdir(parents=True)
    (static_dir / "index.html").write_text("<!DOCTYPE html><title>Stride App</title>", encoding="utf-8")
    (static_dir / "manifest.webmanifest").write_text('{"name":"Stride"}', encoding="utf-8")
    (static_dir / "sw.js").write_text("self.addEventListener('fetch', () => {});", encoding="utf-8")
    (static_dir / "css" / "tokens.css").write_text(":root { --bg: #F7F6F2; }", encoding="utf-8")

    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(
        config=_test_config(),
        repo=sqlite_repo,
        clock=clock,
        static_dir=static_dir,
    )
    client = TestClient(app)

    for route in ("/", "/manifest.webmanifest", "/sw.js", "/static/css/tokens.css"):
        r = client.get(route)
        assert r.status_code == 200
        assert "content-security-policy" in r.headers

    unknown_html = client.get("/unknown-shell.html")
    assert unknown_html.status_code == 404
    assert "content-security-policy" in unknown_html.headers

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "app": "stride", "storage_backend": "sqlite"}

    # Verify `_maybe_seed_development_data` never runs in test/production or when count_users() > 0
    seed_calls: list[str] = []
    monkeypatch.setattr("importlib.util.find_spec", lambda name: object() if name == "stride.seed" else None)

    class _FakeSeedModule:
        @staticmethod
        def seed_development_data(r: Any, c: Any) -> None:
            seed_calls.append("seeded")

    monkeypatch.setattr("importlib.import_module", lambda name: _FakeSeedModule)

    _maybe_seed_development_data(_test_config(app_env="test"), sqlite_repo, clock)
    assert seed_calls == []

    _maybe_seed_development_data(
        _test_config(app_env="production", session_secret_key="a" * 64, csrf_secret_key="b" * 64),
        sqlite_repo,
        clock,
    )
    assert seed_calls == []

    # Empty development DB -> seeds once
    _maybe_seed_development_data(_test_config(app_env="development"), sqlite_repo, clock)
    assert seed_calls == ["seeded"]

    # Non-empty development DB -> skipped
    sqlite_repo.upsert_user(User(user_id="user_ana", email="ana@example.com", name="Ana"))
    _maybe_seed_development_data(_test_config(app_env="development"), sqlite_repo, clock)
    assert seed_calls == ["seeded"]


def test_ephemeral_secret_process_cache_and_production_secret_hardening(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SESSION_SECRET_KEY", raising=False)
    monkeypatch.delenv("SESSION_SECRET_FILE", raising=False)
    monkeypatch.delenv("CSRF_SECRET_KEY", raising=False)
    monkeypatch.delenv("CSRF_SECRET_FILE", raising=False)
    _EPHEMERAL_SECRET_CACHE.pop("SESSION_SECRET_KEY", None)
    _EPHEMERAL_SECRET_CACHE.pop("CSRF_SECRET_KEY", None)

    cfg1 = AppConfig(app_env="test")
    cfg2 = AppConfig(app_env="test")
    assert len(cfg1.session_secret_key) == 64
    assert len(cfg1.csrf_secret_key) == 64
    assert cfg1.session_secret_key == cfg2.session_secret_key
    assert cfg1.csrf_secret_key == cfg2.csrf_secret_key
    assert cfg1.session_secret_key != cfg1.csrf_secret_key

    # Whitespace stripping across secret, OIDC, and string fields
    padded = AppConfig(
        app_env="  test  ",
        storage_backend="  sqlite  ",
        session_secret_key="  " + ("s" * 32) + "  ",
        csrf_secret_key="  " + ("c" * 32) + "  ",
        cron_oidc_audience="  https://stride.example.run.app  ",
        cron_service_account_email="  Scheduler@Example.IAM.GServiceAccount.com  ",
    )
    assert padded.app_env == "test"
    assert padded.storage_backend == "sqlite"
    assert padded.session_secret_key == "s" * 32
    assert padded.csrf_secret_key == "c" * 32
    assert padded.cron_oidc_audience == "https://stride.example.run.app"
    assert padded.cron_service_account_email == "scheduler@example.iam.gserviceaccount.com"

    # Production rejects unset, whitespace-only, <16-char, and placeholder secrets
    valid_prod_key = "v" * 32
    for bad_secret in (
        "   ",
        "short-secret-15",
        "replace-in-production-via-secret-manager",
        "replace-with-key-1234567890",
        "changeme-1234567890",
        "your-secret-key-here-1234",
    ):
        with pytest.raises(RuntimeError, match="Failing closed"):
            AppConfig(
                app_env="production",
                session_secret_key=bad_secret,
                csrf_secret_key=valid_prod_key,
            )
        with pytest.raises(RuntimeError, match="Failing closed"):
            AppConfig(
                app_env="production",
                session_secret_key=valid_prod_key,
                csrf_secret_key=bad_secret,
            )

    monkeypatch.setenv("SESSION_SECRET_KEY", "replace-in-production-via-secret-manager")
    with pytest.raises(RuntimeError, match="Failing closed"):
        resolve_secret("SESSION_SECRET_KEY", app_env="production")


def test_csrf_secret_rotation_and_cold_start_prevents_zombie_session(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")

    # 1. Default create_app instances share process-cached ephemeral secrets seamlessly
    c1 = TestClient(create_app(config=AppConfig(app_env="test"), repo=repo, clock=clock))
    r1 = c1.post(
        "/api/auth/dev-login",
        json={"user_id": "u_rot", "email": "rot@example.com", "name": "Rot"},
    )
    assert r1.status_code == 200
    cookie_default = c1.cookies["stride_session"]

    c2 = TestClient(create_app(config=AppConfig(app_env="test"), repo=repo, clock=clock))
    c2.cookies.set("stride_session", cookie_default)
    s2 = c2.get("/api/auth/session").json()
    assert s2["authenticated"] is True
    assert c2.post("/api/auth/logout", headers={CSRF_HEADER_NAME: s2["csrf_token"]}).status_code == 200

    # 2. Explicit csrf_secret_key rotation (k1 -> k2) WITHOUT FixedClock advance re-mints valid CSRF
    app_k1 = create_app(
        config=_test_config(csrf_secret_key="k1" * 16),
        repo=repo,
        clock=clock,
    )
    c_k1 = TestClient(app_k1)
    login_k1 = c_k1.post(
        "/api/auth/dev-login",
        json={"user_id": "u_rot", "email": "rot@example.com", "name": "Rot"},
    )
    csrf_1 = login_k1.json()["csrf_token"]
    rot_cookie = c_k1.cookies["stride_session"]

    app_k2 = create_app(
        config=_test_config(csrf_secret_key="k2" * 16),
        repo=repo,
        clock=clock,
    )
    c_k2 = TestClient(app_k2)
    c_k2.cookies.set("stride_session", rot_cookie)

    # Stale csrf_1 is rejected with 403 while get_valid_session re-binds the persisted session's CSRF
    assert c_k2.post("/api/auth/logout", headers={CSRF_HEADER_NAME: csrf_1}).status_code == 403

    sess_k2 = c_k2.get("/api/auth/session").json()
    assert sess_k2["authenticated"] is True
    csrf_2 = sess_k2["csrf_token"]
    assert csrf_2 != csrf_1

    # Freshly re-bound csrf_2 succeeds on POST /api/auth/logout (200, zero zombie session)
    out_k2 = c_k2.post("/api/auth/logout", headers={CSRF_HEADER_NAME: csrf_2})
    assert out_k2.status_code == 200


def test_rolling_session_refreshes_browser_set_cookie_http_and_https(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_test_config(), repo=sqlite_repo, clock=clock)

    # Unauthenticated GET /api/auth/session emits no Set-Cookie
    unauth = TestClient(app, base_url="http://testserver")
    r_unauth = unauth.get("/api/auth/session")
    assert r_unauth.status_code == 200
    assert "set-cookie" not in r_unauth.headers

    # HTTP authenticated GET /api/auth/session refreshes `stride_session` Max-Age=2592000
    http_client = TestClient(app, base_url="http://testserver")
    http_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    clock.advance(days=5)
    r_http_sess = http_client.get("/api/auth/session")
    assert r_http_sess.status_code == 200
    sc_http = r_http_sess.headers["set-cookie"]
    assert sc_http.startswith("stride_session=")
    assert "Max-Age=2592000" in sc_http
    assert "Secure" not in sc_http

    # HTTPS authenticated GET /api/auth/session refreshes `__Host-stride_session` + Secure
    https_client = TestClient(app, base_url="https://stride.example.com")
    https_client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    clock.advance(days=5)
    r_https_sess = https_client.get("/api/auth/session")
    sc_https = r_https_sess.headers["set-cookie"]
    assert sc_https.startswith("__Host-stride_session=")
    assert "Max-Age=2592000" in sc_https
    assert "Secure" in sc_https


def test_rate_limiter_prunes_expired_and_empty_ip_buckets(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(
        config=_test_config(rate_limit_max_requests=10, rate_limit_window_seconds=60.0),
        repo=sqlite_repo,
        clock=clock,
    )
    sec = app.state.security

    for idx in range(20):
        assert sec.check_rate_limit(f"198.51.100.{idx}:bff") is True
    assert len(sec._rate_windows) == 20

    clock.advance(seconds=61)
    assert sec.check_rate_limit("203.0.113.99:bff") is True
    assert len(sec._rate_windows) == 1
    assert "203.0.113.99:bff" in sec._rate_windows


class _SubresourceHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for attr_name, attr_val in attrs:
            if attr_name in ("href", "src") and attr_val:
                self.refs.append(attr_val)


def test_static_subresource_mounts_for_index_and_options_204(
    tmp_path: Path,
    sqlite_repo: StrideRepository,
) -> None:
    mock_static = tmp_path / "static_sub"
    for sub in ("css", "js", "icons"):
        (mock_static / sub).mkdir(parents=True)
    (mock_static / "index.html").write_text("<!DOCTYPE html><title>Stride</title>", encoding="utf-8")
    (mock_static / "css" / "tokens.css").write_text(":root {}", encoding="utf-8")
    (mock_static / "js" / "main.js").write_text("export const ok = true;", encoding="utf-8")
    (mock_static / "icons" / "icon-192.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    clock = FixedClock("2026-11-22T12:00:00Z")
    mock_client = TestClient(
        create_app(config=_test_config(), repo=sqlite_repo, clock=clock, static_dir=mock_static)
    )
    for path in (
        "/",
        "/static/css/tokens.css",
        "/static/js/main.js",
        "/static/icons/icon-192.png",
        "/css/tokens.css",
        "/js/main.js",
        "/icons/icon-192.png",
        "/api/health",
    ):
        resp = mock_client.get(path)
        assert resp.status_code == 200
        assert "content-security-policy" in resp.headers

    unknown_html = mock_client.get("/nonexistent-page.html")
    assert unknown_html.status_code == 404
    assert "content-security-policy" in unknown_html.headers

    opt = mock_client.options("/api/health")
    assert opt.status_code == 204
    assert opt.headers["allow"] == "GET, POST, OPTIONS"
    assert "content-security-policy" in opt.headers
    assert opt.headers["cache-control"] == "no-store"
    assert "access-control-allow-origin" not in opt.headers

    # Also verify live `static/index.html` subresources resolve 100% HTTP 200
    live_index = DEFAULT_STATIC_DIR / "index.html"
    assert live_index.is_file()
    live_client = TestClient(create_app(config=_test_config(), repo=sqlite_repo, clock=clock))
    index_res = live_client.get("/")
    assert index_res.status_code == 200
    parser = _SubresourceHTMLParser()
    parser.feed(index_res.text)
    checked_urls: list[str] = []
    for raw_ref in parser.refs:
        if raw_ref.startswith(("#", "data:", "mailto:", "http://", "https://")):
            continue
        resolved_path = urljoin("/", raw_ref)
        sub_res = live_client.get(resolved_path)
        assert sub_res.status_code == 200, f"Subresource {raw_ref} ({resolved_path}) -> {sub_res.status_code}"
        checked_urls.append(resolved_path)
    assert len(checked_urls) >= 8


def test_oauth_google_sub_immutable_binding_blocks_recycled_email_takeover(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(
        bootstrap_admin_emails=("ana@example.com", "ana.new@example.com", "bob@example.com"),
    )
    staged_claims: dict[str, Any] = {}

    def fake_exchanger(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        return dict(staged_claims)

    app = create_app(config=cfg, repo=repo, clock=clock, oauth_exchanger=fake_exchanger)

    # 1. Pre-seeded / dev-login account starts with google_sub=None and private tenant data
    c_dev = TestClient(app)
    r_dev = c_dev.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert r_dev.status_code == 200
    pre_user = repo.get_user("user_ana")
    assert pre_user is not None and pre_user.google_sub is None
    cats = repo.list_categories("user_ana")
    repo.record_time_entry(
        "user_ana",
        TimeEntry(
            entry_id="ent_private_1",
            user_id="user_ana",
            category_id=cats[0].category_id,
            minutes=45,
            local_date="2026-11-22",
            idempotency_key="idem_priv_1",
        ),
    )

    # 2. First OAuth login with matching email binds google_sub when user.google_sub is None
    c1 = TestClient(app)
    s1 = c1.get("/api/auth/google/start", follow_redirects=False)
    q1 = parse_qs(urlparse(s1.headers["location"]).query)
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q1["nonce"][0],
        "sub": "sub_ana_original",
        "email": "Ana@Example.com",
        "email_verified": True,
        "name": "Ana",
    })
    cb1 = c1.get(
        f"/api/auth/google/callback?code=c1&state={q1['state'][0]}",
        follow_redirects=False,
    )
    assert cb1.status_code == 302
    bound_user = repo.get_user("user_ana")
    assert bound_user is not None and bound_user.google_sub == "sub_ana_original"

    # 3. Different google_sub with recycled email is rejected with 403 (zero takeover)
    c2 = TestClient(app)
    s2 = c2.get("/api/auth/google/start", follow_redirects=False)
    q2 = parse_qs(urlparse(s2.headers["location"]).query)
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q2["nonce"][0],
        "sub": "sub_recycled_attacker",
        "email": "ana@example.com",
        "email_verified": True,
        "name": "Attacker",
    })
    cb2 = c2.get(
        f"/api/auth/google/callback?code=c2&state={q2['state'][0]}",
        follow_redirects=False,
    )
    assert cb2.status_code == 403
    assert "set-cookie" not in cb2.headers
    assert c2.get("/api/auth/session").json()["authenticated"] is False
    still_orig = repo.get_user_by_email("ana@example.com")
    assert still_orig is not None and still_orig.google_sub == "sub_ana_original"
    assert repo.get_user_by_google_sub("sub_recycled_attacker") is None
    assert len(repo.list_time_entries("user_ana")) == 1

    # 4. Returning user matched by google_sub updates email cleanly; colliding email returns 409
    repo.upsert_user(User(user_id="user_bob", email="bob@example.com", name="Bob"))
    s3 = c1.get("/api/auth/google/start", follow_redirects=False)
    q3 = parse_qs(urlparse(s3.headers["location"]).query)
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q3["nonce"][0],
        "sub": "sub_ana_original",
        "email": "ana.new@example.com",
        "email_verified": True,
        "name": "Ana",
    })
    cb3 = c1.get(
        f"/api/auth/google/callback?code=c3&state={q3['state'][0]}",
        follow_redirects=False,
    )
    assert cb3.status_code == 302
    renamed = repo.get_user_by_google_sub("sub_ana_original")
    assert renamed is not None and renamed.email == "ana.new@example.com"

    s4 = c1.get("/api/auth/google/start", follow_redirects=False)
    q4 = parse_qs(urlparse(s4.headers["location"]).query)
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q4["nonce"][0],
        "sub": "sub_ana_original",
        "email": "bob@example.com",
        "email_verified": True,
        "name": "Ana",
    })
    cb4 = c1.get(
        f"/api/auth/google/callback?code=c4&state={q4['state'][0]}",
        follow_redirects=False,
    )
    assert cb4.status_code == 409


def test_cron_oidc_fails_closed_on_missing_audience_and_omitted_claims(
    sqlite_repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")

    # (a) Default verifier (oidc_verifier=None) with empty cron_oidc_audience NEVER calls google-auth with audience=None
    verify_calls: list[Any] = []

    def spy_verify_oauth2_token(token: str, req: Any, audience: Any = None) -> dict[str, Any]:
        verify_calls.append(audience)
        return {
            "iss": "https://accounts.google.com",
            "aud": str(audience or "any-client"),
            "exp": clock.timestamp() + 600,
            "email": "anyone@gmail.com",
            "email_verified": True,
        }

    monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", spy_verify_oauth2_token)

    for env_name in ("production", "development"):
        unconf_cfg = _test_config(
            app_env=env_name,
            session_secret_key="a" * 64,
            csrf_secret_key="b" * 64,
            cron_oidc_audience="",
            cron_service_account_email="",
        )
        unconf_app = create_app(config=unconf_cfg, repo=sqlite_repo, clock=clock)

        @unconf_app.post("/api/cron/morning")
        def cron_unconf(
            claims: Annotated[dict[str, Any], Depends(require_cron_oidc)],
        ) -> dict[str, Any]:
            return {"claims": claims}

        res_unconf = TestClient(unconf_app).post(
            "/api/cron/morning",
            headers={"Authorization": "Bearer some_google_jwt"},
        )
        assert res_unconf.status_code == 401
        assert verify_calls == []

    # (b) Production with injected verifier STILL fails closed when cron_oidc_audience is empty or stub returns bool
    prod_empty_aud_app = create_app(
        config=_test_config(
            app_env="production",
            session_secret_key="a" * 64,
            csrf_secret_key="b" * 64,
            cron_oidc_audience="",
        ),
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=lambda tok, aud: {
            "iss": "https://accounts.google.com",
            "aud": "unrelated",
            "exp": clock.timestamp() + 300,
            "email": "stride-scheduler@example-project.iam.gserviceaccount.com",
            "email_verified": True,
        },
    )

    @prod_empty_aud_app.post("/api/cron/morning")
    def cron_prod_empty(
        claims: Annotated[dict[str, Any], Depends(require_cron_oidc)],
    ) -> dict[str, Any]:
        return {"claims": claims}

    assert (
        TestClient(prod_empty_aud_app)
        .post("/api/cron/morning", headers={"Authorization": "Bearer tok"})
        .status_code
        == 401
    )

    # (c) Unconditional claim checks on dictionary returns when cron_oidc_audience is configured
    cfg = _test_config()
    token_map: dict[str, Any] = {
        "missing_aud": {
            "iss": "https://accounts.google.com",
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "wrong_aud": {
            "iss": "https://accounts.google.com",
            "aud": "https://other.example.run.app",
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "missing_iss": {
            "aud": cfg.cron_oidc_audience,
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "bad_iss": {
            "iss": "https://evil.example.com",
            "aud": cfg.cron_oidc_audience,
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "missing_exp": {
            "iss": "https://accounts.google.com",
            "aud": cfg.cron_oidc_audience,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "bool_exp": {
            "iss": "https://accounts.google.com",
            "aud": cfg.cron_oidc_audience,
            "exp": True,
            "email": cfg.cron_service_account_email,
            "email_verified": True,
        },
        "unverified_email": {
            "iss": "https://accounts.google.com",
            "aud": cfg.cron_oidc_audience,
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email,
            "email_verified": False,
        },
        "valid_upper_sa": {
            "iss": "accounts.google.com",
            "aud": cfg.cron_oidc_audience,
            "exp": clock.timestamp() + 300,
            "email": cfg.cron_service_account_email.upper(),
        },
    }
    strict_app = create_app(
        config=cfg,
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=lambda tok, aud: token_map[tok],
    )

    @strict_app.post("/api/cron/morning")
    def cron_strict(
        claims: Annotated[dict[str, Any], Depends(require_cron_oidc)],
    ) -> dict[str, Any]:
        return {"ok": True, "aud": claims["aud"]}

    strict_client = TestClient(strict_app)
    for bad_tok in (
        "missing_aud",
        "wrong_aud",
        "missing_iss",
        "bad_iss",
        "missing_exp",
        "bool_exp",
        "unverified_email",
    ):
        resp = strict_client.post(
            "/api/cron/morning",
            headers={"Authorization": f"Bearer {bad_tok}"},
        )
        assert resp.status_code == 401, f"Expected 401 for {bad_tok}, got {resp.status_code}"

    ok_upper = strict_client.post(
        "/api/cron/morning",
        headers={"Authorization": "Bearer valid_upper_sa"},
    )
    assert ok_upper.status_code == 200


def test_auth_input_sanitization_and_controlled_4xx_error_handling(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    cfg = _test_config(
        bootstrap_admin_emails=("ctrl@example.com", "onlyctrl@example.com"),
    )
    staged_claims: dict[str, Any] = {}

    def fake_exchanger(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        return dict(staged_claims)

    app = create_app(config=cfg, repo=repo, clock=clock, oauth_exchanger=fake_exchanger)
    client = TestClient(app, raise_server_exceptions=False)

    # 1. Malformed emails and invalid subjects in ID token claims raise 401 (never 500)
    for bad_claims in (
        {"email": "bad@@example", "sub": "sub_bad_1"},
        {"email": "nodot@localhost", "sub": "sub_bad_2"},
        {"email": None, "sub": "sub_bad_3"},
        {"email": "ctrl@example.com", "sub": None},
        {"email": "ctrl@example.com", "sub": "s" * 129},
        {"email": "ctrl@example.com", "sub": "bad\x00sub"},
    ):
        s_bad = client.get("/api/auth/google/start", follow_redirects=False)
        q_bad = parse_qs(urlparse(s_bad.headers["location"]).query)
        staged_claims.clear()
        staged_claims.update({
            "iss": "https://accounts.google.com",
            "aud": cfg.google_oauth_client_id,
            "exp": clock.timestamp() + 3600,
            "nonce": q_bad["nonce"][0],
            "email_verified": True,
            "name": "Test",
            **bad_claims,
        })
        r_bad = client.get(
            f"/api/auth/google/callback?code=c_bad&state={q_bad['state'][0]}",
            follow_redirects=False,
        )
        assert r_bad.status_code == 401, f"Expected 401 for {bad_claims}, got {r_bad.status_code}"

    # 2. Control characters in claims["name"] are stripped; all-control name falls back to email local-part
    s_ctrl = client.get("/api/auth/google/start", follow_redirects=False)
    q_ctrl = parse_qs(urlparse(s_ctrl.headers["location"]).query)
    staged_claims.clear()
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q_ctrl["nonce"][0],
        "sub": "sub_ctrl_ok",
        "email": "ctrl@example.com",
        "email_verified": True,
        "name": "Ctrl\x07Name\x00\x1f\x7f",
    })
    r_ctrl = client.get(
        f"/api/auth/google/callback?code=c_ctrl&state={q_ctrl['state'][0]}",
        follow_redirects=False,
    )
    assert r_ctrl.status_code == 302
    u_ctrl = repo.get_user_by_google_sub("sub_ctrl_ok")
    assert u_ctrl is not None and u_ctrl.name == "CtrlName"

    s_empty_name = client.get("/api/auth/google/start", follow_redirects=False)
    q_empty_name = parse_qs(urlparse(s_empty_name.headers["location"]).query)
    staged_claims.clear()
    staged_claims.update({
        "iss": "https://accounts.google.com",
        "aud": cfg.google_oauth_client_id,
        "exp": clock.timestamp() + 3600,
        "nonce": q_empty_name["nonce"][0],
        "sub": "sub_only_ctrl",
        "email": "onlyctrl@example.com",
        "email_verified": True,
        "name": "\x00\x07\r\n\x7f",
    })
    r_empty_name = client.get(
        f"/api/auth/google/callback?code=c_empty&state={q_empty_name['state'][0]}",
        follow_redirects=False,
    )
    assert r_empty_name.status_code == 302
    u_fallback = repo.get_user_by_google_sub("sub_only_ctrl")
    assert u_fallback is not None and u_fallback.name == "onlyctrl"

    # 3. _sanitize_next_path rejects control chars, backslashes, open redirects, and >512-char strings
    for unsafe_next in (
        "/\t/example.invalid",
        "/\r/example.invalid",
        "/\n/example.invalid",
        "/\r\nX-Injected: 1",
        "/today\x00",
        "/today\x7f",
        "\\evil.com",
        "/\\evil.com",
        "//evil.com",
        "///evil.com",
        "https://evil.com",
        "/" + "a" * 600,
    ):
        assert _sanitize_next_path(unsafe_next) == "/"
        s_nxt = client.get(
            f"/api/auth/google/start?next={quote(unsafe_next, safe='')}",
            follow_redirects=False,
        )
        assert s_nxt.status_code == 302
        state_nxt = parse_qs(urlparse(s_nxt.headers["location"]).query)["state"][0]
        pending_nxt = repo.get_oauth_state(state_nxt)
        assert pending_nxt is not None and pending_nxt.redirect_after == "/"

    assert _sanitize_next_path("/today?tab=1") == "/today?tab=1"

    # 4. dev-login ValueError email collisions map to HTTP 409 (never 500)
    r_u1 = client.post(
        "/api/auth/dev-login",
        json={"user_id": "u1", "email": "shared@example.com", "name": "U1"},
    )
    assert r_u1.status_code == 200
    r_u2_conflict = client.post(
        "/api/auth/dev-login",
        json={"user_id": "u2", "email": "shared@example.com", "name": "U2"},
    )
    assert r_u2_conflict.status_code == 409
    assert repo.get_user("u2") is None

    r_u3 = client.post(
        "/api/auth/dev-login",
        json={"user_id": "u3", "email": "u4@example.com", "name": "U3"},
    )
    assert r_u3.status_code == 200
    r_u4_default_conflict = client.post("/api/auth/dev-login", json={"user_id": "u4"})
    assert r_u4_default_conflict.status_code == 409
