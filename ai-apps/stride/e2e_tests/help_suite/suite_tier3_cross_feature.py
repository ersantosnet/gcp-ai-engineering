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
"""Tier 3 opaque-box pairwise & multi-feature cross-interaction E2E suite."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from e2e_tests.conftest import (
    E2EHarness,
    StrideE2EClient,
    parse_css_theme_tokens,
    wcag_contrast_ratio,
)
from e2e_tests.help_suite.helpers import (
    EXPECTED_SW_CACHE_NAME,
    EXPECTED_SW_PRECACHE_COUNT,
    PNG_SIGNATURE,
    STATIC_DIR,
    inspect_rgba_png,
    live_stride_http_bridge,
    run_node_esm,
)


def test_help_t3_01_quick_log_sheet_popover_deeplink_closes_sheet_and_returns_to_origin_tab(
    auth_client: StrideE2EClient,
) -> None:
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]
    act_resp = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_cat, "kind": "duration", "daily_target": 60},
    )
    assert act_resp.status_code == 200
    index_html = auth_client.get("/").text

    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            const tabs = ["today", "goals", "checkins", "family", "me"];
            const outcomes = [];

            for (const originTab of tabs) {
              doc.getElementById(`nav-tab-${originTab}`).click();
              await flushAsync();
              const expectedHeading = doc.getElementById("app-page-title").textContent;

              doc.getElementById("open-log-sheet-btn").click();
              await flushAsync();
              const sheet = doc.getElementById("quick-log-sheet");
              const sheetOpened = sheet.open === true && sheet.hasAttribute("open");

              let uniqueIdsOnToday = true;
              if (originTab === "today") {
                const allIds = doc.querySelectorAll("[id]").map((n) => n.id);
                uniqueIdsOnToday = new Set(allIds).size === allIds.length;
              }

              const tipBtn = sheet.querySelector('[data-help-trigger="quick-logging"]');
              tipBtn.click();
              const popId = tipBtn.getAttribute("aria-controls");
              const popEl = doc.getElementById(popId);
              const tipOpenedCleanly =
                tipBtn.getAttribute("aria-expanded") === "true" &&
                !popEl.hasAttribute("hidden") &&
                popEl.getAttribute("style") === null;

              popEl.querySelector('[data-help-article-link="quick-logging-and-honesty"]').click();
              await flushAsync();

              const sheetClosed = sheet.open === false && !sheet.hasAttribute("open");
              const helpHeading =
                doc.getElementById("app-page-title").textContent === "Help Center";
              const zeroActiveNav =
                doc
                  .getElementById("primary-nav")
                  .querySelectorAll("[data-tab]")
                  .filter((b) => b.getAttribute("aria-current") === "page").length === 0;
              const details = doc.getElementById("help-article-quick-logging-and-honesty");
              const detailsExpanded = Boolean(
                details && details.open === true && details.hasAttribute("open")
              );
              const zeroVideo = doc.querySelectorAll("video").length === 0;

              doc.getElementById("help-back-btn").click();
              await flushAsync();
              const returnedTab =
                doc.getElementById(`nav-tab-${originTab}`).getAttribute("aria-current") === "page" &&
                doc.getElementById("app-page-title").textContent === expectedHeading;

              outcomes.push({
                originTab,
                sheetOpened,
                uniqueIdsOnToday,
                tipOpenedCleanly,
                sheetClosed,
                helpHeading,
                zeroActiveNav,
                detailsExpanded,
                zeroVideo,
                returnedTab,
              });
            }
            emitResult({ outcomes });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )

    assert len(res["outcomes"]) == 5
    for row in res["outcomes"]:
        assert all(v is True for k, v in row.items() if k != "originTab"), f"Failure in {row}"


def test_help_t3_02_topbar_help_dark_theme_persistence_category_filter_search_and_back(
    auth_client: StrideE2EClient,
) -> None:
    tokens_text = auth_client.get("/static/css/tokens.css").text
    _, dark_tokens = parse_css_theme_tokens(tokens_text)
    for fg in ("--text-primary", "--text-secondary", "--text-muted"):
        for bg in ("--bg-elevated", "--bg-surface", "--bg-subtle"):
            assert wcag_contrast_ratio(dark_tokens[fg], dark_tokens[bg]) >= 4.5

    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { HELP_CATEGORIES, filterHelpArticles } = await import("./data/help_articles.js");
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-checkins").click();
            await flushAsync();
            const checkinsHeading = doc.getElementById("app-page-title").textContent;

            doc.getElementById("help-open-btn").click();
            await flushAsync();
            const helpHeading = doc.getElementById("app-page-title").textContent;

            doc.getElementById("theme-toggle-btn").click();
            await flushAsync();
            const themeAttr = doc.documentElement.getAttribute("data-theme");
            const metaColor = doc.getElementById("meta-theme-color").getAttribute("content");

            const viewRoot = doc.getElementById("view-root");
            const chosenCat = HELP_CATEGORIES.find((c) => c.id !== "all");
            const catBtn =
              viewRoot.querySelector(`[data-help-category="${chosenCat.id}"]`) ||
              viewRoot.querySelectorAll("button").find((b) => b.textContent.trim() === chosenCat.label);
            catBtn.click();
            const expectedCatIds = filterHelpArticles({ query: "", category: chosenCat.id }).map(
              (a) => `help-article-${a.id}`
            );
            const actualCatIds = getVisibleDetails(viewRoot).map((d) => d.id);

            const sampleArt = filterHelpArticles({ query: "", category: chosenCat.id })[0];
            const kw = sampleArt.keywords[0];
            const search =
              viewRoot.querySelector("#help-search-input") || viewRoot.querySelectorAll("input")[0];
            search.value = kw;
            search.dispatchEvent({ type: "input" });
            const expectedComboIds = filterHelpArticles({
              query: kw,
              category: chosenCat.id,
            }).map((a) => `help-article-${a.id}`);
            const actualComboIds = getVisibleDetails(viewRoot).map((d) => d.id);

            search.value = "__nonexistent_xyz_query__";
            search.dispatchEvent({ type: "input" });
            const zeroCount = getVisibleDetails(viewRoot).length;
            const resetBtn = viewRoot
              .querySelectorAll("button")
              .find((b) => /clear|reset|show all/i.test(b.textContent) && !isElementHidden(b));
            resetBtn.click();
            const afterResetCount = getVisibleDetails(viewRoot).length;
            const zeroVideo = doc.querySelectorAll("video").length === 0;

            doc.getElementById("help-back-btn").click();
            await flushAsync();

            emitResult({
              checkinsHeading,
              helpHeading,
              themeAttr,
              metaColor,
              catMatch: JSON.stringify(actualCatIds) === JSON.stringify(expectedCatIds),
              comboMatch: JSON.stringify(actualComboIds) === JSON.stringify(expectedComboIds),
              zeroCount,
              afterResetCount,
              zeroVideo,
              backHeading: doc.getElementById("app-page-title").textContent,
              backCheckinsActive:
                doc.getElementById("nav-tab-checkins").getAttribute("aria-current") === "page",
              themeStillDark: doc.documentElement.getAttribute("data-theme") === "dark",
            });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )

    assert auth_client.get("/api/me").json()["user"]["theme"] == "dark"
    assert res["checkinsHeading"] == "Check-ins"
    assert res["helpHeading"] == "Help Center"
    assert res["themeAttr"] == "dark"
    assert res["metaColor"] == "#121316"
    assert res["catMatch"] is True
    assert res["comboMatch"] is True
    assert res["zeroCount"] == 0
    assert res["afterResetCount"] >= 1
    assert res["zeroVideo"] is True
    assert res["backHeading"] == "Check-ins"
    assert res["backCheckinsActive"] is True
    assert res["themeStillDark"] is True


def test_help_t3_03_me_launcher_card_back_to_me_then_points_freezes_sharing_tooltip_deeplink(
    auth_client: StrideE2EClient,
) -> None:
    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-me").click();
            await flushAsync();
            const meTitle = doc.getElementById("app-page-title").textContent;
            const viewRoot = doc.getElementById("view-root");
            const forms = viewRoot.querySelectorAll("form");
            const formInvariant =
              forms.length === 2 &&
              Boolean(forms[0].querySelector("#me-weekly-capacity")) &&
              Boolean(forms[1].querySelector("#me-category-name"));

            doc.getElementById("me-open-help-btn").click();
            await flushAsync();
            const onHelp1 = doc.getElementById("app-page-title").textContent === "Help Center";
            const zeroVideo = doc.querySelectorAll("video").length === 0;
            const openCountUnforced = viewRoot
              .querySelectorAll("details")
              .filter((d) => d.open === true).length;

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backOnMe =
              doc.getElementById("app-page-title").textContent === "Me" &&
              doc.getElementById("nav-tab-me").getAttribute("aria-current") === "page";

            const meTip = viewRoot.querySelector('[data-help-trigger="points-freezes-sharing"]');
            meTip.click();
            const tipExpanded = meTip.getAttribute("aria-expanded") === "true";
            doc
              .getElementById(meTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="family-and-privacy"]')
              .click();
            await flushAsync();

            const targetDetails = doc.getElementById("help-article-family-and-privacy");
            const deepLinkedOpen = Boolean(
              targetDetails && targetDetails.open === true && targetDetails.hasAttribute("open")
            );

            emitResult({
              meTitle,
              formInvariant,
              onHelp1,
              zeroVideo,
              openCountUnforced,
              backOnMe,
              tipExpanded,
              deepLinkedOpen,
            });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )

    assert res == {
        "meTitle": "Me",
        "formInvariant": True,
        "onHelp1": True,
        "zeroVideo": True,
        "openCountUnforced": 0,
        "backOnMe": True,
        "tipExpanded": True,
        "deepLinkedOpen": True,
    }


def test_help_t3_05_live_http_shell_sw_and_png_assets_with_strict_media_src_csp(
    anon_client: StrideE2EClient,
    https_anon_client: StrideE2EClient,
) -> None:
    routes = (
        "/",
        "/manifest.webmanifest",
        "/sw.js",
        "/static/js/views/help.js",
        "/static/icons/icon-192.png",
    )
    for route in routes:
        res = anon_client.get(route)
        assert res.status_code == 200
        csp = res.headers.get("content-security-policy", "")
        for req_dir in (
            "default-src 'self'",
            "script-src 'self'",
            "style-src 'self'",
            "media-src 'self'",
        ):
            assert req_dir in csp
        for banned in ("unsafe-inline", "unsafe-eval", "jsdelivr", "tailwindcss"):
            assert banned not in csp
        assert res.headers.get("x-content-type-options", "").lower() == "nosniff"

    assert anon_client.get("/prototype.html").status_code == 404
    for https_route in ("/", "/static/js/views/help.js"):
        h_res = https_anon_client.get(https_route)
        assert h_res.status_code == 200
        assert "media-src 'self'" in h_res.headers.get("content-security-policy", "")

    sw_res = anon_client.get("/sw.js")
    assert sw_res.headers.get("service-worker-allowed") == "/"
    assert EXPECTED_SW_CACHE_NAME in sw_res.text
    assert "/static/js/views/checkins.js" in sw_res.text
    assert "/static/js/views/wizard.js" in sw_res.text
    assert "/static/js/views/checkpoint.js" in sw_res.text
    assert ".mp4" not in sw_res.text
    assert "/prototype.html" not in sw_res.text

    icon_res = anon_client.get("/static/icons/icon-192.png")
    assert icon_res.headers["content-type"].lower() == "image/png"
    assert icon_res.content[:8] == PNG_SIGNATURE
    png_info = inspect_rgba_png(STATIC_DIR / "icons" / "icon-192.png", expected_size=(192, 192))
    assert png_info["valid"] is True and png_info["color_type"] == 6


def test_help_t3_07_today_4_tooltips_interaction_with_dynamic_hard_task_toggle_and_formula_parity(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    e2e_harness.clock.set_local("2026-11-16", "14:30", "UTC")
    today_empty = auth_client.get("/api/today").json()
    assert today_empty["hard_task"] is None

    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]
    gym_resp = auth_client.post(
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5],
        },
    )
    assert gym_resp.status_code == 200
    gym = gym_resp.json()["activity"]
    ns_resp = auth_client.post(
        "/api/activities",
        json={
            "title": "No refined sugar",
            "category_id": self_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert ns_resp.status_code == 200
    no_sugar = ns_resp.json()["activity"]
    hard_resp = auth_client.post(
        "/api/tasks",
        json={
            "title": "Hard Q4 spec",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    )
    assert hard_resp.status_code == 200
    log_gym_resp = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 60,
            "idempotency_key": "t3-07-gym",
        },
    )
    assert log_gym_resp.status_code == 200
    log_ns_resp = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "t3-07-ns",
        },
    )
    assert log_ns_resp.status_code == 200
    today_active = auth_client.get("/api/today").json()
    assert today_active["hard_task"] is not None
    assert today_active["discipline_score"] == 100
    assert today_active["total_points"] == 95
    weights = {t["title"]: t["weight"] for t in today_active["formula_display"]["terms"]}
    assert weights == {"Gym": 60, "No refined sugar": 15}

    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);

        renderTodayView(root, { data: PAYLOAD.todayEmpty, state: {}, actions: {}, doc });
        const emptyTriggers = root
          .querySelectorAll("[data-help-trigger]")
          .map((b) => b.getAttribute("data-help-trigger"))
          .sort();

        const linkedArticles = [];
        renderTodayView(root, {
          data: PAYLOAD.todayActive,
          state: {},
          onOpenHelp: (aid) => linkedArticles.push(aid),
          actions: { onOpenHelp: (aid) => linkedArticles.push(aid) },
          doc,
        });
        const activeTriggers = root
          .querySelectorAll("[data-help-trigger]")
          .map((b) => b.getAttribute("data-help-trigger"))
          .sort();

        const discBtn = root.querySelector('[data-help-trigger="discipline-score"]');
        const paceBtn = root.querySelector('[data-help-trigger="execution-reality"]');
        discBtn.click();
        const discOpened = discBtn.getAttribute("aria-expanded") === "true";
        paceBtn.click();
        const discAutoClosed = discBtn.getAttribute("aria-expanded") === "false";
        const paceOpened = paceBtn.getAttribute("aria-expanded") === "true";
        dispatchEscapeKey(doc, paceBtn);
        const paceClosedEsc = paceBtn.getAttribute("aria-expanded") === "false";

        const helpRoot = doc.createElement("div");
        doc.body.appendChild(helpRoot);
        invokeRenderHelpView(
          helpMod,
          helpRoot,
          { articleId: "discipline-score-and-hard-task" },
          doc
        );
        const artDetails = helpRoot.querySelector("#help-article-discipline-score-and-hard-task");

        emitResult({
          emptyTriggers,
          activeTriggers,
          discOpened,
          discAutoClosed,
          paceOpened,
          paceClosedEsc,
          artOpen: Boolean(artDetails && artDetails.open === true),
          artCites15: Boolean(artDetails && artDetails.textContent.includes("15")),
        });
        """,
        payload={"todayEmpty": today_empty, "todayActive": today_active},
    )
    expected = ["discipline-score", "execution-reality", "hard-task-timer", "quick-logging"]
    assert len(res["emptyTriggers"]) == len(set(res["emptyTriggers"]))
    assert set(res["emptyTriggers"]).issubset(set(expected))
    assert {"execution-reality", "quick-logging"}.issubset(set(res["emptyTriggers"]))
    assert res["activeTriggers"] == expected
    assert res["discOpened"] is True
    assert res["discAutoClosed"] is True
    assert res["paceOpened"] is True
    assert res["paceClosedEsc"] is True
    assert res["artOpen"] is True
    assert res["artCites15"] is True


