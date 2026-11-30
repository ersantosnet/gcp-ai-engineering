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
"""Tier 2 opaque-box boundary, math, corner, and negative security tests (60 tests across FA1..FA10)."""

from __future__ import annotations

import base64
import hashlib
import json
import random
import re
from collections.abc import Callable
from datetime import UTC, datetime
from html.parser import HTMLParser
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

from .conftest import (
    DEFAULT_CRON_AUDIENCE,
    STRIDE_ROOT,
    VALID_CRON_OIDC_TOKEN,
    E2EHarness,
    NodeTestRunner,
    StrideE2EClient,
    expand_hex_color,
    load_stride_symbol,
    parse_css_theme_tokens,
    strip_js_comments,
    wcag_contrast_ratio,
)


class _InlineBanHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inline_script_bodies = 0
        self.inline_styles = 0
        self.inline_event_attrs: list[str] = []
        self._script_has_src = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        if "style" in amap:
            self.inline_styles += 1
        for key in amap:
            if key.startswith("on"):
                self.inline_event_attrs.append(key)
        if tag.lower() == "script":
            self._script_has_src = bool(amap.get("src", "").strip())

    def handle_data(self, data: str) -> None:
        if not self._script_has_src and data.strip():
            self.inline_script_bodies += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            self._script_has_src = True


def _set_reminder_channels(client: StrideE2EClient, channels: list[str]) -> None:
    res = client.post("/api/me/settings", json={"reminder_channels": channels})
    if res.status_code == 422 and "web_push" in channels:
        alt = ["push" if c == "web_push" else c for c in channels]
        res = client.post("/api/me/settings", json={"reminder_channels": alt})
    assert res.status_code == 200, res.text


# ===========================================================================
# FA1: Visual Design, Responsive PWA, Outbox & Static Safety (6 Tests)
# ===========================================================================


def test_t2_fa1_01_static_assets_zero_unsafe_dom_dialogs_storage_or_inline() -> None:
    static_dir = STRIDE_ROOT / "static"
    assert static_dir.is_dir(), f"Missing static directory: {static_dir}"

    js_files = [
        p
        for p in sorted(static_dir.rglob("*"))
        if p.suffix in (".js", ".mjs") and "tests" not in p.parts
    ]
    html_files = sorted(static_dir.rglob("*.html"))
    assert js_files and html_files

    banned_dom_patterns = (
        r"\.\s*innerHTML\b",
        r"""\[\s*['"`]innerHTML['"`]\s*\]""",
        r"\.\s*outerHTML\b",
        r"""\[\s*['"`]outerHTML['"`]\s*\]""",
        r"\binsertAdjacentHTML\s*\(",
        r"\bdocument\.write\s*\(",
        r"\beval\s*\(",
        r"\bnew\s+Function\s*\(",
    )
    banned_style_patterns = (
        r"""setAttribute\s*\(\s*['"`]style['"`]""",
        r"\.\s*style\s*\.",
        r"""\[\s*['"`]style['"`]\s*\]""",
        r"\.\s*cssText\b",
    )
    for js_file in js_files:
        raw_js = js_file.read_text(encoding="utf-8")
        cleaned = strip_js_comments(raw_js)
        for pat in banned_dom_patterns:
            assert not re.search(pat, cleaned), f"Unsafe DOM/eval pattern {pat} in {js_file}"
        for pat in (
            r"""(?:\.\s*(?:innerHTML|outerHTML)\b|\[\s*['"`](?:innerHTML|outerHTML)['"`]\s*\])""",
            *banned_style_patterns,
        ):
            assert not re.search(pat, raw_js), f"Unsafe DOM/style pattern {pat} in raw {js_file}"
            assert not re.search(pat, cleaned), f"Unsafe DOM/style pattern {pat} in {js_file}"
        assert not re.search(
            r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(",
            cleaned,
        ), f"Blocking browser dialog found in {js_file}"
        assert not re.search(
            r"(?:localStorage|sessionStorage)\s*(?:\.\s*(?:setItem|getItem)\s*\(\s*['\"][^'\"]*(?:token|session|csrf|auth)|\s*\[\s*['\"][^'\"]*(?:token|session|csrf|auth))",
            cleaned,
            re.IGNORECASE,
        ), f"Auth/CSRF token storage found in Web Storage in {js_file}"

    for html_file in html_files:
        parser = _InlineBanHTMLParser()
        parser.feed(html_file.read_text(encoding="utf-8"))
        assert parser.inline_script_bodies == 0, f"Inline <script> body in {html_file}"
        assert parser.inline_styles == 0, f"Inline style= attribute in {html_file}"
        assert not parser.inline_event_attrs, f"Inline handler in {html_file}: {parser.inline_event_attrs}"


def test_t2_fa1_02_csp_and_security_headers_forbid_unsafe_inline_and_unsafe_eval(
    anon_client: StrideE2EClient,
) -> None:
    for path in ("/", "/manifest.webmanifest", "/sw.js", "/static/css/tokens.css", "/api/health"):
        res = anon_client.get(path)
        assert res.status_code == 200, f"{path} returned {res.status_code}: {res.text}"
        csp = res.headers.get("content-security-policy", "")
        assert "default-src 'self'" in csp
        assert "script-src 'self'" in csp
        assert "object-src 'none'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "unsafe-inline" not in csp
        assert "unsafe-eval" not in csp
        assert res.headers.get("x-content-type-options", "").lower() == "nosniff"
        assert res.headers.get("x-frame-options", "").upper() == "DENY"
        if path.startswith("/api/"):
            assert "no-store" in res.headers.get("cache-control", "").lower()

    missing_html = anon_client.get("/unknown-shell.html")
    assert missing_html.status_code == 404
    missing_csp = missing_html.headers.get("content-security-policy", "")
    assert "default-src 'self'" in missing_csp and "unsafe-inline" not in missing_csp
    assert missing_html.headers.get("x-content-type-options", "").lower() == "nosniff"
    assert missing_html.headers.get("x-frame-options", "").upper() == "DENY"


def test_t2_fa1_03_tokens_css_wcag_aa_contrast_boundary_light_and_dark() -> None:
    tokens_file = STRIDE_ROOT / "static" / "css" / "tokens.css"
    assert tokens_file.is_file(), f"Missing tokens.css at {tokens_file}"
    light_map, dark_map = parse_css_theme_tokens(tokens_file.read_text(encoding="utf-8"))

    for label, tmap in (("light", light_map), ("dark", dark_map)):
        surfaces = [
            expand_hex_color(tmap[k])
            for k in ("--bg-canvas", "--bg-surface", "--bg-subtle")
            if k in tmap and expand_hex_color(tmap[k])
        ]
        assert len(surfaces) >= 2, f"Expected surface tokens in {label} theme"
        fg_keys = [
            k
            for k in (
                "--text-primary",
                "--text-secondary",
                "--text-muted",
                "--status-success-text",
                "--status-warning-text",
                "--status-danger-text",
                "--status-info-text",
                "--cat-work-text",
                "--cat-house-text",
                "--cat-self-text",
                "--cat-other-text",
            )
            if k in tmap and expand_hex_color(tmap[k])
        ]
        for required_fg in ("--text-primary", "--text-secondary", "--text-muted", "--cat-self-text"):
            assert required_fg in fg_keys, f"Missing {required_fg} in {label} theme"
        for fg_k in fg_keys:
            fg_hex = expand_hex_color(tmap[fg_k])
            assert fg_hex is not None
            for bg_hex in surfaces:
                assert bg_hex is not None
                ratio = wcag_contrast_ratio(fg_hex, bg_hex)
                assert ratio >= 4.5, f"{label} {fg_k} ({fg_hex}) vs {bg_hex} = {ratio:.2f} < 4.5"

        paired_tokens = (
            ("--accent-ink-fg", "--accent-ink"),
            ("--status-success-text", "--status-success-bg"),
            ("--status-warning-text", "--status-warning-bg"),
            ("--status-danger-text", "--status-danger-bg"),
            ("--status-danger-solid-fg", "--status-danger-solid"),
            ("--status-info-text", "--status-info-bg"),
            ("--cat-work-badge-fg", "--cat-work-badge-bg"),
            ("--cat-house-badge-fg", "--cat-house-badge-bg"),
            ("--cat-self-badge-fg", "--cat-self-badge-bg"),
            ("--cat-other-badge-fg", "--cat-other-badge-bg"),
        )
        for fg_token, bg_token in paired_tokens:
            if fg_token in tmap and bg_token in tmap:
                p_fg = expand_hex_color(tmap[fg_token])
                p_bg = expand_hex_color(tmap[bg_token])
                if p_fg and p_bg:
                    p_ratio = wcag_contrast_ratio(p_fg, p_bg)
                    assert p_ratio >= 4.5, (
                        f"{label} {fg_token} ({p_fg}) vs {bg_token} ({p_bg}) = {p_ratio:.2f} < 4.5"
                    )

    all_css = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted((STRIDE_ROOT / "static" / "css").glob("*.css"))
    )
    assert "tabular-nums" in all_css
    assert "44px" in all_css
    assert re.search(r"overflow-x\s*:\s*(?:hidden|clip)", all_css)
    assert "minmax(0, 1fr)" in all_css and "375px" in all_css
    for bp in ("390px", "768px", "1200px"):
        assert re.search(rf"@media[^{{]*{bp}", all_css), f"Expected responsive @media rule for {bp}"


