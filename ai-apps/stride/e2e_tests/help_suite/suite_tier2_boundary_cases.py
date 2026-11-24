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
"""Tier 2 opaque-box boundary, negative, formula-parity, media & security E2E tests (48 tests)."""

from __future__ import annotations

import ast
import math
import re
import struct
import subprocess
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

from e2e_tests.conftest import (
    REPO_ROOT,
    STRIDE_ROOT,
    VALID_CRON_OIDC_TOKEN,
    E2EHarness,
    StrideE2EClient,
    parse_css_theme_tokens,
    strip_js_comments,
    wcag_contrast_ratio,
)
from e2e_tests.help_suite.helpers import (
    CSS_DIR,
    EXPECTED_APACHE_COPYRIGHT,
    EXPECTED_ARTICLE_IDS,
    EXPECTED_TOOLTIP_MAP,
    EXPECTED_VIDEO_CHAPTERS,
    FFMPEG_BIN,
    HYPERFRAMES_HTML_PATH,
    JS_DIR,
    MP4_PATH,
    PNG_SIGNATURE,
    POSTER_PNG_PATH,
    RENDER_SCRIPT_PATH,
    SOUNDTRACK_SCRIPT_PATH,
    STATIC_DIR,
    VIDEO_DIR,
    VTT_PATH,
    assert_demo_directory_untouched,
    build_minimal_png_bytes,
    capture_live_api_snapshot,
    evaluate_hyperframes_timeline_in_node,
    inspect_hyperframes_composition,
    inspect_iso_bmff_atoms,
    inspect_rgba_png,
    parse_and_validate_webvtt,
    parse_csp_directives,
    parse_mp4_top_level_boxes,
    parse_webvtt_cues,
    probe_mp4_streams_and_format,
    run_node_esm,
)


class _StrictShellParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.h1_count = 0
        self.inline_scripts = 0
        self.style_blocks = 0
        self.style_attrs = 0
        self.event_attrs = 0
        self.has_topbar = False
        self.help_btn: dict[str, str] | None = None
        self.help_btn_inside_topbar = False
        self.links: list[str] = []
        self._topbar_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v if v is not None else "") for k, v in attrs}
        t = tag.lower()
        if t == "h1":
            self.h1_count += 1
        if t == "style":
            self.style_blocks += 1
        if t == "script" and not amap.get("src"):
            self.inline_scripts += 1
        if "style" in amap:
            self.style_attrs += 1
        if any(k.startswith("on") for k in amap):
            self.event_attrs += 1

        if t == "header" and amap.get("id") == "app-topbar":
            self.has_topbar = True
            self._topbar_depth = 1
        elif self._topbar_depth > 0 and t not in (
            "meta",
            "link",
            "img",
            "input",
            "br",
            "hr",
            "source",
            "track",
        ):
            self._topbar_depth += 1

        if amap.get("id") == "help-open-btn":
            self.help_btn = amap
            self.help_btn_inside_topbar = self._topbar_depth > 0

        for attr_key in ("href", "src"):
            val = amap.get(attr_key, "").strip()
            if val and not val.startswith("#"):
                self.links.append(val)

    def handle_endtag(self, tag: str) -> None:
        if self._topbar_depth > 0:
            self._topbar_depth -= 1


# ===========================================================================
# F1: Help Knowledge Base Boundaries & Live Backend Parity (Tests 01-06)
# ===========================================================================


