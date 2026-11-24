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
"""Tier 3 opaque-box pairwise & multi-feature cross-interaction E2E suite (12 tests)."""

from __future__ import annotations

import re
import struct
from collections.abc import Callable
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

from e2e_tests.conftest import (
    E2EHarness,
    StrideE2EClient,
    parse_css_theme_tokens,
    wcag_contrast_ratio,
)
from e2e_tests.help_suite.helpers import (
    EXPECTED_TOOLTIP_MAP,
    EXPECTED_VIDEO_CHAPTERS,
    HYPERFRAMES_HTML_PATH,
    MP4_PATH,
    PNG_SIGNATURE,
    VTT_PATH,
    evaluate_hyperframes_timeline_in_node,
    inspect_hyperframes_composition,
    live_stride_http_bridge,
    parse_webvtt_cues,
    probe_mp4_streams_and_format,
    run_node_esm,
)


class _ProtoShellChecker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.h1_count = 0
        self.links: list[str] = []
        self.inline_scripts = 0
        self.inline_styles = 0
        self.has_topbar = False
        self.has_help_btn_in_topbar = False
        self._topbar_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v if v is not None else "") for k, v in attrs}
        t = tag.lower()
        if t == "h1":
            self.h1_count += 1
        if t == "script" and not amap.get("src"):
            self.inline_scripts += 1
        if t == "style" or "style" in amap:
            self.inline_styles += 1
        if t == "header" and amap.get("id") == "app-topbar":
            self.has_topbar = True
            self._topbar_depth = 1
        elif self._topbar_depth > 0 and t not in ("meta", "link", "img", "input", "br", "hr"):
            self._topbar_depth += 1
        if amap.get("id") == "help-open-btn" and self._topbar_depth > 0:
            self.has_help_btn_in_topbar = True
        for attr in ("href", "src"):
            val = amap.get(attr, "").strip()
            if val and not val.startswith("#"):
                self.links.append(val)

    def handle_endtag(self, tag: str) -> None:
        if self._topbar_depth > 0:
            self._topbar_depth -= 1


def test_help_t3_01_quick_log_sheet_4b_popover_deeplink_closes_sheet_seeks_0_05_and_returns_to_origin_tab(
    auth_client: StrideE2EClient,
) -> None:
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]
    act_resp = auth_client.post(
        "/api/plan/activities",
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

            const tabs = ["today", "plan", "goals", "family", "me"];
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
                doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide";
              const zeroActiveNav =
                doc
                  .getElementById("primary-nav")
                  .querySelectorAll("[data-tab]")
                  .filter((b) => b.getAttribute("aria-current") === "page").length === 0;
              const details = doc.getElementById("help-article-quick-logging-and-honesty");
              const detailsExpanded = Boolean(
                details && details.open === true && details.hasAttribute("open")
              );

              doc.querySelector('[data-chapter-seconds="4.5"]').click();
              const seekedTo45 = Number(doc.getElementById("stride-help-video").currentTime) === 4.5;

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
                seekedTo45,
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


def test_help_t3_02_topbar_help_dark_theme_persistence_category_filter_search_chapter_seek_and_back(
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

            doc.getElementById("nav-tab-plan").click();
            await flushAsync();
            const planHeading = doc.getElementById("app-page-title").textContent;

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

            viewRoot.querySelector('[data-chapter-seconds="9.5"]').click();
            const seek95 = Number(doc.getElementById("stride-help-video").currentTime);

            doc.getElementById("help-back-btn").click();
            await flushAsync();

            emitResult({
              planHeading,
              helpHeading,
              themeAttr,
              metaColor,
              catMatch: JSON.stringify(actualCatIds) === JSON.stringify(expectedCatIds),
              comboMatch: JSON.stringify(actualComboIds) === JSON.stringify(expectedComboIds),
              zeroCount,
              afterResetCount,
              seek95,
              backHeading: doc.getElementById("app-page-title").textContent,
              backPlanActive:
                doc.getElementById("nav-tab-plan").getAttribute("aria-current") === "page",
              themeStillDark: doc.documentElement.getAttribute("data-theme") === "dark",
            });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )

    assert auth_client.get("/api/me").json()["user"]["theme"] == "dark"
    assert res["planHeading"] == "Master Plan"
    assert res["helpHeading"] == "Help & 30s Video Guide"
    assert res["themeAttr"] == "dark"
    assert res["metaColor"] == "#121316"
    assert res["catMatch"] is True
    assert res["comboMatch"] is True
    assert res["zeroCount"] == 0
    assert res["afterResetCount"] >= 1
    assert res["seek95"] == 9.5
    assert res["backHeading"] == "Master Plan"
    assert res["backPlanActive"] is True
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
              Boolean(forms[0].querySelector("#me-active-start")) &&
              Boolean(forms[1].querySelector("#me-category-name"));

            doc.getElementById("me-open-help-btn").click();
            await flushAsync();
            const onHelp1 = doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide";
            const hasVideo = Boolean(doc.getElementById("stride-help-video"));
            const openCountUnforced = viewRoot
              .querySelectorAll("details")
              .filter((d) => d.open === true).length;

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backOnMe =
              doc.getElementById("app-page-title").textContent === "Me & Discipline" &&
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
              hasVideo,
              openCountUnforced,
              backOnMe,
              tipExpanded,
              deepLinkedOpen,
            });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )

    assert res == {
        "meTitle": "Me & Discipline",
        "formInvariant": True,
        "onHelp1": True,
        "hasVideo": True,
        "openCountUnforced": 0,
        "backOnMe": True,
        "tipExpanded": True,
        "deepLinkedOpen": True,
    }