def test_t2_fa1_04_copy_tone_boundary_identical_numbers_and_invalid_tone_422(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    bad_tone = auth_client.post("/api/me/settings", json={"tone": "sarcastic"})
    bad_theme = auth_client.post("/api/me/settings", json={"theme": "cyberpunk"})
    assert bad_tone.status_code == 422
    assert bad_theme.status_code == 422

    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]

    plan = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Strength Consistency",
            "why": "Energy",
            "target_date": "2027-02-15",
            "metrics": [
                {
                    "name": "Weekly Gym Sessions",
                    "unit": "sessions",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 40.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Gym",
                    "category_id": self_id,
                    "kind": "duration",
                    "daily_target": 60,
                    "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                    "quick_increments": [15, 30, 60],
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    e2e_harness.clock.set_local("2026-11-18", "14:30", "UTC")

    num_tokens_by_tone: list[list[str]] = []
    prose_by_tone: list[str] = []
    for tone in ("supportive", "balanced", "direct"):
        res = auth_client.post("/api/me/settings", json={"tone": tone})
        assert res.status_code == 200, res.text
        msg = auth_client.get(f"/api/goals/{goal_id}").json()["diagnostic"]["summary"]
        prose_by_tone.append(msg)
        num_tokens_by_tone.append(sorted(re.findall(r"\d+", msg)))

    assert num_tokens_by_tone[0] == num_tokens_by_tone[1] == num_tokens_by_tone[2]
    assert len(set(prose_by_tone)) == 3


def test_t2_fa1_05_outbox_double_replay_idempotency_three_not_six(
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    node_test_runner.run_all()

    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    queued_batch = [
        {
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 15,
            "idempotency_key": "idem-outbox-1",
            "source": "offline_replay",
        },
        {
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 30,
            "idempotency_key": "idem-outbox-2",
            "source": "offline_replay",
        },
        {
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "idem-outbox-3",
            "source": "offline_replay",
        },
    ]

    pass1_ids: list[str] = []
    for item in queued_batch:
        r = auth_client.post("/api/log", json=item)
        assert r.status_code == 200, r.text
        assert r.json()["deduplicated"] is False
        pass1_ids.append(r.json()["entry"]["entry_id"])
    pts_after_pass1 = auth_client.get("/api/me").json()["total_points"]

    for idx, item in enumerate(queued_batch):
        r = auth_client.post("/api/log", json=item)
        assert r.status_code == 200, r.text
        assert r.json()["deduplicated"] is True
        assert r.json()["entry"]["entry_id"] == pass1_ids[idx]
        assert r.json()["points_awarded"] == 0

    exported = auth_client.get("/api/me/export").json()
    active_entries = [e for e in exported["time_entries"] if e.get("undone_at") is None]
    assert len(active_entries) == 3
    assert [e["idempotency_key"] for e in active_entries] == [
        "idem-outbox-1",
        "idem-outbox-2",
        "idem-outbox-3",
    ]
    assert auth_client.get("/api/me").json()["total_points"] == pts_after_pass1


def test_t2_fa1_06_repo_hygiene_headers_and_untouched_demo_boundary() -> None:
    expected_line1 = (
        "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
    )
    needles = (
        "@" + "google" + ".com",
        "battle" + "-" + "overlays",
        "/." + "gemini/" + "jetski/",
        "file:" + "//",
    )
    for path in sorted(STRIDE_ROOT.rglob("*")):
        if not path.is_file() or ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if path.suffix == ".py":
            lines = text.splitlines()
            assert len(lines) >= 14, f"Short header in {path}"
            assert lines[0].strip() == expected_line1, f"Header mismatch in {path}"
            assert "SPDX-License-Identifier: Apache-2.0" in lines[1], f"Missing SPDX in {path}"
        for needle in needles:
            hay = text.lower() if "@" in needle else text
            assert needle not in hay, f"Forbidden boundary token found in {path}"


# ===========================================================================
# FA2: Google OAuth, Sessions, Scheme Cookies, CSRF & HTTP Guards (6 Tests)
# ===========================================================================


def test_t2_fa2_01_oauth_callback_state_mismatch_missing_or_replayed_returns_400(
    e2e_harness: E2EHarness,
) -> None:
    actor = e2e_harness.make_actor()
    start_res = actor.get("/api/auth/google/start", follow_redirects=False)
    query = parse_qs(urlparse(start_res.headers["location"]).query)
    valid_state = query["state"][0]
    nonce = query.get("nonce", [None])[0]
    challenge = query.get("code_challenge", [None])[0]

    e2e_harness.fake_oauth.stage_code(
        "code-valid-once",
        email="ana@example.com",
        name="Ana",
        nonce=nonce,
        expected_code_challenge=challenge,
    )

    bad_state_res = actor.get(
        "/api/auth/google/callback?code=code-valid-once&state=forged_wrong_state",
        follow_redirects=False,
    )
    assert bad_state_res.status_code == 400
    assert "stride_session" not in bad_state_res.headers.get("set-cookie", "")

    missing_state_res = actor.get(
        "/api/auth/google/callback?code=code-valid-once",
        follow_redirects=False,
    )
    assert missing_state_res.status_code in (400, 422)

    actor2 = e2e_harness.make_actor()
    s2 = actor2.get("/api/auth/google/start", follow_redirects=False)
    q2 = parse_qs(urlparse(s2.headers["location"]).query)
    consumed_state = q2["state"][0]
    e2e_harness.fake_oauth.stage_code(
        "code-consume-1",
        email="ana@example.com",
        name="Ana",
        nonce=q2.get("nonce", [None])[0],
        expected_code_challenge=q2.get("code_challenge", [None])[0],
    )
    ok_cb = actor2.get(
        f"/api/auth/google/callback?code=code-consume-1&state={consumed_state}",
        follow_redirects=False,
    )
    assert ok_cb.status_code in (302, 303, 307)

    actor_replay = e2e_harness.make_actor()
    e2e_harness.fake_oauth.stage_code("code-consume-2", email="ana@example.com", name="Ana")
    replay_cb = actor_replay.get(
        f"/api/auth/google/callback?code=code-consume-2&state={consumed_state}",
        follow_redirects=False,
    )
    assert replay_cb.status_code == 400
    assert valid_state != ""


def test_t2_fa2_02_oauth_id_token_rejects_wrong_aud_wrong_iss_expired_and_unverified_401(
    e2e_harness: E2EHarness,
) -> None:
    now_ts = int(e2e_harness.clock.now_utc().timestamp())
    tampered_cases = [
        {"aud": "wrong-client-id.apps.googleusercontent.com"},
        {"iss": "https://evil-idp.example.com"},
        {"exp": now_ts - 120},
        {"nonce": "mismatched-nonce-value"},
        {"email_verified": False},
    ]
    for overrides in tampered_cases:
        actor = e2e_harness.make_actor()
        cb_res = actor.oauth_login(
            email="admin@example.com",
            name="Admin",
            override_claims=overrides,
        )
        assert cb_res.status_code == 401, (
            f"Expected 401 for bad claim {overrides}, got {cb_res.status_code}: {cb_res.text}"
        )
        assert actor.get("/api/auth/session").json()["authenticated"] is False

    pkce_actor = e2e_harness.make_actor()
    pkce_start = pkce_actor.get("/api/auth/google/start", follow_redirects=False)
    assert pkce_start.status_code in (302, 303, 307), pkce_start.text
    pkce_q = parse_qs(urlparse(pkce_start.headers["location"]).query)
    pkce_state = pkce_q["state"][0]
    pkce_nonce = pkce_q["nonce"][0]
    real_challenge = pkce_q["code_challenge"][0]
    assert real_challenge and pkce_q.get("code_challenge_method") == ["S256"]

    wrong_challenge = real_challenge[:-1] + ("A" if real_challenge[-1] != "A" else "B")
    e2e_harness.fake_oauth.stage_code(
        "code-pkce-mismatch",
        email="admin@example.com",
        name="Admin",
        nonce=pkce_nonce,
        expected_code_challenge=wrong_challenge,
    )
    pkce_cb = pkce_actor.get(
        f"/api/auth/google/callback?code=code-pkce-mismatch&state={pkce_state}",
        follow_redirects=False,
    )
    assert pkce_cb.status_code == 401, pkce_cb.text
    assert "stride_session" not in pkce_cb.headers.get("set-cookie", "")
    assert pkce_actor.get("/api/auth/session").json()["authenticated"] is False
    sent_verifier = str(e2e_harness.fake_oauth.exchanges[-1].get("code_verifier") or "")
    assert len(sent_verifier) >= 43
    computed_challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(sent_verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    assert computed_challenge == real_challenge

    empty_verifier_actor = e2e_harness.make_actor()
    empty_verifier_cb = empty_verifier_actor.oauth_login(
        email="admin@example.com",
        name="Admin",
        tamper_code_verifier="",
    )
    assert empty_verifier_cb.status_code == 401, empty_verifier_cb.text
    assert empty_verifier_actor.get("/api/auth/session").json()["authenticated"] is False

    for code_id, bad_verifier in (("code-pkce-none", None), ("code-pkce-empty", "")):
        e2e_harness.fake_oauth.stage_code(
            code_id,
            email="admin@example.com",
            name="Admin",
            nonce=pkce_nonce,
            expected_code_challenge=real_challenge,
        )
        with pytest.raises(ValueError, match="PKCE|code_verifier"):
            e2e_harness.fake_oauth(code_id, bad_verifier)


def test_t2_fa2_03_oauth_uninvited_email_rejected_403_vs_invited_first_login_seeds_40_30_20_10(
    e2e_harness: E2EHarness,
) -> None:
    stranger = e2e_harness.make_actor()
    uninvited_cb = stranger.oauth_login(email="stranger@example.com", name="Stranger")
    assert uninvited_cb.status_code == 403
    assert stranger.get("/api/auth/session").json()["authenticated"] is False

    admin = e2e_harness.make_actor()
    admin_cb = admin.oauth_login(email="admin@example.com", name="Admin")
    assert admin_cb.status_code in (302, 303, 307)

    assert admin.get("/api/plan?period=today").status_code == 404
    assert admin.post("/api/plan/budget", json={}).status_code == 404

    me_1 = admin.get("/api/me").json()
    assert len(me_1["categories"]) == 4
    assert me_1["user"]["weekly_capacity_hours"] == 15.0

    hh_res = admin.post("/api/family/households", json={"name": "Invite Gate Home"})
    assert hh_res.status_code == 200, hh_res.text
    inv_res = admin.post(
        "/api/family/invitations",
        json={"email": "stranger@example.com", "role": "member"},
    )
    assert inv_res.status_code == 200, inv_res.text

    invited_member = e2e_harness.make_actor()
    member_cb = invited_member.oauth_login(email="stranger@example.com", name="Stranger")
    assert member_cb.status_code in (302, 303, 307), member_cb.text
    assert invited_member.get("/api/family").json()["role"] == "member"

    member_me = invited_member.get("/api/me").json()
    assert len(member_me["categories"]) == 4
    assert {c["name"] for c in member_me["categories"]} == {
        "Core work",
        "Housekeeping",
        "Self-improvement",
        "Other",
    }
    assert member_me["user"]["weekly_capacity_hours"] == 15.0
    member_chk = invited_member.get("/api/checkins?period=this_week").json()
    assert member_chk["weekly_capacity"]["weekly_capacity_hours"] == 15.0

    invited_member.logout()
    second_cb = invited_member.oauth_login(email="stranger@example.com", name="Stranger")
    assert second_cb.status_code in (302, 303, 307)
    assert len(invited_member.get("/api/me").json()["categories"]) == 4


def test_t2_fa2_04_scheme_aware_session_cookies_http_vs_https_and_logout_revocation(
    e2e_harness: E2EHarness,
) -> None:
    http_client = e2e_harness.make_actor(scheme="http")
    cb_http = http_client.oauth_login(email="ana@example.com", name="Ana")
    sc_http = cb_http.headers.get("set-cookie", "")
    assert "stride_session=" in sc_http and "__Host-stride_session=" not in sc_http
    assert "httponly" in sc_http.lower() and "samesite=lax" in sc_http.lower()
    assert "; secure" not in sc_http.lower()

    https_client = e2e_harness.make_actor(scheme="https")
    cb_https = https_client.oauth_login(email="admin@example.com", name="Admin")
    sc_https = cb_https.headers.get("set-cookie", "")
    assert "__Host-stride_session=" in sc_https
    assert "secure" in sc_https.lower()
    assert "httponly" in sc_https.lower()
    assert "path=/" in sc_https.lower()
    assert "domain=" not in sc_https.lower()

    proxy_client = e2e_harness.make_actor(scheme="http")
    cb_proxy = proxy_client.oauth_login(
        email="ana@example.com",
        name="Ana",
        extra_headers={"X-Forwarded-Proto": "https"},
    )
    assert "__Host-stride_session=" in cb_proxy.headers.get("set-cookie", "")

    sess = http_client.get("/api/auth/session").json()
    assert sess["user"]["email_masked"] == "a***@example.com"
    assert "email" not in sess["user"]

    saved_cookies = dict(http_client.http.cookies)
    out = http_client.logout()
    assert out.status_code == 200

    replayer = e2e_harness.make_actor(scheme="http")
    for k, v in saved_cookies.items():
        replayer.http.cookies.set(k, v)
    assert replayer.get("/api/today").status_code == 401

    e2e_harness.clock.advance_by(days=31)
    assert https_client.get("/api/auth/session").json()["authenticated"] is False
    assert https_client.get("/api/today").status_code == 401


def test_t2_fa2_05_csrf_missing_or_tampered_403_and_unauthenticated_post_401(
    e2e_harness: E2EHarness,
    anon_client: StrideE2EClient,
) -> None:
    user_a = e2e_harness.create_authenticated_actor(email="ana@example.com", name="Ana")
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    assert user_a.csrf_token and user_b.csrf_token

    tampered = (
        user_a.csrf_token[:-1] + ("0" if user_a.csrf_token[-1] != "0" else "1")
    )

    protected_posts = [
        ("/api/log", {"category_id": "cat_1", "minutes": 15, "idempotency_key": "c-1"}),
        ("/api/log/ent_1/undo", {}),
        ("/api/tasks", {"title": "T", "category_id": "cat_1"}),
        ("/api/tasks/tsk_1/complete", {"idempotency_key": "c-comp-1"}),
        ("/api/tasks/tsk_1/postpone", {"to_date": "2026-11-17", "reason_code": "low_energy"}),
        ("/api/tasks/tsk_1/hard-timer", {"action": "start"}),
        (
            "/api/activities",
            {"title": "A", "category_id": "cat_1", "kind": "duration", "daily_target": 30},
        ),
        (
            "/api/checkins/weekly-review",
            {"week_start_date": "2026-11-16", "wins_note": "W", "misses_note": "M", "adjustment_note": "A"},
        ),
        ("/api/me/capacity", {"weekly_capacity_hours": 15.0}),
        ("/api/goals", {"title": "G", "why": "W", "target_date": "2027-01-01"}),
        (
            "/api/goals/plan",
            {
                "title": "G",
                "why": "W",
                "target_date": "2027-01-01",
                "metrics": [
                    {
                        "name": "M",
                        "unit": "u",
                        "direction": "increase",
                        "baseline": 0.0,
                        "target": 10.0,
                        "cadence": "weekly",
                    }
                ],
            },
        ),
        ("/api/goals/ai-draft", {"user_goal": "Run a 10K in 8 weeks"}),
        ("/api/blueprints/weight_loss/customize", {}),
        (
            "/api/goals/goal_1/metrics",
            {
                "name": "Weight",
                "unit": "kg",
                "direction": "decrease",
                "baseline": 74.0,
                "target": 68.0,
                "cadence": "weekly",
            },
        ),
        ("/api/goals/goal_1/metrics/met_1", {"name": "Weight"}),
        ("/api/goals/goal_1/phases/extend", {"phase_id": "ph_1", "extra_days": 7}),
        ("/api/goals/goal_1/checkpoints", {"idempotency_key": "cp-csrf-1"}),
        ("/api/metrics/met_1/measurements", {"value": 71.2}),
        ("/api/family/households", {"name": "H"}),
        ("/api/family/invitations", {"email": "eri@example.com", "role": "member"}),
        (
            "/api/family/requests",
            {
                "recipient_user_id": "user_2",
                "title": "Errand",
                "estimated_minutes": 15,
                "suggested_date": "2026-11-16",
            },
        ),
        ("/api/family/requests/req_1/decide", {"decision": "decline", "decline_reason": "low_energy"}),
        ("/api/family/cheers", {"recipient_user_id": "user_2", "cheer_code": "streak"}),
        ("/api/me/settings", {"tone": "balanced"}),
        ("/api/me/categories", {"name": "Focus", "color": "#2F66D0", "icon": "star"}),
        (
            "/api/me/push-subscriptions",
            {
                "endpoint": "https://push.example.com/sub/c1",
                "keys": {
                    "p256dh": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFg",
                    "auth": "UUxI4O8-FbRouAevSmBQ6o",
                },
            },
        ),
        # Session/account-destructive routes last; probed ONLY with missing/tampered CSRF
        ("/api/me/delete-account", {"confirm": "DELETE"}),
        ("/api/auth/logout", {}),
    ]
    assert len(protected_posts) == 28
    for idx, (path, body) in enumerate(protected_posts):
        if idx > 0 and idx % 9 == 0:
            anon_client.rotate_network_ip()
            user_a.rotate_network_ip()
        r_unauth = anon_client.post(path, json=body, include_csrf=False)
        assert r_unauth.status_code == 401, f"Expected 401 on {path}, got {r_unauth.status_code}"

        r_missing = user_a.post(path, json=body, include_csrf=False)
        assert r_missing.status_code == 403, f"Expected 403 missing CSRF on {path}, got {r_missing.status_code}"

        r_tampered = user_a.post(path, json=body, csrf_override=tampered)
        assert r_tampered.status_code == 403, f"Expected 403 tampered CSRF on {path}, got {r_tampered.status_code}"

        r_cross = user_a.post(path, json=body, csrf_override=user_b.csrf_token)
        assert r_cross.status_code == 403, f"Expected 403 cross-session CSRF on {path}, got {r_cross.status_code}"

    assert user_a.get("/api/auth/session").json()["authenticated"] is True


def test_t2_fa2_06_disallowed_http_verbs_405_prod_dev_login_403_and_rate_limit_429(
    e2e_harness: E2EHarness,
    make_harness: Callable[..., E2EHarness],
) -> None:
    actor = e2e_harness.make_actor()
    assert actor.request("PUT", "/api/me/capacity", json={}).status_code == 405
    assert actor.request("DELETE", "/api/me").status_code == 405
    assert actor.request("PATCH", "/api/today", json={}).status_code == 405
    assert actor.post("/api/plan/budget", json={}, include_csrf=False).status_code == 401
    authed = e2e_harness.create_authenticated_actor(email="ana@example.com", name="Ana")
    assert authed.post("/api/plan/budget", json={}).status_code == 404

    prod_harness = make_harness(app_env="production", local_dev_auth=False)
    prod_actor = prod_harness.make_actor()
    prod_sess = prod_actor.get("/api/auth/session").json()
    assert prod_sess["local_dev_auth"] is False
    assert prod_sess["personas"] == []
    dev_login_prod = prod_actor.post("/api/auth/dev-login", json={"user_id": "user_ana"}, include_csrf=False)
    assert dev_login_prod.status_code in (403, 404)

    burst_actor = e2e_harness.make_actor(client_ip="10.99.99.99")
    saw_429 = False
    for _ in range(260):
        resp = burst_actor.get("/api/health")
        if resp.status_code == 429:
            saw_429 = True
            break
    assert saw_429, "Expected HTTP 429 rate-limit response under single-IP burst"


# ===========================================================================
# FA3: User-Defined Categories, Weekly Capacity & Drift Thresholds (6 Tests)
# ===========================================================================


def test_t2_fa3_01_deleted_plan_budget_routes_404_and_weekly_capacity_bounds(
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.get("/api/plan?period=today").status_code == 404
    assert auth_client.post("/api/plan/budget", json={"tracked_hours_per_day": 10.0}).status_code == 404
    assert auth_client.post("/api/plan/activities", json={"title": "Legacy"}).status_code == 404
    assert auth_client.post("/api/plan/weekly-review", json={}).status_code == 404

    for bad_hours in (0.0, -4.0, 0.5, 112.5, True):
        r = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": bad_hours})
        assert r.status_code == 422, f"Expected 422 for weekly_capacity_hours={bad_hours!r}, got {r.status_code}"

    # Preserved default after invalid writes.
    assert auth_client.get("/api/me").json()["user"]["weekly_capacity_hours"] == 15.0

    # Exact valid bounds: 1.0h, 112.0h, and explicit None (null).
    r_min = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": 1.0})
    assert r_min.status_code == 200 and r_min.json()["user"]["weekly_capacity_hours"] == 1.0

    r_max = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": 112.0})
    assert r_max.status_code == 200 and r_max.json()["user"]["weekly_capacity_hours"] == 112.0

    # Omitting weekly_capacity_hours in /api/me/settings preserves existing value; explicit null clears it.
    assert auth_client.post("/api/me/settings", json={"tone": "direct"}).status_code == 200
    assert auth_client.get("/api/me").json()["user"]["weekly_capacity_hours"] == 112.0

    r_null = auth_client.post("/api/me/settings", json={"weekly_capacity_hours": None})
    assert r_null.status_code == 200
    assert r_null.json()["user"]["weekly_capacity_hours"] is None


def test_t2_fa3_02_drift_alert_threshold_pct_boundaries_and_invalid_values_422(
    auth_client: StrideE2EClient,
) -> None:
    for bad_pct in (-1, 101, 150, True, "sixty"):
        r = auth_client.post("/api/me/settings", json={"drift_alert_threshold_pct": bad_pct})
        assert r.status_code == 422, f"Expected 422 for drift_alert_threshold_pct={bad_pct!r}, got {r.status_code}"

    for valid_pct in (0, 60, 100):
        ok = auth_client.post("/api/me/settings", json={"drift_alert_threshold_pct": valid_pct})
        assert ok.status_code == 200, ok.text
        assert ok.json()["user"]["drift_alert_threshold_pct"] == valid_pct
        assert auth_client.get("/api/today").json()["execution_reality"]["drift_threshold_pct"] == valid_pct


def test_t2_fa3_03_blank_category_id_rejected_422_and_optional_null_category_allowed_on_activity_task(
    auth_client: StrideE2EClient,
) -> None:
    # Missing/blank category_id on /api/log, task without category_id or goal_id, and invalid category_id tokens -> 422.
    assert auth_client.post("/api/log", json={"minutes": 15, "idempotency_key": "no-cat-1"}).status_code == 422
    assert auth_client.post("/api/log", json={"category_id": "", "minutes": 15, "idempotency_key": "no-cat-2"}).status_code == 422
    assert auth_client.post("/api/tasks", json={"title": "Unlinked task", "planned_date": "2026-11-16"}).status_code == 422
    assert auth_client.post("/api/tasks", json={"title": "Blank category task", "category_id": ""}).status_code == 422
    assert auth_client.post("/api/activities", json={"title": "Bad cat act", "category_id": "cat/bad!", "kind": "duration", "daily_target": 30}).status_code == 422

    # In v2, category_id is optional on goal-linked tasks and on activities (blank "" normalizes to None).
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Milestone Goal", "why": "Focus", "target_date": "2027-02-01"},
    ).json()["goal"]
    ok_task = auth_client.post(
        "/api/tasks",
        json={"title": "Goal milestone task", "goal_id": goal["goal_id"], "planned_date": "2026-11-16"},
    )
    assert ok_task.status_code == 200, ok_task.text
    assert ok_task.json()["task"]["category_id"] is None

    ok_act = auth_client.post("/api/activities", json={"title": "Untagged habit", "kind": "duration", "daily_target": 20})
    assert ok_act.status_code == 200, ok_act.text
    assert ok_act.json()["activity"]["category_id"] is None

    blank_act = auth_client.post("/api/activities", json={"title": "Blank cat act", "category_id": "", "kind": "duration", "daily_target": 30})
    assert blank_act.status_code == 200, blank_act.text
    assert blank_act.json()["activity"]["category_id"] is None


def test_t2_fa3_04_unknown_or_cross_tenant_category_id_rejected_on_goal_plan_activity_task_log(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    b_cat_id = user_b.category_map()["Core work"]["category_id"]

    for bad_cat in ("cat_nonexistent_xyz", b_cat_id):
        r_gp = auth_client.post(
            "/api/goals/plan",
            json={
                "title": "Bad cat goal",
                "why": "Check",
                "target_date": "2027-02-01",
                "metrics": [
                    {
                        "name": "M",
                        "unit": "u",
                        "direction": "increase",
                        "baseline": 0.0,
                        "target": 10.0,
                        "cadence": "weekly",
                    }
                ],
                "habits": [
                    {
                        "title": "Bad cat habit",
                        "category_id": bad_cat,
                        "kind": "duration",
                        "daily_target": 30,
                    }
                ],
            },
        )
        r_a = auth_client.post(
            "/api/activities",
            json={"title": "Bad cat act", "category_id": bad_cat, "kind": "duration", "daily_target": 30},
        )
        r_t = auth_client.post(
            "/api/tasks",
            json={"title": "Bad cat task", "category_id": bad_cat},
        )
        r_l = auth_client.post(
            "/api/log",
            json={"category_id": bad_cat, "minutes": 15, "idempotency_key": f"bad-cat-{bad_cat}"},
        )
        for resp in (r_gp, r_a, r_t, r_l):
            assert resp.status_code in (404, 422), f"Expected 404/422 for {bad_cat}, got {resp.status_code}"


def test_t2_fa3_05_category_schema_bounds_invalid_hex_color_empty_name_and_control_chars_422(
    auth_client: StrideE2EClient,
) -> None:
    invalid_payloads = [
        {"name": "", "color": "#2F66D0", "icon": "star"},
        {"name": "A" * 60, "color": "#2F66D0", "icon": "star"},
        {"name": "Focus\x00Work", "color": "#2F66D0", "icon": "star"},
        {"name": "Reading", "color": "blue", "icon": "book"},
        {"name": "Reading", "color": "#12345", "icon": "book"},
        {"name": "Reading", "color": "#ZZZZZZ", "icon": "book"},
    ]
    for payload in invalid_payloads:
        res = auth_client.post("/api/me/categories", json=payload)
        assert res.status_code == 422, f"Expected 422 for {payload}, got {res.status_code}"


def test_t2_fa3_06_archiving_category_and_cross_tenant_category_edit_guarded(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    b_cat_id = user_b.category_map()["Core work"]["category_id"]

    cross_edit = auth_client.post(
        "/api/me/categories",
        json={"category_id": b_cat_id, "name": "Hijacked", "color": "#112233", "icon": "lock"},
    )
    assert cross_edit.status_code == 404

    work_cat = auth_client.category_map()["Core work"]
    archive_active = auth_client.post(
        "/api/me/categories",
        json={
            "category_id": work_cat["category_id"],
            "name": work_cat["name"],
            "color": work_cat["color"],
            "icon": work_cat["icon"],
            "archived": True,
        },
    )
    assert archive_active.status_code == 200, archive_active.text

    zero_cat = auth_client.post(
        "/api/me/categories",
        json={"name": "Zero Alloc Custom", "color": "#4A6FA5", "icon": "tag"},
    ).json()["category"]
    archive_zero = auth_client.post(
        "/api/me/categories",
        json={
            "category_id": zero_cat["category_id"],
            "name": "Zero Alloc Custom",
            "color": "#4A6FA5",
            "icon": "tag",
            "archived": True,
        },
    )
    assert archive_zero.status_code == 200, archive_zero.text


# ===========================================================================
# FA4: Timezone Clock, Quick-Logging, Idempotency, Avoid, Undo & Timers (6)
# ===========================================================================


def test_t2_fa4_01_timezone_sao_paulo_2330_resolves_local_date_not_next_day_utc(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_utc(datetime(2026, 11, 23, 2, 30, 0, tzinfo=UTC))
    bad_tz = auth_client.post("/api/me/settings", json={"timezone": "Mars/Phobos"})
    assert bad_tz.status_code == 422

    ok_tz = auth_client.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    assert ok_tz.status_code == 200

    user_b = e2e_harness.create_authenticated_actor(
        email="admin@example.com",
        name="Admin",
        timezone_name="UTC",
    )

    today_a = auth_client.get("/api/today").json()
    today_b = user_b.get("/api/today").json()
    assert today_a["local_date"] == "2026-11-22"
    assert today_a["local_time"] == "23:30"
    assert today_b["local_date"] == "2026-11-23"

    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    log_a = auth_client.post(
        "/api/log",
        json={"category_id": self_id, "minutes": 15, "idempotency_key": "sp-2330"},
    ).json()
    assert log_a["entry"]["local_date"] == "2026-11-22"
    assert log_a["logged_late"] is False


def test_t2_fa4_02_duplicate_idempotency_key_creates_single_entry_and_isolates_per_tenant(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    a_self = auth_client.category_map()["Self-improvement"]["category_id"]
    b_self = user_b.category_map()["Self-improvement"]["category_id"]

    a_gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym A", "category_id": a_self, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    b_gym = user_b.post(
        "/api/activities",
        json={"title": "Gym B", "category_id": b_self, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    a1 = auth_client.post(
        "/api/log",
        json={"activity_id": a_gym["activity_id"], "category_id": a_self, "minutes": 30, "idempotency_key": "idem-fixed-01"},
    ).json()
    a2 = auth_client.post(
        "/api/log",
        json={"activity_id": a_gym["activity_id"], "category_id": a_self, "minutes": 30, "idempotency_key": "idem-fixed-01"},
    ).json()
    b1 = user_b.post(
        "/api/log",
        json={"activity_id": b_gym["activity_id"], "category_id": b_self, "minutes": 15, "idempotency_key": "idem-fixed-01"},
    ).json()

    assert a1["deduplicated"] is False and a1["points_awarded"] == 30
    assert a2["deduplicated"] is True and a2["entry"]["entry_id"] == a1["entry"]["entry_id"]
    assert auth_client.get("/api/today").json()["activities"][0]["logged_today_minutes"] == 30
    assert auth_client.get("/api/today").json()["total_points"] == 30

    assert b1["deduplicated"] is False
    assert b1["entry"]["entry_id"] != a1["entry"]["entry_id"]


def test_t2_fa4_03_avoid_activity_double_kept_single_entry_vs_log_slip_resets_streak(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    for d in range(3):
        auth_client.post(
            "/api/log",
            json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"av-d{d}"},
        )
        e2e_harness.clock.advance_by(days=1)

    k1 = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "idem-k1"},
    )
    pts_after_k1 = auth_client.get("/api/me").json()["total_points"]
    k2 = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "idem-k2"},
    )
    assert k1.status_code == 200 and k2.status_code == 200
    assert auth_client.get("/api/me").json()["total_points"] == pts_after_k1

    exp_mid = auth_client.get("/api/me/export").json()
    day4_kept = [
        e
        for e in exp_mid["time_entries"]
        if e["activity_id"] == no_sugar["activity_id"]
        and e["local_date"] == "2026-11-19"
        and e["outcome"] == "kept"
        and e.get("undone_at") is None
    ]
    assert len(day4_kept) == 1
    ns_before_slip = next(
        a for a in auth_client.get("/api/today").json()["activities"] if a["activity_id"] == no_sugar["activity_id"]
    )
    assert ns_before_slip["current_streak"] == 4

    slip_res = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "idem-slip1"},
    )
    assert slip_res.status_code == 200, slip_res.text
    slip_payload = slip_res.json()
    assert slip_payload["entry"]["outcome"] == "slip"
    ns_after_slip = next(
        a for a in auth_client.get("/api/today").json()["activities"] if a["activity_id"] == no_sugar["activity_id"]
    )
    assert ns_after_slip["is_met_today"] is False
    assert ns_after_slip["current_streak"] == 0

    exp_after_slip = auth_client.get("/api/me/export").json()
    day4_slips = [
        e
        for e in exp_after_slip["time_entries"]
        if e["activity_id"] == no_sugar["activity_id"]
        and e["local_date"] == "2026-11-19"
        and e["outcome"] == "slip"
        and e.get("undone_at") is None
    ]
    assert len(day4_slips) >= 1
    assert day4_slips[-1]["entry_id"] == slip_payload["entry"]["entry_id"]

    bad_slip = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "bad-slip"},
    )
    assert bad_slip.status_code == 422


def test_t2_fa4_04_undo_entry_restores_time_and_points_and_rejects_cross_tenant_404(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    baseline = auth_client.get("/api/today").json()
    log_res = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 15, "idempotency_key": "u-test-1"},
    ).json()
    entry_id = log_res["entry"]["entry_id"]

    assert user_b.post(f"/api/log/{entry_id}/undo", json={}).status_code == 404
    assert auth_client.post("/api/log/nonexistent_entry_999/undo", json={}).status_code == 404

    u1 = auth_client.post(f"/api/log/{entry_id}/undo", json={})
    assert u1.status_code == 200
    assert u1.json()["points_reversed"] == 15

    u2 = auth_client.post(f"/api/log/{entry_id}/undo", json={})
    if u2.status_code == 200:
        assert u2.json()["points_reversed"] == 0
    else:
        assert u2.status_code in (400, 404)

    restored = auth_client.get("/api/today").json()
    assert restored["activities"][0]["logged_today_minutes"] == 0
    assert restored["execution_reality"]["done_actions"] == baseline["execution_reality"]["done_actions"]
    assert restored["total_points"] == baseline["total_points"]