def test_t2_f1_01_lookup_unknown_null_prototype_keys_and_deep_immutability() -> None:
    res = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        const norm = normalizeHelpTooltips(mod);
        const badKeys = [
          undefined,
          null,
          "",
          "   ",
          "unknown-id",
          "PACE-AND-CORE-LOOP",
          "__proto__",
          "constructor",
          "toString",
          "valueOf",
          42,
          {},
        ];
        const articleProbes = badKeys.map((k) => mod.getHelpArticleById(k) === null);
        const tooltipProbes = badKeys.map((k) => mod.getHelpTooltip(k) === null);

        let pushThrew = false;
        try {
          mod.HELP_ARTICLES.push({ id: "rogue" });
        } catch (err) {
          pushThrew = err instanceof TypeError;
        }

        emitResult({
          articleIds: mod.HELP_ARTICLES.map((a) => a.id),
          chapterCount: mod.HELP_VIDEO_CHAPTERS.length,
          tooltipIds: Object.keys(norm.byTopicId),
          allArticleProbesNull: articleProbes.every(Boolean),
          allTooltipProbesNull: tooltipProbes.every(Boolean),
          articlesFrozen: Object.isFrozen(mod.HELP_ARTICLES),
          chaptersFrozen: Object.isFrozen(mod.HELP_VIDEO_CHAPTERS),
          tooltipsFrozen: Object.isFrozen(mod.HELP_TOOLTIPS),
          pushThrew,
        });
        """
    )
    assert res["articleIds"] == list(EXPECTED_ARTICLE_IDS)
    assert res["chapterCount"] == 6
    assert set(res["tooltipIds"]) == set(EXPECTED_TOOLTIP_MAP.keys())
    assert res["allArticleProbesNull"] is True
    assert res["allTooltipProbesNull"] is True
    assert res["articlesFrozen"] is True
    assert res["chaptersFrozen"] is True
    assert res["tooltipsFrozen"] is True
    assert res["pushThrew"] is True


def test_t2_f1_02_filter_query_boundaries_empty_whitespace_case_special_regex_and_category() -> None:
    res = run_node_esm(
        r"""
        const { HELP_CATEGORIES, filterHelpArticles } = await import("./data/help_articles.js");
        const emptyA = filterHelpArticles().map((a) => a.id);
        const emptyB = filterHelpArticles({}).map((a) => a.id);
        const emptyC = filterHelpArticles({ query: "" }).map((a) => a.id);
        const wsD = filterHelpArticles({ query: "  \t\n  ", category: "all" }).map((a) => a.id);

        const discIds = filterHelpArticles({ query: "  DISCIPLINE SCORE " }).map((a) => a.id);
        const quietIds = filterHelpArticles({ query: "QUIET HOURS" }).map((a) => a.id);
        const goalIds = filterHelpArticles({ query: "cadence" }).map((a) => a.id);

        const adversarialQueries = [
          "[unclosed(regex*+?^$",
          "\\",
          "<script>alert(1)</script>",
          "__no_match_token_999__",
        ];
        const adversarialCounts = adversarialQueries.map(
          (q) => filterHelpArticles({ query: q }).length
        );

        const nonAllCats = HELP_CATEGORIES.filter((c) => c.id !== "all");
        const catChecks = nonAllCats.map((cat) => {
          const hits = filterHelpArticles({ category: cat.id });
          return hits.length >= 1 && hits.every((a) => a.category === cat.id);
        });
        const badCatCount = filterHelpArticles({ query: "", category: "nonexistent_cat" }).length;

        emitResult({
          firstCat: HELP_CATEGORIES[0],
          emptyA,
          emptyB,
          emptyC,
          wsD,
          discIds,
          quietIds,
          goalIds,
          adversarialCounts,
          allCatsValid: catChecks.every(Boolean),
          badCatCount,
        });
        """
    )
    canonical = list(EXPECTED_ARTICLE_IDS)
    assert res["firstCat"] == {"id": "all", "label": "All guides"}
    assert res["emptyA"] == canonical
    assert res["emptyB"] == canonical
    assert res["emptyC"] == canonical
    assert res["wsD"] == canonical
    assert "consistency-score-and-points" in res["discIds"]
    assert "iphone-pwa-and-reminders" in res["quietIds"]
    assert "goals-and-measurements" in res["goalIds"]
    assert res["adversarialCounts"] == [0, 0, 0, 0]
    assert res["allCatsValid"] is True
    assert res["badCatCount"] == 0


def test_t2_f1_03_hard_task_20pt_cap_and_5_hamilton_reasons_match_live_backend(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 9, 0, 0, tzinfo=UTC))
    work_id = auth_client.category_map()["Core work"]["category_id"]

    hard = auth_client.post(
        "/api/tasks",
        json={
            "title": "Hard architecture memo",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    ).json()["task"]
    second_hard = auth_client.post(
        "/api/tasks",
        json={
            "title": "Second hard task",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    )
    assert second_hard.status_code == 422

    auth_client.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "start"})
    e2e_harness.clock.advance_by(seconds=599)
    early_fin = auth_client.post(
        f"/api/tasks/{hard['task_id']}/hard-timer",
        json={"action": "finish"},
    ).json()
    assert early_fin["timer_completed"] is False and early_fin["points_awarded"] == 0

    e2e_harness.clock.advance_by(seconds=1)
    full_fin = auth_client.post(
        f"/api/tasks/{hard['task_id']}/hard-timer",
        json={"action": "finish"},
    ).json()
    assert full_fin["timer_completed"] is True and full_fin["points_awarded"] == 10

    comp = auth_client.post(
        f"/api/tasks/{hard['task_id']}/complete",
        json={"idempotency_key": "t2-f1-03-hard"},
    ).json()
    assert (full_fin["points_awarded"] + comp["points_awarded"]) == 20

    t_missing = auth_client.post(
        "/api/tasks",
        json={"title": "No reason", "category_id": work_id, "planned_date": "2026-11-16"},
    ).json()["task"]
    assert (
        auth_client.post(
            f"/api/tasks/{t_missing['task_id']}/postpone",
            json={"to_date": "2026-11-17"},
        ).status_code
        == 422
    )

    for idx, code in enumerate(("avoiding_discomfort", "distracted", "low_energy")):
        task = auth_client.post(
            "/api/tasks",
            json={"title": f"Reason {idx}", "category_id": work_id, "planned_date": "2026-11-16"},
        ).json()["task"]
        auth_client.post(
            f"/api/tasks/{task['task_id']}/postpone",
            json={"to_date": "2026-11-17", "reason_code": code},
        )
    me = auth_client.get("/api/me").json()
    assert sum(b["percent"] for b in me["postpone_reason_breakdown"]) == 100

    kb = run_node_esm(
        r"""
        const { getHelpArticleById, getHelpTooltip } = await import("./data/help_articles.js");
        const art = getHelpArticleById("hard-task-and-reasons");
        const tip = getHelpTooltip("hard-task-timer");
        emitResult({
          text: [
            art.title,
            art.summary,
            art.whyItMatters,
            ...art.howToSteps,
            art.formulaOrExample,
            tip.body,
          ].join(" "),
        });
        """
    )
    copy_text = kb["text"].lower()
    assert "10" in copy_text
    assert "2x" in copy_text or "20" in copy_text
    assert not re.search(r"(?<!never\s)(?<!not\s)\b30\s*(?:pts|points)\b", copy_text)
    for reason_name in (
        "avoiding discomfort",
        "distracted",
        "underestimated time",
        "low energy",
        "real emergency",
    ):
        assert reason_name in copy_text


def test_t2_f1_04_two_min_minimum_streak_only_and_avoid_slip_unbridgeable_match_backend(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC))
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "minimum_version": "2-min stretch",
        },
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/plan/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    min_log = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "outcome": "minimum",
            "minutes": 2,
            "idempotency_key": "t2-min-1",
        },
    ).json()
    assert min_log["points_awarded"] == 2
    today1 = auth_client.get("/api/today").json()
    gym_t1 = next(a for a in today1["activities"] if a["activity_id"] == gym["activity_id"])
    assert gym_t1["current_streak"] == 1
    assert gym_t1["is_met_today"] is False
    assert gym_t1["consistency_7d"]["days_met"] == 0
    assert today1["discipline_score"] == 0

    kept1 = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "t2-kept-1",
        },
    ).json()
    assert kept1["points_awarded"] == 15
    kept2 = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "t2-kept-2",
        },
    ).json()
    assert kept2["points_awarded"] == 0

    auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "slip",
            "idempotency_key": "t2-slip-1",
        },
    )
    today2 = auth_client.get("/api/today").json()
    ns_t2 = next(a for a in today2["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_t2["today_outcome"] == "slip"
    assert ns_t2["is_met_today"] is False
    assert ns_t2["current_streak"] == 0
    assert today2["total_points"] == 2

    cap_log = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 300,
            "idempotency_key": "t2-cap-300",
        },
    ).json()
    assert cap_log["points_awarded"] == 58  # 2 already earned -> capped at 60 total for Gym!

    kb = run_node_esm(
        r"""
        const { getHelpArticleById, getHelpTooltip } = await import("./data/help_articles.js");
        const a2 = getHelpArticleById("quick-logging-and-honesty");
        const a4 = getHelpArticleById("consistency-score-and-points");
        const tQuick = getHelpTooltip("quick-logging");
        const tDisc = getHelpTooltip("discipline-score");
        emitResult({
          a2Text: [a2.whyItMatters, ...a2.howToSteps, a2.formulaOrExample, tQuick.body].join(" "),
          a4Text: [a4.whyItMatters, ...a4.howToSteps, a4.formulaOrExample, tDisc.body].join(" "),
        });
        """
    )
    a2_lower = kb["a2Text"].lower()
    a4_lower = kb["a4Text"].lower()
    assert "2" in a2_lower and "streak" in a2_lower and "slip" in a2_lower
    assert "15" in a4_lower and "20" in a4_lower and "250" in a4_lower


def test_t2_f1_05_backdating_minus1d_scored_minus2d_zero_pts_3plus_days_422_and_future_422(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 14, 30, 0, tzinfo=UTC))
    work_id = auth_client.category_map()["Core work"]["category_id"]
    deep = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "Deep work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 60,
        },
    ).json()["activity"]

    assert (
        auth_client.post(
            "/api/log",
            json={
                "activity_id": deep["activity_id"],
                "category_id": work_id,
                "minutes": 15,
                "local_date": "2026-11-17",
                "idempotency_key": "t2-bd-fut",
            },
        ).status_code
        == 422
    )
    assert (
        auth_client.post(
            "/api/log",
            json={
                "activity_id": deep["activity_id"],
                "category_id": work_id,
                "minutes": 15,
                "local_date": "2026-11-13",
                "idempotency_key": "t2-bd-m3",
            },
        ).status_code
        == 422
    )

    m1 = auth_client.post(
        "/api/log",
        json={
            "activity_id": deep["activity_id"],
            "category_id": work_id,
            "minutes": 15,
            "local_date": "2026-11-15",
            "idempotency_key": "t2-bd-m1",
        },
    ).json()
    assert m1["logged_late"] is True and m1["points_awarded"] == 15

    m2 = auth_client.post(
        "/api/log",
        json={
            "activity_id": deep["activity_id"],
            "category_id": work_id,
            "minutes": 15,
            "local_date": "2026-11-14",
            "idempotency_key": "t2-bd-m2",
        },
    ).json()
    assert m2["logged_late"] is True and m2["points_awarded"] == 0

    kb = run_node_esm(
        r"""
        const { getHelpArticleById, getHelpTooltip } = await import("./data/help_articles.js");
        const a2 = getHelpArticleById("quick-logging-and-honesty");
        const tQuick = getHelpTooltip("quick-logging");
        emitResult({
          text: [a2.summary, a2.whyItMatters, ...a2.howToSteps, a2.formulaOrExample, tQuick.body].join(" "),
        });
        """
    )
    txt = kb["text"].lower()
    assert "yesterday" in txt or "1 day" in txt or "-1" in txt
    assert "0" in txt and ("2" in txt or "two" in txt)


def test_t2_f1_06_decreasing_metric_47pct_quiet_hours_half_open_and_4_vs_5_privacy_split(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={
            "timezone": "UTC",
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
            "reminder_channels": ["web_push"],
        },
    )
    auth_client.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/t2-ana",
            "keys": {"p256dh": "k1", "auth": "k2"},
        },
    )

    goal = auth_client.post(
        "/api/goals",
        json={"title": "Lean", "why": "Health", "target_date": "2027-03-01"},
    ).json()["goal"]
    assert (
        auth_client.post(
            f"/api/goals/{goal['goal_id']}/metrics",
            json={
                "name": "Bad Dec",
                "unit": "kg",
                "direction": "decrease",
                "baseline": 74.0,
                "target": 75.0,
                "cadence": "weekly",
            },
        ).status_code
        == 422
    )
    metric = auth_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
        },
    ).json()["metric"]
    assert (
        auth_client.post(
            f"/api/metrics/{metric['metric_id']}/measurements",
            json={"value": 75.0},
        ).json()["progress_pct"]
        == 0
    )
    assert (
        auth_client.post(
            f"/api/metrics/{metric['metric_id']}/measurements",
            json={"value": 67.0},
        ).json()["progress_pct"]
        == 100
    )
    assert (
        auth_client.post(
            f"/api/metrics/{metric['metric_id']}/measurements",
            json={"value": 71.2},
        ).json()["progress_pct"]
        == 47
    )

    e2e_harness.clock.set_local("2026-11-16", "22:00", "UTC")
    c22 = e2e_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert c22["suppressed_quiet_hours_count"] == 1 and c22["dispatched_count"] == 0

    e2e_harness.clock.set_local("2026-11-17", "06:59", "UTC")
    c0659 = e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert c0659["suppressed_quiet_hours_count"] == 1 and c0659["dispatched_count"] == 0

    e2e_harness.clock.set_local("2026-11-17", "07:00", "UTC")
    c0700 = e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert c0700["suppressed_quiet_hours_count"] == 0 and c0700["dispatched_count"] >= 1

    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    fam = auth_client.get("/api/family").json()
    eri_card = next(m for m in fam["members"] if m["user_id"] == eri_uid)
    for opt_in_key in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert opt_in_key not in eri_card

    kb = run_node_esm(
        r"""
        const { getHelpArticleById, getHelpTooltip } = await import("./data/help_articles.js");
        const g = getHelpArticleById("goals-and-measurements");
        const f = getHelpArticleById("family-and-privacy");
        const p = getHelpArticleById("iphone-pwa-and-reminders");
        const t = getHelpTooltip("points-freezes-sharing");
        emitResult({
          goals: [g.whyItMatters, ...g.howToSteps, g.formulaOrExample].join(" "),
          family: [f.whyItMatters, ...f.howToSteps, f.formulaOrExample, t.body].join(" "),
          pwa: [p.whyItMatters, ...p.howToSteps, p.formulaOrExample].join(" "),
        });
        """
    )
    assert "47" in kb["goals"]
    assert "opt-in" in kb["family"].lower() or "private" in kb["family"].lower()
    assert "22:00" in kb["pwa"] and "07:00" in kb["pwa"]


# ===========================================================================
# F2: Accessible Contextual `?` Popover Engine Boundaries (Tests 07-12)
# ===========================================================================


def test_t2_f2_01_unknown_topic_noop_and_rapid_hover_bridge_vs_leave_timeout() -> None:
    res = run_node_esm(
        r"""
        const { closeActiveHelpPopover, renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();

        closeActiveHelpPopover(doc);
        for (const bad of ["", "does-not-exist", null, undefined]) {
          const n = renderHelpTip(bad, {}, doc);
          if (n && n.nodeType === 1) doc.body.appendChild(n);
        }
        const badBtns = doc.querySelectorAll(".help-tip-btn").length;
        const badPops = doc.querySelectorAll(".help-popover").length;

        const tip = renderHelpTip("discipline-score", {}, doc);
        doc.body.appendChild(tip);
        const btn = tip.querySelector(".help-tip-btn");
        const pop = tip.querySelector(".help-popover");

        btn.dispatchEvent({ type: "mouseenter" });
        const openedOnHover = btn.getAttribute("aria-expanded") === "true" && !pop.hasAttribute("hidden");

        btn.dispatchEvent({ type: "mouseleave" });
        tip.dispatchEvent({ type: "mouseleave" });
        await new Promise((r) => setTimeout(r, 15));
        pop.dispatchEvent({ type: "mouseenter" });
        await new Promise((r) => setTimeout(r, 180));
        const staysOpenOnBridge =
          btn.getAttribute("aria-expanded") === "true" && !pop.hasAttribute("hidden");

        pop.dispatchEvent({ type: "mouseleave" });
        tip.dispatchEvent({ type: "mouseleave" });
        await new Promise((r) => setTimeout(r, 280));
        const closesAfterLeave =
          btn.getAttribute("aria-expanded") === "false" && pop.hasAttribute("hidden");

        emitResult({ badBtns, badPops, openedOnHover, staysOpenOnBridge, closesAfterLeave });
        """
    )
    assert res == {
        "badBtns": 0,
        "badPops": 0,
        "openedOnHover": True,
        "staysOpenOnBridge": True,
        "closesAfterLeave": True,
    }


def test_t2_f2_02_single_active_popover_enforcement_and_tap_toggle_across_ten_triggers() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const tips = PAYLOAD.topicIds.map((id) => {
          const t = renderHelpTip(id, {}, doc);
          doc.body.appendChild(t);
          return t;
        });

        const modes = ["click", "mouseenter", "focusin"];
        const counts = [];
        tips.forEach((tip, idx) => {
          const btn = tip.querySelector(".help-tip-btn");
          const mode = idx === tips.length - 1 ? "click" : modes[idx % modes.length];
          if (mode === "click") btn.click();
          else btn.dispatchEvent({ type: mode });
          const openPops = doc.querySelectorAll(".help-popover").filter((p) => !p.hasAttribute("hidden")).length;
          const openBtns = doc
            .querySelectorAll(".help-tip-btn")
            .filter((b) => b.getAttribute("aria-expanded") === "true").length;
          counts.push([openPops, openBtns]);
        });

        const lastBtn = tips[tips.length - 1].querySelector(".help-tip-btn");
        lastBtn.click();
        const finalOpenPops = doc.querySelectorAll(".help-popover").filter((p) => !p.hasAttribute("hidden")).length;
        const finalOpenBtns = doc
          .querySelectorAll(".help-tip-btn")
          .filter((b) => b.getAttribute("aria-expanded") === "true").length;

        emitResult({
          allSingleActive: counts.every(([p, b]) => p === 1 && b === 1),
          finalOpenPops,
          finalOpenBtns,
        });
        """,
        payload={"topicIds": list(EXPECTED_TOOLTIP_MAP.keys())},
    )
    assert res == {"allSingleActive": True, "finalOpenPops": 0, "finalOpenBtns": 0}