def test_help_t3_04_prototype_html_standalone_zero_network_all_10_tooltips_video_chapters_and_5_panel_back(
    anon_client: StrideE2EClient,
) -> None:
    proto_res = anon_client.get("/prototype.html")
    assert proto_res.status_code == 200
    checker = _ProtoShellChecker()
    checker.feed(proto_res.text)
    assert checker.has_topbar is True and checker.has_help_btn_in_topbar is True
    assert len(checker.links) == 7 and len(set(checker.links)) == 7
    assert checker.h1_count == 1
    assert checker.inline_scripts == 0 and checker.inline_styles == 0

    res = run_node_esm(
        r"""
        const { bootPrototype } = await import("./prototype.js");
        globalThis.fetch = () => {
          throw new Error("Zero-network violation in prototype.html");
        };
        const doc = hydrateHtmlFromString(PAYLOAD.protoHtml);
        const win = createMockWindow();
        bootPrototype(doc, win);

        const tabs = ["today", "plan", "goals", "family", "me"];
        const panelChecks = [];
        for (const tab of tabs) {
          doc.querySelector(`[data-tab="${tab}"]`).click();
          const priorHeading = doc.getElementById("page-heading").textContent;
          doc.getElementById("help-open-btn").click();
          const helpHeading = doc.getElementById("page-heading").textContent === "Help & 30s Video Guide";
          const tabHidden = isElementHidden(doc.getElementById(`panel-${tab}`));
          const video = doc.getElementById("stride-help-video");
          const backBtn = doc.getElementById("help-back-btn");
          const helpVisible =
            Boolean(video && backBtn) && !isElementHidden(video) && !isElementHidden(backBtn);

          const seeks = [];
          for (const sec of ["0", "4.5", "9.5", "16", "21.5", "26"]) {
            doc.querySelector(`[data-chapter-seconds="${sec}"]`).click();
            seeks.push(Number(video.currentTime));
          }

          backBtn.click();
          const restored =
            doc.getElementById("page-heading").textContent === priorHeading &&
            !isElementHidden(doc.getElementById(`panel-${tab}`)) &&
            isElementHidden(video);
          panelChecks.push(
            helpHeading &&
              tabHidden &&
              helpVisible &&
              JSON.stringify(seeks) === JSON.stringify([0, 4.5, 9.5, 16, 21.5, 26]) &&
              restored
          );
        }

        const mountMatrix = [
          ["today", false, "discipline-score"],
          ["today", false, "pace-and-catch-up"],
          ["today", false, "hard-task-timer"],
          ["today", false, "quick-logging"],
          ["today", true, "quick-logging"],
          ["plan", false, "capacity-strip"],
          ["plan", false, "master-time-budget"],
          ["plan", false, "cue-stack-and-swap"],
          ["plan", false, "sunday-weekly-review"],
          ["goals", false, "outcome-metrics"],
          ["goals", false, "identity-and-plateau"],
          ["family", false, "task-requests"],
          ["me", false, "points-freezes-sharing"],
        ];

        const tooltipChecks = [];
        for (const [tab, inSheet, topic] of mountMatrix) {
          doc.querySelector(`[data-tab="${tab}"]`).click();
          let scope = doc.getElementById(`panel-${tab}`);
          if (inSheet) {
            doc.getElementById("open-log-sheet-btn").click();
            scope = doc.getElementById("quick-log-sheet");
          }
          const trigger = scope.querySelector(`[data-help-trigger="${topic}"]`);
          trigger.click();
          const targetArt = PAYLOAD.tooltipMap[topic];
          const popEl = doc.getElementById(trigger.getAttribute("aria-controls"));
          popEl.querySelector(`[data-help-article-link="${targetArt}"]`).click();
          const details = doc.getElementById(`help-article-${targetArt}`);
          const expanded = Boolean(details && details.open === true);
          doc.getElementById("help-back-btn").click();
          const backOk = !isElementHidden(doc.getElementById(`panel-${tab}`));
          tooltipChecks.push(expanded && backOk);
        }

        emitResult({
          allPanelsOk: panelChecks.every(Boolean),
          allTooltipsOk: tooltipChecks.every(Boolean),
          tooltipCount: tooltipChecks.length,
        });
        """,
        payload={"protoHtml": proto_res.text, "tooltipMap": EXPECTED_TOOLTIP_MAP},
    )
    assert res == {"allPanelsOk": True, "allTooltipsOk": True, "tooltipCount": 13}