def test_help_t3_08_checkins_3_tooltips_deeplink_and_live_capacity_weekly_review_invariants(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    house_id = cats["Housekeeping"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]
    other_id = cats["Other"]["category_id"]

    deleted_budget = auth_client.post(
        "/api/plan/budget",
        json={
            "tracked_hours_per_day": 10.0,
            "allocations": [
                {"category_id": work_id, "percent": 40.0},
                {"category_id": house_id, "percent": 25.0},
                {"category_id": self_id, "percent": 20.0},
                {"category_id": other_id, "percent": 10.0},
            ],
        },
    )
    assert deleted_budget.status_code == 404
    assert auth_client.get("/api/plan?period=today").status_code == 404

    cap_resp = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": 10.0})
    assert cap_resp.status_code == 200
    assert cap_resp.json()["weekly_capacity"]["weekly_capacity_hours"] == 10.0

    for part_title in ("Exact budget block A", "Exact budget block B"):
        resp = auth_client.post(
            "/api/tasks",
            json={
                "title": part_title,
                "category_id": work_id,
                "planned_date": "2026-11-16",
                "estimated_minutes": 300,
            },
        )
        assert resp.status_code == 200
    wk_exact = auth_client.get("/api/checkins?period=this_week").json()["weekly_capacity"]
    assert wk_exact["total_committed_minutes"] == 600
    assert wk_exact["over_capacity"] is False

    over_resp = auth_client.post(
        "/api/tasks",
        json={
            "title": "Overflow task",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "estimated_minutes": 30,
        },
    )
    assert over_resp.status_code == 200
    wk_over = auth_client.get("/api/checkins?period=this_week").json()["weekly_capacity"]
    assert wk_over["total_committed_minutes"] == 630
    assert wk_over["over_capacity"] is True

    rev = auth_client.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Steady mornings",
            "misses_note": "Monday overcommit",
            "adjustment_note": "Keep weekly commitments under 10 hours",
        },
    )
    assert rev.status_code == 200
    checkins_after = auth_client.get("/api/checkins?period=this_week").json()
    assert checkins_after["latest_weekly_review"]["wins_note"] == "Steady mornings"
    assert checkins_after["weekly_capacity"]["total_committed_minutes"] == 630

    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-checkins").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            const checkinsTriggers = viewRoot
              .querySelectorAll("[data-help-trigger]")
              .map((b) => b.getAttribute("data-help-trigger"))
              .sort();

            const deepLinksOk = [];
            for (const [topic, targetArt] of [
              ["checkpoints-and-diagnosis", "checkins-and-diagnosis"],
              ["if-then-and-recovery", "if-then-and-recovery"],
              ["sunday-weekly-review", "checkins-and-diagnosis"],
            ]) {
              viewRoot.querySelector(`[data-help-trigger="${topic}"]`).click();
              const popId = viewRoot
                .querySelector(`[data-help-trigger="${topic}"]`)
                .getAttribute("aria-controls");
              doc
                .getElementById(popId)
                .querySelector(`[data-help-article-link="${targetArt}"]`)
                .click();
              await flushAsync();
              const d = doc.getElementById(`help-article-${targetArt}`);
              const opened = Boolean(d && d.open === true);
              doc.getElementById("help-back-btn").click();
              await flushAsync();
              const backCheckins =
                doc.getElementById("nav-tab-checkins").getAttribute("aria-current") === "page";
              deepLinksOk.push(opened && backCheckins);
            }
            emitResult({ checkinsTriggers, allDeepLinksOk: deepLinksOk.every(Boolean) });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )
    assert res == {
        "checkinsTriggers": [
            "checkpoints-and-diagnosis",
            "if-then-and-recovery",
            "sunday-weekly-review",
        ],
        "allDeepLinksOk": True,
    }


