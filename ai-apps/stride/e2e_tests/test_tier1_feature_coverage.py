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
"""Tier 1 opaque-box E2E feature coverage tests (58 tests across FA1..FA10)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .conftest import (
    REPO_ROOT,
    STRIDE_ROOT,
    VALID_CRON_OIDC_TOKEN,
    E2EHarness,
    NodeTestRunner,
    StrideE2EClient,
    expand_hex_color,
    parse_css_theme_tokens,
    srgb_relative_luminance,
    strip_js_comments,
    wcag_contrast_ratio,
)


class _HTMLStructureInspector(HTMLParser):
    """Lightweight stdlib HTML inspector for semantic headings, scripts, and inline attributes."""

    def __init__(self) -> None:
        super().__init__()
        self.h1_count = 0
        self.inline_scripts = 0
        self.inline_styles = 0
        self.inline_handlers: list[str] = []
        self._in_external_script = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "h1":
            self.h1_count += 1
        if "style" in attr_map:
            self.inline_styles += 1
        for k in attr_map:
            if k.startswith("on"):
                self.inline_handlers.append(k)
        if tag.lower() == "script":
            self._in_external_script = bool(attr_map.get("src", "").strip())

    def handle_data(self, data: str) -> None:
        if not self._in_external_script and data.strip():
            self.inline_scripts += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            self._in_external_script = True


def _assert_theme_token_contrast(tokens: dict[str, str], theme_label: str) -> None:
    def _pick(*names: str) -> str | None:
        for name in names:
            val = tokens.get(name)
            if val and expand_hex_color(val):
                return expand_hex_color(val)
        return None

    bg_canvas = _pick("--bg-canvas", "--surface-canvas", "--color-bg")
    bg_surface = _pick("--bg-surface", "--surface-card", "--color-surface")
    bg_subtle = _pick("--bg-subtle", "--surface-subtle", "--color-bg-subtle")
    text_primary = _pick("--text-primary", "--color-text", "--ink-primary")
    text_secondary = _pick("--text-secondary", "--text-muted", "--color-text-secondary")
    text_muted = _pick("--text-muted")
    accent_bg = _pick("--accent-ink", "--accent-primary", "--btn-primary-bg")
    accent_fg = _pick("--accent-ink-fg", "--accent-on-primary", "--btn-primary-fg")

    assert bg_canvas is not None, f"Missing canvas token in {theme_label}"
    assert bg_surface is not None, f"Missing surface token in {theme_label}"
    assert text_primary is not None, f"Missing primary text token in {theme_label}"
    assert text_secondary is not None, f"Missing secondary text token in {theme_label}"

    surfaces = [s for s in (bg_canvas, bg_surface, bg_subtle) if s is not None]
    for surface in surfaces:
        ratio_primary = wcag_contrast_ratio(text_primary, surface)
        assert ratio_primary >= 4.5, (
            f"{theme_label} primary text {text_primary} vs {surface} = {ratio_primary:.2f} (< 4.5)"
        )
        ratio_secondary = wcag_contrast_ratio(text_secondary, surface)
        assert ratio_secondary >= 4.5, (
            f"{theme_label} secondary text {text_secondary} vs {surface} = {ratio_secondary:.2f} (< 4.5)"
        )
        if text_muted is not None:
            ratio_muted = wcag_contrast_ratio(text_muted, surface)
            assert ratio_muted >= 4.5, (
                f"{theme_label} muted text {text_muted} vs {surface} = {ratio_muted:.2f} (< 4.5)"
            )

    if accent_bg and accent_fg:
        ratio_btn = wcag_contrast_ratio(accent_fg, accent_bg)
        assert ratio_btn >= 4.5, (
            f"{theme_label} accent fg {accent_fg} vs {accent_bg} = {ratio_btn:.2f} (< 4.5)"
        )


def _enable_reminder_channels(client: StrideE2EClient, channels: list[str]) -> None:
    res = client.post("/api/me/settings", json={"reminder_channels": channels})
    if res.status_code == 422 and "web_push" in channels:
        alt = ["push" if c == "web_push" else c for c in channels]
        res = client.post("/api/me/settings", json={"reminder_channels": alt})
    assert res.status_code == 200, res.text


# ===========================================================================
# FA1: Visual Design, PWA Shell, Offline Outbox, Safe DOM & Repo Deliverables (7)
# ===========================================================================


def test_t1_fa01_calm_daylight_tokens_and_wcag_contrast() -> None:
    tokens_path = STRIDE_ROOT / "static" / "css" / "tokens.css"
    assert tokens_path.is_file(), f"Missing tokens.css at {tokens_path}"
    tokens_text = tokens_path.read_text(encoding="utf-8")
    light_tokens, dark_tokens = parse_css_theme_tokens(tokens_text)

    assert light_tokens, "Expected non-empty light theme custom properties"
    assert dark_tokens, "Expected non-empty dark theme custom properties"

    light_canvas = expand_hex_color(
        light_tokens.get("--bg-canvas") or light_tokens.get("--color-bg", "")
    )
    dark_canvas = expand_hex_color(
        dark_tokens.get("--bg-canvas") or dark_tokens.get("--color-bg", "")
    )
    assert light_canvas is not None and srgb_relative_luminance(light_canvas) > 0.80
    assert dark_canvas is not None and srgb_relative_luminance(dark_canvas) < 0.10

    cat_colors = {
        expand_hex_color(v)
        for k, v in light_tokens.items()
        if "cat" in k and not k.endswith("-text") and expand_hex_color(v)
    }
    assert len(cat_colors) >= 4, f"Expected >= 4 distinct category tokens, got {cat_colors}"

    _assert_theme_token_contrast(light_tokens, "light")
    _assert_theme_token_contrast(dark_tokens, "dark")

    all_css = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted((STRIDE_ROOT / "static" / "css").glob("*.css"))
    )
    assert "tabular-nums" in all_css, "Expected tabular-nums numeric alignment in CSS"


def test_t1_fa01_five_tab_responsive_shell_and_non_overlapping_plus_sheet(
    anon_client: StrideE2EClient,
) -> None:
    static_dir = STRIDE_ROOT / "static"
    assert sorted(p.name for p in static_dir.glob("*.html")) == ["index.html"]

    res = anon_client.get("/")
    assert res.status_code == 200, res.text
    assert "text/html" in res.headers.get("content-type", "")
    html = res.text

    inspector = _HTMLStructureInspector()
    inspector.feed(html)
    assert inspector.h1_count == 1
    assert inspector.inline_scripts == 0
    assert inspector.inline_styles == 0
    assert not inspector.inline_handlers

    for tab_name in ("Today", "Objectives", "Check-ins", "Family", "Me"):
        assert tab_name in html, f"Expected {tab_name!r} tab in index.html"
    assert 'id="open-log-sheet-btn"' in html and ">+<" in html

    unknown_html = anon_client.get("/unknown-shell.html")
    assert unknown_html.status_code == 404

    css_dir = STRIDE_ROOT / "static" / "css"
    css_bundle = "\n".join(p.read_text(encoding="utf-8") for p in sorted(css_dir.glob("*.css")))
    assert "44px" in css_bundle, "Expected >= 44px tap target sizing in CSS"
    assert re.search(
        r"overflow-x\s*:\s*(?:hidden|clip)",
        css_bundle,
    ), "Expected horizontal overflow prevention (overflow-x: hidden|clip) in CSS"
    assert "minmax(0, 1fr)" in css_bundle and "375px" in css_bundle
    for bp in ("390px", "768px", "1200px"):
        assert re.search(rf"@media[^{{]*{bp}", css_bundle), f"Expected responsive @media rule for {bp}"
    assert (
        "safe-area-inset-bottom" in css_bundle or "padding-bottom" in css_bundle
    ), "Expected bottom clearance or safe-area docking so '+' never overlaps card content"


def test_t1_fa01_copy_tones_and_celebration_motion_sound_preferences(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    node_test_runner.run_all()

    celebrate_js = STRIDE_ROOT / "static" / "js" / "ui" / "celebrate.js"
    assert celebrate_js.is_file(), f"Missing celebrate.js at {celebrate_js}"
    celebrate_src = strip_js_comments(celebrate_js.read_text(encoding="utf-8"))
    assert "prefers-reduced-motion" in celebrate_src
    assert "vibrate(" not in celebrate_src, "navigator.vibrate must not be called"

    cats = auth_client.category_map()
    self_cat = cats["Self-improvement"]["category_id"]
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    plan_res = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Build Gym Rhythm",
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
                    "category_id": self_cat,
                    "kind": "duration",
                    "daily_target": 60,
                    "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                    "quick_increments": [15, 30, 60],
                }
            ],
        },
    )
    assert plan_res.status_code == 200, plan_res.text
    goal_id = plan_res.json()["goal"]["goal_id"]

    # Advance 2 days with zero logs so objective diagnostic emits an execution_gap verdict.
    e2e_harness.clock.set_local("2026-11-18", "14:30", "UTC")
    messages: list[str] = []
    numeric_signatures: list[list[str]] = []
    for tone in ("supportive", "balanced", "direct"):
        set_res = auth_client.post(
            "/api/me/settings",
            json={"timezone": "UTC", "tone": tone, "sound_enabled": False, "motion_enabled": False},
        )
        assert set_res.status_code == 200, set_res.text
        today = auth_client.get("/api/today").json()
        assert today["user"]["tone"] == tone
        assert today["user"]["sound_enabled"] is False
        assert today["user"]["motion_enabled"] is False
        assert "pace" not in today
        assert today["execution_reality"]["planned_actions"] >= 1

        detail = auth_client.get(f"/api/goals/{goal_id}").json()
        summary_msg = detail["diagnostic"]["summary"]
        messages.append(summary_msg)
        numeric_signatures.append(re.findall(r"\d+", summary_msg))

    assert numeric_signatures[0] == numeric_signatures[1] == numeric_signatures[2]
    assert len(set(messages)) == 3, f"Expected distinct prose across 3 tones, got {messages}"


def test_t1_fa01_pwa_manifest_network_first_sw_and_outbox_fifo_replay(
    anon_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    man_res = anon_client.get("/manifest.webmanifest")
    assert man_res.status_code == 200, man_res.text
    manifest = json.loads(man_res.text)
    assert manifest.get("display") == "standalone"
    assert manifest.get("short_name") == "Stride"
    assert "Stride" in str(manifest.get("name", ""))
    icon_sizes = {icon.get("sizes") for icon in manifest.get("icons", [])}
    assert "192x192" in icon_sizes and "512x512" in icon_sizes

    icons_dir = STRIDE_ROOT / "static" / "icons"
    for fname in ("icon-192.png", "icon-512.png", "apple-touch-icon.png"):
        icon_file = icons_dir / fname
        assert icon_file.is_file() and icon_file.stat().st_size > 64, f"Missing PNG icon {icon_file}"

    sw_res = anon_client.get("/sw.js")
    assert sw_res.status_code == 200, sw_res.text
    sw_text = sw_res.text
    assert "/api/" in sw_text
    assert "push" in sw_text and "notificationclick" in sw_text
    assert "fetch" in sw_text and "caches" in sw_text

    node_test_runner.run_matching("outbox")


def test_t1_fa01_safe_dom_construction_and_zero_banned_frontend_apis() -> None:
    static_dir = STRIDE_ROOT / "static"
    assert static_dir.is_dir(), f"Missing static directory {static_dir}"

    js_files = [
        p
        for p in sorted(static_dir.rglob("*"))
        if p.suffix in (".js", ".mjs") and "tests" not in p.parts
    ]
    html_files = sorted(static_dir.rglob("*.html"))
    assert js_files, "Expected frontend ES-module .js files under static/"
    assert [p.name for p in html_files] == ["index.html"], (
        "Expected index.html as the sole HTML shell under static/"
    )

    combined_js = ""
    for js_file in js_files:
        raw_js = js_file.read_text(encoding="utf-8")
        stripped = strip_js_comments(raw_js)
        combined_js += "\n" + stripped
        for candidate in (raw_js, stripped):
            assert not re.search(
                r"""(?:\.\s*(?:innerHTML|outerHTML)\b|\[\s*['"`](?:innerHTML|outerHTML)['"`]\s*\])""",
                candidate,
            ), f"Forbidden innerHTML/outerHTML sink in {js_file}"
            assert not re.search(
                r"""(?:\.\s*style\s*\.|\[\s*['"`]style['"`]\s*\]|\.\s*cssText\b|setAttribute\s*\(\s*['"`]style['"`])""",
                candidate,
            ), f"Forbidden inline style mutation in {js_file}"
        for forbidden in ("insertAdjacentHTML", "document.write"):
            assert forbidden not in stripped, f"Forbidden DOM sink {forbidden} in {js_file}"
        assert not re.search(
            r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(",
            stripped,
        ), f"Forbidden native dialog in {js_file}"
        assert not re.search(
            r"(?:localStorage|sessionStorage)\s*\.\s*(?:setItem|getItem)\s*\(\s*['\"][^'\"]*(?:token|session|csrf|auth)",
            stripped,
            re.IGNORECASE,
        ), f"Forbidden token access in Web Storage inside {js_file}"

    assert "createElement(" in combined_js, "Expected safe document.createElement usage"
    assert "createElementNS(" in combined_js, "Expected safe SVG document.createElementNS usage"

    for html_file in html_files:
        inspector = _HTMLStructureInspector()
        inspector.feed(html_file.read_text(encoding="utf-8"))
        assert inspector.inline_scripts == 0, f"Inline <script> found in {html_file}"
        assert inspector.inline_styles == 0, f"Inline style= found in {html_file}"
        assert not inspector.inline_handlers, f"Inline handler found in {html_file}"


def test_t1_fa01_repo_hygiene_apache_headers_docs_and_demo_untouched() -> None:
    py_files = [
        p
        for p in sorted(STRIDE_ROOT.rglob("*.py"))
        if ".venv" not in p.parts and "__pycache__" not in p.parts
    ]
    assert py_files, "Expected Python files in ai-apps/stride/"
    expected_copyright = (
        "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
    )
    for py_file in py_files:
        lines = py_file.read_text(encoding="utf-8").splitlines()
        assert len(lines) >= 14, f"Missing 14-line Apache-2.0 header in {py_file}"
        assert lines[0].strip() == expected_copyright, f"Bad line 1 header in {py_file}"
        assert "SPDX-License-Identifier: Apache-2.0" in lines[1], f"Missing SPDX tag in {py_file}"

    forbidden_needles = (
        "@" + "google" + ".com",
        "battle" + "-" + "overlays",
        "/." + "gemini/" + "jetski/",
        "file:" + "//",
    )
    for doc_path in (
        STRIDE_ROOT / "README.md",
        REPO_ROOT / "ai-apps" / "README.md",
        REPO_ROOT / "README.md",
    ):
        assert doc_path.is_file(), f"Missing README deliverable: {doc_path}"
        content = doc_path.read_text(encoding="utf-8")
        assert "Stride" in content or "stride" in content, f"Expected Stride documented in {doc_path}"
        for needle in forbidden_needles:
            assert needle not in content.lower() if "@" in needle else needle not in content, (
                f"Boundary violation in {doc_path}"
            )

    demo_dir = REPO_ROOT / "demos" / "personal-ai-coach-todo"
    stride_start_ts = datetime(2026, 11, 22, 12, 58, 0, tzinfo=UTC).timestamp()
    git_proc = subprocess.run(
        ["git", "status", "--porcelain", "--", "demos/personal-ai-coach-todo/"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    if git_proc.stdout.strip():
        for src in demo_dir.rglob("*"):
            if not src.is_file():
                continue
            if any(part in src.parts for part in (".venv", "__pycache__", ".pytest_cache", "data")):
                continue
            assert src.stat().st_mtime < stride_start_ts, (
                f"demos/personal-ai-coach-todo file modified during Stride build: {src}"
            )

    demo_py = demo_dir / ".venv" / "bin" / "python"
    assert demo_py.is_file(), f"Expected demo virtualenv python at {demo_py}"
    demo_test = subprocess.run(
        [str(demo_py), "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=str(demo_dir),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert demo_test.returncode == 0 and "18 passed" in demo_test.stdout, (
        f"Demo regression suite failed:\n{demo_test.stdout}\n{demo_test.stderr}"
    )

    boundary_file = REPO_ROOT / "tests" / "test_repo_boundary.py"
    assert boundary_file.is_file(), f"Missing repo boundary suite at {boundary_file}"
    tools_py = REPO_ROOT / "tools" / ".venv" / "bin" / "python"
    boundary_py = tools_py if tools_py.is_file() else Path(sys.executable)
    sub_env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    boundary_proc = subprocess.run(
        [
            str(boundary_py),
            "-B",
            "-m",
            "pytest",
            str(boundary_file),
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
        ],
        cwd=str(REPO_ROOT),
        env=sub_env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert boundary_proc.returncode == 0 and "4 passed" in boundary_proc.stdout, (
        f"tests/test_repo_boundary.py failed:\n{boundary_proc.stdout}\n{boundary_proc.stderr}"
    )


# ===========================================================================
# FA2: Auth, Sessions, Hardened Security, Dev Seed & Dual Storage/Deploy (6)
# ===========================================================================


def test_t1_fa02_health_and_strict_security_headers_csp(anon_client: StrideE2EClient) -> None:
    res = anon_client.get("/api/health")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "stride"
    assert payload["storage_backend"] == "sqlite"

    assert "no-store" in res.headers.get("cache-control", "").lower()
    assert res.headers.get("x-content-type-options", "").lower() == "nosniff"
    assert res.headers.get("x-frame-options", "").upper() == "DENY"

    csp = res.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp

    opt_res = anon_client.request("OPTIONS", "/api/health")
    assert opt_res.status_code in (200, 204, 405)
    assert "content-security-policy" in opt_res.headers


def test_t1_fa02_google_oauth_pkce_flow_and_first_login_seeding(
    e2e_harness: E2EHarness,
) -> None:
    actor = e2e_harness.make_actor(scheme="http")
    start_res = actor.get("/api/auth/google/start", follow_redirects=False)
    assert start_res.status_code in (302, 303, 307), start_res.text
    loc = start_res.headers["location"]
    query = parse_qs(urlparse(loc).query)
    assert query["code_challenge_method"] == ["S256"]
    assert "state" in query and "nonce" in query and "code_challenge" in query
    scope_tokens = set(query["scope"][0].split())
    assert {"openid", "email", "profile"}.issubset(scope_tokens)
    assert "calendar" not in query["scope"][0].lower()

    cb_res = actor.oauth_login(email="ana@example.com", name="Ana")
    assert cb_res.status_code in (302, 303, 307), cb_res.text
    assert cb_res.headers["location"] == "/"

    sess = actor.refresh_session()
    assert sess["authenticated"] is True
    assert sess["csrf_token"]
    assert "email" not in sess["user"]
    assert sess["user"]["email_masked"].endswith("@example.com")
    assert "*" in sess["user"]["email_masked"]

    assert actor.get("/api/plan?period=today").status_code == 404
    assert actor.post("/api/plan/budget", json={}).status_code == 404

    me = actor.get("/api/me").json()
    assert me["user"]["weekly_capacity_hours"] == 15.0
    checkins = actor.get("/api/checkins?period=this_week").json()
    assert checkins["weekly_capacity"]["weekly_capacity_hours"] == 15.0
    cat_names = {c["name"] for c in me["categories"]}
    assert cat_names == {"Core work", "Housekeeping", "Self-improvement", "Other"}


def test_t1_fa02_scheme_aware_cookies_csrf_and_session_logout(
    e2e_harness: E2EHarness,
) -> None:
    http_actor = e2e_harness.make_actor(scheme="http")
    http_cb = http_actor.oauth_login(email="ana@example.com", name="Ana")
    http_set_cookie = http_cb.headers.get("set-cookie", "")
    assert "stride_session=" in http_set_cookie
    assert "__Host-stride_session=" not in http_set_cookie
    assert "httponly" in http_set_cookie.lower()
    assert "samesite=lax" in http_set_cookie.lower()
    assert "; secure" not in http_set_cookie.lower()

    https_actor = e2e_harness.make_actor(scheme="https")
    https_cb = https_actor.oauth_login(
        email="admin@example.com",
        name="Admin",
        extra_headers={"X-Forwarded-Proto": "https"},
    )
    https_set_cookie = https_cb.headers.get("set-cookie", "")
    assert "__Host-stride_session=" in https_set_cookie
    assert "secure" in https_set_cookie.lower()
    assert "httponly" in https_set_cookie.lower()
    assert "path=/" in https_set_cookie.lower()

    upd_res = http_actor.post("/api/me/settings", json={"tone": "direct"})
    assert upd_res.status_code == 200, upd_res.text

    out_res = http_actor.logout()
    assert out_res.status_code == 200
    assert out_res.json()["status"] == "logged_out"
    after_sess = http_actor.get("/api/auth/session").json()
    assert after_sess["authenticated"] is False


def test_t1_fa02_local_dev_persona_switcher_and_14_day_dev_seed(
    make_harness: Callable[..., E2EHarness],
) -> None:
    prod_harness = make_harness(app_env="production", local_dev_auth=False)
    prod_actor = prod_harness.make_actor()
    prod_sess = prod_actor.get("/api/auth/session").json()
    assert prod_sess["local_dev_auth"] is False
    assert prod_sess["personas"] == []

    dev_harness = make_harness(app_env="development", local_dev_auth=True)
    dev_actor = dev_harness.make_actor()
    dev_sess = dev_actor.get("/api/auth/session").json()
    assert dev_sess["local_dev_auth"] is True
    personas = dev_sess["personas"]
    assert len(personas) >= 2, f"Expected >= 2 seeded dev personas, got {personas}"

    login_1 = dev_actor.dev_login(personas[0]["user_id"])
    assert login_1.status_code == 200, login_1.text
    today_1 = dev_actor.get("/api/today")
    assert today_1.status_code == 200
    assert "execution_reality" in today_1.json()
    checkins_30 = dev_actor.get("/api/checkins?period=last_30_days").json()
    assert len(checkins_30["objective_execution"]) >= 2
    assert checkins_30["weekly_capacity"]["total_committed_minutes"] > 0
    fam = dev_actor.get("/api/family").json()
    assert fam["household"] is not None
    assert len(fam["members"]) >= 2

    login_2 = dev_actor.dev_login(personas[1]["user_id"])
    assert login_2.status_code == 200, login_2.text
    assert login_2.json()["user"]["user_id"] == personas[1]["user_id"]
    fam_2 = dev_actor.get("/api/family")
    assert "Lose 6 kg" not in fam_2.text  # Ana's private objective never leaks to partner


def test_t1_fa02_dual_storage_sqlite_and_firestore_http_parity(
    make_harness: Callable[..., E2EHarness],
) -> None:
    snapshots: dict[str, dict[str, Any]] = {}
    for backend in ("sqlite", "firestore"):
        harness = make_harness(
            backend_name=backend,
            initial_utc=datetime(2026, 11, 22, 14, 30, 0, tzinfo=UTC),
        )
        actor = harness.create_authenticated_actor(email="ana@example.com", name="Ana")
        health = actor.get("/api/health").json()
        assert health["storage_backend"] == backend

        cats = actor.category_map()
        self_cat = cats["Self-improvement"]["category_id"]
        act = actor.post(
            "/api/activities",
            json={
                "title": "Gym",
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).json()["activity"]
        log_res = actor.post(
            "/api/log",
            json={
                "activity_id": act["activity_id"],
                "category_id": self_cat,
                "minutes": 30,
                "idempotency_key": "parity-idem-1",
            },
        )
        assert log_res.status_code == 200, log_res.text
        today = actor.get("/api/today").json()
        checkins = actor.get("/api/checkins?period=this_week").json()
        snapshots[backend] = {
            "logged_today_minutes": today["activities"][0]["logged_today_minutes"],
            "points_today": today["points_today"],
            "total_points": today["total_points"],
            "discipline_score": today["discipline_score"],
            "planned_actions": today["execution_reality"]["planned_actions"],
            "done_actions": today["execution_reality"]["done_actions"],
            "committed_minutes": checkins["weekly_capacity"]["total_committed_minutes"],
        }

    assert snapshots["sqlite"] == snapshots["firestore"]
    assert snapshots["sqlite"]["logged_today_minutes"] == 30
    assert snapshots["sqlite"]["points_today"] == 30


def test_t1_fa02_dockerfile_and_cloud_run_deploy_script_deliverables() -> None:
    dockerfile = STRIDE_ROOT / "Dockerfile"
    deploy_script = STRIDE_ROOT / "deploy" / "deploy_cloud_run.sh"
    assert dockerfile.is_file(), f"Missing Dockerfile at {dockerfile}"
    assert deploy_script.is_file(), f"Missing deploy script at {deploy_script}"

    df_text = dockerfile.read_text(encoding="utf-8")
    assert "python:3.12" in df_text
    assert re.search(r"^\s*USER\s+(?!root\b)\S+", df_text, re.MULTILINE), (
        "Dockerfile must switch to a non-root USER"
    )
    assert "8080" in df_text

    syntax_check = subprocess.run(
        ["bash", "-n", str(deploy_script)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax_check.returncode == 0, f"bash -n failed: {syntax_check.stderr}"

    sh_text = deploy_script.read_text(encoding="utf-8")
    assert "firestore" in sh_text.lower()
    assert "run deploy" in sh_text
    for window in ("morning", "midday", "evening"):
        assert window in sh_text, f"Expected Cloud Scheduler cron job for {window!r}"


# ===========================================================================
# FA3: User Clock, Categories & Daily Percentage TimeBudget (5)
# ===========================================================================


def test_t1_fa03_timezone_clock_sao_paulo_late_night_local_date(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_utc(datetime(2026, 11, 23, 2, 30, 0, tzinfo=UTC))
    res = auth_client.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    assert res.status_code == 200, res.text

    today = auth_client.get("/api/today").json()
    assert today["local_date"] == "2026-11-22"
    assert today["local_time"] == "23:30"


def test_t1_fa03_timezone_switch_updates_local_clock_across_zones(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_utc(datetime(2026, 11, 22, 15, 0, 0, tzinfo=UTC))

    res_la = auth_client.post("/api/me/settings", json={"timezone": "America/Los_Angeles"})
    assert res_la.status_code == 200, res_la.text
    today_la = auth_client.get("/api/today").json()
    assert today_la["local_date"] == "2026-11-22"
    assert today_la["local_time"] == "07:00"

    res_tyo = auth_client.post("/api/me/settings", json={"timezone": "Asia/Tokyo"})
    assert res_tyo.status_code == 200, res_tyo.text
    today_tyo = auth_client.get("/api/today").json()
    assert today_tyo["local_date"] == "2026-11-23"
    assert today_tyo["local_time"] == "00:00"


def test_t1_fa03_four_default_categories_and_custom_category_crud(
    auth_client: StrideE2EClient,
) -> None:
    me_init = auth_client.get("/api/me").json()
    init_names = {c["name"] for c in me_init["categories"]}
    assert init_names == {"Core work", "Housekeeping", "Self-improvement", "Other"}

    create_res = auth_client.post(
        "/api/me/categories",
        json={"name": "Family time", "color": "#7B4FA3", "icon": "heart"},
    )
    assert create_res.status_code == 200, create_res.text
    cat = create_res.json()["category"]
    assert cat["name"] == "Family time"
    assert cat["color"].upper() == "#7B4FA3"

    upd_res = auth_client.post(
        "/api/me/categories",
        json={
            "category_id": cat["category_id"],
            "name": "Quality family",
            "color": "#5B3F90",
            "icon": "sparkles",
        },
    )
    assert upd_res.status_code == 200, upd_res.text
    me_after = auth_client.get("/api/me").json()
    by_id = {c["category_id"]: c for c in me_after["categories"]}
    assert by_id[cat["category_id"]]["name"] == "Quality family"
    assert by_id[cat["category_id"]]["color"].upper() == "#5B3F90"


def test_t1_fa03_categories_linked_across_activity_task_and_log(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    work_id = cats["Core work"]["category_id"]

    act_res = auth_client.post(
        "/api/activities",
        json={
            "title": "Reading",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert act_res.status_code == 200, act_res.text
    act_id = act_res.json()["activity"]["activity_id"]

    task_res = auth_client.post(
        "/api/tasks",
        json={
            "title": "Architecture review",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "due_date": "2026-11-16",
            "estimated_minutes": 45,
        },
    )
    assert task_res.status_code == 200, task_res.text
    assert task_res.json()["task"]["category_id"] == work_id

    log_res = auth_client.post(
        "/api/log",
        json={
            "activity_id": act_id,
            "category_id": self_id,
            "minutes": 15,
            "idempotency_key": "t1-fa03-log-1",
        },
    )
    assert log_res.status_code == 200, log_res.text

    today = auth_client.get("/api/today").json()
    assert "pace" not in today
    assert today["activities"][0]["logged_today_minutes"] == 15
    exported = auth_client.get("/api/me/export").json()
    rollup_self = [r for r in exported["daily_rollups"] if r["category_id"] == self_id]
    assert sum(r["logged_minutes"] for r in rollup_self) == 15
    assert any(r["activity_id"] == act_id for r in exported["habit_month_rollups"])


def test_t1_fa03_legacy_plan_budget_removed_and_weekly_capacity_guardrail(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]

    # Legacy v1 TimeBudget & /api/plan/* endpoints are permanently removed (404).
    assert auth_client.get("/api/plan?period=today").status_code == 404
    assert (
        auth_client.post(
            "/api/plan/budget",
            json={"tracked_hours_per_day": 8.0, "allocations": []},
        ).status_code
        == 404
    )
    assert auth_client.post("/api/plan/activities", json={"title": "Legacy"}).status_code == 404
    assert auth_client.post("/api/plan/weekly-review", json={}).status_code == 404

    cap_res = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": 8.0})
    assert cap_res.status_code == 200, cap_res.text
    cap_body = cap_res.json()
    assert cap_body["user"]["weekly_capacity_hours"] == 8.0
    assert cap_body["weekly_capacity"]["weekly_capacity_minutes"] == 480
    assert cap_body["weekly_capacity"]["over_capacity"] is False

    # Commit 600 min/week (10h > 8h cap) via an activity and verify non-blocking overload flag.
    act_res = auth_client.post(
        "/api/activities",
        json={
            "title": "Deep focus",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 120,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    )
    assert act_res.status_code == 200, act_res.text
    wk = auth_client.get("/api/checkins?period=this_week").json()["weekly_capacity"]
    assert wk["total_committed_minutes"] == 600
    assert wk["over_capacity"] is True
    assert wk["over_by_minutes"] == 120

    # Clearing weekly_capacity_hours (explicit null) disables the warning cleanly.
    clear_res = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": None})
    assert clear_res.status_code == 200, clear_res.text
    assert clear_res.json()["user"]["weekly_capacity_hours"] is None
    assert clear_res.json()["weekly_capacity"]["over_capacity"] is False


# ===========================================================================
# FA4: Two-Tap Quick Logging, Avoid Honesty, Undo, Timers & 2-Min Minimum (6)
# ===========================================================================


def test_t1_fa04_two_tap_duration_and_count_quick_logging(auth_client: StrideE2EClient) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "quick_increments": [15, 30, 60],
        },
    ).json()["activity"]
    water = auth_client.post(
        "/api/activities",
        json={
            "title": "Hydration",
            "category_id": self_id,
            "kind": "count",
            "daily_target": 8,
        },
    ).json()["activity"]
    vitamins = auth_client.post(
        "/api/activities",
        json={
            "title": "Vitamins",
            "category_id": self_id,
            "kind": "yes_no",
            "daily_target": 1,
        },
    ).json()["activity"]

    r1 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 15, "idempotency_key": "k-g1"},
    )
    r2 = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "k-g2"},
    )
    r3 = auth_client.post(
        "/api/log",
        json={"activity_id": water["activity_id"], "category_id": self_id, "count_value": 3, "idempotency_key": "k-w1"},
    )
    r4 = auth_client.post(
        "/api/log",
        json={"activity_id": vitamins["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "k-v1"},
    )
    for resp in (r1, r2, r3, r4):
        assert resp.status_code == 200, resp.text
        assert isinstance(resp.json()["praise_message"], str) and resp.json()["praise_message"]

    today = auth_client.get("/api/today").json()
    by_title = {a["title"]: a for a in today["activities"]}
    assert by_title["Gym"]["logged_today_minutes"] == 45
    assert by_title["Hydration"]["logged_today_count"] == 3
    assert by_title["Vitamins"]["is_met_today"] is True


def test_t1_fa04_idempotency_key_deduplication_on_log_replay(auth_client: StrideE2EClient) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    payload = {
        "activity_id": gym["activity_id"],
        "category_id": self_id,
        "minutes": 30,
        "idempotency_key": "idem-001",
    }
    first = auth_client.post("/api/log", json=payload).json()
    second = auth_client.post("/api/log", json=payload).json()

    assert first["deduplicated"] is False
    assert first["points_awarded"] == 30
    assert second["deduplicated"] is True
    assert second["entry"]["entry_id"] == first["entry"]["entry_id"]

    today = auth_client.get("/api/today").json()
    assert today["activities"][0]["logged_today_minutes"] == 30
    assert today["total_points"] == 30


def test_t1_fa04_avoid_activity_idempotent_kept_and_streak_resetting_slip(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    k1 = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "ns-k1"},
    )
    k2 = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "ns-k2"},
    )
    assert k1.status_code == 200 and k2.status_code == 200

    day1_today = auth_client.get("/api/today").json()
    ns_day1 = next(a for a in day1_today["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_day1["is_met_today"] is True
    assert ns_day1["current_streak"] == 1

    e2e_harness.clock.advance_by(days=1)
    slip_res = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "ns-slip"},
    )
    assert slip_res.status_code == 200, slip_res.text
    slip_data = slip_res.json()
    assert slip_data["entry"]["outcome"] == "slip"

    day2_today = auth_client.get("/api/today").json()
    ns_day2 = next(a for a in day2_today["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_day2["is_met_today"] is False
    assert ns_day2["current_streak"] == 0

    exported = auth_client.get("/api/me/export").json()
    active_slips = [
        e
        for e in exported["time_entries"]
        if e["activity_id"] == no_sugar["activity_id"]
        and e["outcome"] == "slip"
        and e.get("undone_at") is None
    ]
    assert len(active_slips) == 1
    assert active_slips[0]["entry_id"] == slip_data["entry"]["entry_id"]
    assert active_slips[0]["local_date"] == day2_today["local_date"]


def test_t1_fa04_undo_logged_entry_restores_time_rollups_and_points(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    log_data = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "undo-1"},
    ).json()
    entry_id = log_data["entry"]["entry_id"]
    assert log_data["total_points"] == 30

    undo_res = auth_client.post(f"/api/log/{entry_id}/undo", json={})
    assert undo_res.status_code == 200, undo_res.text
    undo_data = undo_res.json()
    assert undo_data["undone_entry_id"] == entry_id
    assert undo_data["points_reversed"] == 30
    assert undo_data["total_points"] == 0

    today = auth_client.get("/api/today").json()
    assert today["activities"][0]["logged_today_minutes"] == 0
    assert today["total_points"] == 0

    exported = auth_client.get("/api/me/export").json()
    matched = [e for e in exported["time_entries"] if e["entry_id"] == entry_id]
    assert len(matched) == 1 and matched[0]["undone_at"] is not None
    assert sum(ev["points"] for ev in exported["score_events"]) == 0


def test_t1_fa04_timestamp_based_10_min_hard_task_and_activity_timers(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 10, 0, 0, tzinfo=UTC))
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]

    task = auth_client.post(
        "/api/tasks",
        json={
            "title": "Write design doc",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "due_date": "2026-11-16",
            "estimated_minutes": 45,
            "is_hard_task": True,
        },
    ).json()["task"]

    start_res = auth_client.post(f"/api/tasks/{task['task_id']}/hard-timer", json={"action": "start"})
    assert start_res.status_code == 200, start_res.text

    e2e_harness.clock.advance_by(minutes=11)
    fin_res = auth_client.post(f"/api/tasks/{task['task_id']}/hard-timer", json={"action": "finish"})
    assert fin_res.status_code == 200, fin_res.text
    fin_data = fin_res.json()
    assert abs(fin_data["elapsed_seconds"] - 660.0) < 1.0
    assert fin_data["timer_completed"] is True

    node_test_runner.run_all()


def test_t1_fa04_minimum_two_minute_activity_version_preserves_streak(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    run_act = auth_client.post(
        "/api/activities",
        json={
            "title": "Morning run",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 30,
            "minimum_version": "2-min walk",
        },
    ).json()["activity"]

    r_day1 = auth_client.post(
        "/api/log",
        json={"activity_id": run_act["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "min-d1"},
    )
    assert r_day1.status_code == 200

    e2e_harness.clock.advance_by(days=1)
    r_day2 = auth_client.post(
        "/api/log",
        json={
            "activity_id": run_act["activity_id"],
            "category_id": self_id,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "min-d2",
        },
    )
    assert r_day2.status_code == 200, r_day2.text

    today = auth_client.get("/api/today").json()
    act_card = next(a for a in today["activities"] if a["activity_id"] == run_act["activity_id"])
    assert act_card["current_streak"] == 2
    assert act_card["logged_today_minutes"] == 2


# ===========================================================================
# FA5: Objectives, Blueprints, AI Draft, Phases, Checkpoints, Check-ins & Rollups (6)
# ===========================================================================


def test_t1_fa05_atomic_goal_plan_creation_phases_and_extend_phase(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    plan_res = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Run Half-Marathon",
            "why": "Endurance and energy",
            "target_date": "2027-02-07",
            "visibility": "household",
            "share_measurements_with_household": True,
            "checkpoint_cadence": "weekly",
            "expected_lag_days": 14,
            "phases": [
                {
                    "title": "Base",
                    "start_date": "2026-11-16",
                    "end_date": "2026-12-13",
                    "summary": "Build aerobic volume",
                },
                {
                    "title": "Build",
                    "start_date": "2026-12-14",
                    "end_date": "2027-02-07",
                    "summary": "Extend long runs",
                },
            ],
            "metrics": [
                {
                    "name": "Long Run Distance",
                    "unit": "km",
                    "direction": "increase",
                    "baseline": 6.0,
                    "target": 21.1,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Aerobic Run",
                    "category_id": self_id,
                    "kind": "duration",
                    "daily_target": 40,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 3,
                    "planned_week_days": [0, 2, 5],
                    "minimum_version": "10-min brisk walk",
                }
            ],
            "tasks": [
                {
                    "title": "Register for race",
                    "category_id": self_id,
                    "due_date": "2026-11-23",
                    "estimated_minutes": 15,
                }
            ],
        },
    )
    assert plan_res.status_code == 200, plan_res.text
    body = plan_res.json()
    goal = body["goal"]
    assert len(goal["phases"]) == 2
    assert len(body["metrics"]) == 1
    assert len(body["activities"]) == 1
    assert len(body["tasks"]) == 1
    assert body["weekly_capacity"]["total_committed_minutes"] >= 120

    today = auth_client.get("/api/today").json()
    assert "pace" not in today
    assert today["execution_reality"]["planned_actions"] >= 1
    assert today["activities"][0]["phase_title"] == "Base"

    base_phase_id = goal["phases"][0]["phase_id"]
    ext_res = auth_client.post(
        f"/api/goals/{goal['goal_id']}/phases/extend",
        json={"phase_id": base_phase_id, "extra_days": 7, "shift_target_date": True},
    )
    assert ext_res.status_code == 200, ext_res.text
    ext_goal = ext_res.json()["goal"]
    assert ext_goal["phases"][0]["end_date"] == "2026-12-20"
    assert ext_goal["phases"][1]["start_date"] == "2026-12-21"
    assert ext_goal["target_date"] == "2027-02-14"


def test_t1_fa05_blueprints_catalog_customize_and_ai_draft_503_fallback(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    bp_res = auth_client.get("/api/blueprints")
    assert bp_res.status_code == 200, bp_res.text
    bps = bp_res.json()["blueprints"]
    bp_ids = {b["blueprint_id"] for b in bps}
    assert bp_ids == {
        "weight_loss",
        "eat_better",
        "gym_habit",
        "run_marathon",
        "new_profession",
        "new_language",
    }

    cust_res = auth_client.post(
        "/api/blueprints/run_marathon/customize",
        json={
            "start_date": "2026-11-16",
            "target_weeks": 16,
            "availability_days_per_week": 4,
        },
    )
    assert cust_res.status_code == 200, cust_res.text
    cust = cust_res.json()
    assert cust["blueprint"]["blueprint_id"] == "run_marathon"
    assert len(cust["draft"]["phases"]) == 4
    assert len(cust["draft"]["metrics"]) >= 1
    assert len(cust["draft"]["habits"]) >= 1
    assert cust["weekly_capacity_impact"] is not None

    # Default config has ENABLE_AI_PLANNER=false -> 503 with ranked fallback_blueprints & security headers.
    ai_res = auth_client.post(
        "/api/goals/ai-draft",
        json={
            "user_goal": "Run a half marathon in 16 weeks",
            "target_weeks": 16,
            "availability_days_per_week": 4,
        },
    )
    assert ai_res.status_code == 503, ai_res.text
    assert "no-store" in ai_res.headers.get("cache-control", "").lower()
    assert "default-src 'self'" in ai_res.headers.get("content-security-policy", "")
    ai_body = ai_res.json()
    assert ai_body["reason"] == "disabled"
    assert len(ai_body["fallback_blueprints"]) == 3
    assert "run_marathon" in {b["blueprint_id"] for b in ai_body["fallback_blueprints"]}


def test_t1_fa05_goal_checkpoint_preview_submit_and_idempotent_replay(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    plan = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Healthy Weight",
            "why": "Energy",
            "target_date": "2027-03-01",
            "checkpoint_cadence": "weekly",
            "metrics": [
                {
                    "name": "Body Weight",
                    "unit": "kg",
                    "direction": "decrease",
                    "baseline": 74.0,
                    "target": 68.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Brisk Walk",
                    "category_id": self_id,
                    "kind": "duration",
                    "daily_target": 30,
                    "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    metric_id = plan["metrics"][0]["metric_id"]
    act_id = plan["activities"][0]["activity_id"]

    for day_offset in range(7):
        e2e_harness.clock.set_local(f"2026-11-{16 + day_offset:02d}", "10:00", "UTC")
        assert (
            auth_client.post(
                "/api/log",
                json={
                    "activity_id": act_id,
                    "category_id": self_id,
                    "minutes": 30,
                    "idempotency_key": f"cp-walk-{day_offset}",
                },
            ).status_code
            == 200
        )

    e2e_harness.clock.set_local("2026-11-23", "09:00", "UTC")
    today = auth_client.get("/api/today").json()
    assert any(c["goal_id"] == goal_id for c in today["due_checkpoints"])

    preview_res = auth_client.get(f"/api/goals/{goal_id}/checkpoint-preview")
    assert preview_res.status_code == 200, preview_res.text
    assert preview_res.json()["goal_id"] == goal_id

    cp_payload = {
        "idempotency_key": "cp-t1-w1",
        "measurements": [{"metric_id": metric_id, "value": 73.1, "note": "Week 1 weigh-in"}],
        "reflection_note": "Daily walks felt smooth",
        "obstacle_note": "",
        "adjustments": [],
    }
    first = auth_client.post(f"/api/goals/{goal_id}/checkpoints", json=cp_payload)
    assert first.status_code == 200, first.text
    first_data = first.json()
    assert first_data["deduplicated"] is False
    assert first_data["points_awarded"] == 15
    assert first_data["diagnostic"] is not None
    assert first_data["next_checkpoint_date"] == "2026-11-29"

    replay = auth_client.post(f"/api/goals/{goal_id}/checkpoints", json=cp_payload)
    assert replay.status_code == 200, replay.text
    replay_data = replay.json()
    assert replay_data["deduplicated"] is True
    assert replay_data["points_awarded"] == 0
    assert replay_data["checkpoint"]["checkpoint_id"] == first_data["checkpoint"]["checkpoint_id"]

    hist = auth_client.get(f"/api/goals/{goal_id}/checkpoints").json()
    assert len(hist["checkpoints"]) == 1


def test_t1_fa05_four_period_checkins_hub_and_chart_rendering(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    plan = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Spanish B1",
            "why": "Travel comfortably",
            "target_date": "2027-03-01",
            "metrics": [
                {
                    "name": "Speaking Lessons",
                    "unit": "sessions",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 30.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Spanish Practice",
                    "category_id": self_id,
                    "kind": "duration",
                    "daily_target": 25,
                    "schedule_days": [0, 1, 2, 3, 4],
                }
            ],
        },
    ).json()
    act_id = plan["activities"][0]["activity_id"]

    auth_client.post(
        "/api/log",
        json={"activity_id": act_id, "category_id": self_id, "minutes": 25, "idempotency_key": "c4-1"},
    )
    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": act_id, "category_id": self_id, "minutes": 25, "idempotency_key": "c4-2"},
    )
    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"category_id": work_id, "minutes": 60, "idempotency_key": "c4-3"},
    )

    for period in ("this_week", "last_7_days", "last_14_days", "last_30_days"):
        res = auth_client.get(f"/api/checkins?period={period}")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["period"] == period
        assert len(data["objective_execution"]) == 1
        assert data["objective_execution"][0]["completed_actions"] >= 2
        assert data["weekly_capacity"] is not None

    node_test_runner.run_matching("chart")


def test_t1_fa05_daily_and_habit_month_rollup_exact_parity_across_logs_and_undos(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-18", "15:00", "UTC")
    cats = auth_client.category_map()
    cat_ids = [c["category_id"] for c in cats.values()]
    self_id = cats["Self-improvement"]["category_id"]
    dates = ["2026-11-16", "2026-11-17", "2026-11-18"]

    act = auth_client.post(
        "/api/activities",
        json={
            "title": "Mobility",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 20,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    created_ids: list[str] = []
    for idx in range(8):
        resp = auth_client.post(
            "/api/log",
            json={
                "activity_id": act["activity_id"] if idx % 2 == 0 else None,
                "category_id": self_id if idx % 2 == 0 else cat_ids[idx % len(cat_ids)],
                "minutes": (idx + 1) * 10,
                "local_date": dates[idx % len(dates)],
                "idempotency_key": f"rollup-k-{idx}",
            },
        )
        assert resp.status_code == 200, resp.text
        created_ids.append(resp.json()["entry"]["entry_id"])

    for undo_id in (created_ids[0], created_ids[5]):
        u_res = auth_client.post(f"/api/log/{undo_id}/undo", json={})
        assert u_res.status_code == 200, u_res.text

    exported = auth_client.get("/api/me/export").json()
    expected_by_pair: dict[tuple[str, str], int] = {}
    expected_act_by_date: dict[str, int] = {}
    for entry in exported["time_entries"]:
        if entry.get("undone_at") is None:
            pair = (entry["local_date"], entry["category_id"])
            expected_by_pair[pair] = expected_by_pair.get(pair, 0) + (entry.get("minutes") or 0)
            if entry.get("activity_id") == act["activity_id"]:
                d_str = entry["local_date"]
                expected_act_by_date[d_str] = expected_act_by_date.get(d_str, 0) + (
                    entry.get("minutes") or 0
                )

    rollup_by_pair = {
        (r["local_date"], r["category_id"]): r["logged_minutes"]
        for r in exported["daily_rollups"]
        if r["logged_minutes"] > 0
    }
    assert rollup_by_pair == expected_by_pair

    month_rollups = [
        r for r in exported["habit_month_rollups"] if r["activity_id"] == act["activity_id"]
    ]
    assert len(month_rollups) == 1
    days_map = month_rollups[0]["days"]
    rollup_act_by_date = {
        day_key: summary["logged_minutes"]
        for day_key, summary in days_map.items()
        if summary["logged_minutes"] > 0
    }
    assert rollup_act_by_date == expected_act_by_date


def test_t1_fa05_sunday_weekly_review_persists_and_places_flexible_habit_days(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-22", "19:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    flex = auth_client.post(
        "/api/activities",
        json={
            "title": "Strength Training",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 45,
            "schedule_mode": "times_per_week",
            "frequency_target": 3,
            "planned_week_days": [0, 2, 4],
        },
    ).json()["activity"]

    rev_res = auth_client.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Consistent gym mornings",
            "misses_note": "Friday travel conflict",
            "adjustment_note": "Move strength days to Tue/Thu/Sat",
            "planned_week_days_by_activity": {flex["activity_id"]: [1, 3, 5]},
        },
    )
    assert rev_res.status_code == 200, rev_res.text
    rev_body = rev_res.json()
    assert rev_body["weekly_review"]["wins_note"] == "Consistent gym mornings"
    assert len(rev_body["updated_activities"]) == 1
    assert rev_body["updated_activities"][0]["planned_week_days"] == [1, 3, 5]

    checkins = auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()
    assert checkins["latest_weekly_review"]["wins_note"] == "Consistent gym mornings"
    flex_after = next(
        a for a in checkins["flexible_habits"] if a["activity_id"] == flex["activity_id"]
    )
    assert flex_after["planned_week_days"] == [1, 3, 5]


# ===========================================================================
# FA6: Trailing Consistency, Streaks with Freeze & Weighted Discipline Score (5)
# ===========================================================================


def test_t1_fa06_trailing_7d_and_30d_consistency_for_young_activity(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-20", "10:00", "UTC")
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    act = auth_client.post(
        "/api/activities",
        json={
            "title": "Piano",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "y-1"},
    )
    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "y-2"},
    )
    e2e_harness.clock.advance_by(days=1)

    today = auth_client.get("/api/today").json()
    c7_today = today["activities"][0]["consistency_7d"]
    assert c7_today["days_met"] == 2
    assert c7_today["days_due"] == 3
    assert c7_today["pct"] == 67

    me = auth_client.get("/api/me").json()
    c30 = next(c for c in me["consistency_30d"] if c["activity_id"] == act["activity_id"])
    assert c30["days_met"] == 2
    assert c30["days_due"] == 3
    assert c30["pct"] == 67


def test_t1_fa06_weekday_only_schedule_consistency_on_sunday(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    act = auth_client.post(
        "/api/activities",
        json={
            "title": "Deep work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 90,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]

    for day_idx in range(5):
        auth_client.post(
            "/api/log",
            json={
                "activity_id": act["activity_id"],
                "category_id": work_id,
                "minutes": 90,
                "idempotency_key": f"wk-{day_idx}",
            },
        )
        e2e_harness.clock.advance_by(days=1)

    e2e_harness.clock.set_local("2026-11-22", "18:00", "UTC")
    me = auth_client.get("/api/me").json()
    c7 = next(c for c in me["consistency_7d"] if c["activity_id"] == act["activity_id"])
    assert c7["days_met"] == 5
    assert c7["days_due"] == 5
    assert c7["pct"] == 100


def test_t1_fa06_consecutive_due_day_streaks_and_streak_freeze(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    act = auth_client.post(
        "/api/activities",
        json={
            "title": "Journal",
            "category_id": self_id,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "sf-1"},
    )
    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "sf-2"},
    )
    e2e_harness.clock.advance_by(days=2)
    auth_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "sf-4"},
    )

    today = auth_client.get("/api/today").json()
    card = next(a for a in today["activities"] if a["activity_id"] == act["activity_id"])
    assert card["current_streak"] >= 3


def test_t1_fa06_weighted_discipline_score_hand_computed_fixture(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-21", "10:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    deep = auth_client.post(
        "/api/activities",
        json={"title": "Deep work", "category_id": work_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": deep["activity_id"], "category_id": work_id, "minutes": 60, "idempotency_key": "ds-d1"},
    )
    auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "ds-n1"},
    )

    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": deep["activity_id"], "category_id": work_id, "minutes": 60, "idempotency_key": "ds-d2"},
    )

    today = auth_client.get("/api/today").json()
    me = auth_client.get("/api/me").json()
    assert today["discipline_score"] == 90
    assert me["discipline_score"] == 90
    assert today["formula_display"]["total_weight"] == 75
    weights = {t["title"]: t["weight"] for t in today["formula_display"]["terms"]}
    assert weights == {"Deep work": 60, "No sugar": 15}


def test_t1_fa06_discipline_score_neutral_when_zero_activities_due(
    auth_client: StrideE2EClient,
) -> None:
    today = auth_client.get("/api/today")
    me = auth_client.get("/api/me")
    assert today.status_code == 200 and me.status_code == 200
    t_json = today.json()
    m_json = me.json()
    assert isinstance(t_json["discipline_score"], int)
    assert 0 <= t_json["discipline_score"] <= 100
    assert t_json["formula_display"]["total_weight"] == 0
    assert m_json["formula_display"]["total_weight"] == 0


# ===========================================================================
# FA7: Points Ledger, Caps, Hard Task 2x, Levels/PRs, Backdating & Postpone (6)
# ===========================================================================


def test_t1_fa07_daily_target_point_cap_300_min_on_60_min_target(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    auth_client.post(
        "/api/activities",
        json={"title": "Unmet Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    )

    for idx in range(5):
        res = auth_client.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 60,
                "idempotency_key": f"cap60-{idx}",
            },
        )
        assert res.status_code == 200, res.text

    today = auth_client.get("/api/today").json()
    gym_card = next(a for a in today["activities"] if a["activity_id"] == gym["activity_id"])
    assert gym_card["logged_today_minutes"] == 300
    assert today["points_today"] == 60

    me = auth_client.get("/api/me").json()
    assert me["total_points"] == 60
    assert me["score_events_total_check"] == 60


def test_t1_fa07_task_points_all_due_met_bonus_and_ledger_recomputation(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 40},
    ).json()["activity"]
    task = auth_client.post(
        "/api/tasks",
        json={"title": "Submit expense report", "category_id": work_id, "planned_date": "2026-11-16"},
    ).json()["task"]

    comp = auth_client.post(
        f"/api/tasks/{task['task_id']}/complete",
        json={"idempotency_key": "task-comp-1"},
    ).json()
    assert comp["points_awarded"] == 10

    log_res = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 40, "idempotency_key": "all-due-1"},
    ).json()
    assert log_res["points_awarded"] == 60

    me = auth_client.get("/api/me").json()
    exported = auth_client.get("/api/me/export").json()
    ledger_sum = sum(ev["points"] for ev in exported["score_events"])
    assert me["total_points"] == 70
    assert me["score_events_total_check"] == 70
    assert ledger_sum == 70


def test_t1_fa07_hard_task_carry_over_and_double_points(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]

    std_task = auth_client.post(
        "/api/tasks",
        json={"title": "Standard task", "category_id": work_id, "planned_date": "2026-11-17", "is_hard_task": False},
    ).json()["task"]
    hard_task = auth_client.post(
        "/api/tasks",
        json={"title": "Hard tax prep", "category_id": work_id, "planned_date": "2026-11-16", "is_hard_task": True},
    ).json()["task"]

    post_res = auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )
    assert post_res.status_code == 200, post_res.text
    assert post_res.json()["task"]["carry_over_count"] == 1

    e2e_harness.clock.advance_by(days=1)
    today = auth_client.get("/api/today").json()
    assert today["hard_task"] is not None
    assert today["hard_task"]["task_id"] == hard_task["task_id"]
    assert today["hard_task"]["carry_over_count"] == 1

    std_comp = auth_client.post(
        f"/api/tasks/{std_task['task_id']}/complete",
        json={"idempotency_key": "std-c1"},
    ).json()
    hard_comp = auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/complete",
        json={"idempotency_key": "hard-c1"},
    ).json()
    assert std_comp["points_awarded"] == 10
    assert hard_comp["points_awarded"] == 20


def test_t1_fa07_levels_progression_and_seven_personal_records(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    act = auth_client.post(
        "/api/activities",
        json={"title": "Deep build", "category_id": work_id, "kind": "duration", "daily_target": 120},
    ).json()["activity"]

    saw_records = False
    for day in range(3):
        res = auth_client.post(
            "/api/log",
            json={
                "activity_id": act["activity_id"],
                "category_id": work_id,
                "minutes": 120,
                "idempotency_key": f"lvl-d-{day}",
            },
        ).json()
        if res.get("new_records"):
            saw_records = True
        e2e_harness.clock.advance_by(days=1)

    assert saw_records, "Expected personal record notifications when setting initial records"
    me = auth_client.get("/api/me").json()
    assert me["total_points"] >= 360
    assert me["level"] >= 2
    assert me["next_level_points"] > me["total_points"]

    expected_pr_keys = {
        "best_day_points",
        "best_week_points",
        "longest_activity_streak",
        "most_weekly_activity_minutes",
        "longest_all_targets_met_run",
        "best_discipline_score",
        "longest_no_postpone_run",
    }
    assert expected_pr_keys.issubset(set(me["personal_records"].keys()))


def test_t1_fa07_two_day_late_backdating_points_vs_zero_points(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-22", "15:00", "UTC")
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    auth_client.post(
        "/api/activities",
        json={"title": "Extra activity", "category_id": self_id, "kind": "duration", "daily_target": 30},
    )

    yest = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 20,
            "local_date": "2026-11-21",
            "idempotency_key": "late-1d",
        },
    )
    assert yest.status_code == 200, yest.text
    assert yest.json()["logged_late"] is True
    assert yest.json()["points_awarded"] == 20

    two_days = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 20,
            "local_date": "2026-11-20",
            "idempotency_key": "late-2d",
        },
    )
    assert two_days.status_code == 200, two_days.text
    assert two_days.json()["logged_late"] is True
    assert two_days.json()["points_awarded"] == 0


def test_t1_fa07_postpone_reason_codes_and_100_percent_breakdown(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    reasons = ("avoiding_discomfort", "distracted", "low_energy")

    for idx, code in enumerate(reasons):
        task = auth_client.post(
            "/api/tasks",
            json={"title": f"Task {idx}", "category_id": work_id, "planned_date": "2026-11-16"},
        ).json()["task"]
        p_res = auth_client.post(
            f"/api/tasks/{task['task_id']}/postpone",
            json={"to_date": "2026-11-17", "reason_code": code},
        )
        assert p_res.status_code == 200, p_res.text

    breakdown = auth_client.get("/api/me").json()["postpone_reason_breakdown"]
    total_count = sum(item["count"] for item in breakdown)
    total_pct = sum(item["percent"] for item in breakdown)
    nonzero_pcts = sorted(item["percent"] for item in breakdown if item["count"] > 0)
    assert total_count == 3
    assert total_pct == 100
    assert nonzero_pcts == [33, 33, 34]


# ===========================================================================
# FA8: Goals, Directional Metrics, Nearest-Int Progress, Trend & Cadences (5)
# ===========================================================================


def test_t1_fa08_goal_linked_to_duration_and_avoid_activities(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "idempotency_key": "g-gym"},
    )
    auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "g-ns"},
    )

    goal_res = auth_client.post(
        "/api/goals",
        json={
            "title": "Metabolic Reset",
            "why": "Energy for family evenings",
            "target_date": "2027-02-01",
            "linked_activity_ids": [gym["activity_id"], no_sugar["activity_id"]],
        },
    )
    assert goal_res.status_code == 200, goal_res.text
    goal_id = goal_res.json()["goal"]["goal_id"]

    detail = auth_client.get(f"/api/goals/{goal_id}").json()
    linked = {a["title"]: a for a in detail["linked_activities"]}
    assert set(linked.keys()) == {"Gym", "No sugar"}
    assert linked["Gym"]["consistency_7d_pct"] == 100
    assert linked["No sugar"]["kind"] == "avoid"
    assert linked["No sugar"]["current_streak"] == 1


def test_t1_fa08_decreasing_metric_nearest_int_progress_74_to_71_2_is_47(
    auth_client: StrideE2EClient,
) -> None:
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Healthy Weight", "why": "Run pain-free", "target_date": "2027-03-01"},
    ).json()["goal"]
    metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Body Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
            "min_valid": 30.0,
            "max_valid": 250.0,
        },
    ).json()["metric"]

    meas_res = auth_client.post(
        f"/api/metrics/{metric['metric_id']}/measurements",
        json={"value": 71.2, "note": "Morning weigh-in"},
    )
    assert meas_res.status_code == 200, meas_res.text
    assert meas_res.json()["progress_pct"] == 47

    detail = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    assert detail["metrics"][0]["progress_pct"] == 47
    assert detail["metrics"][0]["latest_value"] == 71.2