def test_t2_f2_03_simultaneous_today_and_quick_log_sheet_zero_duplicate_ids() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const todayHost = el("section", { id: "today-host" }, [], doc);
        const sheetDialog = el("dialog", { id: "quick-log-sheet" }, [], doc);
        const otherHost = el("section", { id: "other-views-host" }, [], doc);
        doc.body.appendChild(todayHost);
        doc.body.appendChild(sheetDialog);
        doc.body.appendChild(otherHost);

        for (const t of ["discipline-score", "pace-and-catch-up", "hard-task-timer", "quick-logging"]) {
          todayHost.appendChild(renderHelpTip(t, {}, doc));
        }
        sheetDialog.appendChild(renderHelpTip("quick-logging", {}, doc));
        for (const t of [
          "capacity-strip",
          "master-time-budget",
          "sunday-weekly-review",
          "outcome-metrics",
          "task-requests",
          "points-freezes-sharing",
        ]) {
          otherHost.appendChild(renderHelpTip(t, {}, doc));
        }

        const allIds = doc.querySelectorAll("[id]").map((n) => n.id);
        const quickAnchors = doc
          .querySelectorAll(".help-tip-anchor")
          .filter((a) => a.getAttribute("data-help-topic") === "quick-logging");
        const quickControls = quickAnchors.map((a) =>
          a.querySelector(".help-tip-btn").getAttribute("aria-controls")
        );
        const allResolved = quickControls.every((cid) => Boolean(doc.getElementById(cid)));

        emitResult({
          totalIdCount: allIds.length,
          uniqueIdCount: new Set(allIds).size,
          quickControls,
          allResolved,
        });
        """
    )
    assert res["totalIdCount"] == res["uniqueIdCount"]
    assert len(res["quickControls"]) == 2
    assert res["quickControls"][0] != res["quickControls"][1]
    assert all(
        re.match(r"^help-popover-quick-logging-\d+$", cid) for cid in res["quickControls"]
    )
    assert res["allResolved"] is True


def test_t2_f2_04_viewport_375px_edge_clamping_uses_css_modifier_classes_with_zero_inline_style() -> None:
    tooltip_src = (JS_DIR / "ui" / "tooltip.js").read_text(encoding="utf-8")
    stripped = strip_js_comments(tooltip_src)
    assert ".style" not in stripped
    assert '["style"]' not in stripped and "['style']" not in stripped
    assert "cssText" not in stripped
    assert 'setAttribute("style"' not in stripped and "setAttribute('style'" not in stripped

    comp_css = (CSS_DIR / "components.css").read_text(encoding="utf-8")
    for cls in (".help-popover--align-start", ".help-popover--align-end", ".help-popover--above"):
        assert cls in comp_css, f"Missing CSS modifier class {cls} in components.css"

    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const win = createMockWindow({ width: 375, height: 667 });
        doc.defaultView = win;
        const prevWin = globalThis.window;
        globalThis.window = win;
        try {
          const leftTip = renderHelpTip("discipline-score", { align: "auto" }, doc);
          const rightTip = renderHelpTip("pace-and-catch-up", { align: "auto" }, doc);
          const bottomTip = renderHelpTip("hard-task-timer", { align: "auto" }, doc);
          for (const t of [leftTip, rightTip, bottomTip]) doc.body.appendChild(t);

          leftTip.querySelector(".help-tip-btn").getBoundingClientRect = () => ({
            left: 8, right: 52, top: 80, bottom: 124, width: 44, height: 44,
          });
          leftTip.querySelector(".help-popover").getBoundingClientRect = () => ({
            left: -90, right: 190, top: 128, bottom: 268, width: 280, height: 140,
          });

          rightTip.querySelector(".help-tip-btn").getBoundingClientRect = () => ({
            left: 323, right: 367, top: 80, bottom: 124, width: 44, height: 44,
          });
          rightTip.querySelector(".help-popover").getBoundingClientRect = () => ({
            left: 205, right: 485, top: 128, bottom: 268, width: 280, height: 140,
          });

          bottomTip.querySelector(".help-tip-btn").getBoundingClientRect = () => ({
            left: 160, right: 204, top: 590, bottom: 634, width: 44, height: 44,
          });
          bottomTip.querySelector(".help-popover").getBoundingClientRect = () => ({
            left: 42, right: 322, top: 638, bottom: 798, width: 280, height: 160,
          });

          leftTip.querySelector(".help-tip-btn").click();
          const leftClass = leftTip.querySelector(".help-popover").className;

          rightTip.querySelector(".help-tip-btn").click();
          const rightClass = rightTip.querySelector(".help-popover").className;

          bottomTip.querySelector(".help-tip-btn").click();
          const bottomClass = bottomTip.querySelector(".help-popover").className;

          const anyStyleAttr = [leftTip, rightTip, bottomTip].some(
            (t) =>
              t.getAttribute("style") !== null ||
              t.querySelector(".help-tip-btn").getAttribute("style") !== null ||
              t.querySelector(".help-popover").getAttribute("style") !== null
          );
          emitResult({ leftClass, rightClass, bottomClass, anyStyleAttr });
        } finally {
          globalThis.window = prevWin;
        }
        """
    )
    assert "help-popover--align-start" in res["leftClass"]
    assert "help-popover--align-end" in res["rightClass"]
    assert "help-popover--above" in res["bottomClass"]
    assert res["anyStyleAttr"] is False


def test_t2_f2_05_escape_key_focus_restoration_outside_pointer_dismissal_and_deep_link_close() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const openedArticles = [];
        const tip = renderHelpTip(
          "outcome-metrics",
          { onOpenArticle: (id) => openedArticles.push(id) },
          doc
        );
        const outsideDiv = doc.createElement("div");
        doc.body.appendChild(tip);
        doc.body.appendChild(outsideDiv);

        const btn = tip.querySelector(".help-tip-btn");
        const pop = tip.querySelector(".help-popover");
        const link = pop.querySelector(".help-popover__link");
        const lacksNativeContains = typeof btn.contains === "undefined";

        let focusCalls = 0;
        btn.focus = () => {
          focusCalls += 1;
          doc.activeElement = btn;
        };

        btn.click();
        dispatchEscapeKey(doc, btn);
        const focusAfterFirstEsc = focusCalls;
        const closedAfterEsc = pop.hasAttribute("hidden") && btn.getAttribute("aria-expanded") === "false";
        dispatchEscapeKey(doc, btn);
        const focusAfterSecondEsc = focusCalls;

        btn.click();
        doc.dispatchEvent({ type: "pointerdown", target: link, preventDefault() {} });
        const staysOpenOnInsidePointer = !pop.hasAttribute("hidden");
        dispatchOutsideTap(doc, outsideDiv);
        const closesOnOutsidePointer = pop.hasAttribute("hidden");

        btn.click();
        link.click();
        const closedAfterDeepLink =
          pop.hasAttribute("hidden") && btn.getAttribute("aria-expanded") === "false";

        emitResult({
          lacksNativeContains,
          closedAfterEsc,
          focusAfterFirstEsc,
          focusAfterSecondEsc,
          staysOpenOnInsidePointer,
          closesOnOutsidePointer,
          closedAfterDeepLink,
          openedArticles,
        });
        """
    )
    assert res == {
        "lacksNativeContains": True,
        "closedAfterEsc": True,
        "focusAfterFirstEsc": 1,
        "focusAfterSecondEsc": 1,
        "staysOpenOnInsidePointer": True,
        "closesOnOutsidePointer": True,
        "closedAfterDeepLink": True,
        "openedArticles": ["goals-and-measurements"],
    }


def test_t2_f2_06_wcag_aa_contrast_light_and_dark_44px_tap_floor_18px_glyph_and_sentence_cap() -> None:
    tokens_css = (CSS_DIR / "tokens.css").read_text(encoding="utf-8")
    comp_css = (CSS_DIR / "components.css").read_text(encoding="utf-8")
    light_pal, dark_pal = parse_css_theme_tokens(tokens_css)

    help_css_blocks = re.findall(r"\.help-(?:tip|popover)[^{]*\{([^}]*)\}", comp_css)
    assert help_css_blocks, "Expected .help-tip-* and .help-popover* rules in components.css"
    for block_body in help_css_blocks:
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block_body), (
            f"Hardcoded hex literal found inside .help-* rule: {block_body!r}"
        )

    assert re.search(r"\.help-tip-glyph\s*\{[^}]*width\s*:\s*18px", comp_css)
    assert re.search(r"\.help-tip-glyph\s*\{[^}]*height\s*:\s*18px", comp_css)

    for theme_name, pal in (("light", light_pal), ("dark", dark_pal)):
        for fg in ("--text-primary", "--text-secondary", "--text-muted"):
            for bg in ("--bg-surface", "--bg-elevated", "--bg-subtle"):
                assert wcag_contrast_ratio(pal[fg], pal[bg]) >= 4.5, f"{theme_name} {fg}/{bg}"
        if "--cat-work-text" in pal:
            assert wcag_contrast_ratio(pal["--cat-work-text"], pal["--bg-elevated"]) >= 4.5
        for ui in ("--border-control", "--focus-ring"):
            assert wcag_contrast_ratio(pal[ui], pal["--bg-surface"]) >= 3.0

    tips = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        const norm = normalizeHelpTooltips(mod);
        emitResult({ bodies: norm.list.map((t) => t.body) });
        """
    )["bodies"]
    assert len(tips) == 12
    for body in tips:
        stripped = body.strip()
        assert 20 <= len(stripped) <= 450, f"Tooltip body length out of bounds: {stripped!r}"
        assert "<" not in stripped and ">" not in stripped
        sentences = [s for s in re.split(r"[.!?]+(?:\s+|$)", stripped) if s.strip()]
        assert 1 <= len(sentences) <= 2, f"Expected 1-2 sentences, got {len(sentences)}: {stripped!r}"


# ===========================================================================
# F3: `media-src 'self'` CSP, `stride-pwa-v3` SW & Scanner Rules (Tests 13-18)
# ===========================================================================


def test_t2_f3_01_mp4_http_range_partial_content_206_and_unsatisfiable_range_416(
    anon_client: StrideE2EClient,
) -> None:
    r_head = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-63"},
    )
    assert r_head.status_code == 206
    assert r_head.headers.get("accept-ranges", "").lower() == "bytes"
    assert r_head.headers["content-type"].lower().startswith("video/mp4")
    assert len(r_head.content) == 64
    assert r_head.content[4:8] == b"ftyp"
    cr_match = re.match(r"^bytes 0-63/(\d+)$", r_head.headers.get("content-range", ""))
    assert cr_match is not None
    assert int(cr_match.group(1)) < 5 * 1024 * 1024
    assert "no-store" not in r_head.headers.get("cache-control", "").lower()

    r_mid = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=1024-2047"},
    )
    assert r_mid.status_code == 206
    assert len(r_mid.content) == 1024
    assert r_mid.headers.get("content-range", "").startswith("bytes 1024-2047/")

    r_oob = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=99999999-99999999"},
    )
    assert r_oob.status_code == 416