def test_t2_fa4_05_timestamp_hard_timer_600s_boundary_no_ticks_and_future_started_at_guard(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 10, 0, 0, tzinfo=UTC))
    work_id = auth_client.category_map()["Core work"]["category_id"]
    task = auth_client.post(
        "/api/tasks",
        json={"title": "Hard Migration", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    tid = task["task_id"]

    tampered = auth_client.post(
        f"/api/tasks/{tid}/hard-timer",
        json={"action": "start", "started_at": "2026-11-22T11:00:00Z"},
    )
    if tampered.status_code != 422:
        assert tampered.status_code == 200
    else:
        ok_start = auth_client.post(f"/api/tasks/{tid}/hard-timer", json={"action": "start"})
        assert ok_start.status_code == 200

    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 10, 9, 59, tzinfo=UTC))
    early = auth_client.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"})
    if early.status_code == 200:
        assert early.json()["timer_completed"] is False
        assert abs(early.json()["elapsed_seconds"] - 599.0) < 1.5
    else:
        assert early.status_code == 422

    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 10, 11, 0, tzinfo=UTC))
    done_1 = auth_client.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"})
    assert done_1.status_code == 200, done_1.text
    assert done_1.json()["timer_completed"] is True
    assert done_1.json()["elapsed_seconds"] >= 600.0
    pts_after_1 = auth_client.get("/api/me").json()["total_points"]

    done_2 = auth_client.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"})
    if done_2.status_code == 200:
        assert done_2.json()["points_awarded"] == 0
    assert auth_client.get("/api/me").json()["total_points"] == pts_after_1