def test_t1_fa08_increasing_metric_progress_and_svg_trend_geometry(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Strength", "why": "Deadlift milestone", "target_date": "2027-04-01"},
    ).json()["goal"]
    metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Deadlift 5RM",
            "unit": "kg",
            "direction": "increase",
            "baseline": 60.0,
            "target": 100.0,
            "cadence": "weekly",
        },
    ).json()["metric"]

    m1 = auth_client.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 70.0}).json()
    assert m1["progress_pct"] == 25

    e2e_harness.clock.advance_by(days=7)
    m2 = auth_client.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 80.0}).json()
    assert m2["progress_pct"] == 50

    detail = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    values = [pt["value"] for pt in detail["metrics"][0]["measurements"]]
    assert values == [70.0, 80.0]

    node_test_runner.run_matching("chart")


def test_t1_fa08_cadence_due_prompts_daily_and_weekly_on_today(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Fitness", "why": "Consistency", "target_date": "2027-01-31"},
    ).json()["goal"]
    m_daily = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "Resting HR", "unit": "bpm", "direction": "decrease", "baseline": 68.0, "target": 58.0, "cadence": "daily"},
    ).json()["metric"]
    m_weekly = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "Waist", "unit": "cm", "direction": "decrease", "baseline": 88.0, "target": 82.0, "cadence": "weekly"},
    ).json()["metric"]

    due_before = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert {m_daily["metric_id"], m_weekly["metric_id"]}.issubset(due_before)

    auth_client.post(f"/api/metrics/{m_daily['metric_id']}/measurements", json={"value": 66.0})
    auth_client.post(f"/api/metrics/{m_weekly['metric_id']}/measurements", json={"value": 87.0})
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    due_1d = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert due_1d == {m_daily["metric_id"]}

    e2e_harness.clock.set_local("2026-11-22", "09:00", "UTC")
    due_7d = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert due_7d == {m_daily["metric_id"], m_weekly["metric_id"]}