def test_t2_f3_02_vtt_and_poster_mime_types_nosniff_and_disallowed_http_verbs_405(
    anon_client: StrideE2EClient,
) -> None:
    vtt = anon_client.get("/static/media/stride-overview-30s.vtt")
    assert vtt.status_code == 200
    assert vtt.headers["content-type"].lower().startswith("text/vtt")
    assert vtt.headers.get("x-content-type-options", "").lower() == "nosniff"
    assert vtt.text.lstrip("\ufeff").startswith("WEBVTT")

    png = anon_client.get("/static/media/stride-overview-poster.png")
    assert png.status_code == 200
    assert png.headers["content-type"].lower() == "image/png"
    assert png.headers.get("x-content-type-options", "").lower() == "nosniff"
    assert png.content[:8] == PNG_SIGNATURE

    for verb in ("PUT", "DELETE", "PATCH"):
        res = anon_client.request(verb, "/static/media/stride-overview-30s.mp4")
        assert res.status_code == 405


def test_t2_f3_03_csp_policy_enforces_exact_media_src_self_and_rejects_cdn_or_unsafe_directives(
    anon_client: StrideE2EClient,
) -> None:
    routes = (
        "/",
        "/prototype.html",
        "/sw.js",
        "/static/media/stride-overview-30s.vtt",
        "/static/media/stride-overview-30s.mp4",
        "/api/health",
    )
    for route in routes:
        resp = anon_client.get(route)
        assert resp.status_code == 200
        csp = resp.headers.get("content-security-policy", "")
        directives = parse_csp_directives(csp)
        assert directives.get("media-src") == ["'self'"]
        assert directives.get("default-src") == ["'self'"]
        assert directives.get("script-src") == ["'self'"]
        assert directives.get("style-src") == ["'self'"]
        assert directives.get("object-src") == ["'none'"]
        assert directives.get("frame-ancestors") == ["'none'"]
        lower = csp.lower()
        for banned in (
            "'unsafe-inline'",
            "'unsafe-eval'",
            "'wasm-unsafe-eval'",
            "*",
            "http:",
            "blob:",
            "jsdelivr",
        ):
            assert banned not in lower, f"Banned CSP token {banned!r} on {route}"


def test_t2_f3_04_sw_vm_undefined_headers_vs_range_get_only_vs_range_has_vs_mp4_passthrough() -> None:
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        let waitP = null;
        vmSw.listeners.get("install")({ waitUntil(p) { waitP = p; } });
        await waitP;

        function fire(request) {
          let responded = false;
          let promise = null;
          vmSw.listeners.get("fetch")({
            request,
            respondWith(p) {
              responded = true;
              promise = p;
            },
          });
          return { responded, promise };
        }

        const helpJsUrl = "https://stride.example/static/js/views/help.js";
        vmSw.setSimulatedFetch(async () => new vmSw.FakeResponse("/* help */", { status: 200 }));
        const r1 = fire({ method: "GET", url: helpJsUrl });
        await r1.promise;

        const r2 = fire({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-poster.png",
          headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-63" : null) },
        });
        const r3 = fire({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-poster.png",
          headers: { has: (k) => k.toLowerCase() === "range" },
        });
        const r4 = fire({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-30s.mp4",
        });

        const partialUrl = "https://stride.example/static/media/partial-test.txt";
        vmSw.setSimulatedFetch(async () => new vmSw.FakeResponse("part", { status: 206 }));
        const r5 = fire({ method: "GET", url: partialUrl });
        if (r5.promise) await r5.promise;

        const v2 = vmSw.cacheBuckets.get("stride-pwa-v3");
        emitResult({
          r1Responded: r1.responded,
          r1Cached: v2.has(helpJsUrl),
          r2Responded: r2.responded,
          r3Responded: r3.responded,
          r4Responded: r4.responded,
          mp4InCache: Array.from(v2.keys()).some((k) => k.endsWith(".mp4")),
          partial206Cached: v2.has(partialUrl),
        });
        """
    )
    assert res == {
        "r1Responded": True,
        "r1Cached": True,
        "r2Responded": False,
        "r3Responded": False,
        "r4Responded": False,
        "mp4InCache": False,
        "partial206Cached": False,
    }


def test_t2_f3_05_sw_v2_cache_migration_prunes_v1_and_precache_manifest_excludes_mp4() -> None:
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        vmSw.cacheBuckets.set("stride-pwa-v0", new Map([["/a", {}]]));
        vmSw.cacheBuckets.set("stride-pwa-v1", new Map([["/b", {}]]));

        let w1 = null;
        vmSw.listeners.get("install")({ waitUntil(p) { w1 = p; } });
        await w1;
        let w2 = null;
        vmSw.listeners.get("activate")({ waitUntil(p) { w2 = p; } });
        await w2;

        emitResult({
          bucketNames: Array.from(vmSw.cacheBuckets.keys()),
          urls: Array.from(vmSw.cacheBuckets.get("stride-pwa-v3").keys()),
        });
        """
    )
    assert res["bucketNames"] == ["stride-pwa-v3"]
    urls = set(res["urls"])
    assert len(urls) == 33
    for required in (
        "/static/js/data/help_articles.js",
        "/static/js/ui/tooltip.js",
        "/static/js/views/help.js",
        "/static/media/stride-overview-poster.png",
        "/static/media/stride-overview-30s.vtt",
    ):
        assert required in urls
    assert not any(u.endswith(".mp4") for u in urls)


def test_t2_f3_06_static_scanner_media_rules_reject_corrupt_vtt_mp4_and_unsafe_csp(
    tmp_path: Path,
    anon_client: StrideE2EClient,
) -> None:
    def _is_compliant_csp(csp_value: str) -> bool:
        if not csp_value or not csp_value.strip() or "," in csp_value:
            return False
        directives = parse_csp_directives(csp_value)
        if directives.get("media-src") != ["'self'"]:
            return False
        if directives.get("default-src") != ["'self'"] or directives.get("script-src") != ["'self'"]:
            return False
        if directives.get("style-src") != ["'self'"] or directives.get("object-src") != ["'none'"]:
            return False
        lower = csp_value.lower()
        return not any(
            tok in lower
            for tok in ("'unsafe-inline'", "'unsafe-eval'", "*", "http:", "blob:", "jsdelivr")
        )

    root_resp = anon_client.get("/")
    assert root_resp.status_code == 200
    live_csp = root_resp.headers["content-security-policy"]
    assert _is_compliant_csp(live_csp) is True

    csp_no_media = re.sub(r"media-src\s+'self'\s*;?\s*", "", live_csp)
    assert _is_compliant_csp(csp_no_media) is False
    csp_cdn_media = live_csp.replace("media-src 'self'", "media-src https://cdn.jsdelivr.net")
    assert _is_compliant_csp(csp_cdn_media) is False
    csp_unsafe = live_csp.replace("script-src 'self'", "script-src 'self' 'unsafe-inline'")
    assert _is_compliant_csp(csp_unsafe) is False

    live_vtt = parse_and_validate_webvtt(VTT_PATH)
    assert live_vtt["valid"] is True and live_vtt["errors"] == []
    live_mp4 = inspect_iso_bmff_atoms(MP4_PATH)
    assert live_mp4["has_ftyp_header"] is True and live_mp4["is_faststart"] is True
    live_png = inspect_rgba_png(POSTER_PNG_PATH, expected_size=(1080, 1920))
    assert live_png["valid"] is True and live_png["color_type"] == 6

    bad_vtt = tmp_path / "bad.vtt"
    bad_vtt.write_text("INVALID_HEADER\n00:00.000 --> 00:05.000\nHi\n", encoding="utf-8")
    assert parse_and_validate_webvtt(bad_vtt)["valid"] is False

    leak_vtt = tmp_path / "leak.vtt"
    leak_vtt.write_text(
        VTT_PATH.read_text(encoding="utf-8").rstrip("\n")
        + " <script>x</script> foo"
        + "@"
        + "google"
        + ".com\n",
        encoding="utf-8",
    )
    leak_res = parse_and_validate_webvtt(leak_vtt)
    assert leak_res["valid"] is False and len(leak_res["errors"]) >= 2

    bad_mp4 = tmp_path / "bad.mp4"
    bad_mp4.write_bytes(b"\x00\x00\x00\x18NOPEisom000000000000")
    bad_mp4_res = inspect_iso_bmff_atoms(bad_mp4)
    assert bad_mp4_res["has_ftyp_header"] is False and bad_mp4_res["is_faststart"] is False

    bad_png = tmp_path / "bad_rgb.png"
    bad_png.write_bytes(build_minimal_png_bytes(width=16, height=16, color_type=2))
    bad_png_res = inspect_rgba_png(bad_png, expected_size=(16, 16))
    assert bad_png_res["valid"] is False and bad_png_res["color_type"] == 2


# ===========================================================================
# F4: Canonical `1080x1920` 30s HyperFrames Composition Boundaries (Tests 19-24)
# ===========================================================================


def test_t2_f4_01_composition_outside_static_root_dimensions_and_hidden_clip_css() -> None:
    assert HYPERFRAMES_HTML_PATH.is_file()
    assert list(STATIC_DIR.rglob("*explainer*")) == []
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    root = info["root_attrs"]
    assert root is not None
    assert root.get("data-composition-id") == "stride-overview-30s"
    assert root.get("data-start") == "0"
    assert root.get("data-width") == "1080"
    assert root.get("data-height") == "1920"
    sizing_styles = root.get("style", "") + "\n" + info["joined_styles"]
    assert "1080px" in sizing_styles and "1920px" in sizing_styles
    assert "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js" in info["external_scripts"]
    assert re.search(r"\.clip\s*\{[^}]*visibility\s*:\s*hidden", info["joined_styles"])
    assert info["video_clips"] == []


def test_t2_f4_02_all_clips_have_finite_numeric_start_and_duration_and_non_overlapping_tracks() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    clips = info["clips"]
    assert len(clips) >= 6
    seen_ids: set[str] = set()
    tracks: dict[str, list[tuple[float, float]]] = {}
    all_intervals: set[tuple[float, float]] = set()

    for clip in clips:
        cid = clip["id"]
        assert cid and cid not in seen_ids, f"Missing or duplicate clip id: {cid!r}"
        seen_ids.add(cid)
        ds, dd = str(clip["data_start"] or ""), str(clip["data_duration"] or "")
        assert re.match(r"^\d+(?:\.\d+)?$", ds), f"Non-numeric data-start {ds!r} on {cid}"
        assert re.match(r"^\d+(?:\.\d+)?$", dd), f"Non-numeric data-duration {dd!r} on {cid}"
        start = float(ds)
        dur = float(dd)
        assert 0.0 <= start < 30.0 and dur > 0.0 and start + dur <= 30.0001
        t_key = str(clip["data_track_index"])
        tracks.setdefault(t_key, []).append((start, start + dur))
        all_intervals.add((round(start, 2), round(start + dur, 2)))

    for t_key, spans in tracks.items():
        ordered = sorted(spans)
        for i in range(1, len(ordered)):
            assert ordered[i - 1][1] <= ordered[i][0] + 1e-6, f"Overlap on track {t_key}"

    required = {(0.0, 4.5), (4.5, 9.5), (9.5, 16.0), (16.0, 21.5), (21.5, 26.0), (26.0, 30.0)}
    assert required.issubset(all_intervals)