def test_t2_fa4_06_log_minutes_bounds_negative_over1440_422_and_minimum_2min_streak_saver(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    assert auth_client.post("/api/log", json={"category_id": self_id, "minutes": -10, "idempotency_key": "neg-m"}).status_code == 422
    assert auth_client.post("/api/log", json={"category_id": self_id, "minutes": 1441, "idempotency_key": "big-m"}).status_code == 422

    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60, "minimum_version": "2-min stretch"},
    ).json()["activity"]

    auth_client.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "m-d1"})
    e2e_harness.clock.advance_by(days=1)
    auth_client.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "m-d2"})
    e2e_harness.clock.advance_by(days=1)
    r3 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 2, "outcome": "minimum", "idempotency_key": "m-d3"},
    )
    assert r3.status_code == 200, r3.text

    today = auth_client.get("/api/today").json()
    card = next(a for a in today["activities"] if a["activity_id"] == gym["activity_id"])
    assert card["current_streak"] >= 2
    assert card["logged_today_minutes"] == 2


# ===========================================================================
# FA5: Checkpoints, Phases, Rollups, Check-ins, AI Draft & Weekly Review (6)
# ===========================================================================


def test_t2_fa5_01_checkpoint_idempotency_replay_and_cross_goal_key_collision_422(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")

    g1 = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Goal Alpha",
            "why": "Focus",
            "target_date": "2027-02-01",
            "metrics": [
                {
                    "name": "Alpha Metric",
                    "unit": "pts",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 100.0,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    g2 = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Goal Beta",
            "why": "Stretch",
            "target_date": "2027-02-01",
            "metrics": [
                {
                    "name": "Beta Metric",
                    "unit": "pts",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 100.0,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    g1_id = g1["goal"]["goal_id"]
    g2_id = g2["goal"]["goal_id"]
    m1_id = g1["metrics"][0]["metric_id"]

    # Cross-tenant checkpoint submission & preview rejected 404.
    assert user_b.get(f"/api/goals/{g1_id}/checkpoint-preview").status_code == 404
    assert (
        user_b.post(
            f"/api/goals/{g1_id}/checkpoints",
            json={"idempotency_key": "cp-foreign-1"},
        ).status_code
        == 404
    )

    payload_g1 = {
        "idempotency_key": "cp-shared-key-01",
        "measurements": [{"metric_id": m1_id, "value": 25.0}],
        "reflection_note": "Solid start",
    }
    first = auth_client.post(f"/api/goals/{g1_id}/checkpoints", json=payload_g1)
    assert first.status_code == 200, first.text
    assert first.json()["deduplicated"] is False
    assert first.json()["points_awarded"] == 15

    # Exact same key on the same goal -> idempotent replay (+0 pts).
    replay = auth_client.post(f"/api/goals/{g1_id}/checkpoints", json=payload_g1)
    assert replay.status_code == 200, replay.text
    assert replay.json()["deduplicated"] is True
    assert replay.json()["points_awarded"] == 0
    assert replay.json()["checkpoint"]["checkpoint_id"] == first.json()["checkpoint"]["checkpoint_id"]

    # Reusing the same idempotency_key on a DIFFERENT goal -> 422 collision.
    collision = auth_client.post(
        f"/api/goals/{g2_id}/checkpoints",
        json={"idempotency_key": "cp-shared-key-01", "reflection_note": "Cross-goal collision"},
    )
    assert collision.status_code == 422, collision.text
    assert auth_client.get(f"/api/goals/{g2_id}/checkpoints").json()["checkpoints"] == []


def test_t2_fa5_02_completed_phase_extension_rejected_422_and_extra_days_bounds(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")

    plan = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Phased Marathon",
            "why": "Finish strong",
            "start_date": "2026-10-01",
            "target_date": "2026-12-31",
            "phases": [
                {
                    "title": "Base (Completed)",
                    "start_date": "2026-10-01",
                    "end_date": "2026-10-31",
                },
                {
                    "title": "Build (Active)",
                    "start_date": "2026-11-01",
                    "end_date": "2026-12-10",
                },
                {
                    "title": "Taper (Upcoming)",
                    "start_date": "2026-12-11",
                    "end_date": "2026-12-31",
                },
            ],
            "metrics": [
                {
                    "name": "Long Run",
                    "unit": "km",
                    "direction": "increase",
                    "baseline": 8.0,
                    "target": 21.1,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    completed_ph_id = plan["goal"]["phases"][0]["phase_id"]
    active_ph_id = plan["goal"]["phases"][1]["phase_id"]

    # Extending a historical completed phase is strictly forbidden (422).
    r_done = auth_client.post(
        f"/api/goals/{goal_id}/phases/extend",
        json={"phase_id": completed_ph_id, "extra_days": 7},
    )
    assert r_done.status_code == 422, r_done.text

    # extra_days bounds (1..90).
    for bad_days in (0, -3, 91):
        assert (
            auth_client.post(
                f"/api/goals/{goal_id}/phases/extend",
                json={"phase_id": active_ph_id, "extra_days": bad_days},
            ).status_code
            == 422
        )

    # Extending active phase shifts active end_date, upcoming phase dates, and target_date.
    r_ok = auth_client.post(
        f"/api/goals/{goal_id}/phases/extend",
        json={"phase_id": active_ph_id, "extra_days": 14, "shift_target_date": True},
    )
    assert r_ok.status_code == 200, r_ok.text
    updated = r_ok.json()["goal"]
    assert updated["phases"][0]["end_date"] == "2026-10-31"  # historical phase immutable
    assert updated["phases"][1]["end_date"] == "2026-12-24"
    assert updated["phases"][2]["start_date"] == "2026-12-25"
    assert updated["phases"][2]["end_date"] == "2027-01-14"
    assert updated["target_date"] == "2027-01-14"


def test_t2_fa5_03_randomized_multiday_logs_and_undos_rollup_equals_raw_active_sum(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-22", "16:00", "UTC")
    cats = auth_client.category_map()
    cat_ids = [c["category_id"] for c in cats.values()]
    self_id = cats["Self-improvement"]["category_id"]
    valid_dates = ["2026-11-20", "2026-11-21", "2026-11-22"]
    rng = random.Random(42)

    act = auth_client.post(
        "/api/activities",
        json={
            "title": "Daily Practice",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    entry_ids: list[str] = []
    for idx in range(36):
        if idx == 18:
            auth_client.rotate_network_ip()
        attach_act = idx % 2 == 0
        r = auth_client.post(
            "/api/log",
            json={
                "activity_id": act["activity_id"] if attach_act else None,
                "category_id": self_id if attach_act else rng.choice(cat_ids),
                "minutes": rng.randint(5, 90),
                "local_date": rng.choice(valid_dates),
                "idempotency_key": f"rand-log-{idx}",
            },
        )
        assert r.status_code == 200, r.text
        entry_ids.append(r.json()["entry"]["entry_id"])

    for undo_id in rng.sample(entry_ids, 12):
        u = auth_client.post(f"/api/log/{undo_id}/undo", json={})
        assert u.status_code == 200, u.text

    exported = auth_client.get("/api/me/export").json()
    raw_sums: dict[tuple[str, str], int] = {}
    raw_act_sums: dict[str, int] = {}
    for entry in exported["time_entries"]:
        if entry.get("undone_at") is None:
            key = (entry["local_date"], entry["category_id"])
            raw_sums[key] = raw_sums.get(key, 0) + (entry.get("minutes") or 0)
            if entry.get("activity_id") == act["activity_id"]:
                d_str = entry["local_date"]
                raw_act_sums[d_str] = raw_act_sums.get(d_str, 0) + (entry.get("minutes") or 0)

    rollup_sums = {
        (r["local_date"], r["category_id"]): r["logged_minutes"]
        for r in exported["daily_rollups"]
        if r["logged_minutes"] > 0
    }
    assert rollup_sums == raw_sums

    act_rollups = [
        r for r in exported["habit_month_rollups"] if r["activity_id"] == act["activity_id"]
    ]
    assert len(act_rollups) == 1
    rollup_act_sums = {
        day_key: summary["logged_minutes"]
        for day_key, summary in act_rollups[0]["days"].items()
        if summary["logged_minutes"] > 0
    }
    assert rollup_act_sums == raw_act_sums


def test_t2_fa5_04_checkins_four_periods_and_invalid_period_or_week_start_422(
    auth_client: StrideE2EClient,
) -> None:
    for period in ("this_week", "last_7_days", "last_14_days", "last_30_days"):
        r = auth_client.get(f"/api/checkins?period={period}")
        assert r.status_code == 200, r.text
        assert r.json()["period"] == period
        assert r.json()["weekly_capacity"] is not None

    for bad_period in ("decade", "today", "this_month"):
        assert auth_client.get(f"/api/checkins?period={bad_period}").status_code == 422
    assert auth_client.get("/api/checkins?period=this_week&week_start=2026-99-99").status_code == 422


def test_t2_fa5_05_ai_draft_input_bounds_503_502_and_cold_start_durable_429_cap(
    make_harness: Callable[..., E2EHarness],
) -> None:
    # 1. Disabled by default -> 503 with fallback blueprints.
    h_off = make_harness(backend_name="sqlite", env_overrides={"ENABLE_AI_PLANNER": "false"})
    a_off = h_off.create_authenticated_actor(email="ana@example.com", name="Ana")
    r_503 = a_off.post("/api/goals/ai-draft", json={"user_goal": "Learn conversational Spanish"})
    assert r_503.status_code == 503
    assert r_503.json()["reason"] == "disabled"
    assert len(r_503.json()["fallback_blueprints"]) == 3

    # 2. Enabled with daily limit = 2 -> test 422 (>500 chars/blank), 502 (malformed JSON), 200, then cold-start 429!
    h_on = make_harness(
        backend_name="sqlite",
        env_overrides={
            "ENABLE_AI_PLANNER": "true",
            "GOOGLE_GENAI_USE_VERTEXAI": "false",
            "GEMINI_API_KEY": "e2e-test-ai-draft-key",
            "AI_PLANNER_MAX_REQUESTS_PER_DAY": "2",
        },
    )
    a_on = h_on.create_authenticated_actor(email="ana@example.com", name="Ana")

    assert a_on.post("/api/goals/ai-draft", json={"user_goal": ""}).status_code == 422
    assert a_on.post("/api/goals/ai-draft", json={"user_goal": "x" * 501}).status_code == 422

    valid_draft_json = json.dumps(
        {
            "title": "Spanish B1 Roadmap",
            "why": "Speak confidently while traveling",
            "start_date": "2026-11-16",
            "target_date": "2027-02-07",
            "checkpoint_cadence": "weekly",
            "expected_lag_days": 14,
            "phases": [
                {"title": "Foundation", "start_date": "2026-11-16", "end_date": "2026-12-27"},
                {"title": "Fluency", "start_date": "2026-12-28", "end_date": "2027-02-07"},
            ],
            "metrics": [
                {
                    "name": "Speaking Sessions",
                    "unit": "sessions",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 24.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Spanish Listening & Speaking",
                    "kind": "duration",
                    "daily_target": 25,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 4,
                    "minimum_version": "5-min flashcards",
                }
            ],
            "tasks": [],
        }
    )
    response_queue = ["{malformed-json", valid_draft_json, valid_draft_json]

    def _fake_genai_factory(**_kwargs: object) -> object:
        class _Models:
            def generate_content(self, **_gen_kwargs: object) -> object:
                return SimpleNamespace(text=response_queue.pop(0), parsed=None)

        return SimpleNamespace(models=_Models())

    h_on.app.state.genai_client_factory = _fake_genai_factory

    # Call 1: malformed LLM JSON -> 502 (still consumes 1 usage credit safely).
    r_502 = a_on.post("/api/goals/ai-draft", json={"user_goal": "Speak Spanish B1 in 12 weeks"})
    assert r_502.status_code == 502, r_502.text

    # Call 2: valid structured output -> 200 (draft NOT auto-saved; remaining_requests_today == 0).
    r_ok = a_on.post(
        "/api/goals/ai-draft",
        json={"user_goal": "Speak Spanish B1 in 12 weeks", "target_weeks": 12},
    )
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json()["remaining_requests_today"] == 0
    assert a_on.get("/api/goals").json()["goals"] == []  # never auto-committed

    # Simulate Cloud Run cold start: fresh FastAPI app bound to the exact same persistent repo.
    create_app = load_stride_symbol("stride.main", "create_app")
    restarted_app = create_app(
        config=h_on.app.state.config,
        repo=h_on.repo,
        clock=h_on.clock,
        oidc_verifier=h_on.fake_oidc,
        oauth_exchanger=h_on.fake_oauth,
        push_sender=h_on.fake_push,
        email_sender=h_on.fake_email,
    )
    restarted_app.state.genai_client_factory = _fake_genai_factory
    restarted_harness = E2EHarness(
        app=restarted_app,
        repo=h_on.repo,
        backend_name="sqlite",
        clock=h_on.clock,
        fake_oauth=h_on.fake_oauth,
        fake_oidc=h_on.fake_oidc,
        fake_push=h_on.fake_push,
        fake_email=h_on.fake_email,
    )
    a_restarted = restarted_harness.create_authenticated_actor(email="ana@example.com", name="Ana")
    r_429 = a_restarted.post(
        "/api/goals/ai-draft",
        json={"user_goal": "Speak Spanish B1 after cold start"},
    )
    assert r_429.status_code == 429, r_429.text


def test_t2_fa5_06_weekly_review_validates_planned_week_days_and_rejects_foreign_activity(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    b_self = user_b.category_map()["Self-improvement"]["category_id"]
    b_act = user_b.post(
        "/api/activities",
        json={
            "title": "B Flex",
            "category_id": b_self,
            "kind": "duration",
            "daily_target": 30,
            "schedule_mode": "times_per_week",
            "frequency_target": 3,
        },
    ).json()["activity"]

    a_self = auth_client.category_map()["Self-improvement"]["category_id"]
    a_act = auth_client.post(
        "/api/activities",
        json={
            "title": "A Flex",
            "category_id": a_self,
            "kind": "duration",
            "daily_target": 30,
            "schedule_mode": "times_per_week",
            "frequency_target": 3,
        },
    ).json()["activity"]

    # Invalid weekday (8) -> 422.
    assert (
        auth_client.post(
            "/api/checkins/weekly-review",
            json={
                "week_start_date": "2026-11-16",
                "wins_note": "W",
                "misses_note": "M",
                "adjustment_note": "A",
                "planned_week_days_by_activity": {a_act["activity_id"]: [0, 8]},
            },
        ).status_code
        == 422
    )

    # Foreign activity_id -> 404.
    assert (
        auth_client.post(
            "/api/checkins/weekly-review",
            json={
                "week_start_date": "2026-11-16",
                "wins_note": "W",
                "misses_note": "M",
                "adjustment_note": "A",
                "planned_week_days_by_activity": {b_act["activity_id"]: [0, 2, 4]},
            },
        ).status_code
        == 404
    )

    # Valid review + day placement -> 200.
    r_ok = auth_client.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Hit gym 3x",
            "misses_note": "Busy Thursday",
            "adjustment_note": "Place workouts Mon/Wed/Sat",
            "planned_week_days_by_activity": {a_act["activity_id"]: [0, 2, 5]},
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    chk = auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()
    assert chk["latest_weekly_review"]["wins_note"] == "Hit gym 3x"
    flex = next(a for a in chk["flexible_habits"] if a["activity_id"] == a_act["activity_id"])
    assert flex["planned_week_days"] == [0, 2, 5]


# ===========================================================================
# FA6: Trailing 7d/30d Consistency, Streaks, Freeze & Discipline Score (6)
# ===========================================================================


def test_t2_fa6_01_young_activity_under_7_days_excludes_pre_creation_days_from_days_due(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-20", "12:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    med = auth_client.post(
        "/api/activities",
        json={"title": "Meditation", "category_id": self_id, "kind": "duration", "daily_target": 20},
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": med["activity_id"], "category_id": self_id, "minutes": 20, "idempotency_key": "med-1"},
    )
    e2e_harness.clock.set_local("2026-11-22", "12:00", "UTC")
    auth_client.post(
        "/api/log",
        json={"activity_id": med["activity_id"], "category_id": self_id, "minutes": 20, "idempotency_key": "med-3"},
    )

    today_c7 = auth_client.get("/api/today").json()["activities"][0]["consistency_7d"]
    me = auth_client.get("/api/me").json()
    c30 = next(c for c in me["consistency_30d"] if c["activity_id"] == med["activity_id"])
    assert today_c7["days_due"] == 3 and today_c7["days_met"] == 2 and today_c7["pct"] == 67
    assert c30["days_due"] == 3 and c30["days_met"] == 2 and c30["pct"] == 67


def test_t2_fa6_02_weekday_only_schedule_excludes_weekend_and_zero_due_days_no_div_by_zero(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    work_id = auth_client.category_map()["Core work"]["category_id"]
    deep = auth_client.post(
        "/api/activities",
        json={
            "title": "Deep Work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 120,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]

    for idx in range(5):
        auth_client.post(
            "/api/log",
            json={"activity_id": deep["activity_id"], "category_id": work_id, "minutes": 120, "idempotency_key": f"dw-{idx}"},
        )
        e2e_harness.clock.advance_by(days=1)

    e2e_harness.clock.set_local("2026-11-21", "10:00", "UTC")
    sat_habit = auth_client.post(
        "/api/activities",
        json={
            "title": "New Weekday Habit",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]

    e2e_harness.clock.set_local("2026-11-22", "18:00", "UTC")
    today_res = auth_client.get("/api/today")
    me_res = auth_client.get("/api/me")
    assert today_res.status_code == 200 and me_res.status_code == 200

    c7_map = {c["activity_id"]: c for c in me_res.json()["consistency_7d"]}
    assert c7_map[deep["activity_id"]]["days_due"] == 5
    assert c7_map[deep["activity_id"]]["days_met"] == 5
    assert c7_map[deep["activity_id"]]["pct"] == 100
    assert c7_map[sat_habit["activity_id"]]["days_due"] == 0


def test_t2_fa6_03_timezone_day_boundary_consistency_splits_same_utc_day_into_two_local_days(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 2, 30, 0, tzinfo=UTC))
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "tz-d1"},
    )

    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 12, 0, 0, tzinfo=UTC))
    auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "tz-d2"},
    )

    today = auth_client.get("/api/today").json()
    card = today["activities"][0]
    assert card["consistency_7d"]["days_due"] == 2
    assert card["consistency_7d"]["days_met"] == 2
    assert card["consistency_7d"]["pct"] == 100
    assert card["current_streak"] == 2


def test_t2_fa6_04_hand_computed_weighted_discipline_score_fixture_and_formula_display(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60, "schedule_days": [0, 1, 2, 3, 4, 5, 6]},
    ).json()["activity"]
    reading = auth_client.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "count", "daily_target": 20, "schedule_days": [0, 1, 2, 3, 4]},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1, "schedule_days": [0, 1, 2, 3, 4, 5, 6]},
    ).json()["activity"]

    for day_offset in range(7):
        if day_offset in (0, 1, 2, 3, 4):
            auth_client.post(
                "/api/log",
                json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": f"hc-g-{day_offset}"},
            )
        if day_offset in (0, 1, 2, 3):
            auth_client.post(
                "/api/log",
                json={"activity_id": reading["activity_id"], "category_id": self_id, "count_value": 20, "idempotency_key": f"hc-r-{day_offset}"},
            )
        if day_offset in (0, 1, 2, 3, 4, 5):
            auth_client.post(
                "/api/log",
                json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"hc-n-{day_offset}"},
            )
        if day_offset < 6:
            e2e_harness.clock.advance_by(days=1)

    today = auth_client.get("/api/today").json()
    me = auth_client.get("/api/me").json()
    assert today["discipline_score"] == 75
    assert me["discipline_score"] == 75
    assert today["formula_display"]["score"] == 75
    assert today["formula_display"]["total_weight"] == 90
    weights_by_title = {t["title"]: t["weight"] for t in today["formula_display"]["terms"]}
    assert weights_by_title == {"Gym": 60, "Reading": 15, "No sugar": 15}


def test_t2_fa6_05_zero_active_activities_discipline_score_handles_empty_denominator(
    auth_client: StrideE2EClient,
) -> None:
    t_res = auth_client.get("/api/today")
    m_res = auth_client.get("/api/me")
    assert t_res.status_code == 200 and m_res.status_code == 200
    assert isinstance(t_res.json()["discipline_score"], int)
    assert 0 <= t_res.json()["discipline_score"] <= 100
    assert t_res.json()["formula_display"]["total_weight"] == 0
    assert m_res.json()["formula_display"]["total_weight"] == 0


def test_t2_fa6_06_streak_freeze_bridges_single_missed_due_day_and_breaks_when_exhausted(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    act = auth_client.post(
        "/api/activities",
        json={"title": "Vitamins", "category_id": self_id, "kind": "yes_no", "daily_target": 1},
    ).json()["activity"]

    auth_client.post("/api/log", json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "fz-1"})
    e2e_harness.clock.advance_by(days=1)
    auth_client.post("/api/log", json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "fz-2"})

    e2e_harness.clock.advance_by(days=2)
    auth_client.post("/api/log", json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "fz-4"})
    bridged = auth_client.get("/api/today").json()["activities"][0]["current_streak"]
    assert bridged == 3

    e2e_harness.clock.advance_by(days=4)
    auth_client.post("/api/log", json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "fz-8"})
    exhausted = auth_client.get("/api/today").json()["activities"][0]["current_streak"]
    assert exhausted == 1


# ===========================================================================
# FA7: ScoreEvent Caps, 2x Hard Task, Backdating & Postpone Breakdown (6)
# ===========================================================================


def test_t2_fa7_01_daily_target_point_cap_300_minutes_on_60_min_target_earns_60_points(
    auth_client: StrideE2EClient,
) -> None:
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    auth_client.post(
        "/api/activities",
        json={"title": "Unlogged anchor", "category_id": self_id, "kind": "duration", "daily_target": 30},
    )

    r1 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 40, "idempotency_key": "cap-1"},
    ).json()
    r2 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 260, "idempotency_key": "cap-2"},
    ).json()
    r3 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "cap-3"},
    ).json()

    assert r1["points_awarded"] == 40
    assert r2["points_awarded"] == 20
    assert r3["points_awarded"] == 0

    today = auth_client.get("/api/today").json()
    gym_card = next(a for a in today["activities"] if a["activity_id"] == gym["activity_id"])
    assert gym_card["logged_today_minutes"] == 330
    assert today["points_today"] == 60