def test_t1_fa08_cadence_due_prompts_biweekly_and_monthly(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-10-20", "09:00", "UTC")
    goal = auth_client.post(
        "/api/goals",
        json={"title": "Endurance", "why": "10K race", "target_date": "2027-05-01"},
    ).json()["goal"]
    m_bi = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "5K Time", "unit": "min", "direction": "decrease", "baseline": 28.0, "target": 23.0, "cadence": "every_two_weeks"},
    ).json()["metric"]
    m_mo = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "VO2 Max", "unit": "ml/kg", "direction": "increase", "baseline": 42.0, "target": 50.0, "cadence": "monthly"},
    ).json()["metric"]

    auth_client.post(f"/api/metrics/{m_bi['metric_id']}/measurements", json={"value": 27.5})
    auth_client.post(f"/api/metrics/{m_mo['metric_id']}/measurements", json={"value": 43.0})

    e2e_harness.clock.set_local("2026-11-02", "09:00", "UTC")
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    e2e_harness.clock.set_local("2026-11-03", "09:00", "UTC")
    due_14d = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert due_14d == {m_bi["metric_id"]}

    e2e_harness.clock.set_local("2026-11-20", "09:00", "UTC")
    due_31d = {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]}
    assert due_31d == {m_bi["metric_id"], m_mo["metric_id"]}