def test_help_t3_05_live_http_shell_sw_and_media_range_streaming_with_strict_media_src_csp(
    anon_client: StrideE2EClient,
    https_anon_client: StrideE2EClient,
) -> None:
    routes = (
        "/",
        "/prototype.html",
        "/sw.js",
        "/static/media/stride-overview-poster.png",
        "/static/media/stride-overview-30s.vtt",
        "/static/media/stride-overview-30s.mp4",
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

    for https_route in ("/", "/static/media/stride-overview-30s.mp4"):
        h_res = https_anon_client.get(https_route)
        assert h_res.status_code == 200
        assert "media-src 'self'" in h_res.headers.get("content-security-policy", "")

    sw_res = anon_client.get("/sw.js")
    assert sw_res.headers.get("service-worker-allowed") == "/"
    assert "stride-pwa-v3" in sw_res.text
    assert "/static/media/stride-overview-poster.png" in sw_res.text
    assert "/static/media/stride-overview-30s.vtt" in sw_res.text
    assert "/static/media/stride-overview-30s.mp4" not in sw_res.text

    poster_res = anon_client.get("/static/media/stride-overview-poster.png")
    assert poster_res.headers["content-type"].lower() == "image/png"
    assert poster_res.content[:8] == PNG_SIGNATURE
    width, height, bit_depth, color_type, _, _, _ = struct.unpack(
        ">IIBBBBB",
        poster_res.content[16:29],
    )
    assert (width, height, bit_depth, color_type) == (1080, 1920, 8, 6)

    vtt_res = anon_client.get("/static/media/stride-overview-30s.vtt")
    assert vtt_res.headers["content-type"].lower().startswith("text/vtt")
    assert vtt_res.text.lstrip("\ufeff").startswith("WEBVTT")
    assert "00:00.000" in vtt_res.text and "00:30.000" in vtt_res.text

    range_res = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-1023"},
    )
    assert range_res.status_code == 206
    assert range_res.headers["content-type"].lower().startswith("video/mp4")
    assert range_res.headers.get("accept-ranges", "").lower() == "bytes"
    cr_m = re.match(r"^bytes 0-1023/(\d+)$", range_res.headers.get("content-range", ""))
    assert cr_m is not None
    total_size = int(cr_m.group(1))
    assert 1024 < total_size < 5 * 1024 * 1024
    assert len(range_res.content) == 1024
    assert range_res.content[4:8] == b"ftyp"
    assert "media-src 'self'" in range_res.headers.get("content-security-policy", "")