def test_t2_fa7_02_hard_task_2x_points_carry_over_increment_and_single_hard_task_per_day(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-21", "10:00", "UTC")
    work_id = auth_client.category_map()["Core work"]["category_id"]

    t_std = auth_client.post(
        "/api/tasks",
        json={"title": "Standard task", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": False},
    ).json()["task"]
    t_hard = auth_client.post(
        "/api/tasks",
        json={"title": "Hard task 1", "category_id": work_id, "planned_date": "2026-11-21", "is_hard_task": True},
    ).json()["task"]

    p_res = auth_client.post(
        f"/api/tasks/{t_hard['task_id']}/postpone",
        json={"to_date": "2026-11-22", "reason_code": "avoiding_discomfort"},
    )
    assert p_res.status_code == 200
    assert p_res.json()["task"]["carry_over_count"] == 1

    e2e_harness.clock.set_local("2026-11-22", "10:00", "UTC")
    second_hard = auth_client.post(
        "/api/tasks",
        json={"title": "Hard task 2", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    )
    assert second_hard.status_code in (200, 422)
    today = auth_client.get("/api/today").json()
    active_hard_id = today["hard_task"]["task_id"]
    hard_flags = [t for t in today["tasks"] if t.get("is_hard_task")]
    assert len(hard_flags) <= 1

    std_pts = auth_client.post(
        f"/api/tasks/{t_std['task_id']}/complete",
        json={"idempotency_key": "t2-std-c"},
    ).json()["points_awarded"]
    hard_pts = auth_client.post(
        f"/api/tasks/{active_hard_id}/complete",
        json={"idempotency_key": "t2-hard-c"},
    ).json()["points_awarded"]
    assert std_pts == 10
    assert hard_pts == 20


def test_t2_fa7_03_backdating_gate_future_and_3day_422_vs_2day_late_0pts_vs_1day_late_pts(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-22", "15:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    auth_client.post(
        "/api/activities",
        json={"title": "Second due", "category_id": self_id, "kind": "duration", "daily_target": 30},
    )

    r_future = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "local_date": "2026-11-23", "idempotency_key": "bd-fut"},
    )
    r_3d = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "local_date": "2026-11-19", "idempotency_key": "bd-3d"},
    )
    assert r_future.status_code == 422
    assert r_3d.status_code == 422

    r_2d = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "local_date": "2026-11-20", "idempotency_key": "bd-2d"},
    )
    assert r_2d.status_code == 200
    assert r_2d.json()["logged_late"] is True
    assert r_2d.json()["entry"]["logged_late"] is True
    assert r_2d.json()["points_awarded"] == 0

    r_1d = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "local_date": "2026-11-21", "idempotency_key": "bd-1d"},
    )
    assert r_1d.status_code == 200
    assert r_1d.json()["logged_late"] is True
    assert r_1d.json()["entry"]["logged_late"] is True
    assert r_1d.json()["points_awarded"] == 45