def test_help_t3_09_goals_and_family_tooltips_empty_vs_populated_state_and_live_47pct_and_privacy_parity(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    empty_goals = auth_client.get("/api/goals").json()
    empty_family = auth_client.get("/api/family").json()

    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    r_gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    )
    assert r_gym.status_code == 200
    gym = r_gym.json()["activity"]
    r_ns = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    )
    assert r_ns.status_code == 200
    no_sugar = r_ns.json()["activity"]

    r_g1 = auth_client.post(
        "/api/goals",
        json={
            "title": "Body Recomp",
            "why": "Vitality",
            "target_date": "2027-03-01",
            "linked_activity_ids": [gym["activity_id"], no_sugar["activity_id"]],
        },
    )
    assert r_g1.status_code == 200
    g1 = r_g1.json()["goal"]
    r_m1 = auth_client.post(
        f"/api/goals/{g1['goal_id']}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
        },
    )
    assert r_m1.status_code == 200
    m1 = r_m1.json()["metric"]
    r_meas = auth_client.post(
        f"/api/metrics/{m1['metric_id']}/measurements",
        json={"value": 71.2},
    )
    assert r_meas.status_code == 200
    meas = r_meas.json()
    assert meas["progress_pct"] == 47

    r_g2 = auth_client.post(
        "/api/goals",
        json={
            "title": "Endurance",
            "why": "Stamina",
            "target_date": "2027-05-01",
            "linked_activity_ids": [gym["activity_id"]],
        },
    )
    assert r_g2.status_code == 200

    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    ana_uid = auth_client.user["user_id"]  # type: ignore[index]
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    r_req1 = eri.post(
        "/api/family/requests",
        json={
            "recipient_user_id": ana_uid,
            "title": "Buy milk",
            "estimated_minutes": 20,
            "suggested_date": "2026-11-16",
        },
    )
    assert r_req1.status_code == 200
    req1 = r_req1.json()["task_request"]
    r_req2 = eri.post(
        "/api/family/requests",
        json={
            "recipient_user_id": ana_uid,
            "title": "Call plumber",
            "estimated_minutes": 15,
            "suggested_date": "2026-11-17",
        },
    )
    assert r_req2.status_code == 200
    eri_self = eri.category_map()["Self-improvement"]["category_id"]
    r_gift = eri.post(
        "/api/tasks",
        json={"title": "Secret Gift", "category_id": eri_self, "planned_date": "2026-11-16"},
    )
    assert r_gift.status_code == 200
    r_eg = eri.post(
        "/api/goals",
        json={"title": "Eri Goal", "why": "Fit", "target_date": "2027-03-01"},
    )
    assert r_eg.status_code == 200
    eg = r_eg.json()["goal"]
    r_em = eri.post(
        f"/api/goals/{eg['goal_id']}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 84.0,
            "target": 78.0,
            "cadence": "weekly",
        },
    )
    assert r_em.status_code == 200
    em = r_em.json()["metric"]
    assert eri.post(f"/api/metrics/{em['metric_id']}/measurements", json={"value": 81.2}).status_code == 200

    assert (
        auth_client.post(
            f"/api/family/requests/{req1['request_id']}/decide",
            json={"decision": "accept", "category_id": "cat_nonexistent_bad"},
        ).status_code
        == 422
    )
    eri_card = next(
        m for m in auth_client.get("/api/family").json()["members"] if m["user_id"] == eri_uid
    )
    for pkey in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert pkey not in eri_card

    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { renderGoalsView } = await import("./views/goals.js");
            const { renderFamilyView } = await import("./views/family.js");
            const { bootStrideApp } = await import("./main.js");

            const scratchDoc = createTrackedMemoryDocument();
            const gEmptyEl = scratchDoc.createElement("div");
            const fEmptyEl = scratchDoc.createElement("div");
            renderGoalsView(gEmptyEl, { data: PAYLOAD.emptyGoals, state: {}, actions: {}, doc: scratchDoc });
            renderFamilyView(fEmptyEl, { data: PAYLOAD.emptyFamily, state: {}, actions: {}, doc: scratchDoc });

            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-goals").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            const popGoalsTriggers = viewRoot
              .querySelectorAll("[data-help-trigger]")
              .map((b) => b.getAttribute("data-help-trigger"))
              .sort();
            const gTip = viewRoot.querySelector('[data-help-trigger="objectives-and-phases"]');
            gTip.click();
            doc
              .getElementById(gTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="objectives-and-phases"]')
              .click();
            await flushAsync();
            const goalsArtOpen = Boolean(doc.getElementById("help-article-objectives-and-phases")?.open);
            doc.getElementById("help-back-btn").click();
            await flushAsync();

            doc.getElementById("nav-tab-family").click();
            await flushAsync();
            const popFamilyTriggers = viewRoot
              .querySelectorAll("[data-help-trigger]")
              .map((b) => b.getAttribute("data-help-trigger"));
            const fTip = viewRoot.querySelector('[data-help-trigger="task-requests"]');
            fTip.click();
            doc
              .getElementById(fTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="family-and-privacy"]')
              .click();
            await flushAsync();
            const familyArtOpen = Boolean(doc.getElementById("help-article-family-and-privacy")?.open);

            emitResult({
              emptyGoalsTriggers: gEmptyEl
                .querySelectorAll("[data-help-trigger]")
                .map((b) => b.getAttribute("data-help-trigger"))
                .sort(),
              emptyFamilyTriggers: fEmptyEl
                .querySelectorAll("[data-help-trigger]")
                .map((b) => b.getAttribute("data-help-trigger")),
              popGoalsTriggers,
              popFamilyTriggers,
              goalsArtOpen,
              familyArtOpen,
            });
            """,
            payload={
                "baseUrl": base_url,
                "indexHtml": index_html,
                "emptyGoals": empty_goals,
                "emptyFamily": empty_family,
            },
        )
    assert res["emptyGoalsTriggers"] == ["objectives-and-phases", "weekly-capacity"]
    assert res["emptyFamilyTriggers"] == ["task-requests"]
    assert res["popGoalsTriggers"] == ["objectives-and-phases", "weekly-capacity"]
    assert res["popFamilyTriggers"] == ["task-requests"]
    assert res["goalsArtOpen"] is True
    assert res["familyArtOpen"] is True


def test_help_t3_10_sw_v4_upgrade_offline_help_shell_cache_hit_vs_api_and_post_bypass(
    anon_client: StrideE2EClient,
) -> None:
    sw_source = anon_client.get("/sw.js").text
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm({ swSource: PAYLOAD.swSource });
        vmSw.cacheBuckets.set("stride-pwa-v1", new Map([["/stale.js", { status: 200 }]]));
        vmSw.cacheBuckets.set("stride-pwa-v3", new Map([["/old.js", { status: 200 }]]));

        let w1 = null;
        vmSw.listeners.get("install")({ waitUntil(p) { w1 = p; } });
        await w1;

        let w2 = null;
        vmSw.listeners.get("activate")({ waitUntil(p) { w2 = p; } });
        await w2;

        const v4Bucket = vmSw.cacheBuckets.get(PAYLOAD.cacheName);
        const precacheUrls = Array.from(v4Bucket.keys());

        vmSw.setSimulatedFetch(async () => {
          throw new TypeError("Offline");
        });

        const offlineTargets = [
          "/",
          "/manifest.webmanifest",
          "/static/js/views/help.js",
          "/static/js/data/help_articles.js",
          "/static/js/ui/tooltip.js",
          "/static/js/views/checkins.js",
          "/static/js/views/wizard.js",
          "/static/js/views/checkpoint.js",
        ];
        const offlineStatuses = [];
        for (const pathPart of offlineTargets) {
          let p = null;
          vmSw.listeners.get("fetch")({
            request: { method: "GET", url: `https://stride.example${pathPart}` },
            respondWith(pr) { p = pr; },
          });
          const r = await p;
          offlineStatuses.push(r.status);
        }

        function checkBypass(request) {
          let called = false;
          vmSw.listeners.get("fetch")({
            request,
            respondWith() { called = true; },
          });
          return !called;
        }

        const b1 = checkBypass({
          method: "GET",
          url: "https://stride.example/api/today",
        });
        const b2 = checkBypass({
          method: "POST",
          url: "https://stride.example/api/log",
        });
        const b3 = checkBypass({
          method: "GET",
          url: "https://cdn.example/other.js",
        });

        emitResult({
          oldDeleted:
            !vmSw.cacheBuckets.has("stride-pwa-v1") && !vmSw.cacheBuckets.has("stride-pwa-v3"),
          claimed: vmSw.getClaim(),
          precacheCount: precacheUrls.length,
          hasMp4: precacheUrls.some((u) => u.endsWith(".mp4")),
          allOffline200: offlineStatuses.every((s) => s === 200),
          bypassesOk: b1 && b2 && b3,
        });
        """,
        payload={"swSource": sw_source, "cacheName": EXPECTED_SW_CACHE_NAME},
    )
    assert res == {
        "oldDeleted": True,
        "claimed": True,
        "precacheCount": EXPECTED_SW_PRECACHE_COUNT,
        "hasMp4": False,
        "allOffline200": True,
        "bypassesOk": True,
    }