def test_t2_f4_03_synchronous_paused_gsap_timeline_exact_30s_duration_and_zero_infinite_or_play() -> None:
    vm_res = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH)
    assert vm_res["registeredSync"] is True
    assert vm_res["paused"] is True
    assert vm_res["playCalled"] is False
    assert vm_res["infiniteRepeat"] is False
    assert abs(float(vm_res["duration"]) - 30.0) < 1e-6


def test_t2_f4_04_strict_frame_determinism_zero_random_clock_fetch_or_css_keyframes() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    tl_code = strip_js_comments(info["inline_scripts"][0])
    for banned in ("Math.random", "Date.now", "new Date", "fetch(", "XMLHttpRequest", ".play("):
        assert banned not in tl_code, f"Non-deterministic token {banned!r} in timeline script"

    styles = info["joined_styles"]
    assert "#3b82f6" not in styles.lower()
    assert "roboto" not in styles.lower()
    for calm_hex in ("#f7f6f2", "#2f66d0", "#e09b2d", "#6c9e78", "#d15f3b"):
        assert calm_hex in info["raw_html"].lower()
    assert "tabular-nums" in info["raw_html"]


def test_t2_f4_05_verbatim_playback_driver_boundary_visibility_at_exact_scene_transitions() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    driver = info["inline_scripts"][-1]
    for marker in (
        "[data-composition-id]",
        ".clip[data-start][data-duration]",
        "parseFloat(clip.dataset.start)",
        "parseFloat(clip.dataset.duration)",
        "window.__timelines",
        "timeline.seek(t)",
    ):
        assert marker in driver

    ordered_spans = (
        (0.0, 4.5),
        (4.5, 9.5),
        (9.5, 16.0),
        (16.0, 21.5),
        (21.5, 26.0),
        (26.0, 30.0),
    )
    primary_order: list[str] = []
    for span in ordered_spans:
        matching = [
            c
            for c in info["clips"]
            if (
                round(float(c["data_start"]), 2),
                round(float(c["data_start"]) + float(c["data_duration"]), 2),
            )
            == span
        ]
        assert matching, f"Missing primary scene clip for span {span}"
        matching.sort(
            key=lambda c: (
                0 if "scene" in c["classes"] else 1,
                int(c["data_track_index"]) if str(c["data_track_index"]).isdigit() else 99,
            )
        )
        primary_order.append(matching[0]["id"])
    primary_ids = set(primary_order)
    assert len(primary_ids) == 6

    boundaries = [-0.1, 0.0, 4.499, 4.5, 9.5, 16.0, 21.5, 26.0, 29.999, 30.0]
    vm_res = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH, sample_times=boundaries)
    vis_by_time = vm_res["visibleClipsByTime"]
    observed_sequence: list[str] = []
    for t_val in boundaries:
        t_key = str(t_val) if str(t_val) in vis_by_time else str(int(t_val))
        vis_primary = [cid for cid in vis_by_time[t_key] if cid in primary_ids]
        if t_val < 0.0 or t_val >= 30.0:
            assert len(vis_primary) == 0, f"Expected 0 primary scenes at t={t_val}, got {vis_primary}"
        else:
            assert len(vis_primary) == 1, f"Expected 1 primary scene at t={t_val}, got {vis_primary}"
            if not observed_sequence or observed_sequence[-1] != vis_primary[0]:
                observed_sequence.append(vis_primary[0])
    assert observed_sequence == primary_order


def test_t2_f4_06_six_storyboard_scenes_encode_required_headlines_and_5_reason_chips() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    txt = info["rendered_text"].lower()
    for headline in (
        "know where your time goes",
        "log daily effort in two taps",
        "turn discomfort and excuses into action",
        "tie daily discipline to measured results",
        "plan together without losing privacy",
        "own your hours",
        "beat your records",
        "get results",
    ):
        assert headline in txt, f"Missing storyboard headline {headline!r}"
    assert "10:00" in txt
    assert "47%" in txt or "71.2" in txt or "68" in txt
    for reason_chip in (
        "avoiding discomfort",
        "distracted",
        "underestimated time",
        "low energy",
        "real emergency",
    ):
        assert reason_chip in txt, f"Missing postpone reason chip {reason_chip!r}"


# ===========================================================================
# F5: Procedural Soundtrack, CDP Renderer & Media Binary Boundaries (Tests 25-30)
# ===========================================================================


def test_t2_f5_01_mp4_size_under_5mb_and_iso_bmff_moov_before_mdat_faststart() -> None:
    assert MP4_PATH.is_file()
    mp4_bytes = MP4_PATH.read_bytes()
    assert 10_000 < len(mp4_bytes) < 5 * 1024 * 1024

    boxes = parse_mp4_top_level_boxes(mp4_bytes)
    box_types = [b_type for b_type, _, _ in boxes]
    assert box_types[0] == b"ftyp"
    assert b"moov" in box_types and b"mdat" in box_types
    assert box_types.index(b"moov") < box_types.index(b"mdat")

    synthetic_bad = (
        struct.pack(">I4s", 16, b"ftyp")
        + b"isom0000"
        + struct.pack(">I4s", 16, b"mdat")
        + b"01234567"
        + struct.pack(">I4s", 16, b"moov")
        + b"01234567"
    )
    bad_types = [b_type for b_type, _, _ in parse_mp4_top_level_boxes(synthetic_bad)]
    assert not (bad_types.index(b"moov") < bad_types.index(b"mdat"))


def test_t2_f5_02_ffprobe_mp4_streams_1080x1920_h264_yuv420p_aac_30s_and_frame_count() -> None:
    meta = probe_mp4_streams_and_format(MP4_PATH)
    assert abs(meta["duration"] - 30.0) <= 0.15
    vs = meta["video_stream"]
    aus = meta["audio_stream"]
    assert vs["codec_name"] == "h264"
    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1920
    assert vs["pix_fmt"] == "yuv420p"
    assert vs.get("r_frame_rate") == "30/1"
    nb_frames = int(vs.get("nb_frames", "0"))
    assert 895 <= nb_frames <= 905
    assert aus["codec_name"] == "aac"
    assert abs(float(aus.get("duration", meta["duration"])) - 30.0) <= 0.25


def test_t2_f5_03_poster_png_1080x1920_8bit_rgba_color_type_6_and_rejects_rgb_color_type_2(
    tmp_path: Path,
) -> None:
    assert POSTER_PNG_PATH.is_file()
    info = inspect_rgba_png(POSTER_PNG_PATH, expected_size=(1080, 1920))
    assert info["valid"] is True and info["errors"] == []
    assert info["bit_depth"] == 8 and info["color_type"] == 6
    assert info["width"] == 1080 and info["height"] == 1920
    assert info["raw_scanline_bytes"] == 1920 * (1 + 1080 * 4)
    assert info["distinct_sampled_colors"] >= 16

    rgb_path = tmp_path / "bad_rgb.png"
    rgb_path.write_bytes(build_minimal_png_bytes(width=16, height=16, color_type=2))
    rgb_info = inspect_rgba_png(rgb_path, expected_size=(16, 16))
    assert rgb_info["valid"] is False
    assert rgb_info["color_type"] == 2
    assert any("color_type=6" in err for err in rgb_info["errors"])

    corrupt_crc_bytes = bytearray(build_minimal_png_bytes(width=16, height=16, color_type=6))
    corrupt_crc_bytes[32] ^= 0xFF
    corrupt_crc_path = tmp_path / "bad_crc.png"
    corrupt_crc_path.write_bytes(bytes(corrupt_crc_bytes))
    crc_info = inspect_rgba_png(corrupt_crc_path, expected_size=(16, 16))
    assert crc_info["valid"] is False
    assert any("CRC32 mismatch" in err for err in crc_info["errors"])

    corrupt_sig_path = tmp_path / "bad_sig.png"
    corrupt_sig_path.write_bytes(b"NOT_A_VALID_PNG_BUFFER_0123456789ABCDEF")
    sig_info = inspect_rgba_png(corrupt_sig_path, expected_size=(16, 16))
    assert sig_info["valid"] is False
    assert any("Invalid PNG signature" in err for err in sig_info["errors"])


def test_t2_f5_04_webvtt_contiguous_0_to_30s_cues_utf8_no_overlaps_and_6_scene_alignment() -> None:
    assert VTT_PATH.is_file()
    vtt_text = VTT_PATH.read_text(encoding="utf-8")
    assert "<script" not in vtt_text.lower()
    cues = parse_webvtt_cues(vtt_text)
    assert len(cues) >= 6
    assert abs(cues[0]["start"] - 0.0) <= 0.25
    assert abs(cues[-1]["end"] - 30.0) <= 0.25
    for idx, cue in enumerate(cues):
        assert cue["start"] < cue["end"]
        assert cue["text"]
        if idx + 1 < len(cues):
            assert cue["end"] <= cues[idx + 1]["start"] + 1e-6
            assert cues[idx + 1]["start"] - cue["end"] <= 0.5

    chapters = run_node_esm(
        r"""
        const { HELP_VIDEO_CHAPTERS } = await import("./data/help_articles.js");
        emitResult({ chapters: HELP_VIDEO_CHAPTERS });
        """
    )["chapters"]
    assert [(c["timeLabel"], float(c["startSeconds"])) for c in chapters] == [
        (lbl, s) for lbl, s, _ in EXPECTED_VIDEO_CHAPTERS
    ]
    cue_starts = [c["start"] for c in cues]
    for ch in chapters:
        ch_start = float(ch["startSeconds"])
        assert any(abs(cs - ch_start) <= 0.25 for cs in cue_starts), (
            f"Chapter start {ch_start} misaligned with WebVTT cue starts {cue_starts}"
        )