def test_help_t3_06_hyperframes_6_scene_timeline_captions_and_help_video_chapters_3_way_parity() -> None:
    comp = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    assert comp["root_attrs"] is not None
    assert comp["root_attrs"].get("data-composition-id") == "stride-overview-30s"
    assert comp["root_attrs"].get("data-width") == "1080"
    assert comp["root_attrs"].get("data-height") == "1920"

    clip_pairs = {
        (round(float(c["data_start"]), 2), round(float(c["data_duration"]), 2))
        for c in comp["clips"]
    }
    expected_scene_pairs = {(0.0, 4.5), (4.5, 5.0), (9.5, 6.5), (16.0, 5.5), (21.5, 4.5), (26.0, 4.0)}
    assert expected_scene_pairs.issubset(clip_pairs)

    tl_vm = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH)
    assert tl_vm["registeredSync"] is True and abs(float(tl_vm["duration"]) - 30.0) < 1e-6

    cues = parse_webvtt_cues(VTT_PATH.read_text(encoding="utf-8"))
    assert len(cues) >= 6
    assert abs(cues[0]["start"] - 0.0) <= 0.25 and abs(cues[-1]["end"] - 30.0) <= 0.25
    joined_vtt = " ".join(c["text"] for c in cues).lower()
    for beat_word in ("time", "two taps", "measured results", "privacy", "stride"):
        assert beat_word in joined_vtt, f"Missing storyboard keyword {beat_word!r} in WebVTT"

    mp4_meta = probe_mp4_streams_and_format(MP4_PATH)
    assert mp4_meta["video_stream"]["codec_name"] == "h264"
    assert mp4_meta["audio_stream"]["codec_name"] == "aac"
    assert abs(mp4_meta["duration"] - 30.0) <= 0.15

    ui_meta = run_node_esm(
        r"""
        const { HELP_ARTICLES, HELP_VIDEO_CHAPTERS } = await import("./data/help_articles.js");
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        invokeRenderHelpView(helpMod, root, {}, doc);
        const chipSecs = root
          .querySelectorAll(".help-chapter-chip")
          .map((c) => Number(c.getAttribute("data-chapter-seconds")));
        const validStarts = new Set(HELP_VIDEO_CHAPTERS.map((c) => Number(c.startSeconds)));
        const allArticleChaptersValid = HELP_ARTICLES.every((a) =>
          validStarts.has(Number(a.videoChapterSeconds))
        );
        emitResult({
          chapterPairs: HELP_VIDEO_CHAPTERS.map((c) => [c.timeLabel, Number(c.startSeconds)]),
          chipSecs,
          allArticleChaptersValid,
        });
        """
    )
    assert ui_meta["chapterPairs"] == [[lbl, s] for lbl, s, _ in EXPECTED_VIDEO_CHAPTERS]
    assert ui_meta["chipSecs"] == [s for _, s, _ in EXPECTED_VIDEO_CHAPTERS]
    assert ui_meta["allArticleChaptersValid"] is True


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
        "/api/plan/activities",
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
        "/api/plan/activities",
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
        const paceBtn = root.querySelector('[data-help-trigger="pace-and-catch-up"]');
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
          { articleId: "consistency-score-and-points" },
          doc
        );
        const artDetails = helpRoot.querySelector("#help-article-consistency-score-and-points");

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
    expected = ["discipline-score", "hard-task-timer", "pace-and-catch-up", "quick-logging"]
    assert len(res["emptyTriggers"]) == len(set(res["emptyTriggers"]))
    assert set(res["emptyTriggers"]).issubset(set(expected))
    assert {"pace-and-catch-up", "quick-logging"}.issubset(set(res["emptyTriggers"]))
    assert res["activeTriggers"] == expected
    assert res["discOpened"] is True
    assert res["discAutoClosed"] is True
    assert res["paceOpened"] is True
    assert res["paceClosedEsc"] is True
    assert res["artOpen"] is True
    assert res["artCites15"] is True