def test_help_t3_11_bottom_nav_interrupt_from_help_clears_deeplink_and_reopen_starts_unforced(
    auth_client: StrideE2EClient,
) -> None:
    work_id = auth_client.category_map()["Core work"]["category_id"]
    today_date = auth_client.get("/api/today").json()["local_date"]
    hard_resp = auth_client.post(
        "/api/tasks",
        json={
            "title": "Ship Q4 design doc",
            "category_id": work_id,
            "planned_date": today_date,
            "is_hard_task": True,
        },
    )
    assert hard_resp.status_code == 200
    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.indexHtml);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            const viewRoot = doc.getElementById("view-root");
            const hardTip = viewRoot.querySelector('[data-help-trigger="hard-task-timer"]');
            hardTip.click();
            doc
              .getElementById(hardTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="discipline-score-and-hard-task"]')
              .click();
            await flushAsync();

            const firstDeepOpen =
              doc.getElementById("app-page-title").textContent === "Help Center" &&
              doc.getElementById("help-article-discipline-score-and-hard-task").open === true;

            // Exit directly via bottom-nav Objectives without clicking Back
            doc.getElementById("nav-tab-goals").click();
            await flushAsync();
            const onGoals =
              doc.getElementById("app-page-title").textContent === "Objectives" &&
              doc.getElementById("nav-tab-goals").getAttribute("aria-current") === "page";

            // Re-open Help via top-bar button
            doc.getElementById("help-open-btn").click();
            await flushAsync();
            const staleCleared =
              doc.getElementById("app-page-title").textContent === "Help Center" &&
              doc.getElementById("help-article-discipline-score-and-hard-task").open === false;

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const returnedToGoals =
              doc.getElementById("app-page-title").textContent === "Objectives" &&
              doc.getElementById("nav-tab-goals").getAttribute("aria-current") === "page";

            emitResult({ firstDeepOpen, onGoals, staleCleared, returnedToGoals });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )
    assert res == {
        "firstDeepOpen": True,
        "onGoals": True,
        "staleCleared": True,
        "returnedToGoals": True,
    }