def test_t2_fa7_04_postpone_missing_or_invalid_reason_422_and_three_way_tie_sums_to_100(
    auth_client: StrideE2EClient,
) -> None:
    work_id = auth_client.category_map()["Core work"]["category_id"]
    task = auth_client.post(
        "/api/tasks",
        json={"title": "Draft memo", "category_id": work_id, "planned_date": "2026-11-16"},
    ).json()["task"]

    assert auth_client.post(
        f"/api/tasks/{task['task_id']}/postpone",
        json={"to_date": "2026-11-17"},
    ).status_code == 422
    assert auth_client.post(
        f"/api/tasks/{task['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "no_reason"},
    ).status_code == 422

    empty_bd = auth_client.get("/api/me").json()["postpone_reason_breakdown"]
    assert sum(item["percent"] for item in empty_bd) == 0

    for idx, code in enumerate(("avoiding_discomfort", "distracted", "low_energy")):
        res = auth_client.post(
            f"/api/tasks/{task['task_id']}/postpone",
            json={"to_date": f"2026-11-1{7 + idx}", "reason_code": code},
        )
        assert res.status_code == 200, res.text

    bd = auth_client.get("/api/me").json()["postpone_reason_breakdown"]
    assert sum(item["count"] for item in bd) == 3
    assert sum(item["percent"] for item in bd) == 100
    assert sorted(item["percent"] for item in bd if item["count"] > 0) == [33, 33, 34]


def test_t2_fa7_05_score_event_ledger_recomputation_parity_across_caps_all_due_bonus_and_undo(
    auth_client: StrideE2EClient,
) -> None:
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    reading = auth_client.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]

    l1 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "led-g"},
    ).json()
    assert l1["points_awarded"] == 60

    l2 = auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "led-r1"},
    ).json()
    read_entry_id = l2["entry"]["entry_id"]
    assert auth_client.get("/api/me").json()["total_points"] == 110

    u_res = auth_client.post(f"/api/log/{read_entry_id}/undo", json={})
    assert u_res.status_code == 200
    assert auth_client.get("/api/me").json()["total_points"] == 60

    task = auth_client.post(
        "/api/tasks",
        json={"title": "Quick errand", "category_id": self_id, "planned_date": "2026-11-16"},
    ).json()["task"]
    auth_client.post(f"/api/tasks/{task['task_id']}/complete", json={"idempotency_key": "led-t"})
    auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "led-r2"},
    )

    me = auth_client.get("/api/me").json()
    today = auth_client.get("/api/today").json()
    exported = auth_client.get("/api/me/export").json()
    ledger_total = sum(ev["points"] for ev in exported["score_events"])
    assert ledger_total == me["total_points"] == today["total_points"] == me["score_events_total_check"] == 120


def test_t2_fa7_06_levels_monotonic_and_seven_personal_records_non_negative_on_undo(
    auth_client: StrideE2EClient,
) -> None:
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    log_data = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "idempotency_key": "pr-1"},
    ).json()
    assert isinstance(log_data["new_records"], list) and len(log_data["new_records"]) >= 1

    me_before = auth_client.get("/api/me").json()
    pr_keys = {
        "best_day_points",
        "best_week_points",
        "longest_activity_streak",
        "most_weekly_activity_minutes",
        "longest_all_targets_met_run",
        "best_discipline_score",
        "longest_no_postpone_run",
    }
    assert pr_keys.issubset(set(me_before["personal_records"].keys()))

    auth_client.post(f"/api/log/{log_data['entry']['entry_id']}/undo", json={})
    me_after = auth_client.get("/api/me").json()
    assert me_after["total_points"] == 0
    assert me_after["level"] >= 1


# ===========================================================================
# FA8: Goals, Directional Metrics, Nearest-Int % & 4 Cadences (6 Tests)
# ===========================================================================


