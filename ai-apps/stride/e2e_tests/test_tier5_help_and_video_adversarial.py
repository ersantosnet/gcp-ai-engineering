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
"""Tier 5 White-Box Adversarial Tests: Help Center, Scanners, Layout & Pytest Integration."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

from e2e_tests.conftest import E2EHarness, StrideE2EClient
from e2e_tests.help_suite.helpers import (
    EXPECTED_SW_CACHE_NAME,
    EXPECTED_SW_PRECACHE_COUNT,
    live_stride_http_bridge,
    run_node_esm,
)
from tests import test_static_scan as tss

STRIDE_ROOT = Path(__file__).resolve().parents[1]

_FILE_SCHEME = "file:" + "//"

CANONICAL_PY_HEADER = [
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)",
    "# SPDX-License-Identifier: Apache-2.0",
    "#",
    '# Licensed under the Apache License, Version 2.0 (the "License");',
    "# you may not use this file except in compliance with the License.",
    "# You may obtain a copy of the License at",
    "#",
    "#     https://www.apache.org/licenses/LICENSE-2.0",
    "#",
    "# Unless required by applicable law or agreed to in writing, software",
    '# distributed under the License is distributed on an "AS IS" BASIS,',
    "# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.",
    "# See the License for the specific language governing permissions and",
    "# limitations under the License.",
]


# ===========================================================================
# Challenger 2 — Help Collection, Scanners & Main Pytest Integration
# ===========================================================================


def test_adv_t5_c2_01_main_pytest_collects_all_help_suite_and_adversarial_items() -> None:
    """Verify bare pytest integrates all 79 Help E2E functions without suite duplication."""
    pyproject = tomllib.loads((STRIDE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_opts = pyproject["tool"]["pytest"]["ini_options"]
    assert pytest_opts["testpaths"] == ["tests", "e2e_tests"]
    assert "python_files" not in pytest_opts

    reexport_path = STRIDE_ROOT / "e2e_tests" / "test_help_and_video_e2e.py"
    assert reexport_path.is_file(), "Missing e2e_tests/test_help_and_video_e2e.py collector"

    expected_names: list[str] = []
    for mod_file in sorted((STRIDE_ROOT / "e2e_tests" / "help_suite").glob("suite_tier*.py")):
        tree = ast.parse(mod_file.read_text(encoding="utf-8"))
        expected_names.extend(
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    assert len(expected_names) == 79
    assert len(expected_names) == len(set(expected_names))

    reexport_tree = ast.parse(reexport_path.read_text(encoding="utf-8"))
    imported_names: set[str] = set()
    dunder_all: list[str] = []
    for node in reexport_tree.body:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "e2e_tests.help_suite.suite_tier"
        ):
            for alias in node.names:
                assert alias.name != "*", "Wildcard F403 re-exports are forbidden"
                imported_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    assert isinstance(node.value, (ast.List, ast.Tuple))
                    dunder_all = [
                        elt.value
                        for elt in node.value.elts
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    ]

    assert imported_names == set(expected_names)
    assert dunder_all == sorted(expected_names)


def test_adv_t5_c2_08_static_inventory_excludes_retired_video_and_enforces_31_entry_v4_sw() -> None:
    """Verify retired video/prototype assets are absent and sw.js enforces 31-entry stride-pwa-v4."""
    assert not (STRIDE_ROOT / "video").exists()
    assert not (STRIDE_ROOT / "static" / "media").exists()
    assert not (STRIDE_ROOT / "static" / "prototype.html").exists()
    assert not (STRIDE_ROOT / "static" / "js" / "prototype.js").exists()
    assert sorted(p.name for p in (STRIDE_ROOT / "static").glob("*.html")) == ["index.html"]

    sw_src = (STRIDE_ROOT / "static" / "sw.js").read_text("utf-8")
    assert EXPECTED_SW_CACHE_NAME in sw_src
    sw_urls = tss._extract_sw_precache_urls(sw_src)
    assert len(sw_urls) == tss.EXPECTED_PRECACHE_COUNT == EXPECTED_SW_PRECACHE_COUNT == 31
    assert "/static/js/views/checkins.js" in sw_urls
    assert "/static/js/views/wizard.js" in sw_urls
    assert "/static/js/views/checkpoint.js" in sw_urls
    assert all(
        not u.endswith(".mp4") and not u.endswith(".vtt") and "/prototype.html" not in u
        for u in sw_urls
    )


def test_adv_t5_c2_13_all_four_activity_kinds_in_today_and_quick_log_sheet_keep_zero_pill_clutter() -> None:
    """Mount duration, count, yes_no, and avoid activities and verify 0 ? leaks in .pill-row."""
    res = run_node_esm(
        r"""
        import { renderTodayView } from "./views/today.js";
        import { openQuickLogSheet } from "./ui/sheet.js";

        const doc = createMemoryDocument();
        const cToday = el("section", { id: "panel-today" }, [], doc);
        const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
        doc.body.appendChild(cToday);
        doc.body.appendChild(sheet);

        const activities = [
          { activity_id: "a1", title: "Write", category_id: "c1", kind: "duration", daily_target: 60, quick_increments: [15, 30], minimum_version: "2m outline" },
          { activity_id: "a2", title: "Water", category_id: "c1", kind: "count", daily_target: 8, quick_increments: [1, 2], minimum_version: "1 glass" },
          { activity_id: "a3", title: "Stretch", category_id: "c1", kind: "yes_no", daily_target: 1, minimum_version: "2 breaths" },
          { activity_id: "a4", title: "No Sugar", category_id: "c1", kind: "avoid", daily_target: 1, minimum_version: "Herbal tea" },
        ];
        renderTodayView(cToday, {
          data: {
            local_date: "2026-11-22",
            hard_task: { task_id: "t1", title: "Tax prep", estimated_minutes: 30 },
            activities,
            tasks: [{ task_id: "t1", title: "Tax prep", category_id: "c1", status: "todo" }],
          },
          state: {},
          actions: {},
          doc,
        });
        openQuickLogSheet({
          activities,
          categories: [{ category_id: "c1", name: "Core", color: "#2F66D0" }],
          localDate: "2026-11-22",
        }, doc);

        const modeActionCounts = [];
        const pillRows = sheet.querySelectorAll(".pill-row");
        for (const actBtn of pillRows[0].querySelectorAll("button")) {
          actBtn.click();
          modeActionCounts.push(sheet.querySelectorAll(".pill-row").at(-1).querySelectorAll("button").length);
        }
        pillRows[1].querySelectorAll("button")[0].click();
        modeActionCounts.push(sheet.querySelectorAll(".pill-row").at(-1).querySelectorAll("button").length);

        const pillTipLeaks = doc
          .querySelectorAll(".pill-row")
          .reduce((n, r) => n + r.querySelectorAll(".help-tip-anchor").length, 0);
        const todayTopics = cToday
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"))
          .sort();
        const sheetTopics = sheet
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"));

        emitResult({ modeActionCounts, pillTipLeaks, todayTopics, sheetTopics });
        """
    )
    assert res["pillTipLeaks"] == 0
    assert all(c >= 2 for c in res["modeActionCounts"])
    assert res["todayTopics"] == [
        "discipline-score",
        "execution-reality",
        "hard-task-timer",
        "quick-logging",
    ]
    assert res["sheetTopics"] == ["quick-logging"]


def test_adv_t5_c2_14_empty_and_null_views_render_exact_help_topic_sets_not_vacuous_subsets() -> None:
    """Assert exact help-tip topic lists across empty/null Today, Check-ins, Goals, Family, and Me."""
    res = run_node_esm(
        r"""
        import { renderTodayView } from "./views/today.js";
        import { renderCheckinsView } from "./views/checkins.js";
        import { renderGoalsView } from "./views/goals.js";
        import { renderFamilyView } from "./views/family.js";
        import { renderMeView } from "./views/me.js";

        const doc = createMemoryDocument();
        const sections = ["today", "checkins", "goals", "family", "me"].map((k) => {
          const s = el("section", { id: `empty-${k}` }, [], doc);
          doc.body.appendChild(s);
          return s;
        });
        renderTodayView(sections[0], {
          data: { local_date: "2026-11-22", hard_task: null, activities: [], tasks: [] },
          state: {},
          actions: {},
          doc,
        });
        renderCheckinsView(sections[1], {
          data: { due_checkpoints: [], objectives: [], weekly_review: null },
          state: {},
          actions: {},
          doc,
        });
        renderGoalsView(sections[2], { data: { goals: [] }, state: {}, actions: {}, doc });
        renderFamilyView(sections[3], { data: { household: null }, state: {}, actions: {}, doc });
        renderMeView(sections[4], { data: { user: {}, categories: [] }, actions: {}, doc });

        const topicsOf = (s) =>
          s.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")).sort();
        const allIds = doc.querySelectorAll("[id]").map((n) => n.id);
        emitResult({
          today: topicsOf(sections[0]),
          checkins: topicsOf(sections[1]),
          goals: topicsOf(sections[2]),
          family: topicsOf(sections[3]),
          me: topicsOf(sections[4]),
          totalIds: allIds.length,
          uniqueIds: new Set(allIds).size,
        });
        """
    )
    assert res["today"] == [
        "discipline-score",
        "execution-reality",
        "hard-task-timer",
        "quick-logging",
    ]
    assert res["checkins"] == [
        "checkpoints-and-diagnosis",
        "if-then-and-recovery",
        "sunday-weekly-review",
    ]
    assert res["goals"] == ["objectives-and-phases"]
    assert res["family"] == ["task-requests"]
    assert res["me"] == ["points-freezes-sharing"]
    assert res["totalIds"] == res["uniqueIds"]


def test_adv_t5_c2_15_unauthenticated_sign_in_help_round_trip_strictly_restores_auth_gate(
    anon_client: StrideE2EClient,
) -> None:
    """Strictly verify unauthenticated Sign-In -> #help-open-btn -> #help-back-btn without vacuous ifs."""
    unauth_html = anon_client.get("/").text
    with live_stride_http_bridge(anon_client) as anon_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            const fetchedPaths = [];
            installBridgeFetch(PAYLOAD.baseUrl);
            const origFetch = globalThis.fetch;
            globalThis.fetch = async (url, init) => {
              fetchedPaths.push(String(url));
              return origFetch(url, init);
            };
            await bootStrideApp(doc, win);
            await flushAsync();

            const helpBtn = doc.getElementById("help-open-btn");
            const viewRoot = doc.getElementById("view-root");
            const primaryNav = doc.getElementById("primary-nav");

            const beforeClick = {
              signInTitle: doc.getElementById("app-page-title").textContent,
              helpBtnExists: Boolean(helpBtn),
              helpBtnVisible: Boolean(helpBtn && !isElementHidden(helpBtn)),
              navHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              videoAbsentBefore: doc.querySelectorAll("video").length === 0,
            };

            helpBtn.click();
            await flushAsync();

            const backBtn = doc.getElementById("help-back-btn");
            const inHelp = {
              helpTitle: doc.getElementById("app-page-title").textContent,
              navStillHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              zeroVideos: doc.querySelectorAll("video").length === 0,
              articleCount: viewRoot.querySelectorAll(".help-article-card").length,
              backBtnExists: Boolean(backBtn),
            };

            backBtn.click();
            await flushAsync();

            const afterBack = {
              restoredTitle: doc.getElementById("app-page-title").textContent,
              zeroVideosAfterBack: doc.querySelectorAll("video").length === 0,
              navStillHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              todayFetches: fetchedPaths.filter((p) => p.includes("/api/today")).length,
            };
            emitResult({ beforeClick, inHelp, afterBack });
            """,
            payload={"baseUrl": anon_url, "html": unauth_html},
        )
    assert res["beforeClick"] == {
        "signInTitle": "Sign in to Stride",
        "helpBtnExists": True,
        "helpBtnVisible": True,
        "navHidden": True,
        "videoAbsentBefore": True,
    }
    assert res["inHelp"] == {
        "helpTitle": "Help Center",
        "navStillHidden": True,
        "zeroVideos": True,
        "articleCount": 9,
        "backBtnExists": True,
    }
    assert res["afterBack"] == {
        "restoredTitle": "Sign in to Stride",
        "zeroVideosAfterBack": True,
        "navStillHidden": True,
        "todayFetches": 0,
    }


def test_adv_t5_c2_16_all_stride_files_enforce_canonical_apache_header_and_readme_accuracy() -> None:
    """Verify 14-line Eri Santos Apache-2.0 headers, zero file-scheme URIs, and accurate README counts."""
    skip_dirs = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    py_files = sorted(
        p for p in STRIDE_ROOT.rglob("*.py") if not (set(p.parts) & skip_dirs)
    )
    assert len(py_files) >= 54
    for p in py_files:
        lines = p.read_text(encoding="utf-8").splitlines()
        assert lines[:14] == CANONICAL_PY_HEADER, f"Non-canonical 14-line header in {p}"

    for p in sorted(STRIDE_ROOT.rglob("*")):
        if not p.is_file() or (set(p.parts) & skip_dirs):
            continue
        if p.suffix.lower() in {".png", ".mp4", ".wav", ".ico", ".woff2"}:
            continue
        # Skip gitignored local SQLite artifacts (e.g. stride_dev.db created by `python -m stride.main`).
        if p.suffix.lower() in {".db", ".sqlite", ".sqlite3"} or p.name.endswith(
            ("-wal", "-shm", "-journal")
        ):
            continue
        txt = p.read_text(encoding="utf-8")
        assert _FILE_SCHEME not in txt, f"Forbidden literal file-scheme URI in {p}"
        if p.suffix in {".js", ".mjs", ".css"}:
            head = "\n".join(txt.splitlines()[:5])
            assert "Copyright 2026 Eri Santos" in head, f"Missing personal copyright in {p}"
            assert "SPDX-License-Identifier: Apache-2.0" in head, f"Missing SPDX tag in {p}"

    readme_txt = (STRIDE_ROOT / "README.md").read_text(encoding="utf-8")
    assert "140 test functions / 144 collected items" not in readme_txt, (
        "Stale pre-M4 E2E test count comment remains in ai-apps/stride/README.md"
    )


# ===========================================================================
# Challenger 1 — Dual-Backend Live Activity Kinds, Self-Loop & Dev-Login
# Recovery, Media Verb/Range Matrix, and 375px Chromium Formula Layout (4)
# ===========================================================================


def test_adv_live_four_activity_kinds_pill_rows_and_quick_log_sheet_zero_tooltips(
    dual_backend_harness: E2EHarness,
) -> None:
    """Seed all 4 activity kinds on SQLite & Firestore, round-trip POST /api/log, and assert 0 pill-row tooltips."""
    dual_backend_harness.clock.set_local("2026-11-22", "11:00", "UTC")
    actor = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cats = actor.category_map()
    core_cat_id = cats["Core work"]["category_id"]
    self_cat_id = cats["Self-improvement"]["category_id"]

    seeded_specs = [
        {
            "title": "Deep focus sprint",
            "category_id": core_cat_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30, 60],
            "minimum_version": "2-min outline",
        },
        {
            "title": "Hydration glasses",
            "category_id": self_cat_id,
            "kind": "count",
            "daily_target": 8,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [1, 2],
            "minimum_version": "1 sip",
        },
        {
            "title": "Morning mobility",
            "category_id": self_cat_id,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2 shoulder rolls",
        },
        {
            "title": "Zero doomscrolling",
            "category_id": self_cat_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "Phone in hallway",
        },
    ]
    created_ids: dict[str, str] = {}
    for spec in seeded_specs:
        resp = actor.post("/api/activities", json=spec)
        assert resp.status_code == 200, resp.text
        created_ids[spec["kind"]] = resp.json()["activity"]["activity_id"]

    today_payload = actor.get("/api/today").json()
    me_payload = actor.get("/api/me").json()
    assert {a["kind"] for a in today_payload["activities"]} >= {
        "duration",
        "count",
        "yes_no",
        "avoid",
    }

    with live_stride_http_bridge(actor) as bridge_url:
        probe = run_node_esm(
            r"""
            import { renderTodayView } from "./views/today.js";
            import { openQuickLogSheet } from "./ui/sheet.js";
            import { makeIdempotencyKey } from "./api.js";

            installBridgeFetch(PAYLOAD.baseUrl);
            const doc = createMemoryDocument();
            const todaySection = el("section", { id: "panel-today" }, [], doc);
            const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
            doc.body.appendChild(todaySection);
            doc.body.appendChild(sheet);

            const submittedPayloads = [];
            async function submitLiveLog(wire) {
              const body = { ...wire };
              delete body.title;
              if (!body.idempotency_key) {
                body.idempotency_key = makeIdempotencyKey("t5");
              }
              const res = await fetch("/api/log", {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  "X-CSRF-Token": PAYLOAD.csrfToken,
                },
                body: JSON.stringify(body),
              });
              if (!res.ok) {
                throw new Error(`POST /api/log failed (${res.status}): ${await res.text()}`);
              }
              const json = await res.json();
              submittedPayloads.push({ wire: body, status: res.status, points: json.points_awarded });
            }

            const pendingPromises = [];
            renderTodayView(todaySection, {
              data: PAYLOAD.today,
              state: {},
              actions: {
                onQuickLog: (p) => {
                  pendingPromises.push(submitLiveLog(p));
                },
              },
              doc,
            });

            openQuickLogSheet(
              {
                activities: PAYLOAD.today.activities,
                categories: PAYLOAD.me.categories,
                localDate: PAYLOAD.today.local_date,
                onSubmitLog: (p) => {
                  pendingPromises.push(submitLiveLog(p));
                },
              },
              doc
            );

            const allTodayButtons = todaySection
              .querySelectorAll(".pill-row")
              .flatMap((row) => row.querySelectorAll("button"));
            const allTodayBtnTexts = allTodayButtons.map((b) => b.textContent.trim());

            const allSheetBtnTexts = [];
            const sheetActivityChips = sheet.querySelectorAll(".pill-row")[0]?.querySelectorAll("button") || [];
            for (const chip of sheetActivityChips) {
              chip.click();
              const actionBtns =
                sheet
                  .querySelectorAll(".pill-row")
                  .at(-1)
                  ?.querySelectorAll("button") || [];
              for (const b of actionBtns) {
                allSheetBtnTexts.push(b.textContent.trim());
              }
            }

            const activityCards = todaySection.querySelectorAll(".activity-card");
            const countCard = activityCards.find((c) => c.textContent.includes("Hydration glasses"));
            const yesNoCard = activityCards.find((c) => c.textContent.includes("Morning mobility"));
            const countPlusOneBtn = countCard
              ?.querySelectorAll("button")
              .find((b) => b.textContent.trim() === "+1");
            const yesNoDoneBtn = yesNoCard
              ?.querySelectorAll("button")
              .find((b) => b.textContent.trim() === "Done");

            if (!countPlusOneBtn || !yesNoDoneBtn) {
              throw new Error(
                "Missing +1 or Done pill buttons in rendered Today view: " +
                  JSON.stringify(allTodayBtnTexts)
              );
            }
            countPlusOneBtn.click();
            yesNoDoneBtn.click();
            await Promise.all(pendingPromises);

            const pillTooltipLeaks = doc
              .querySelectorAll(".pill-row")
              .reduce(
                (acc, row) =>
                  acc +
                  row.querySelectorAll(".help-tip-btn").length +
                  row.querySelectorAll(".help-tip-anchor").length,
                0
              );

            emitResult({
              allTodayBtnTexts,
              allSheetBtnTexts,
              submittedCount: submittedPayloads.length,
              pillTooltipLeaks,
            });
            """,
            payload={
                "baseUrl": bridge_url,
                "csrfToken": actor.csrf_token,
                "today": today_payload,
                "me": me_payload,
            },
        )

    assert probe["pillTooltipLeaks"] == 0
    assert probe["submittedCount"] == 2
    btn_texts = set(probe["allTodayBtnTexts"])
    sheet_btn_texts = set(probe["allSheetBtnTexts"])
    assert {"+15 min", "+1", "Done", "Kept", "Log slip"}.issubset(btn_texts)
    assert {"+15 min", "+1 count", "Done", "Kept today", "Log slip"}.issubset(sheet_btn_texts)
    assert any(t.startswith("2-min:") for t in btn_texts)

    refreshed = actor.get("/api/today").json()
    by_id = {a["activity_id"]: a for a in refreshed["activities"]}
    assert by_id[created_ids["count"]]["logged_today_count"] == 1
    assert by_id[created_ids["yes_no"]]["is_met_today"] is True
    assert by_id[created_ids["yes_no"]]["today_outcome"] == "done"


def test_adv_unauthenticated_repeat_help_open_back_and_dev_login_recovery(
    e2e_harness: E2EHarness,
) -> None:
    """Verify anonymous double #help-open-btn, corrupted previousTab='help' Back guard, and dev-login recovery."""
    e2e_harness.clock.set_local("2026-11-22", "09:30", "UTC")
    actor = e2e_harness.make_actor(scheme="http")
    shell_html = actor.get("/").text

    with live_stride_http_bridge(actor) as bridge_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const { appStore } = await import("./store.js");

            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);

            await bootStrideApp(doc, win);
            await flushAsync();

            const helpOpenBtn = doc.getElementById("help-open-btn");
            const primaryNav = doc.getElementById("primary-nav");
            const titleEl = doc.getElementById("app-page-title");

            helpOpenBtn.click();
            await flushAsync();
            helpOpenBtn.click();
            await flushAsync();

            const afterDoubleOpen = {
              title: titleEl.textContent,
              navHidden: isElementHidden(primaryNav),
              activeTab: appStore.getState().activeTab,
              previousTab: appStore.getState().previousTab,
            };

            appStore.setState({ previousTab: "help" });
            const backBtn = doc.getElementById("help-back-btn");
            backBtn.click();
            await flushAsync();

            const afterCorruptedBack = {
              title: titleEl.textContent,
              navHidden: isElementHidden(primaryNav),
              activeTab: appStore.getState().activeTab,
              videoUnmounted: doc.getElementById("stride-help-video") === null,
            };

            const anaBtn = doc.querySelector('[data-user-id="user_ana"]');
            if (!anaBtn) {
              throw new Error("Expected [data-user-id='user_ana'] dev persona button on Sign-In view");
            }
            anaBtn.click();
            await flushAsync(12);

            const afterDevLogin = {
              authenticated: appStore.getState().authenticated,
              activeTab: appStore.getState().activeTab,
              navHidden: isElementHidden(primaryNav),
              title: titleEl.textContent,
            };

            emitResult({ afterDoubleOpen, afterCorruptedBack, afterDevLogin });
            """,
            payload={"baseUrl": bridge_url, "html": shell_html},
        )

    assert res["afterDoubleOpen"] == {
        "title": "Help Center",
        "navHidden": True,
        "activeTab": "help",
        "previousTab": "today",
    }
    assert res["afterCorruptedBack"] == {
        "title": "Sign in to Stride",
        "navHidden": True,
        "activeTab": "today",
        "videoUnmounted": True,
    }
    assert res["afterDevLogin"]["authenticated"] is True
    assert res["afterDevLogin"]["activeTab"] == "today"
    assert res["afterDevLogin"]["navHidden"] is False
    assert res["afterDevLogin"]["title"] not in {"Sign in to Stride", "Help Center"}
    assert "Nov" in res["afterDevLogin"]["title"] or "2026" in res["afterDevLogin"]["title"]


def test_adv_bff_static_assets_options_head_405_and_404_security_headers(
    anon_client: StrideE2EClient,
) -> None:
    """Verify GET 200, OPTIONS 204, HEAD 405, and 404 headers across static routes and retired paths."""
    static_routes = (
        "/",
        "/manifest.webmanifest",
        "/sw.js",
        "/static/js/views/help.js",
        "/static/icons/icon-192.png",
    )
    for route in static_routes:
        get_resp = anon_client.get(route)
        assert get_resp.status_code == 200, f"GET {route} failed: {get_resp.status_code}"
        csp_get = get_resp.headers.get("content-security-policy", "")
        assert "media-src 'self'" in csp_get
        assert tss.validate_csp_header(csp_get) == []
        assert get_resp.headers.get("x-content-type-options") == "nosniff"

        opt_resp = anon_client.request("OPTIONS", route)
        assert opt_resp.status_code == 204
        assert opt_resp.headers.get("allow") == "GET, POST, OPTIONS"
        assert "no-store" not in opt_resp.headers.get("cache-control", "").lower()
        assert tss.validate_csp_header(opt_resp.headers.get("content-security-policy", "")) == []
        assert opt_resp.headers.get("x-content-type-options") == "nosniff"

        head_resp = anon_client.request("HEAD", route)
        assert head_resp.status_code == 405
        assert head_resp.headers.get("allow") == "GET, POST, OPTIONS"
        assert tss.validate_csp_header(head_resp.headers.get("content-security-policy", "")) == []
        assert head_resp.headers.get("x-content-type-options") == "nosniff"

    for gone_route in ("/prototype.html", "/static/media/stride-overview-30s.mp4"):
        gone_resp = anon_client.get(gone_route)
        assert gone_resp.status_code == 404
        assert tss.validate_csp_header(gone_resp.headers.get("content-security-policy", "")) == []
        assert gone_resp.headers.get("x-content-type-options") == "nosniff"


def test_adv_help_formula_box_375px_wrapping_all_guides_expanded(
    anon_client: StrideE2EClient,
    tmp_path: Path,
) -> None:
    """Verify .help-formula-box CSS rules and 375x812 headless Chromium layout with all 9 guides open."""
    views_css = (STRIDE_ROOT / "static" / "css" / "views.css").read_text(encoding="utf-8")
    box_match = re.search(r"\.help-formula-box\s*\{([^}]*)\}", views_css)
    copy_match = re.search(r"\.help-formula-box__copy\s*\{([^}]*)\}", views_css)
    assert box_match is not None, "Missing .help-formula-box rule in static/css/views.css"
    assert copy_match is not None, "Missing .help-formula-box__copy rule in static/css/views.css"
    assert re.search(r"min-width\s*:\s*0\b", box_match.group(1)), (
        ".help-formula-box must set min-width: 0"
    )
    assert re.search(r"min-width\s*:\s*0\b", copy_match.group(1)), (
        ".help-formula-box__copy must set min-width: 0"
    )
    assert re.search(r"overflow-wrap\s*:\s*(?:anywhere|break-word)\b", copy_match.group(1)), (
        ".help-formula-box__copy must set overflow-wrap: anywhere|break-word"
    )

    with live_stride_http_bridge(anon_client) as bridge_url:
        metrics = run_node_esm(
            r"""
            import { spawn } from "node:child_process";
            import os from "node:os";

            async function findChromium() {
              const homes = new Set([os.homedir()]);
              try {
                if (os.userInfo().homedir) homes.add(os.userInfo().homedir);
              } catch {}
              const roots = [];
              if (process.env.PLAYWRIGHT_BROWSERS_PATH) {
                roots.push(process.env.PLAYWRIGHT_BROWSERS_PATH);
              }
              for (const h of homes) {
                if (h) roots.push(path.join(h, ".cache", "ms-playwright"));
              }
              for (const root of roots) {
                const entries = await fs.promises.readdir(root).catch(() => []);
                const shells = entries
                  .filter((e) => e.startsWith("chromium_headless_shell-"))
                  .sort()
                  .reverse();
                for (const d of shells) {
                  const bin = path.join(
                    root,
                    d,
                    "chrome-headless-shell-linux64",
                    "chrome-headless-shell"
                  );
                  if (fs.existsSync(bin)) return bin;
                }
              }
              for (const sysBin of ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]) {
                if (fs.existsSync(sysBin)) return sysBin;
              }
              throw new Error("Could not locate chrome-headless-shell for 375x812 layout test");
            }

              function connectCdp(wsUrl) {
              return new Promise((resolve, reject) => {
                const ws = new WebSocket(wsUrl);
                let seq = 1;
                const pending = new Map();
                const events = new Map();
                ws.addEventListener("message", (ev) => {
                  const msg = JSON.parse(String(ev.data));
                  if (msg.id && pending.has(msg.id)) {
                    const p = pending.get(msg.id);
                    pending.delete(msg.id);
                    if (msg.error) p.reject(new Error(JSON.stringify(msg.error)));
                    else p.resolve(msg.result);
                  } else if (msg.method && events.has(msg.method)) {
                    for (const fn of [...events.get(msg.method)]) fn(msg);
                  }
                });
                ws.addEventListener("error", (err) => reject(err));
                ws.addEventListener("open", () => {
                  resolve({
                    send(method, params = {}, sessionId = undefined) {
                      const id = seq++;
                      return new Promise((res, rej) => {
                        pending.set(id, { resolve: res, reject: rej });
                        const payload = sessionId
                          ? { id, method, params, sessionId }
                          : { id, method, params };
                        ws.send(JSON.stringify(payload));
                      });
                    },
                    once(method) {
                      return new Promise((res) => {
                        const list = events.get(method) || [];
                        const handler = (m) => {
                          const idx = list.indexOf(handler);
                          if (idx >= 0) list.splice(idx, 1);
                          res(m);
                        };
                        list.push(handler);
                        events.set(method, list);
                      });
                    },
                    close() {
                      try { ws.close(); } catch {}
                    },
                  });
                });
              });
            }

            const chromiumBin = await findChromium();
            const userDataDir = path.join(PAYLOAD.tmpDir, "cdp-profile");
            const homeDir = path.join(PAYLOAD.tmpDir, "cdp-home");
            fs.mkdirSync(userDataDir, { recursive: true });
            fs.mkdirSync(homeDir, { recursive: true });

            const chromeProc = spawn(
              chromiumBin,
              [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--hide-scrollbars",
                "--window-size=375,812",
                "--remote-debugging-port=0",
                `--user-data-dir=${userDataDir}`,
                "about:blank",
              ],
              {
                env: {
                  ...process.env,
                  HOME: homeDir,
                  XDG_CONFIG_HOME: homeDir,
                  XDG_CACHE_HOME: homeDir,
                  XDG_RUNTIME_DIR: homeDir,
                },
                stdio: ["ignore", "pipe", "pipe"],
              }
            );

            let cdp = null;
            try {
              const wsUrl = await new Promise((resolve, reject) => {
                let buf = "";
                const timer = setTimeout(
                  () => reject(new Error("Timed out launching chrome-headless-shell: " + buf)),
                  12000
                );
                chromeProc.stderr.on("data", (chunk) => {
                  buf += chunk.toString("utf8");
                  const m = /DevTools listening on (ws:\/\/[^\s]+)/.exec(buf);
                  if (m) {
                    clearTimeout(timer);
                    resolve(m[1]);
                  }
                });
                chromeProc.on("exit", (code) => {
                  clearTimeout(timer);
                  reject(new Error(`chrome-headless-shell exited early (${code}): ${buf}`));
                });
              });

              cdp = await connectCdp(wsUrl);
              const { targetId } = await cdp.send("Target.createTarget", {
                url: "about:blank",
              });
              const { sessionId } = await cdp.send("Target.attachToTarget", {
                targetId,
                flatten: true,
              });
              await cdp.send("Page.enable", {}, sessionId);
              await cdp.send("Runtime.enable", {}, sessionId);
              await cdp.send(
                "Emulation.setDeviceMetricsOverride",
                { width: 375, height: 812, deviceScaleFactor: 2, mobile: true },
                sessionId
              );
              const loaded = cdp.once("Page.loadEventFired");
              await cdp.send(
                "Page.navigate",
                { url: `${PAYLOAD.baseUrl}/` },
                sessionId
              );
              await loaded;

              const evalResult = await cdp.send(
                "Runtime.evaluate",
                {
                  awaitPromise: true,
                  returnByValue: true,
                  expression: `
                    (async () => {
                      const deadline = Date.now() + 8000;
                      while (Date.now() < deadline) {
                        if (
                          document.readyState === "complete" &&
                          document.getElementById("help-open-btn") &&
                          document.querySelectorAll("#view-root *").length > 0
                        ) {
                          break;
                        }
                        await new Promise((r) => setTimeout(r, 25));
                      }
                      document.getElementById("help-open-btn").click();
                      await new Promise((r) => setTimeout(r, 80));

                      const cards = Array.from(document.querySelectorAll("details.help-article-card"));
                      for (const d of cards) {
                        d.open = true;
                      }
                      const unbroken90 =
                        "100×(w₁·d₁/D₁+w₂·d₂/D₂+w₃·d₃/D₃+w₄·d₄/D₄)/(w₁+w₂+w₃+w₄)=94.28571428571429_unbroken_token_90";
                      const copies = Array.from(document.querySelectorAll(".help-formula-box__copy"));
                      for (const c of copies) {
                        c.textContent = unbroken90;
                      }
                      void document.body.offsetHeight;
                      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

                      return {
                        cardCount: cards.length,
                        copyCount: copies.length,
                        docScrollWidth: document.documentElement.scrollWidth,
                        viewportWidth: window.innerWidth,
                        boxes: copies.map((c, idx) => ({
                          idx,
                          clientWidth: c.clientWidth,
                          scrollWidth: c.scrollWidth,
                        })),
                      };
                    })()
                  `,
                },
                sessionId
              );
              emitResult(evalResult.result.value);
            } finally {
              if (cdp) cdp.close();
              try {
                chromeProc.kill("SIGKILL");
              } catch {}
              await new Promise((resolve) => {
                if (chromeProc.exitCode !== null || chromeProc.signalCode !== null) {
                  resolve();
                } else {
                  chromeProc.once("close", () => resolve());
                  setTimeout(resolve, 2000);
                }
              });
            }
            """,
            payload={"baseUrl": bridge_url, "tmpDir": str(tmp_path)},
            timeout=35,
        )

    assert metrics["cardCount"] == 9
    assert metrics["copyCount"] == 9
    assert metrics["viewportWidth"] == 375
    assert metrics["docScrollWidth"] <= 375, (
        f"375px viewport overflowed horizontally: docScrollWidth={metrics['docScrollWidth']}"
    )
    for box in metrics["boxes"]:
        assert box["clientWidth"] > 0
        assert box["scrollWidth"] <= box["clientWidth"], (
            f"Formula box #{box['idx']} overflowed: {box}"
        )