# ===========================================================================
# FA9: Households, Invitations, TaskRequests, Privacy, Export & Delete (6)
# ===========================================================================


def test_t1_fa09_household_creation_admin_role_and_email_invitation(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    hh_res = auth_client.post("/api/family/households", json={"name": "Santos Home"})
    assert hh_res.status_code == 200, hh_res.text
    assert hh_res.json()["membership"]["role"] == "admin"

    inv_res = auth_client.post(
        "/api/family/invitations",
        json={"email": "  Eri@Example.com  ", "role": "member"},
    )
    assert inv_res.status_code == 200, inv_res.text

    eri = e2e_harness.make_actor()
    cb_res = eri.oauth_login(email="eri@example.com", name="Eri")
    assert cb_res.status_code in (302, 303, 307), cb_res.text

    fam = auth_client.get("/api/family").json()
    assert fam["household"]["name"] == "Santos Home"
    assert fam["role"] == "admin"
    assert len(fam["members"]) == 2


def test_t1_fa09_task_request_send_and_accept_spawns_recipient_task(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]

    send_res = auth_client.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri_uid,
            "title": "Pick up groceries",
            "estimated_minutes": 30,
            "suggested_date": "2026-11-16",
        },
    )
    assert send_res.status_code == 200, send_res.text
    req_id = send_res.json()["task_request"]["request_id"]

    ana_fam_1 = auth_client.get("/api/family").json()
    assert ana_fam_1["sent_requests"][0]["sender_status"] == "pending"

    eri_house_id = eri.category_map()["Housekeeping"]["category_id"]
    acc_res = eri.post(
        f"/api/family/requests/{req_id}/decide",
        json={
            "decision": "accept",
            "category_id": eri_house_id,
            "planned_date": "2026-11-16",
        },
    )
    assert acc_res.status_code == 200, acc_res.text
    spawned = acc_res.json()["spawned_task"]

    ana_fam_2 = auth_client.get("/api/family").json()
    assert ana_fam_2["sent_requests"][0]["sender_status"] == "scheduled"

    eri_today = eri.get("/api/today").json()
    matched_tasks = [t for t in eri_today["tasks"] if t["task_id"] == spawned["task_id"]]
    assert len(matched_tasks) == 1 and matched_tasks[0]["sender_name"] == "Ana"

    comp_res = eri.post(
        f"/api/tasks/{spawned['task_id']}/complete",
        json={"idempotency_key": "fam-comp-1"},
    )
    assert comp_res.status_code == 200, comp_res.text

    ana_fam_3 = auth_client.get("/api/family").json()
    assert ana_fam_3["sent_requests"][0]["sender_status"] == "done"
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 100