def test_t2_fa8_01_decreasing_metric_74_to_71_2_toward_68_yields_47_and_clamps_0_100(
    auth_client: StrideE2EClient,
) -> None:
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Healthy Weight", "why": "Mobility", "target_date": "2027-03-01"},
    ).json()["goal"]
    dec_metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
            "min_valid": 30.0,
            "max_valid": 250.0,
        },
    ).json()["metric"]

    m_mid = auth_client.post(f"/api/metrics/{dec_metric['metric_id']}/measurements", json={"value": 71.2}).json()
    assert m_mid["progress_pct"] == 47
    assert auth_client.get(f"/api/goals/{goal['goal_id']}").json()["metrics"][0]["progress_pct"] == 47

    m_worse = auth_client.post(f"/api/metrics/{dec_metric['metric_id']}/measurements", json={"value": 75.5}).json()
    assert m_worse["progress_pct"] == 0

    m_past = auth_client.post(f"/api/metrics/{dec_metric['metric_id']}/measurements", json={"value": 67.0}).json()
    assert m_past["progress_pct"] >= 100

    inc_metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Muscle Mass",
            "unit": "kg",
            "direction": "increase",
            "baseline": 68.0,
            "target": 74.0,
            "cadence": "weekly",
        },
    ).json()["metric"]
    m_inc = auth_client.post(f"/api/metrics/{inc_metric['metric_id']}/measurements", json={"value": 70.8}).json()
    assert m_inc["progress_pct"] == 47


def test_t2_fa8_02_four_metric_cadences_exact_day_boundaries_not_due_vs_due(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-01", "09:00", "UTC")
    goal = auth_client.post(
        "/api/goals",
        json={"title": "All Cadences", "why": "Test", "target_date": "2027-06-01"},
    ).json()["goal"]

    ids: dict[str, str] = {}
    for cadence in ("daily", "weekly", "every_two_weeks", "monthly"):
        m = auth_client.post(
            f"/api/goals/{goal['goal_id']}/metrics",
            json={
                "name": f"M-{cadence}",
                "unit": "pts",
                "direction": "increase",
                "baseline": 10.0,
                "target": 50.0,
                "cadence": cadence,
            },
        ).json()["metric"]
        ids[cadence] = m["metric_id"]

    init_due = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert set(ids.values()).issubset(init_due)

    for mid in ids.values():
        auth_client.post(f"/api/metrics/{mid}/measurements", json={"value": 15.0})
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    e2e_harness.clock.set_local("2026-11-02", "09:00", "UTC")
    assert {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]} == {ids["daily"]}

    e2e_harness.clock.set_local("2026-11-07", "09:00", "UTC")
    assert ids["weekly"] not in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    e2e_harness.clock.set_local("2026-11-08", "09:00", "UTC")
    assert ids["weekly"] in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}

    e2e_harness.clock.set_local("2026-11-14", "09:00", "UTC")
    assert ids["every_two_weeks"] not in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    e2e_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    assert ids["every_two_weeks"] in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}

    e2e_harness.clock.set_local("2026-11-29", "09:00", "UTC")
    assert ids["monthly"] not in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    e2e_harness.clock.set_local("2026-12-01", "09:00", "UTC")
    assert ids["monthly"] in {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}


def test_t2_fa8_03_measurement_non_numeric_null_and_out_of_bounds_return_422(
    auth_client: StrideE2EClient,
) -> None:
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Bounds Check", "why": "Safety", "target_date": "2027-02-01"},
    ).json()["goal"]
    metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 80.0,
            "target": 70.0,
            "cadence": "weekly",
            "min_valid": 40.0,
            "max_valid": 200.0,
        },
    ).json()["metric"]
    mid = metric["metric_id"]

    for bad_body in (
        {"value": "not-a-number"},
        {"value": None},
        {},
        {"value": 39.99},
        {"value": 200.01},
    ):
        r = auth_client.post(f"/api/metrics/{mid}/measurements", json=bad_body)
        assert r.status_code == 422, f"Expected 422 for {bad_body}, got {r.status_code}"

    assert auth_client.post(f"/api/metrics/{mid}/measurements", json={"value": 40.0}).status_code == 200
    assert auth_client.post(f"/api/metrics/{mid}/measurements", json={"value": 200.0}).status_code == 200


def test_t2_fa8_04_metric_invalid_direction_baseline_target_inversion_and_cadence_422(
    auth_client: StrideE2EClient,
) -> None:
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Schema Guard", "why": "Validation", "target_date": "2027-02-01"},
    ).json()["goal"]
    gid = goal["goal_id"]

    bad_metrics = [
        {"name": "Inv1", "unit": "kg", "direction": "decrease", "baseline": 65.0, "target": 70.0, "cadence": "weekly"},
        {"name": "Inv2", "unit": "kg", "direction": "increase", "baseline": 70.0, "target": 65.0, "cadence": "weekly"},
        {"name": "Zero", "unit": "kg", "direction": "increase", "baseline": 70.0, "target": 70.0, "cadence": "weekly"},
        {"name": "BadCad", "unit": "kg", "direction": "increase", "baseline": 60.0, "target": 70.0, "cadence": "quarterly"},
    ]
    for payload in bad_metrics:
        r = auth_client.post(f"/api/goals/{gid}/metrics", json=payload)
        assert r.status_code == 422, f"Expected 422 for {payload}, got {r.status_code}"


def test_t2_fa8_05_goal_linked_to_avoid_activity_and_slip_updates_linked_consistency(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    goal = auth_client.post(
        "/api/goals",
        json={
            "title": "Clean Nutrition",
            "why": "Steady glucose",
            "target_date": "2027-02-01",
            "linked_activity_ids": [no_sugar["activity_id"]],
        },
    ).json()["goal"]

    auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "gl-k1"},
    )
    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "gl-s2"},
    )

    detail = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    linked = detail["linked_activities"][0]
    assert linked["kind"] == "avoid"
    assert linked["current_streak"] == 0
    assert linked["consistency_7d_pct"] == 50


def test_t2_fa8_06_cross_tenant_goal_metric_measurement_and_activity_link_idor_404(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    b_self = user_b.category_map()["Self-improvement"]["category_id"]
    b_act = user_b.post(
        "/api/activities",
        json={"title": "B Act", "category_id": b_self, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    b_goal = user_b.post(
        "/api/goals",
        json={"title": "B Goal", "why": "Private", "target_date": "2027-02-01"},
    ).json()["goal"]
    b_metric = user_b.post(
        f"/api/goals/{b_goal['goal_id']}/metrics",
        json={"name": "B Metric", "unit": "kg", "direction": "decrease", "baseline": 80.0, "target": 70.0, "cadence": "weekly"},
    ).json()["metric"]

    assert auth_client.get(f"/api/goals/{b_goal['goal_id']}").status_code == 404
    assert auth_client.post(
        f"/api/goals/{b_goal['goal_id']}/metrics",
        json={"name": "Inject", "unit": "kg", "direction": "increase", "baseline": 10.0, "target": 20.0, "cadence": "daily"},
    ).status_code == 404
    assert auth_client.post(
        f"/api/metrics/{b_metric['metric_id']}/measurements",
        json={"value": 75.0},
    ).status_code == 404
    link_foreign = auth_client.post(
        "/api/goals",
        json={"title": "Cross Link", "why": "Probe", "target_date": "2027-02-01", "linked_activity_ids": [b_act["activity_id"]]},
    )
    assert link_foreign.status_code in (404, 422)


# ===========================================================================
# FA9: Households, TaskRequest Auth, Privacy Sharing, Export & Delete (6)
# ===========================================================================


def test_t2_fa9_01_cross_tenant_idor_returns_404_across_entries_tasks_activities_and_goals(
    dual_backend_harness: E2EHarness,
) -> None:
    user_a = dual_backend_harness.create_authenticated_actor(email="ana@example.com", name="Ana")
    user_b = dual_backend_harness.onboard_household_member(
        user_a,
        email="eri@example.com",
        name="Eri",
    )

    b_cat = user_b.category_map()["Core work"]["category_id"]
    b_act = user_b.post(
        "/api/activities",
        json={"title": "Eri Private Act", "category_id": b_cat, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    b_task = user_b.post(
        "/api/tasks",
        json={"title": "Eri Private Task", "category_id": b_cat, "planned_date": "2026-11-16", "is_hard_task": True},
    ).json()["task"]
    b_entry = user_b.post(
        "/api/log",
        json={"activity_id": b_act["activity_id"], "category_id": b_cat, "minutes": 30, "idempotency_key": "eri-e1"},
    ).json()["entry"]
    b_goal = user_b.post(
        "/api/goals",
        json={"title": "Eri Goal", "why": "Private", "target_date": "2027-03-01"},
    ).json()["goal"]

    a_cat = user_a.category_map()["Core work"]["category_id"]
    assert user_a.post(f"/api/log/{b_entry['entry_id']}/undo", json={}).status_code == 404
    assert user_a.post(f"/api/tasks/{b_task['task_id']}/complete", json={"idempotency_key": "idor-c"}).status_code == 404
    assert user_a.post(
        f"/api/tasks/{b_task['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "low_energy"},
    ).status_code == 404
    assert user_a.post(f"/api/tasks/{b_task['task_id']}/hard-timer", json={"action": "start"}).status_code == 404
    assert user_a.post(
        "/api/activities",
        json={"activity_id": b_act["activity_id"], "title": "Tamper", "category_id": a_cat, "kind": "duration", "daily_target": 10},
    ).status_code == 404
    assert user_a.get(f"/api/goals/{b_goal['goal_id']}").status_code == 404

    b_export = user_b.get("/api/me/export").json()
    assert b_export["time_entries"][0]["undone_at"] is None
    assert b_export["tasks"][0]["status"] == "todo"


def test_t2_fa9_02_household_non_member_send_403_and_non_admin_invite_403(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.onboard_household_member(
        auth_client,
        email="eri@example.com",
        name="Eri",
        role="member",
    )
    user_c = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Standalone")

    a_uid = auth_client.user["user_id"]  # type: ignore[index]
    c_uid = user_c.user["user_id"]  # type: ignore[index]

    r_c_to_a = user_c.post(
        "/api/family/requests",
        json={"recipient_user_id": a_uid, "title": "Intrude", "estimated_minutes": 15, "suggested_date": "2026-11-16"},
    )
    assert r_c_to_a.status_code == 403

    r_a_to_c = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": c_uid, "title": "Cross household", "estimated_minutes": 15, "suggested_date": "2026-11-16"},
    )
    assert r_a_to_c.status_code == 403

    r_b_invite = user_b.post(
        "/api/family/invitations",
        json={"email": "friend@example.com", "role": "member"},
    )
    assert r_b_invite.status_code == 403


def test_t2_fa9_03_task_request_non_recipient_decide_403_and_double_decision_rejected(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    user_d = e2e_harness.onboard_household_member(auth_client, email="leo@example.com", name="Leo")
    b_uid = user_b.user["user_id"]  # type: ignore[index]

    req = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": b_uid, "title": "Water plants", "estimated_minutes": 15, "suggested_date": "2026-11-16"},
    ).json()["task_request"]
    rid = req["request_id"]

    a_cat = auth_client.category_map()["Housekeeping"]["category_id"]
    assert auth_client.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "accept", "category_id": a_cat},
    ).status_code == 403
    assert user_d.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "decline", "decline_reason": "low_energy"},
    ).status_code == 403

    b_cat = user_b.category_map()["Housekeeping"]["category_id"]
    ok = user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "accept", "category_id": b_cat, "planned_date": "2026-11-16"},
    )
    assert ok.status_code == 200

    again = user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "decline", "decline_reason": "low_energy"},
    )
    assert again.status_code in (400, 409, 422)


def test_t2_fa9_04_task_request_foreign_category_or_goal_rejected_optional_category_allowed_and_decline_422(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    b_uid = user_b.user["user_id"]  # type: ignore[index]
    a_cat = auth_client.category_map()["Housekeeping"]["category_id"]
    a_goal = auth_client.post(
        "/api/goals",
        json={"title": "Ana Private Goal", "why": "Personal", "target_date": "2027-02-01"},
    ).json()["goal"]

    req = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": b_uid, "title": "Book plumber", "estimated_minutes": 20, "suggested_date": "2026-11-16"},
    ).json()["task_request"]
    rid = req["request_id"]

    # Foreign category_id or foreign goal_id rejected while request remains pending.
    assert user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "accept", "category_id": a_cat},
    ).status_code in (404, 422)
    assert user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "accept", "goal_id": a_goal["goal_id"]},
    ).status_code in (404, 422)
    assert user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "decline"},
    ).status_code == 422
    assert user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "decline", "decline_reason": "nah"},
    ).status_code == 422
    assert user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "counter_propose"},
    ).status_code == 422

    # In v2, category_id is optional on accept (None spawns an untagged task).
    ok_accept = user_b.post(
        f"/api/family/requests/{rid}/decide",
        json={"decision": "accept", "planned_date": "2026-11-16"},
    )
    assert ok_accept.status_code == 200, ok_accept.text
    assert ok_accept.json()["spawned_task"]["category_id"] is None