def test_t2_f5_05_soundtrack_synthesizer_stdlib_ast_and_decoded_aac_non_silent_unclipped() -> None:
    assert SOUNDTRACK_SCRIPT_PATH.is_file()
    tree = ast.parse(SOUNDTRACK_SCRIPT_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                assert root_mod in sys.stdlib_module_names, f"Non-stdlib import {root_mod}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            assert root_mod in sys.stdlib_module_names, f"Non-stdlib import {root_mod}"

    assert MP4_PATH.is_file() and FFMPEG_BIN.is_file()
    proc = subprocess.run(
        [
            str(FFMPEG_BIN),
            "-v",
            "error",
            "-i",
            str(MP4_PATH),
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            "22050",
            "pipe:1",
        ],
        capture_output=True,
        timeout=25,
        check=True,
    )
    raw_pcm = proc.stdout
    sample_count = len(raw_pcm) // 2
    assert abs(sample_count - 22050 * 30) <= 4410
    samples = struct.unpack(f"<{sample_count}h", raw_pcm[: sample_count * 2])

    for _, s_sec, e_sec in EXPECTED_VIDEO_CHAPTERS:
        i0 = int(s_sec * 22050)
        i1 = min(sample_count, int(e_sec * 22050))
        seg = samples[i0:i1]
        rms = math.sqrt(sum(float(v) * float(v) for v in seg) / len(seg))
        peak = max(abs(v) for v in seg)
        assert rms >= 80.0, f"Decoded AAC window [{s_sec}, {e_sec}] too quiet (rms={rms})"
        assert peak < 32700, f"Decoded AAC window [{s_sec}, {e_sec}] clipped (peak={peak})"


def test_t2_f5_06_render_hyperframes_mjs_zero_file_scheme_valid_syntax_and_raf_guard() -> None:
    assert RENDER_SCRIPT_PATH.is_file()
    check_proc = subprocess.run(
        ["node", "--check", str(RENDER_SCRIPT_PATH)],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert check_proc.returncode == 0, check_proc.stderr
    src = RENDER_SCRIPT_PATH.read_text(encoding="utf-8")
    assert ("file:" + "//") not in src
    assert "900" in src or "30" in src
    assert "faststart" in src.lower()


# ===========================================================================
# F6: Help Center View & `9:16` Video Hero Player Boundaries (Tests 31-36)
# ===========================================================================


def test_t2_f6_01_zero_match_search_empty_state_and_one_tap_clear_reset() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const initialVisible = getVisibleDetails(root).length;
        const search = root.querySelector("#help-search-input") || root.querySelectorAll("input")[0];
        search.value = "zzzz_unmatched_needle_404";
        search.dispatchEvent({ type: "input" });

        const zeroVisible = getVisibleDetails(root).length;
        const clearBtn = root
          .querySelectorAll("button")
          .find((b) => /clear|reset|show all/i.test(b.textContent) && !isElementHidden(b));
        const clearBtnType = clearBtn?.getAttribute("type");
        clearBtn?.click();

        emitResult({
          initialVisible,
          zeroVisible,
          hasClearBtn: Boolean(clearBtn),
          clearBtnType,
          valueAfterClear: search.value,
          restoredVisible: getVisibleDetails(root).length,
        });
        """
    )
    assert res == {
        "initialVisible": 9,
        "zeroVisible": 0,
        "hasClearBtn": True,
        "clearBtnType": "button",
        "valueAfterClear": "",
        "restoredVisible": 9,
    }


def test_t2_f6_02_invalid_deep_link_article_id_fallback_without_crash_vs_valid_auto_expand() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();

        const badIds = ["nonexistent-article-999", "", null, "__proto__"];
        const badCounts = badIds.map((badId) => {
          const root = doc.createElement("div");
          invokeRenderHelpView(helpMod, root, { articleId: badId }, doc);
          return getVisibleDetails(root).length;
        });

        const validChecks = PAYLOAD.articleIds.map((aid) => {
          const root = doc.createElement("div");
          invokeRenderHelpView(helpMod, root, { articleId: aid }, doc);
          const allDetails = root.querySelectorAll("details");
          const target = root.querySelector(`#help-article-${aid}`);
          const openIds = allDetails.filter((d) => d.open === true).map((d) => d.id);
          const hasSteps = target.querySelectorAll("li").length >= 2;
          return (
            Boolean(target) &&
            target.open === true &&
            target.hasAttribute("open") &&
            openIds.length === 1 &&
            openIds[0] === `help-article-${aid}` &&
            hasSteps
          );
        });

        emitResult({ badCounts, allValidOk: validChecks.every(Boolean) });
        """,
        payload={"articleIds": list(EXPECTED_ARTICLE_IDS)},
    )
    assert res["badCounts"] == [9, 9, 9, 9]
    assert res["allValidOk"] is True


def test_t2_f6_03_chapter_seek_chips_guard_missing_and_rejecting_video_play_in_headless_dom() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const video = root.querySelector("#stride-help-video");
        const track = video.querySelector("track");
        const chips = root.querySelectorAll(".help-chapter-chip");

        const seeksUndefinedPlay = [];
        for (const chip of chips) {
          chip.click();
          seeksUndefinedPlay.push(Number(video.currentTime));
        }

        let unhandled = 0;
        const onRej = () => { unhandled += 1; };
        process.on("unhandledRejection", onRej);
        video.play = () => Promise.reject(new Error("NotAllowedError"));
        chips[3].click();
        await new Promise((r) => setTimeout(r, 20));
        process.off("unhandledRejection", onRej);

        emitResult({
          controls: video.hasAttribute("controls"),
          playsinline: video.hasAttribute("playsinline"),
          preload: video.getAttribute("preload"),
          poster: video.getAttribute("poster"),
          src: getVideoSource(video),
          trackDefault: track.hasAttribute("default"),
          trackSrc: track.getAttribute("src"),
          chipSecs: chips.map((c) => c.getAttribute("data-chapter-seconds")),
          seeksUndefinedPlay,
          afterRejectSeek: Number(video.currentTime),
          unhandled,
        });
        """
    )
    assert res["controls"] is True
    assert res["playsinline"] is True
    assert res["preload"] == "metadata"
    assert res["poster"] == "/static/media/stride-overview-poster.png"
    assert res["src"] == "/static/media/stride-overview-30s.mp4"
    assert res["trackDefault"] is True
    assert res["trackSrc"] == "/static/media/stride-overview-30s.vtt"
    assert res["chipSecs"] == ["0", "4.5", "9.5", "16", "21.5", "26"]
    assert res["seeksUndefinedPlay"] == [0.0, 4.5, 9.5, 16.0, 21.5, 26.0]
    assert res["afterRejectSeek"] == 16.0
    assert res["unhandled"] == 0


def test_t2_f6_04_combined_category_chip_and_keyword_intersection_and_null_container_guard() -> None:
    res = run_node_esm(
        r"""
        const { HELP_ARTICLES, HELP_CATEGORIES } = await import("./data/help_articles.js");
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();

        helpMod.renderHelpView(null, {});

        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const pwaArticle = HELP_ARTICLES.find((a) => a.id === "iphone-pwa-and-reminders");
        const otherCat = HELP_CATEGORIES.find((c) => c.id !== "all" && c.id !== pwaArticle.category);

        const otherChip =
          root.querySelector(`[data-help-category="${otherCat.id}"]`) ||
          root.querySelectorAll("button").find((b) => b.textContent.trim() === otherCat.label);
        otherChip.click();
        const catOnlyCount = getVisibleDetails(root).length;

        const search = root.querySelector("#help-search-input") || root.querySelectorAll("input")[0];
        search.value = "Home Screen";
        search.dispatchEvent({ type: "input" });
        const disjointCount = getVisibleDetails(root).length;

        const allChip =
          root.querySelector('[data-help-category="all"]') ||
          root.querySelectorAll("button").find((b) => b.textContent.trim() === "All guides");
        allChip.click();
        const restoredKeywordIds = getVisibleDetails(root).map((d) => d.id);

        emitResult({ catOnlyCount, disjointCount, restoredKeywordIds });
        """
    )
    assert 1 <= res["catOnlyCount"] < 9
    assert res["disjointCount"] == 0
    assert "help-article-iphone-pwa-and-reminders" in res["restoredKeywordIds"]


def test_t2_f6_05_zero_h1_inside_help_view_and_programmatic_label_parity_on_search_input() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const h1Count = root.querySelectorAll("h1").length;
        const ids = root.querySelectorAll("[id]").map((n) => n.id);
        const inputs = root.querySelectorAll("input");
        const inputLabelChecks = inputs.map((inp) => {
          const aria = inp.getAttribute("aria-label");
          const lbl = inp.id ? root.querySelector(`[for="${inp.id}"]`) : null;
          const lblText = lbl ? lbl.textContent.trim() : null;
          if (!aria && !lblText) return false;
          if (aria && lblText) return aria === lblText;
          return true;
        });
        const summariesCount = root.querySelectorAll("details").filter((d) =>
          Boolean(d.querySelector("summary"))
        ).length;

        emitResult({
          h1Count,
          totalIds: ids.length,
          uniqueIds: new Set(ids).size,
          inputCount: inputs.length,
          allInputsLabeled: inputLabelChecks.every(Boolean),
          summariesCount,
        });
        """
    )
    assert res["h1Count"] == 0
    assert res["totalIds"] == res["uniqueIds"]
    assert res["inputCount"] >= 1
    assert res["allInputsLabeled"] is True
    assert res["summariesCount"] == 9


def test_t2_f6_06_portrait_9_16_css_constraints_and_zero_unsafe_dom_or_inline_style_in_help_js() -> None:
    help_js_path = JS_DIR / "views" / "help.js"
    assert help_js_path.is_file()
    raw_help = help_js_path.read_text(encoding="utf-8")
    stripped_help = strip_js_comments(raw_help)
    for banned in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        ".style.",
        '["style"]',
        "['style']",
        'setAttribute("style"',
        "alert(",
        "confirm(",
        "prompt(",
        "localStorage",
        "sessionStorage",
    ):
        assert banned not in stripped_help, f"Forbidden token {banned!r} in views/help.js"

    def _strip_css_comments(css_src: str) -> str:
        return re.sub(r"/\*.*?\*/", "", css_src, flags=re.DOTALL)

    def _strip_min_width_media(css_src: str) -> str:
        chunks: list[str] = []
        idx = 0
        media_re = re.compile(r"@media\s*\([^)]*min-width\s*:", re.IGNORECASE)
        while idx < len(css_src):
            m = media_re.search(css_src, idx)
            if not m:
                chunks.append(css_src[idx:])
                break
            chunks.append(css_src[idx : m.start()])
            open_brace = css_src.find("{", m.end())
            if open_brace < 0:
                break
            depth = 1
            cur = open_brace + 1
            while cur < len(css_src) and depth > 0:
                if css_src[cur] == "{":
                    depth += 1
                elif css_src[cur] == "}":
                    depth -= 1
                cur += 1
            idx = cur
        return "".join(chunks)

    base_css = _strip_css_comments((CSS_DIR / "base.css").read_text(encoding="utf-8"))
    assert re.search(r"overflow-x\s*:\s*clip", base_css)

    combined_css = (
        _strip_css_comments((CSS_DIR / "views.css").read_text(encoding="utf-8"))
        + "\n"
        + _strip_css_comments((CSS_DIR / "components.css").read_text(encoding="utf-8"))
    )
    help_rule_bodies = [
        body
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", combined_css)
        if ".help-" in sel or "#stride-help-video" in sel
    ]
    joined_help_css = "\n".join(help_rule_bodies)
    assert re.search(r"aspect-ratio\s*:\s*9\s*/\s*16", joined_help_css)

    max_h_vals = [v.strip().lower() for v in re.findall(r"max-height\s*:\s*([^;]+)", joined_help_css)]
    max_w_vals = [
        v.strip().lower()
        for body in help_rule_bodies
        if "aspect-ratio" in body or "video" in body
        for v in re.findall(r"max-width\s*:\s*([^;]+)", body)
    ]

    def _is_bounded_max_h(val: str) -> bool:
        if val.startswith(("min(", "clamp(")):
            return True
        m_px = re.match(r"^(\d+(?:\.\d+)?)px$", val)
        if m_px:
            return float(m_px.group(1)) <= 640.0
        m_rem = re.match(r"^(\d+(?:\.\d+)?)rem$", val)
        if m_rem:
            return float(m_rem.group(1)) <= 40.0
        m_vh = re.match(r"^(\d+(?:\.\d+)?)d?vh$", val)
        if m_vh:
            return float(m_vh.group(1)) <= 85.0
        return False

    def _is_bounded_max_w(val: str) -> bool:
        if val.startswith(("min(", "clamp(")):
            return True
        m_px = re.match(r"^(\d+(?:\.\d+)?)px$", val)
        if m_px:
            return float(m_px.group(1)) <= 360.0
        m_rem = re.match(r"^(\d+(?:\.\d+)?)rem$", val)
        if m_rem:
            return float(m_rem.group(1)) <= 24.0
        return False

    assert any(_is_bounded_max_h(v) for v in max_h_vals) or any(
        _is_bounded_max_w(v) for v in max_w_vals
    ), f"Expected bounded portrait max-height or max-width, got max_h={max_h_vals}, max_w={max_w_vals}"

    base_mobile_css = _strip_min_width_media(combined_css)
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", base_mobile_css):
        if ".help-" not in sel and "#stride-help-video" not in sel:
            continue
        for prop, raw_val in re.findall(r"(?<![-\w])(width|min-width)\s*:\s*([^;]+)", body):
            m_fixed = re.match(r"^(\d+(?:\.\d+)?)px$", raw_val.strip().lower())
            if m_fixed:
                px_val = float(m_fixed.group(1))
                assert px_val <= 351.0, (
                    f"Base-mobile rule {sel.strip()!r} sets fixed {prop}: {px_val}px > 351px"
                )