def test_t1_fa09_task_request_counter_propose_and_decline_with_reason(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]

    r1 = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Clean garage", "estimated_minutes": 60, "suggested_date": "2026-11-16"},
    ).json()["task_request"]
    r2 = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Assemble shelf", "estimated_minutes": 45, "suggested_date": "2026-11-16"},
    ).json()["task_request"]

    cp_res = eri.post(
        f"/api/family/requests/{r1['request_id']}/decide",
        json={"decision": "counter_propose", "counter_proposed_date": "2026-11-25"},
    )
    assert cp_res.status_code == 200, cp_res.text
    assert cp_res.json()["task_request"]["status"] == "counter_proposed"
    assert cp_res.json()["task_request"]["counter_proposed_date"] == "2026-11-25"

    dec_res = eri.post(
        f"/api/family/requests/{r2['request_id']}/decide",
        json={"decision": "decline", "decline_reason": "underestimated_time"},
    )
    assert dec_res.status_code == 200, dec_res.text
    assert dec_res.json()["task_request"]["status"] == "declined"
    assert dec_res.json()["task_request"]["decline_reason"] == "underestimated_time"


def test_t1_fa09_default_privacy_sharing_omits_five_private_fields(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    eri_cats = eri.category_map()
    self_id = eri_cats["Self-improvement"]["category_id"]

    t = eri.post(
        "/api/tasks",
        json={"title": "Surprise birthday party", "category_id": self_id, "planned_date": "2026-11-16"},
    ).json()["task"]
    eri.post(
        f"/api/tasks/{t['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "low_energy"},
    )
    eri.post("/api/log", json={"category_id": self_id, "minutes": 25, "idempotency_key": "priv-1"})
    goal = eri.post(
        "/api/goals",
        json={"title": "Weight Goal", "why": "Health", "target_date": "2027-02-01"},
    ).json()["goal"]
    metric = eri.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 74.0, "target": 68.0, "cadence": "weekly"},
    ).json()["metric"]
    eri.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 71.2})

    fam_res = auth_client.get("/api/family")
    assert fam_res.status_code == 200, fam_res.text
    raw_body = fam_res.text
    assert "Surprise birthday party" not in raw_body
    assert "71.2" not in raw_body

    eri_card = next(m for m in fam_res.json()["members"] if m["user_id"] == eri_uid)
    for forbidden_key in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert forbidden_key not in eri_card, f"Private key {forbidden_key} leaked in default card"