def test_help_t3_08_plan_3_tooltips_deeplink_and_live_budget_capacity_weekly_review_invariants(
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

    bad_budget = auth_client.post(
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
    assert bad_budget.status_code == 422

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
    mon_exact = next(
        d
        for d in auth_client.get("/api/plan?period=today").json()["capacity_strip"]
        if d["date"] == "2026-11-16"
    )
    assert mon_exact["committed_minutes"] == 600
    assert mon_exact["overloaded"] is False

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
    mon_over = next(
        d
        for d in auth_client.get("/api/plan?period=today").json()["capacity_strip"]
        if d["date"] == "2026-11-16"
    )
    assert mon_over["committed_minutes"] == 630
    assert mon_over["overloaded"] is True

    rev = auth_client.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Steady mornings",
            "misses_note": "Monday overcommit",
            "adjustment_note": "Shift Core work to 50%",
            "next_week_allocations": [
                {"category_id": work_id, "percent": 50.0},
                {"category_id": house_id, "percent": 20.0},
                {"category_id": self_id, "percent": 20.0},
                {"category_id": other_id, "percent": 10.0},
            ],
        },
    )
    assert rev.status_code == 200
    pva = auth_client.get("/api/plan?period=today").json()["plan_vs_actual"]
    work_cat_pva = next(c for c in pva["categories"] if c["category_id"] == work_id)
    assert work_cat_pva["planned_minutes"] == 300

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

            doc.getElementById("nav-tab-plan").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            const planTriggers = viewRoot
              .querySelectorAll("[data-help-trigger]")
              .map((b) => b.getAttribute("data-help-trigger"))
              .sort();

            const deepLinksOk = [];
            for (const [topic, targetArt] of [
              ["capacity-strip", "master-plan-and-capacity"],
              ["master-time-budget", "master-plan-and-capacity"],
              ["cue-stack-and-swap", "habit-playbook"],
              ["sunday-weekly-review", "master-plan-and-capacity"],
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
              const backPlan =
                doc.getElementById("nav-tab-plan").getAttribute("aria-current") === "page";
              deepLinksOk.push(opened && backPlan);
            }
            emitResult({ planTriggers, allDeepLinksOk: deepLinksOk.every(Boolean) });
            """,
            payload={"baseUrl": base_url, "indexHtml": index_html},
        )
    assert res == {
        "planTriggers": [
            "capacity-strip",
            "cue-stack-and-swap",
            "master-time-budget",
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
        "/api/plan/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    )
    assert r_gym.status_code == 200
    gym = r_gym.json()["activity"]
    r_ns = auth_client.post(
        "/api/plan/activities",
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
            json={"decision": "accept"},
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
              .map((b) => b.getAttribute("data-help-trigger"));
            const gTip = viewRoot.querySelector('[data-help-trigger="outcome-metrics"]');
            gTip.click();
            doc
              .getElementById(gTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="goals-and-measurements"]')
              .click();
            await flushAsync();
            const goalsArtOpen = Boolean(doc.getElementById("help-article-goals-and-measurements")?.open);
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
                .map((b) => b.getAttribute("data-help-trigger")),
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
    assert res["emptyGoalsTriggers"] == ["outcome-metrics", "identity-and-plateau"]
    assert res["emptyFamilyTriggers"] == ["task-requests"]
    assert res["popGoalsTriggers"] == ["outcome-metrics", "identity-and-plateau"]
    assert res["popFamilyTriggers"] == ["task-requests"]
    assert res["goalsArtOpen"] is True
    assert res["familyArtOpen"] is True


def test_help_t3_10_sw_v2_upgrade_offline_help_shell_poster_vtt_cache_hit_vs_mp4_range_bypass(
    anon_client: StrideE2EClient,
) -> None:
    sw_source = anon_client.get("/sw.js").text
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm({ swSource: PAYLOAD.swSource });
        vmSw.cacheBuckets.set("stride-pwa-v1", new Map([["/stale.js", { status: 200 }]]));

        let w1 = null;
        vmSw.listeners.get("install")({ waitUntil(p) { w1 = p; } });
        await w1;

        let w2 = null;
        vmSw.listeners.get("activate")({ waitUntil(p) { w2 = p; } });
        await w2;

        const v2Bucket = vmSw.cacheBuckets.get("stride-pwa-v3");
        const precacheUrls = Array.from(v2Bucket.keys());

        vmSw.setSimulatedFetch(async () => {
          throw new TypeError("Offline");
        });

        const offlineTargets = [
          "/",
          "/prototype.html",
          "/static/js/views/help.js",
          "/static/js/data/help_articles.js",
          "/static/js/ui/tooltip.js",
          "/static/media/stride-overview-poster.png",
          "/static/media/stride-overview-30s.vtt",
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
          url: "https://stride.example/static/media/stride-overview-30s.mp4",
        });
        const b2 = checkBypass({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-30s.mp4",
          headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-1023" : null) },
        });
        const b3 = checkBypass({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-poster.png",
          headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-63" : null) },
        });

        emitResult({
          v1Deleted: !vmSw.cacheBuckets.has("stride-pwa-v1"),
          claimed: vmSw.getClaim(),
          precacheCount: precacheUrls.length,
          hasMp4: precacheUrls.includes("/static/media/stride-overview-30s.mp4"),
          allOffline200: offlineStatuses.every((s) => s === 200),
          bypassesOk: b1 && b2 && b3,
        });
        """,
        payload={"swSource": sw_source},
    )
    assert res == {
        "v1Deleted": True,
        "claimed": True,
        "precacheCount": 33,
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
              .querySelector('[data-help-article-link="hard-task-and-reasons"]')
              .click();
            await flushAsync();

            const firstDeepOpen =
              doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide" &&
              doc.getElementById("help-article-hard-task-and-reasons").open === true;

            // Exit directly via bottom-nav Goals without clicking Back
            doc.getElementById("nav-tab-goals").click();
            await flushAsync();
            const onGoals =
              doc.getElementById("app-page-title").textContent === "Goals & Results" &&
              doc.getElementById("nav-tab-goals").getAttribute("aria-current") === "page";

            // Re-open Help via top-bar button
            doc.getElementById("help-open-btn").click();
            await flushAsync();
            const staleCleared =
              doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide" &&
              doc.getElementById("help-article-hard-task-and-reasons").open === false;

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const returnedToGoals =
              doc.getElementById("app-page-title").textContent === "Goals & Results" &&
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
            assert.ok(doc.getElementById("stride-help-video"), "Expected #stride-help-video mounted in Help");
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
                doc.querySelector('[data-chapter-seconds="26"]').click();
                const seek26 = Number(doc.getElementById("stride-help-video").currentTime);
                doc.getElementById("help-back-btn").click();
                await flushAsync();

                emitResult({
                  seek26,
                  backOnToday:
                    doc.getElementById("nav-tab-today").getAttribute("aria-current") === "page",
                });
                """,
                payload={"baseUrl": b_url, "html": idx_html},
            )

        assert ui_probe == {"seek26": 26.0, "backOnToday": True}
        log_resp = ana.post(
            "/api/log",
            json={"category_id": work_id, "minutes": 30, "idempotency_key": "t3-12-log30"},
        )
        assert log_resp.status_code == 200
        today_data = ana.get("/api/today").json()
        me_data = ana.get("/api/me").json()
        vtt_csp = ana.get("/static/media/stride-overview-30s.vtt").headers.get(
            "content-security-policy",
            "",
        )
        backend_results[backend_name] = (
            today_data["pace"]["expected_minutes"],
            today_data["pace"]["logged_minutes"],
            today_data["pace"]["unlogged_minutes"],
            me_data["user"]["theme"],
            me_data["total_points"],
            "media-src 'self'" in vtt_csp,
        )

    assert backend_results["sqlite"] == backend_results["firestore"]
    assert backend_results["sqlite"][-1] is True