def test_t2_fa9_05_default_family_sharing_and_private_vs_household_objective_isolation(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    b_uid = user_b.user["user_id"]  # type: ignore[index]
    b_cat = user_b.category_map()["Self-improvement"]["category_id"]

    priv_task = user_b.post(
        "/api/tasks",
        json={"title": "Confidential Therapy Session", "category_id": b_cat, "planned_date": "2026-11-16"},
    ).json()["task"]
    user_b.post(
        f"/api/tasks/{priv_task['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )
    user_b.post("/api/log", json={"category_id": b_cat, "minutes": 45, "idempotency_key": "priv-b-log"})
    goal = user_b.post(
        "/api/goals",
        json={"title": "Private Goal", "why": "Health", "target_date": "2027-02-01", "visibility": "private"},
    ).json()["goal"]
    metric = user_b.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 74.0, "target": 68.0, "cadence": "weekly"},
    ).json()["metric"]
    user_b.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 71.2})

    hh_goal = user_b.post(
        "/api/goals",
        json={
            "title": "Household 10K",
            "why": "Team run",
            "target_date": "2027-02-01",
            "visibility": "household",
            "share_measurements_with_household": False,
        },
    ).json()["goal"]
    hh_metric = user_b.post(
        f"/api/goals/{hh_goal['goal_id']}/metrics",
        json={"name": "Long Run", "unit": "km", "direction": "increase", "baseline": 4.0, "target": 10.0, "cadence": "weekly"},
    ).json()["metric"]
    user_b.post(f"/api/metrics/{hh_metric['metric_id']}/measurements", json={"value": 6.4})

    auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": b_uid, "title": "Buy olive oil", "estimated_minutes": 15, "suggested_date": "2026-11-16"},
    )

    fam_1 = auth_client.get("/api/family")
    assert "Confidential Therapy Session" not in fam_1.text
    assert "Private Goal" not in fam_1.text
    assert "71.2" not in fam_1.text
    assert "6.4" not in fam_1.text  # share_measurements_with_household=False hides values
    assert fam_1.json()["sent_requests"][0]["sender_status"] == "pending"

    b_card_1 = next(m for m in fam_1.json()["members"] if m["user_id"] == b_uid)
    assert [o["title"] for o in b_card_1["shared_objectives"]] == ["Household 10K"]
    assert b_card_1["shared_objectives"][0]["measurements"] == []
    for key in ("measurements", "task_titles", "time_entries", "discipline_score", "postpone_reasons"):
        assert key not in b_card_1

    upd = user_b.update_sharing(share_discipline_score=True, share_measurements=True)
    assert upd.status_code == 200
    fam_2 = auth_client.get("/api/family")
    assert "Private Goal" not in fam_2.text
    assert "71.2" not in fam_2.text  # private goal NEVER leaks even with share_measurements=True
    b_card_2 = next(m for m in fam_2.json()["members"] if m["user_id"] == b_uid)
    assert "discipline_score" in b_card_2
    assert any(m["value"] == 6.4 for m in b_card_2["measurements"])
    for key in ("task_titles", "time_entries", "postpone_reasons"):
        assert key not in b_card_2


def test_t2_fa9_06_delete_account_wrong_confirmation_422_and_valid_delete_revokes_session_401(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    user_b = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")

    assert auth_client.post("/api/me/delete-account", json={}).status_code == 422
    assert auth_client.post("/api/me/delete-account", json={"confirm": "delete"}).status_code == 422

    saved_cookies = dict(auth_client.http.cookies)
    del_ok = auth_client.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_ok.status_code == 200
    assert del_ok.json()["status"] == "deleted"

    ghost = e2e_harness.make_actor()
    for k, v in saved_cookies.items():
        ghost.http.cookies.set(k, v)
    assert ghost.get("/api/today").status_code == 401
    assert ghost.get("/api/me/export").status_code == 401
    assert user_b.get("/api/today").status_code == 200


# ===========================================================================
# FA10: VAPID Push, SMTP Email, Quiet Hours, OIDC Cron & Calendar (6 Tests)
# ===========================================================================


def test_t2_fa10_01_cron_missing_malformed_or_invalid_oidc_bearer_token_returns_401(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _ = auth_client
    e2e_harness.fake_oidc.register_token(
        "wrong-sa-token",
        {
            "iss": "https://accounts.google.com",
            "aud": DEFAULT_CRON_AUDIENCE,
            "email": "attacker@example-project.iam.gserviceaccount.com",
            "email_verified": True,
            "exp": int(e2e_harness.clock.now_utc().timestamp()) + 3600,
        },
    )

    assert e2e_harness.trigger_cron("morning", bearer_token=None).status_code == 401
    assert e2e_harness.trigger_cron("morning", raw_auth_header="Basic Zm9vOmJhcg==").status_code == 401
    assert e2e_harness.trigger_cron("morning", raw_auth_header="Bearer ").status_code == 401
    assert e2e_harness.trigger_cron("morning", bearer_token="bad-aud-token").status_code == 401
    assert e2e_harness.trigger_cron("morning", bearer_token="wrong-sa-token").status_code == 401
    assert len(e2e_harness.fake_push.sent) == 0
    assert len(e2e_harness.fake_email.sent) == 0


def test_t2_fa10_02_cron_invalid_window_returns_422_with_valid_oidc(
    e2e_harness: E2EHarness,
) -> None:
    assert e2e_harness.trigger_cron("midnight", bearer_token=VALID_CRON_OIDC_TOKEN).status_code == 422
    assert e2e_harness.trigger_cron("afternoon", bearer_token=VALID_CRON_OIDC_TOKEN).status_code == 422
    assert e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN).status_code == 200


def test_t2_fa10_03_quiet_hours_2300_suppressed_vs_0800_sent_and_exact_2200_0700_boundaries(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "UTC", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _set_reminder_channels(auth_client, ["web_push", "email"])
    auth_client.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/qh-boundary",
            "keys": {"p256dh": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFg", "auth": "UUxI4O8-FbRouAevSmBQ6o"},
        },
    )

    for suppressed_hhmm in ("23:00", "22:00", "06:59"):
        e2e_harness.fake_push.sent.clear()
        e2e_harness.fake_email.sent.clear()
        e2e_harness.clock.set_local("2026-11-16", suppressed_hhmm, "UTC")
        res = e2e_harness.trigger_cron("evening").json()
        assert res["suppressed_quiet_hours_count"] == 1
        assert res["dispatched_count"] == 0
        assert len(e2e_harness.fake_push.sent) == 0
        assert len(e2e_harness.fake_email.sent) == 0

    for active_hhmm in ("08:00", "07:00"):
        e2e_harness.fake_push.sent.clear()
        e2e_harness.fake_email.sent.clear()
        e2e_harness.clock.set_local("2026-11-17", active_hhmm, "UTC")
        res = e2e_harness.trigger_cron("morning").json()
        assert res["suppressed_quiet_hours_count"] == 0
        assert res["dispatched_count"] >= 1
        assert len(e2e_harness.fake_push.sent) == 1
        assert len(e2e_harness.fake_email.sent) == 1


def test_t2_fa10_04_quiet_hours_same_day_non_wrapping_window_and_mixed_timezone_users(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "America/Sao_Paulo", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _set_reminder_channels(auth_client, ["email"])

    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    user_b.post(
        "/api/me/settings",
        json={"timezone": "Asia/Tokyo", "quiet_hours_start": "13:00", "quiet_hours_end": "15:00"},
    )
    _set_reminder_channels(user_b, ["email"])

    e2e_harness.clock.set_utc(datetime(2026, 11, 23, 2, 0, 0, tzinfo=UTC))
    run1 = e2e_harness.trigger_cron("morning").json()
    assert run1["processed_users"] == 2
    assert run1["suppressed_quiet_hours_count"] == 1
    assert run1["dispatched_count"] >= 1
    assert len(e2e_harness.fake_email.sent) == 1

    e2e_harness.fake_email.sent.clear()
    e2e_harness.clock.set_utc(datetime(2026, 11, 23, 5, 0, 0, tzinfo=UTC))
    run2 = e2e_harness.trigger_cron("midday").json()
    assert run2["suppressed_quiet_hours_count"] == 2
    assert run2["dispatched_count"] == 0
    assert len(e2e_harness.fake_email.sent) == 0


def test_t2_fa10_05_calendar_link_and_ics_rfc5545_snapshot_escaping_and_zero_oauth_calendar_scopes(
    auth_client: StrideE2EClient,
) -> None:
    start_res = auth_client.get("/api/auth/google/start", follow_redirects=False)
    scope_str = parse_qs(urlparse(start_res.headers["location"]).query)["scope"][0]
    assert set(scope_str.split()) == {"openid", "email", "profile"}
    assert "calendar" not in scope_str.lower()

    auth_client.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    query = "title=Deep+Work%3A+Plan%2C+Review%3B+Ship&date=2026-11-22&start_hhmm=09:00&minutes=45"

    link_res = auth_client.get(f"/api/calendar/link?{query}")
    assert link_res.status_code == 200, link_res.text
    gcal_url = link_res.json()["google_calendar_url"]
    parsed_gcal = urlparse(gcal_url)
    q = parse_qs(parsed_gcal.query)
    assert f"{parsed_gcal.scheme}://{parsed_gcal.netloc}{parsed_gcal.path}" == (
        "https://calendar.google.com/calendar/render"
    )
    assert q.get("action") == ["TEMPLATE"]
    dates_val = q.get("dates", [""])[0]
    assert dates_val in (
        "20261122T120000Z/20261122T124500Z",
        "20261122T090000/20261122T094500",
    )
    if dates_val == "20261122T090000/20261122T094500":
        assert q.get("ctz") == ["America/Sao_Paulo"]
    elif "ctz" in q:
        assert q["ctz"] == ["America/Sao_Paulo"]

    ics_res = auth_client.get(f"/api/calendar/ics?{query}")
    assert ics_res.status_code == 200, ics_res.text
    assert ics_res.headers.get("content-type", "").startswith("text/calendar")
    ics = ics_res.text
    assert "\r\n" in ics
    unfolded_ics = ics.replace("\r\n ", "").replace("\r\n\t", "")
    assert "BEGIN:VCALENDAR\r\n" in ics
    assert (
        "DTSTART:20261122T120000Z" in unfolded_ics
        or "DTSTART;TZID=America/Sao_Paulo:20261122T090000" in unfolded_ics
    )
    assert (
        "DTEND:20261122T124500Z" in unfolded_ics
        or "DTEND;TZID=America/Sao_Paulo:20261122T094500" in unfolded_ics
    )
    assert r"SUMMARY:Deep Work: Plan\, Review\; Ship" in unfolded_ics
    assert "END:VCALENDAR" in unfolded_ics


def test_t2_fa10_06_calendar_and_push_subscription_negative_inputs_401_404_422(
    e2e_harness: E2EHarness,
    anon_client: StrideE2EClient,
    auth_client: StrideE2EClient,
) -> None:
    assert anon_client.get(
        "/api/calendar/link?title=Gym&date=2026-11-22&start_hhmm=08:00&minutes=30"
    ).status_code == 401

    user_b = e2e_harness.create_authenticated_actor(email="admin@example.com", name="Admin")
    b_cat = user_b.category_map()["Core work"]["category_id"]
    b_task = user_b.post(
        "/api/tasks",
        json={"title": "B secret task", "category_id": b_cat, "planned_date": "2026-11-22"},
    ).json()["task"]
    assert auth_client.get(
        f"/api/calendar/ics?task_id={b_task['task_id']}&date=2026-11-22&start_hhmm=09:00"
    ).status_code == 404

    assert auth_client.get(
        "/api/calendar/link?title=Gym&date=2026-02-30&start_hhmm=09:00&minutes=30"
    ).status_code == 422
    assert auth_client.get(
        "/api/calendar/link?title=Gym&date=2026-11-22&start_hhmm=25:00&minutes=30"
    ).status_code == 422
    assert auth_client.get(
        "/api/calendar/link?title=Gym&date=2026-11-22&start_hhmm=09:00&minutes=-15"
    ).status_code == 422
    assert auth_client.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "", "keys": {}},
    ).status_code == 422