def test_t1_fa09_opt_in_privacy_sharing_exposes_only_enabled_fields(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    self_id = eri.category_map()["Self-improvement"]["category_id"]

    t = eri.post(
        "/api/tasks",
        json={"title": "Private note task", "category_id": self_id, "planned_date": "2026-11-16"},
    ).json()["task"]
    eri.post(
        f"/api/tasks/{t['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "distracted"},
    )

    # Create one private objective (never shared) and one household objective (shared, optional measurements).
    priv_plan = eri.post(
        "/api/goals/plan",
        json={
            "title": "Private Weight Cut",
            "why": "Personal",
            "target_date": "2027-03-01",
            "visibility": "private",
            "metrics": [
                {
                    "name": "Secret Weight",
                    "unit": "kg",
                    "direction": "decrease",
                    "baseline": 82.0,
                    "target": 76.0,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    eri.post(
        f"/api/metrics/{priv_plan['metrics'][0]['metric_id']}/measurements",
        json={"value": 79.4},
    )

    hh_plan = eri.post(
        "/api/goals/plan",
        json={
            "title": "Shared Half-Marathon",
            "why": "Run together",
            "target_date": "2027-03-01",
            "visibility": "household",
            "share_measurements_with_household": True,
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
    eri.post(
        f"/api/metrics/{hh_plan['metrics'][0]['metric_id']}/measurements",
        json={"value": 12.5},
    )

    upd = eri.update_sharing(
        share_discipline_score=True,
        share_postpone_reasons=True,
        share_execution_summary=True,
    )
    assert upd.status_code == 200, upd.text

    fam_res = auth_client.get("/api/family")
    assert "Private Weight Cut" not in fam_res.text
    assert "79.4" not in fam_res.text
    eri_card = next(m for m in fam_res.json()["members"] if m["user_id"] == eri_uid)
    assert "discipline_score" in eri_card
    assert "postpone_reasons" in eri_card
    assert "execution_summary" in eri_card
    assert "plan_vs_actual_summary" not in eri_card
    shared_titles = [o["title"] for o in eri_card["shared_objectives"]]
    assert shared_titles == ["Shared Half-Marathon"]
    assert eri_card["shared_objectives"][0]["measurements"]
    for still_private in ("measurements", "task_titles", "time_entries"):
        assert still_private not in eri_card

    upd_meas = eri.update_sharing(share_measurements=True)
    assert upd_meas.status_code == 200, upd_meas.text
    fam_res_2 = auth_client.get("/api/family")
    # Even with legacy share_measurements=True, private objectives stay strictly excluded.
    assert "Private Weight Cut" not in fam_res_2.text
    assert "79.4" not in fam_res_2.text
    eri_card_2 = next(m for m in fam_res_2.json()["members"] if m["user_id"] == eri_uid)
    assert "measurements" in eri_card_2
    assert any(m["value"] == 12.5 for m in eri_card_2["measurements"])
    for still_private in ("task_titles", "time_entries"):
        assert still_private not in eri_card_2


def test_t1_fa09_self_service_data_export_and_account_deletion(
    auth_client: StrideE2EClient,
) -> None:
    exp_res = auth_client.get("/api/me/export")
    assert exp_res.status_code == 200, exp_res.text
    bundle = exp_res.json()
    expected_keys = {
        "user",
        "categories",
        "activities",
        "tasks",
        "time_entries",
        "daily_rollups",
        "habit_month_rollups",
        "score_events",
        "goals",
        "metrics",
        "measurements",
        "checkpoints",
    }
    assert expected_keys.issubset(set(bundle.keys()))
    assert "budget" not in bundle

    del_res = auth_client.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_res.status_code == 200, del_res.text
    assert del_res.json()["status"] == "deleted"

    sess = auth_client.get("/api/auth/session").json()
    assert sess["authenticated"] is False
    assert auth_client.get("/api/today").status_code == 401


# ===========================================================================
# FA10: VAPID Web Push, SMTP Email, Quiet Hours, OIDC Cron & Calendar (6)
# ===========================================================================


def test_t1_fa10_web_push_subscription_and_morning_cron_delivery_outside_quiet_hours(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "UTC", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _enable_reminder_channels(auth_client, ["web_push"])

    sub_res = auth_client.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/sub/ana-1",
            "keys": {"p256dh": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFg", "auth": "UUxI4O8-FbRouAevSmBQ6o"},
        },
    )
    assert sub_res.status_code == 200, sub_res.text
    assert sub_res.json()["subscription_id"]

    e2e_harness.clock.set_local("2026-11-16", "08:00", "UTC")
    cron_res = e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200, cron_res.text
    body = cron_res.json()
    assert body["dispatched_count"] >= 1
    assert body["suppressed_quiet_hours_count"] == 0
    assert any("ana-1" in item["endpoint"] for item in e2e_harness.fake_push.sent)


def test_t1_fa10_smtp_email_reminder_channel_delivery(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "UTC", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _enable_reminder_channels(auth_client, ["email"])

    e2e_harness.clock.set_local("2026-11-16", "12:30", "UTC")
    cron_res = e2e_harness.trigger_cron("midday", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200, cron_res.text
    assert cron_res.json()["dispatched_count"] >= 1
    assert len(e2e_harness.fake_email.sent) >= 1
    assert "ana@example.com" in str(e2e_harness.fake_email.sent[0]["to"])


def test_t1_fa10_quiet_hours_midnight_wrap_suppression_at_2300_vs_0800(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "UTC", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _enable_reminder_channels(auth_client, ["email"])

    e2e_harness.clock.set_local("2026-11-16", "23:00", "UTC")
    night_res = e2e_harness.trigger_cron("evening").json()
    assert night_res["dispatched_count"] == 0
    assert night_res["suppressed_quiet_hours_count"] == 1
    assert len(e2e_harness.fake_email.sent) == 0

    e2e_harness.clock.set_local("2026-11-17", "08:00", "UTC")
    morn_res = e2e_harness.trigger_cron("morning").json()
    assert morn_res["dispatched_count"] >= 1
    assert morn_res["suppressed_quiet_hours_count"] == 0
    assert len(e2e_harness.fake_email.sent) >= 1


def test_t1_fa10_oidc_cron_authenticated_across_all_three_windows(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _ = auth_client
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    for window in ("morning", "midday", "evening"):
        res = e2e_harness.trigger_cron(window, bearer_token=VALID_CRON_OIDC_TOKEN)
        assert res.status_code == 200, res.text
        assert res.json()["window"] == window


def test_t1_fa10_stateless_google_calendar_template_link(
    auth_client: StrideE2EClient,
) -> None:
    start_res = auth_client.get("/api/auth/google/start", follow_redirects=False)
    scope_q = parse_qs(urlparse(start_res.headers["location"]).query)["scope"][0]
    assert "calendar" not in scope_q.lower()

    res = auth_client.get(
        "/api/calendar/link?title=Deep+Work&date=2026-11-22&start_hhmm=09:00&minutes=60"
    )
    assert res.status_code == 200, res.text
    gcal_url = res.json()["google_calendar_url"]
    parsed_gcal = urlparse(gcal_url)
    gcal_q = parse_qs(parsed_gcal.query)
    assert f"{parsed_gcal.scheme}://{parsed_gcal.netloc}{parsed_gcal.path}" == (
        "https://calendar.google.com/calendar/render"
    )
    assert gcal_q.get("action") == ["TEMPLATE"]
    assert gcal_q.get("text") == ["Deep Work"]
    assert "/" in gcal_q.get("dates", [""])[0]

    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym Block", "category_id": self_id, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    act_link = auth_client.get(
        f"/api/calendar/link?activity_id={gym['activity_id']}&date=2026-11-22&start_hhmm=09:00&minutes=45"
    )
    assert act_link.status_code == 200, act_link.text
    act_q = parse_qs(urlparse(act_link.json()["google_calendar_url"]).query)
    assert "Gym Block" in act_q.get("text", [""])[0]


def test_t1_fa10_stateless_rfc5545_ics_calendar_download(
    auth_client: StrideE2EClient,
) -> None:
    res = auth_client.get(
        "/api/calendar/ics?title=Weekly+Review&date=2026-11-22&start_hhmm=18:00&minutes=30"
    )
    assert res.status_code == 200, res.text
    assert res.headers.get("content-type", "").startswith("text/calendar")
    body = res.text
    assert "\r\n" in body
    unfolded = body.replace("\r\n ", "").replace("\r\n\t", "")
    for token in (
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        "UID:",
        "DTSTAMP:",
        "SUMMARY:Weekly Review",
        "END:VEVENT",
        "END:VCALENDAR",
    ):
        assert token in unfolded, f"Missing RFC 5545 token {token!r} in .ics output"
    assert re.search(r"^DTSTART(?:;TZID=[^:\r\n]+)?:\d{8}T\d{6}Z?\r?$", unfolded, re.MULTILINE)
    assert re.search(r"^DTEND(?:;TZID=[^:\r\n]+)?:\d{8}T\d{6}Z?\r?$", unfolded, re.MULTILINE)