# ===========================================================================
# F7: Top-Bar `?` Entry, `Me` Card & Non-Tab `"help"` Routing Boundaries (Tests 37-42)
# ===========================================================================


def test_t2_f7_01_router_tab_ids_stays_5_invalid_tab_normalizes_to_today_and_help_clears_nav_aria() -> None:
    res = run_node_esm(
        r"""
        const { createStore } = await import("./store.js");
        const { TAB_IDS, createRouter, syncShellChrome } = await import("./router.js");
        const doc = hydrateHtmlShell("../index.html");
        const store = createStore({ authenticated: true, user: { name: "Ana" } });
        const router = createRouter({
          store,
          doc,
          renderTab: async () => syncShellChrome(store.getState(), {}, doc),
        });

        await router.navigate("invalid_tab");
        const tabInvalid = store.getState().activeTab;
        await router.navigate("");
        const tabEmpty = store.getState().activeTab;

        await router.navigate("help", { articleId: "family-and-privacy" });
        const tabHelp = store.getState().activeTab;
        const headingHelp = doc.getElementById("app-page-title").textContent;
        const navBtns = doc.getElementById("primary-nav").querySelectorAll("[data-tab]");
        const anyAriaCurrent = navBtns.some((b) => b.getAttribute("aria-current") === "page");
        const anyActiveClass = navBtns.some((b) => b.classList.contains("is-active"));

        emitResult({
          tabIds: TAB_IDS,
          tabInvalid,
          tabEmpty,
          tabHelp,
          headingHelp,
          anyAriaCurrent,
          anyActiveClass,
        });
        """
    )
    assert res == {
        "tabIds": ["today", "plan", "goals", "family", "me"],
        "tabInvalid": "today",
        "tabEmpty": "today",
        "tabHelp": "help",
        "headingHelp": "Help & 30s Video Guide",
        "anyAriaCurrent": False,
        "anyActiveClass": False,
    }


def test_t2_f7_02_back_navigation_roundtrip_from_all_5_tabs_and_repeated_help_click_no_self_loop() -> None:
    res = run_node_esm(
        r"""
        const { bootPrototype } = await import("./prototype.js");
        const doc = hydrateHtmlShell("../prototype.html");
        const win = createMockWindow();
        bootPrototype(doc, win);

        const tabs = ["today", "plan", "goals", "family", "me"];
        const roundtrips = [];
        for (const t of tabs) {
          doc.querySelector(`[data-tab="${t}"]`).click();
          const panelBefore = !isElementHidden(doc.getElementById(`panel-${t}`));

          doc.getElementById("help-open-btn").click();
          const onHelpHeading = doc.getElementById("page-heading").textContent === "Help & 30s Video Guide";
          const allFiveHidden = tabs.every((k) => isElementHidden(doc.getElementById(`panel-${k}`)));
          const helpVisible =
            !isElementHidden(doc.getElementById("stride-help-video")) &&
            !isElementHidden(doc.getElementById("help-back-btn"));

          // Second click while already on Help must NOT clobber previousTab with "help"
          doc.getElementById("help-open-btn").click();
          doc.getElementById("help-back-btn").click();

          const panelRestored = !isElementHidden(doc.getElementById(`panel-${t}`));
          const helpHidden =
            isElementHidden(doc.getElementById("stride-help-video")) &&
            isElementHidden(doc.getElementById("help-back-btn"));
          const ariaRestored =
            doc.querySelector(`[data-tab="${t}"]`).getAttribute("aria-current") === "page";
          roundtrips.push(
            panelBefore &&
              onHelpHeading &&
              allFiveHidden &&
              helpVisible &&
              panelRestored &&
              helpHidden &&
              ariaRestored
          );
        }
        emitResult({ allOk: roundtrips.every(Boolean), count: roundtrips.length });
        """
    )
    assert res == {"allOk": True, "count": 5}


def test_t2_f7_03_index_and_prototype_html_topbar_help_btn_exact_7_links_and_single_h1(
    anon_client: StrideE2EClient,
) -> None:
    for route, is_proto in (("/", False), ("/prototype.html", True)):
        resp = anon_client.get(route)
        assert resp.status_code == 200
        p = _StrictShellParser()
        p.feed(resp.text)
        assert p.h1_count == 1
        assert p.inline_scripts == 0
        assert p.style_blocks == 0
        assert p.style_attrs == 0
        assert p.event_attrs == 0
        assert p.has_topbar is True
        assert p.help_btn is not None and p.help_btn_inside_topbar is True
        assert p.help_btn.get("type") == "button"
        assert "icon-pill-btn" in p.help_btn.get("class", "")
        assert p.help_btn.get("aria-label") == "Open Help and 30-second video guide"
        assert "href" not in p.help_btn
        if is_proto:
            assert len(p.links) == 7 and len(set(p.links)) == 7


def test_t2_f7_04_me_view_help_launcher_card_is_form_free_and_preserves_form0_and_form1() -> None:
    res = run_node_esm(
        r"""
        const { renderMeView } = await import("./views/me.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);

        const helpCalls = [];
        let saveSettingsCalls = 0;
        let saveCategoryCalls = 0;
        const onOpenHelp = (arg) => helpCalls.push(arg ?? null);

        renderMeView(root, {
          data: { user: { name: "Ana", theme: "light", tone: "balanced" }, categories: [] },
          onOpenHelp,
          actions: {
            onOpenHelp,
            onSaveSettings: () => { saveSettingsCalls += 1; },
            onSaveCategory: () => { saveCategoryCalls += 1; },
            onCreateCategory: () => { saveCategoryCalls += 1; },
            onEnablePush() {},
            onExportData() {},
            onLogout() {},
            onPromptDeleteAccount() {},
          },
          doc,
        });

        const btn = root.querySelector("#me-open-help-btn");
        btn.click();

        const forms = root.querySelectorAll("form");
        forms[0].dispatchEvent({ type: "submit", preventDefault() {} });
        const catName = root.querySelector("#me-category-name");
        if (catName) catName.value = "Reading";
        forms[1].dispatchEvent({ type: "submit", preventDefault() {} });

        emitResult({
          btnTag: btn.tagName,
          btnType: btn.getAttribute("type"),
          mentionsHelp: root.textContent.includes("Help & 30s Video Guide") || root.textContent.includes("Help"),
          helpCalls,
          formCount: forms.length,
          saveSettingsCalls,
          saveCategoryCalls,
        });
        """
    )
    assert res == {
        "btnTag": "BUTTON",
        "btnType": "button",
        "mentionsHelp": True,
        "helpCalls": [None],
        "formCount": 2,
        "saveSettingsCalls": 1,
        "saveCategoryCalls": 1,
    }


def test_t2_f7_05_boot_prototype_minimal_synthetic_dom_without_panel_help_or_help_btn_does_not_crash() -> None:
    res = run_node_esm(
        r"""
        const { bootPrototype } = await import("./prototype.js");

        // 1. Minimal synthetic DOM lacking #panel-help and #help-open-btn must boot & handle deep-link without crashing
        const minimalDoc = createTrackedMemoryDocument();
        const minimalWin = createMockWindow();
        const main = el(
          "main",
          { id: "main-content" },
          [
            el("h1", { id: "page-heading", text: "Today" }, [], minimalDoc),
            el("section", { id: "panel-today" }, [], minimalDoc),
            el("section", { id: "panel-plan", hidden: true }, [], minimalDoc),
            el("section", { id: "panel-goals", hidden: true }, [], minimalDoc),
            el("section", { id: "panel-family", hidden: true }, [], minimalDoc),
            el("section", { id: "panel-me", hidden: true }, [], minimalDoc),
          ],
          minimalDoc
        );
        minimalDoc.body.appendChild(main);

        bootPrototype(minimalDoc, minimalWin);
        const minimalTodayRendered = minimalDoc.getElementById("panel-today").children.length > 0;
        const minimalLink = minimalDoc.getElementById("panel-today").querySelector(".help-popover__link");
        assert.ok(minimalLink, "Expected .help-popover__link inside minimal #panel-today");
        minimalLink.click();
        const minimalHeading = minimalDoc.getElementById("page-heading").textContent;

        // 2. Hydrated prototype.html deep-link opens Help view and auto-expands target <details>
        const protoDoc = hydrateHtmlShell("../prototype.html");
        bootPrototype(protoDoc, createMockWindow());
        const tipBtn = protoDoc.getElementById("panel-today").querySelector(".help-tip-btn");
        tipBtn.click();
        const firstLink = protoDoc.getElementById("panel-today").querySelector(".help-popover__link");
        const targetArtId = firstLink.getAttribute("data-help-article-link");
        firstLink.click();

        const targetDetails = protoDoc.getElementById(`help-article-${targetArtId}`);
        emitResult({
          minimalTodayRendered,
          minimalHeading,
          protoHeading: protoDoc.getElementById("page-heading").textContent,
          helpControlsVisible:
            !isElementHidden(protoDoc.getElementById("stride-help-video")) &&
            !isElementHidden(protoDoc.getElementById("help-back-btn")),
          targetExpanded: Boolean(
            targetDetails &&
              !isElementHidden(targetDetails) &&
              targetDetails.open === true &&
              targetDetails.hasAttribute("open")
          ),
        });
        """
    )
    assert res == {
        "minimalTodayRendered": True,
        "minimalHeading": "Help & 30s Video Guide",
        "protoHeading": "Help & 30s Video Guide",
        "helpControlsVisible": True,
        "targetExpanded": True,
    }