def test_help_t3_12_unauthenticated_signin_vs_authenticated_help_and_dual_backend_parity(
    make_harness: Callable[..., E2EHarness],
) -> None:
    unauth_harness = make_harness(backend_name="sqlite")
    anon = unauth_harness.make_actor()
    unauth_html = anon.get("/").text
    with live_stride_http_bridge(anon) as anon_url:
        unauth_res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            const signInTitle = doc.getElementById("app-page-title").textContent === "Sign in to Stride";
            const navHidden = doc.getElementById("primary-nav").hasAttribute("hidden");
            const helpBtn = doc.getElementById("help-open-btn");
            assert.ok(helpBtn && !isElementHidden(helpBtn), "Expected visible #help-open-btn on Sign-In");
            helpBtn.click();
            await flushAsync();
            assert.ok(doc.getElementById("help-search-input"), "Expected #help-search-input mounted in Help");
            assert.strictEqual(doc.querySelectorAll("video").length, 0, "Expected zero video elements");
            const backBtn = doc.getElementById("help-back-btn");
            assert.ok(backBtn && !isElementHidden(backBtn), "Expected visible #help-back-btn in Help");
            backBtn.click();
            await flushAsync();
            const safeAfterClick = doc.getElementById("app-page-title").textContent === "Sign in to Stride";
            emitResult({ signInTitle, navHidden, safeAfterClick });
            """,
            payload={"baseUrl": anon_url, "html": unauth_html},
        )
    assert unauth_res == {"signInTitle": True, "navHidden": True, "safeAfterClick": True}

    backend_results: dict[str, tuple[Any, ...]] = {}
    for backend_name in ("sqlite", "firestore"):
        harness = make_harness(
            backend_name=backend_name,
            initial_utc=datetime(2026, 11, 22, 14, 30, 0, tzinfo=UTC),
        )
        ana = harness.create_authenticated_actor(
            email="ana@example.com",
            name="Ana",
            timezone_name="UTC",
        )
        work_id = ana.category_map()["Core work"]["category_id"]
        idx_html = ana.get("/").text

        with live_stride_http_bridge(ana) as b_url:
            ui_probe = run_node_esm(
                r"""
                const { bootStrideApp } = await import("./main.js");
                const doc = hydrateHtmlFromString(PAYLOAD.html);
                const win = createMockWindow();
                installBridgeFetch(PAYLOAD.baseUrl);
                await bootStrideApp(doc, win);
                await flushAsync();

                doc.getElementById("theme-toggle-btn").click();
                await flushAsync();
                doc.getElementById("help-open-btn").click();
                await flushAsync();
                const helpCount = doc.querySelectorAll(".help-article-card").length;
                doc.getElementById("help-back-btn").click();
                await flushAsync();

                emitResult({
                  helpCount,
                  backOnToday:
                    doc.getElementById("nav-tab-today").getAttribute("aria-current") === "page",
                });
                """,
                payload={"baseUrl": b_url, "html": idx_html},
            )

        assert ui_probe == {"helpCount": 9, "backOnToday": True}
        log_resp = ana.post(
            "/api/log",
            json={"category_id": work_id, "minutes": 30, "idempotency_key": "t3-12-log30"},
        )
        assert log_resp.status_code == 200
        today_data = ana.get("/api/today").json()
        me_data = ana.get("/api/me").json()
        help_csp = ana.get("/static/js/views/help.js").headers.get(
            "content-security-policy",
            "",
        )
        backend_results[backend_name] = (
            today_data["execution_reality"]["planned_actions"],
            today_data["execution_reality"]["done_actions"],
            today_data["execution_reality"]["adherence_pct"],
            me_data["user"]["theme"],
            me_data["total_points"],
            "media-src 'self'" in help_csp,
        )

    assert backend_results["sqlite"] == backend_results["firestore"]
    assert backend_results["sqlite"][-1] is True