def test_t2_f7_06_store_reset_auth_state_and_unauthenticated_shell_boundary() -> None:
    res = run_node_esm(
        r"""
        const { createStore } = await import("./store.js");
        const { syncShellChrome } = await import("./router.js");
        const doc = hydrateHtmlShell("../index.html");

        const store = createStore();
        const fresh = store.getState();

        store.setState({
          authenticated: true,
          activeTab: "help",
          previousTab: "family",
          activeHelpArticleId: "family-and-privacy",
        });
        const afterReset = store.resetAuthState();
        syncShellChrome(afterReset, {}, doc);

        emitResult({
          freshPrev: fresh.previousTab,
          freshArt: fresh.activeHelpArticleId,
          resetAuth: afterReset.authenticated,
          resetTab: afterReset.activeTab,
          resetPrev: afterReset.previousTab,
          resetArt: afterReset.activeHelpArticleId,
          navHidden: doc.getElementById("primary-nav").hasAttribute("hidden"),
          titleText: doc.getElementById("app-page-title").textContent,
        });
        """
    )
    assert res == {
        "freshPrev": "today",
        "freshArt": None,
        "resetAuth": False,
        "resetTab": "today",
        "resetPrev": "today",
        "resetArt": None,
        "navHidden": True,
        "titleText": "Sign in to Stride",
    }


# ===========================================================================
# F8: Restrained 10 `?` Mounts, Hygiene, Licensing & Demo Boundary (Tests 43-48)
# ===========================================================================


def test_t2_f8_01_exact_11_mount_sites_across_views_and_zero_badges_inside_summary(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    auth_client.post(
        "/api/plan/activities",
        json={"title": "Deep work", "category_id": work_id, "kind": "duration", "daily_target": 120},
    )
    auth_client.post(
        "/api/plan/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    )
    today_date = auth_client.get("/api/today").json()["local_date"]
    auth_client.post(
        "/api/tasks",
        json={"title": "Hard Q4", "category_id": work_id, "planned_date": today_date, "is_hard_task": True},
    )
    for g_title in ("Goal Alpha", "Goal Beta"):
        g = auth_client.post(
            "/api/goals",
            json={"title": g_title, "why": "Focus", "target_date": "2027-03-01"},
        ).json()["goal"]
        auth_client.post(
            f"/api/goals/{g['goal_id']}/metrics",
            json={
                "name": f"{g_title} Metric",
                "unit": "pts",
                "direction": "increase",
                "baseline": 0.0,
                "target": 10.0,
                "cadence": "weekly",
            },
        )
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri.post(
        "/api/family/requests",
        json={
            "recipient_user_id": auth_client.user["user_id"],  # type: ignore[index]
            "title": "Pick up groceries",
            "estimated_minutes": 30,
            "suggested_date": today_date,
        },
    )
    snapshot = capture_live_api_snapshot(auth_client)

    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");

        const doc = createTrackedMemoryDocument();
        function mount(fn, data) {
          const box = doc.createElement("section");
          doc.body.appendChild(box);
          fn(box, { data, state: {}, actions: {}, doc });
          return box
            .querySelectorAll(".help-tip-anchor")
            .map((a) => a.getAttribute("data-help-topic"))
            .sort();
        }
        const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
        doc.body.appendChild(sheet);

        const today = mount(renderTodayView, PAYLOAD.today);
        const plan = mount(renderPlanView, PAYLOAD.plan);
        const goals = mount(renderGoalsView, PAYLOAD.goals);
        const family = mount(renderFamilyView, PAYLOAD.family);
        const me = mount(renderMeView, PAYLOAD.me);
        openQuickLogSheet(
          {
            activities: PAYLOAD.today.activities,
            categories: PAYLOAD.me.categories,
            localDate: PAYLOAD.today.local_date,
          },
          doc
        );
        const sheetTopics = sheet
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"));

        const summaryViolations = doc
          .querySelectorAll("summary")
          .filter(
            (s) =>
              s.querySelectorAll("button").length > 0 ||
              s.querySelectorAll(".help-tip-anchor").length > 0
          ).length;

        emitResult({ today, sheetTopics, plan, goals, family, me, summaryViolations });
        """,
        payload=snapshot,
    )
    assert res["today"] == ["discipline-score", "hard-task-timer", "pace-and-catch-up", "quick-logging"]
    assert res["sheetTopics"] == ["quick-logging"]
    assert res["plan"] == ["capacity-strip", "cue-stack-and-swap", "master-time-budget", "sunday-weekly-review"]
    assert res["goals"] == ["identity-and-plateau", "outcome-metrics"]
    assert res["family"] == ["task-requests"]
    assert res["me"] == ["points-freezes-sharing"]
    assert res["summaryViolations"] == 0


def test_t2_f8_02_empty_and_null_state_branches_preserve_exact_per_view_tooltip_counts() -> None:
    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");

        const doc = createTrackedMemoryDocument();
        const cToday = doc.createElement("div");
        const cGoals = doc.createElement("div");
        const cFamily = doc.createElement("div");
        const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
        for (const n of [cToday, cGoals, cFamily, sheet]) doc.body.appendChild(n);

        renderTodayView(cToday, {
          data: {
            local_date: "2026-11-16",
            user: { name: "Ana", tone: "balanced" },
            pace: { categories: [], expected_minutes: 0, logged_minutes: 0, unlogged_minutes: 600 },
            hard_task: null,
            formula_display: null,
            activities: [],
            tasks_today: [],
            due_measurements: [],
          },
          state: {},
          actions: {},
          doc,
        });
        renderGoalsView(cGoals, { data: { goals: [] }, state: {}, actions: {}, doc });
        renderFamilyView(cFamily, {
          data: { household: null, members: [], inbox_requests: [], sent_requests: [] },
          state: {},
          actions: {},
          doc,
        });

        const openedHelp = [];
        const cb = (aid) => {
          openedHelp.push(aid);
        };
        openQuickLogSheet(
          {
            activities: [],
            categories: [{ category_id: "c1", name: "Core work", color: "#2F66D0" }],
            localDate: "2026-11-16",
            onOpenHelp: cb,
            onOpenArticle: cb,
            actions: { onOpenHelp: cb, onOpenArticle: cb },
          },
          doc
        );
        const sheetTopics = sheet
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"));
        const sheetBtn = sheet.querySelector('[data-help-trigger="quick-logging"]');
        sheetBtn.click();
        sheet.querySelector(".help-popover__link").click();

        emitResult({
          todayTopics: cToday
            .querySelectorAll(".help-tip-anchor")
            .map((a) => a.getAttribute("data-help-topic"))
            .sort(),
          goalsTopics: cGoals.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
          familyTopics: cFamily.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
          sheetTopics,
          sheetClosedAfter: sheet.open === false && !sheet.hasAttribute("open"),
          openedHelp,
        });
        """
    )
    assert res["todayTopics"] == [
        "discipline-score",
        "hard-task-timer",
        "pace-and-catch-up",
        "quick-logging",
    ]
    assert res["goalsTopics"] == ["outcome-metrics", "identity-and-plateau"]
    assert res["familyTopics"] == ["task-requests"]
    assert res["sheetTopics"] == ["quick-logging"]
    assert res["sheetClosedAfter"] is True
    assert res["openedHelp"] == ["quick-logging-and-honesty"]


def test_t2_f8_03_zero_help_badges_on_obvious_controls_nav_tabs_and_theme_toggles() -> None:
    res = run_node_esm(
        r"""
        const { bootPrototype } = await import("./prototype.js");
        const doc = hydrateHtmlShell("../prototype.html");
        const win = createMockWindow();
        bootPrototype(doc, win);

        for (const tab of ["today", "plan", "goals", "family", "me"]) {
          doc.querySelector(`[data-tab="${tab}"]`).click();
        }
        doc.querySelector('[data-tab="today"]').click();
        doc.getElementById("open-log-sheet-btn").click();

        const navCount = doc.getElementById("primary-nav").querySelectorAll(".help-tip-anchor").length;
        const topbarCount = doc.getElementById("app-topbar").querySelectorAll(".help-tip-anchor").length;
        const pillRowCount = doc
          .querySelectorAll(".pill-row")
          .reduce((acc, n) => acc + n.querySelectorAll(".help-tip-anchor").length, 0);
        const taskRowCount = doc
          .querySelectorAll(".task-row")
          .reduce((acc, n) => acc + n.querySelectorAll(".help-tip-anchor").length, 0);
        const checkBtnCount = doc
          .querySelectorAll(".task-check-btn")
          .reduce((acc, n) => acc + n.querySelectorAll(".help-tip-anchor").length, 0);

        emitResult({ navCount, topbarCount, pillRowCount, taskRowCount, checkBtnCount });
        """
    )
    assert res == {
        "navCount": 0,
        "topbarCount": 0,
        "pillRowCount": 0,
        "taskRowCount": 0,
        "checkBtnCount": 0,
    }


def test_t2_f8_04_stride_tree_zero_file_uri_or_corp_boundary_leaks_including_video_and_docs() -> None:
    needles = (
        "file:" + "//",
        "@" + "google" + ".com",
        "battle" + "-" + "overlays",
        "/." + "gemini/" + "jetski/",
        "/" + "usr/" + "local/" + "google/",
        "Copyright" + " 2026 Google LLC",
    )
    video_files_scanned = 0
    for path in sorted(STRIDE_ROOT.rglob("*")):
        if not path.is_file() or ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        if VIDEO_DIR in path.parents:
            video_files_scanned += 1
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for needle in needles:
            hay = text.lower() if "@" in needle else text
            assert needle not in hay, f"Forbidden boundary token found in {path}"
    assert video_files_scanned >= 3


def test_t2_f8_05_every_python_and_js_deliverable_carries_eri_santos_apache2_header_and_readme_docs() -> None:
    assert SOUNDTRACK_SCRIPT_PATH.is_file()
    for py_path in sorted(STRIDE_ROOT.rglob("*.py")):
        if ".venv" in py_path.parts or "__pycache__" in py_path.parts:
            continue
        lines = py_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) >= 14, f"Short header in {py_path}"
        assert lines[0].strip() == EXPECTED_APACHE_COPYRIGHT, f"Header mismatch in {py_path}"
        assert "SPDX-License-Identifier: Apache-2.0" in lines[1], f"Missing SPDX in {py_path}"

    assert RENDER_SCRIPT_PATH.is_file(), f"Missing renderer script: {RENDER_SCRIPT_PATH}"
    for js_path in (
        JS_DIR / "data" / "help_articles.js",
        JS_DIR / "ui" / "tooltip.js",
        JS_DIR / "views" / "help.js",
    ):
        assert js_path.is_file(), f"Missing JS deliverable: {js_path}"
        js_head = "\n".join(js_path.read_text(encoding="utf-8").splitlines()[:20])
        assert "Copyright 2026 Eri Santos" in js_head
        assert "Apache-2.0" in js_head

    readme = (STRIDE_ROOT / "README.md").read_text(encoding="utf-8")
    assert "help.js" in readme or "Help & 30s Video Guide" in readme
    assert "tooltip.js" in readme or "popover" in readme.lower()
    assert "render_hyperframes.mjs" in readme and "stride_explainer_30s.html" in readme
    assert "media-src 'self'" in readme
    for forbidden_link in (".gemini/", ".agents/", "_agents/", "AGENTS.md", "GEMINI.md"):
        assert f"]({forbidden_link}" not in readme


def test_t2_f8_06_personal_ai_coach_todo_demo_directory_remains_100_percent_unmodified() -> None:
    demo_dir = REPO_ROOT / "demos" / "personal-ai-coach-todo"
    assert demo_dir.is_dir()
    assert_demo_directory_untouched()
