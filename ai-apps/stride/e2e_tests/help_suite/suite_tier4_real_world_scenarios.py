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
"""Tier 4 real-world longitudinal onboarding + domain E2E scenarios (6 functions / 8 items)."""

from __future__ import annotations

import json
import struct
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import pytest

from e2e_tests.conftest import (
    VALID_CRON_OIDC_TOKEN,
    E2EHarness,
    NodeTestRunner,
    StrideE2EClient,
)
from e2e_tests.help_suite.helpers import (
    PNG_SIGNATURE,
    live_stride_http_bridge,
    run_node_esm,
)


def _set_channels(client: StrideE2EClient, channels: list[str]) -> None:
    res = client.post("/api/me/settings", json={"reminder_channels": channels})
    if res.status_code == 422 and "web_push" in channels:
        alt = ["push" if c == "web_push" else c for c in channels]
        res = client.post("/api/me/settings", json={"reminder_channels": alt})
    assert res.status_code == 200, res.text


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_help_t4_scenario_01_first_day_onboarding_video_tour_and_100pct_master_plan_setup(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 16, 10, 0, 0, tzinfo=UTC),  # 07:00 America/Sao_Paulo
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="America/Sao_Paulo",
    )

    cats = ana.category_map()
    assert set(cats.keys()) == {"Core work", "Housekeeping", "Self-improvement", "Other"}
    plan_init = ana.get("/api/plan?period=today").json()
    assert plan_init["budget"]["tracked_hours_per_day"] == 10.0
    assert sorted(a["percent"] for a in plan_init["budget"]["allocations"]) == [10.0, 20.0, 30.0, 40.0]
    today_07 = ana.get("/api/today").json()
    assert today_07["pace"]["elapsed_fraction"] == 0.0
    assert today_07["pace"]["expected_minutes"] == 0

    index_html = ana.get("/").text
    with live_stride_http_bridge(ana) as base_url:
        tour = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("help-open-btn").click();
            await flushAsync();
            const onHelp = doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide";
            const video = doc.getElementById("stride-help-video");
            const track = video.querySelector("track");
            const videoOk =
              video.hasAttribute("controls") &&
              video.hasAttribute("playsinline") &&
              video.getAttribute("preload") === "metadata" &&
              video.getAttribute("poster") === "/static/media/stride-overview-poster.png" &&
              track.getAttribute("src") === "/static/media/stride-overview-30s.vtt" &&
              track.hasAttribute("default");

            doc.querySelector('[data-chapter-seconds="0"]').click();
            const t0 = Number(video.currentTime);
            doc.querySelector('[data-chapter-seconds="26"]').click();
            const t26 = Number(video.currentTime);

            const viewRoot = doc.getElementById("view-root");
            const search =
              viewRoot.querySelector("#help-search-input") || viewRoot.querySelectorAll("input")[0];
            search.value = "unlogged";
            search.dispatchEvent({ type: "input" });
            const matchedPlanArt = getVisibleDetails(viewRoot).find(
              (d) => d.id === "help-article-master-plan-and-capacity"
            );
            const cites100AndUnlogged = Boolean(
              matchedPlanArt &&
                matchedPlanArt.textContent.includes("100") &&
                matchedPlanArt.textContent.toLowerCase().includes("unlogged")
            );

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backToday = doc.getElementById("nav-tab-today").getAttribute("aria-current") === "page";

            doc.getElementById("nav-tab-plan").click();
            await flushAsync();
            const capTip = viewRoot.querySelector('[data-help-trigger="capacity-strip"]');
            capTip.click();
            const budgetTip = viewRoot.querySelector('[data-help-trigger="master-time-budget"]');
            budgetTip.click();
            doc
              .getElementById(budgetTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="master-plan-and-capacity"]')
              .click();
            await flushAsync();
            const planDeepExpanded = doc.getElementById("help-article-master-plan-and-capacity").open === true;
            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backPlan = doc.getElementById("nav-tab-plan").getAttribute("aria-current") === "page";

            emitResult({
              onHelp,
              videoOk,
              t0,
              t26,
              cites100AndUnlogged,
              backToday,
              planDeepExpanded,
              backPlan,
            });
            """,
            payload={"baseUrl": base_url, "html": index_html},
        )
    assert tour == {
        "onHelp": True,
        "videoOk": True,
        "t0": 0.0,
        "t26": 26.0,
        "cites100AndUnlogged": True,
        "backToday": True,
        "planDeepExpanded": True,
        "backPlan": True,
    }

    work_id = cats["Core work"]["category_id"]
    house_id = cats["Housekeeping"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]
    other_id = cats["Other"]["category_id"]

    assert (
        ana.post(
            "/api/plan/budget",
            json={
                "tracked_hours_per_day": 10.0,
                "allocations": [
                    {"category_id": work_id, "percent": 40.0},
                    {"category_id": house_id, "percent": 20.0},
                    {"category_id": self_id, "percent": 20.0},
                    {"category_id": other_id, "percent": 10.0},
                ],
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/plan/budget",
            json={
                "tracked_hours_per_day": 10.0,
                "allocations": [
                    {"category_id": work_id, "percent": 45.0},
                    {"category_id": house_id, "percent": 25.0},
                    {"category_id": self_id, "percent": 20.0},
                    {"category_id": other_id, "percent": 10.0},
                ],
            },
        ).status_code
        == 200
    )

    r_deep = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 180,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    )
    assert r_deep.status_code == 200
    deep = r_deep.json()["activity"]
    r_gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5],
            "quick_increments": [15, 30, 60],
        },
    )
    assert r_gym.status_code == 200
    gym = r_gym.json()["activity"]

    plan_after = ana.get("/api/plan?period=today").json()
    mon_cap = next(d for d in plan_after["capacity_strip"] if d["date"] == "2026-11-16")
    assert mon_cap["committed_minutes"] == 240
    assert mon_cap["budget_minutes"] == 600
    assert mon_cap["overloaded"] is False
    assert plan_after["plan_vs_actual"]["unlogged_minutes"] == 600

    harness.clock.set_local("2026-11-16", "14:30", "America/Sao_Paulo")
    with live_stride_http_bridge(ana) as base_url2:
        pace_ui = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            const viewRoot = doc.getElementById("view-root");
            const paceTip = viewRoot.querySelector('[data-help-trigger="pace-and-catch-up"]');
            paceTip.click();
            doc
              .getElementById(paceTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="pace-and-core-loop"]')
              .click();
            await flushAsync();
            const paceArtOpen = doc.getElementById("help-article-pace-and-core-loop").open === true;
            doc.getElementById("help-back-btn").click();
            await flushAsync();
            emitResult({ paceArtOpen });
            """,
            payload={"baseUrl": base_url2, "html": index_html},
        )
    assert pace_ui["paceArtOpen"] is True

    mid_today = ana.get("/api/today").json()
    assert mid_today["pace"]["elapsed_fraction"] == 0.5
    assert mid_today["pace"]["expected_minutes"] == 300
    assert mid_today["pace"]["status"] == "behind"
    assert mid_today["pace"]["catch_up_step"]["category_name"] == "Core work"

    r_dw_log = ana.post(
        "/api/log",
        json={
            "activity_id": deep["activity_id"],
            "category_id": work_id,
            "minutes": 60,
            "idempotency_key": "s1-dw-60",
        },
    )
    assert r_dw_log.status_code == 200
    r_gym_log = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 15,
            "idempotency_key": "s1-gym-15",
        },
    )
    assert r_gym_log.status_code == 200
    after_today = ana.get("/api/today").json()
    me_after = ana.get("/api/me").json()
    assert after_today["pace"]["logged_minutes"] == 75
    assert after_today["pace"]["unlogged_minutes"] == 525
    assert me_after["total_points"] == 75 == me_after["score_events_total_check"]


def test_help_t4_scenario_02_bad_day_2min_minimum_streak_save_avoid_honesty_and_late_backdating(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    r_gym = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "minimum_version": "2-min mobility + air squats",
        },
    )
    assert r_gym.status_code == 200
    gym = r_gym.json()["activity"]
    r_ns = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "No refined sugar",
            "category_id": self_id,
            "kind": "avoid",
            "daily_target": 1,
        },
    )
    assert r_ns.status_code == 200
    no_sugar = r_ns.json()["activity"]
    r_read = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "Reading",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [5],  # Saturday-only so Days 1-2 all-due bonus isn't blocked
        },
    )
    assert r_read.status_code == 200
    reading = r_read.json()["activity"]

    # Days 1-2 (Nov 16, Nov 17)
    for d_str in ("2026-11-16", "2026-11-17"):
        e2e_harness.clock.set_local(d_str, "12:00", "UTC")
        r_l1 = auth_client.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 60,
                "idempotency_key": f"s2-gym-{d_str}",
            },
        )
        assert r_l1.status_code == 200
        r_l2 = auth_client.post(
            "/api/log",
            json={
                "activity_id": no_sugar["activity_id"],
                "category_id": self_id,
                "outcome": "kept",
                "idempotency_key": f"s2-ns-{d_str}",
            },
        )
        assert r_l2.status_code == 200

    r_dup = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "s2-ns-dup-d2",
        },
    )
    assert r_dup.status_code == 200
    dup_kept = r_dup.json()
    assert dup_kept["points_awarded"] == 0
    t_day2 = auth_client.get("/api/today").json()
    assert t_day2["total_points"] == 190
    assert t_day2["discipline_score"] == 100

    # Day 3 (Nov 18 — Bad Day Onboarding via Quick-Log Sheet #4b)
    e2e_harness.clock.set_local("2026-11-18", "18:00", "UTC")
    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        sheet_help = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("open-log-sheet-btn").click();
            await flushAsync();
            const sheet = doc.getElementById("quick-log-sheet");
            const qTip = sheet.querySelector('[data-help-trigger="quick-logging"]');
            qTip.click();
            doc
              .getElementById(qTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="quick-logging-and-honesty"]')
              .click();
            await flushAsync();

            const sheetClosed = !sheet.open && !sheet.hasAttribute("open");
            const details = doc.getElementById("help-article-quick-logging-and-honesty");
            const detailsOpen = details.open === true;
            const textLower = details.textContent.toLowerCase();
            const explainsRules =
              textLower.includes("2") &&
              textLower.includes("streak") &&
              textLower.includes("slip") &&
              textLower.includes("late");

            doc.querySelector('[data-chapter-seconds="4.5"]').click();
            const seek45 = Number(doc.getElementById("stride-help-video").currentTime);

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backToday = doc.getElementById("nav-tab-today").getAttribute("aria-current") === "page";

            emitResult({ sheetClosed, detailsOpen, explainsRules, seek45, backToday });
            """,
            payload={"baseUrl": base_url, "html": index_html},
        )
    assert sheet_help == {
        "sheetClosed": True,
        "detailsOpen": True,
        "explainsRules": True,
        "seek45": 4.5,
        "backToday": True,
    }

    r_min = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "outcome": "minimum",
            "minutes": 2,
            "idempotency_key": "s2-gym-d3-min",
        },
    )
    assert r_min.status_code == 200
    min_res = r_min.json()
    assert min_res["points_awarded"] == 2
    r_d3_ns = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "s2-ns-d3-kept",
        },
    )
    assert r_d3_ns.status_code == 200
    t_day3 = auth_client.get("/api/today").json()
    gym_d3 = next(a for a in t_day3["activities"] if a["activity_id"] == gym["activity_id"])
    assert gym_d3["current_streak"] == 3
    assert gym_d3["is_met_today"] is False
    assert gym_d3["consistency_7d"]["days_met"] == 2

    # Day 4 (Nov 19 — Honest Avoid Slip)
    e2e_harness.clock.set_local("2026-11-19", "20:00", "UTC")
    pts_before_d4 = auth_client.get("/api/me").json()["total_points"]
    r_d4_k = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "s2-ns-d4-k",
        },
    )
    assert r_d4_k.status_code == 200
    r_d4_slip = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "slip",
            "idempotency_key": "s2-ns-d4-slip",
        },
    )
    assert r_d4_slip.status_code == 200
    t_day4 = auth_client.get("/api/today").json()
    ns_d4 = next(a for a in t_day4["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_d4["today_outcome"] == "slip"
    assert ns_d4["is_met_today"] is False
    assert ns_d4["current_streak"] == 0
    me_d4 = auth_client.get("/api/me").json()
    assert me_d4["total_points"] == pts_before_d4 == me_d4["score_events_total_check"]

    # Day 6 (Nov 21 — Freeze & Late Backdating)
    e2e_harness.clock.set_local("2026-11-21", "18:00", "UTC")
    assert (
        auth_client.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 30,
                "local_date": "2026-11-18",
                "idempotency_key": "s2-bd-3d",
            },
        ).status_code
        == 422
    )
    assert (
        auth_client.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 30,
                "local_date": "2026-11-22",
                "idempotency_key": "s2-bd-fut",
            },
        ).status_code
        == 422
    )

    r_late_2d = auth_client.post(
        "/api/log",
        json={
            "activity_id": reading["activity_id"],
            "category_id": self_id,
            "minutes": 30,
            "local_date": "2026-11-19",
            "idempotency_key": "s2-bd-2d",
        },
    )
    assert r_late_2d.status_code == 200
    late_2d = r_late_2d.json()
    assert late_2d["logged_late"] is True and late_2d["points_awarded"] == 0

    r_late_1d = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 60,
            "local_date": "2026-11-20",
            "idempotency_key": "s2-bd-1d",
        },
    )
    assert r_late_1d.status_code == 200
    late_1d = r_late_1d.json()
    assert late_1d["logged_late"] is True and late_1d["points_awarded"] == 60

    r_gym_d6 = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 60,
            "idempotency_key": "s2-gym-d6",
        },
    )
    assert r_gym_d6.status_code == 200
    r_ns_d5 = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "s2-ns-d5",
            "local_date": "2026-11-20",
        },
    )
    assert r_ns_d5.status_code == 200
    r_ns_d6 = auth_client.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "s2-ns-d6",
        },
    )
    assert r_ns_d6.status_code == 200
    t_day6 = auth_client.get("/api/today").json()
    gym_d6 = next(a for a in t_day6["activities"] if a["activity_id"] == gym["activity_id"])
    ns_d6 = next(a for a in t_day6["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert gym_d6["current_streak"] >= 5  # Nov 19 missed day bridged by 1-day freeze
    assert ns_d6["current_streak"] == 2  # Nov 19 explicit slip NOT bridged by freeze


def test_help_t4_scenario_03_procrastination_breaker_10min_hard_timer_2x_cap_and_reason_breakdown(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    house_id = cats["Housekeeping"]["category_id"]

    r_hard = auth_client.post(
        "/api/tasks",
        json={
            "title": "Finish Q4 architecture report",
            "category_id": work_id,
            "estimated_minutes": 60,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    )
    assert r_hard.status_code == 200
    hard = r_hard.json()["task"]
    assert (
        auth_client.post(
            "/api/tasks",
            json={
                "title": "Second hard task",
                "category_id": work_id,
                "planned_date": "2026-11-16",
                "is_hard_task": True,
            },
        ).status_code
        == 422
    )
    r_desk = auth_client.post(
        "/api/tasks",
        json={"title": "Clean desk", "category_id": house_id, "planned_date": "2026-11-16"},
    )
    assert r_desk.status_code == 200
    t_desk = r_desk.json()["task"]
    r_rec = auth_client.post(
        "/api/tasks",
        json={"title": "File receipts", "category_id": house_id, "planned_date": "2026-11-16"},
    )
    assert r_rec.status_code == 200
    t_receipts = r_rec.json()["task"]

    assert (
        auth_client.post(
            f"/api/tasks/{hard['task_id']}/postpone",
            json={"to_date": "2026-11-17"},
        ).status_code
        == 422
    )
    r_p_hard = auth_client.post(
        f"/api/tasks/{hard['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )
    assert r_p_hard.status_code == 200
    p_hard = r_p_hard.json()["task"]
    assert p_hard["carry_over_count"] == 1

    r_p_desk = auth_client.post(
        f"/api/tasks/{t_desk['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "distracted"},
    )
    assert r_p_desk.status_code == 200
    r_p_rec = auth_client.post(
        f"/api/tasks/{t_receipts['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "low_energy"},
    )
    assert r_p_rec.status_code == 200
    breakdown = auth_client.get("/api/me").json()["postpone_reason_breakdown"]
    assert sum(r["percent"] for r in breakdown) == 100
    assert sorted(r["percent"] for r in breakdown if r["percent"] > 0) == [33, 33, 34]

    e2e_harness.clock.set_local("2026-11-17", "09:00", "UTC")
    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        ui = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            const viewRoot = doc.getElementById("view-root");
            const hTip = viewRoot.querySelector('[data-help-trigger="hard-task-timer"]');
            hTip.click();
            doc
              .getElementById(hTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="hard-task-and-reasons"]')
              .click();
            await flushAsync();

            const details = doc.getElementById("help-article-hard-task-and-reasons");
            const artOpen = details.open === true;
            const txt = details.textContent.toLowerCase();
            const hasTimerAndCap = txt.includes("10") && (txt.includes("20") || txt.includes("2x"));
            const hasAll5Reasons = [
              "avoiding discomfort",
              "distracted",
              "underestimated time",
              "low energy",
              "real emergency",
            ].every((r) => txt.includes(r));

            doc.querySelector('[data-chapter-seconds="9.5"]').click();
            const seek95 = Number(doc.getElementById("stride-help-video").currentTime);

            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backToday = doc.getElementById("nav-tab-today").getAttribute("aria-current") === "page";
            emitResult({ artOpen, hasTimerAndCap, hasAll5Reasons, seek95, backToday });
            """,
            payload={"baseUrl": base_url, "html": index_html},
        )
    assert ui == {
        "artOpen": True,
        "hasTimerAndCap": True,
        "hasAll5Reasons": True,
        "seek95": 9.5,
        "backToday": True,
    }

    assert (
        auth_client.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "start"}).status_code
        == 200
    )
    e2e_harness.clock.advance_by(minutes=5)
    r_early = auth_client.post(
        f"/api/tasks/{hard['task_id']}/hard-timer",
        json={"action": "finish"},
    )
    assert r_early.status_code == 200
    early = r_early.json()
    assert early["timer_completed"] is False and early["points_awarded"] == 0

    e2e_harness.clock.advance_by(minutes=6)  # 660s total elapsed, zero intermediate ticks
    r_done_timer = auth_client.post(
        f"/api/tasks/{hard['task_id']}/hard-timer",
        json={"action": "finish"},
    )
    assert r_done_timer.status_code == 200
    done_timer = r_done_timer.json()
    assert done_timer["timer_completed"] is True and done_timer["points_awarded"] == 10

    r_done_hard = auth_client.post(
        f"/api/tasks/{hard['task_id']}/complete",
        json={"idempotency_key": "s3-hard-done"},
    )
    assert r_done_hard.status_code == 200
    done_hard = r_done_hard.json()
    r_done_std = auth_client.post(
        f"/api/tasks/{t_desk['task_id']}/complete",
        json={"idempotency_key": "s3-std-done"},
    )
    assert r_done_std.status_code == 200
    done_std = r_done_std.json()
    assert done_std["points_awarded"] == 10
    assert (done_timer["points_awarded"] + done_hard["points_awarded"]) == 20
    me_final = auth_client.get("/api/me").json()
    assert me_final["total_points"] == 30 == me_final["score_events_total_check"]


def test_help_t4_scenario_04_effort_linked_decreasing_weight_goal_47pct_and_cadence_checkin(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    assert auth_client.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    index_html = auth_client.get("/").text

    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    r_gym = auth_client.post(
        "/api/plan/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 45},
    )
    assert r_gym.status_code == 200
    gym = r_gym.json()["activity"]
    r_ns = auth_client.post(
        "/api/plan/activities",
        json={
            "title": "No refined sugar",
            "category_id": self_id,
            "kind": "avoid",
            "daily_target": 1,
        },
    )
    assert r_ns.status_code == 200
    no_sugar = r_ns.json()["activity"]

    r_goal = auth_client.post(
        "/api/goals",
        json={
            "title": "Strong & Lean",
            "why": "Energy and longevity",
            "target_date": "2027-03-01",
            "linked_activity_ids": [gym["activity_id"], no_sugar["activity_id"]],
        },
    )
    assert r_goal.status_code == 200
    goal = r_goal.json()["goal"]
    r_metric = auth_client.post(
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
    )
    assert r_metric.status_code == 200
    metric = r_metric.json()["metric"]

    with live_stride_http_bridge(auth_client) as base_url:
        pre_ui = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-goals").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            const mTip = viewRoot.querySelector('[data-help-trigger="outcome-metrics"]');
            mTip.click();
            doc
              .getElementById(mTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="goals-and-measurements"]')
              .click();
            await flushAsync();

            const details = doc.getElementById("help-article-goals-and-measurements");
            const artOpen = details.open === true;
            const txt = details.textContent.toLowerCase();
            const citesAvoidAnd47 = txt.includes("avoid") && txt.includes("47");
            doc.querySelector('[data-chapter-seconds="16"]').click();
            const seek16 = Number(doc.getElementById("stride-help-video").currentTime);
            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backGoals = doc.getElementById("nav-tab-goals").getAttribute("aria-current") === "page";
            emitResult({ artOpen, citesAvoidAnd47, seek16, backGoals });
            """,
            payload={"baseUrl": base_url, "html": index_html},
        )
    assert pre_ui == {"artOpen": True, "citesAvoidAnd47": True, "seek16": 16.0, "backGoals": True}

    due_init = [d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]]
    assert metric["metric_id"] in due_init

    for bad_payload in (
        {"value": 15.0},
        {"value": 300.0},
        {"value": 73.5, "local_date": "2026-11-17"},
    ):
        assert (
            auth_client.post(
                f"/api/metrics/{metric['metric_id']}/measurements",
                json=bad_payload,
            ).status_code
            == 422
        )

    r_base_m = auth_client.post(
        f"/api/metrics/{metric['metric_id']}/measurements",
        json={"value": 74.0},
    )
    assert r_base_m.status_code == 200
    base_m = r_base_m.json()
    assert base_m["progress_pct"] == 0
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    for offset in range(8):
        d_str = (date(2026, 11, 16) + timedelta(days=offset)).isoformat()
        e2e_harness.clock.set_local(d_str, "10:00", "UTC")
        r_lg = auth_client.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 45,
                "idempotency_key": f"s4-gym-{d_str}",
            },
        )
        assert r_lg.status_code == 200
        r_ln = auth_client.post(
            "/api/log",
            json={
                "activity_id": no_sugar["activity_id"],
                "category_id": self_id,
                "outcome": "kept",
                "idempotency_key": f"s4-ns-{d_str}",
            },
        )
        assert r_ln.status_code == 200

    # Day 8 (Nov 23)
    e2e_harness.clock.set_local("2026-11-23", "10:00", "UTC")
    due_w2 = [d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]]
    assert metric["metric_id"] in due_w2
    r_w2_m = auth_client.post(
        f"/api/metrics/{metric['metric_id']}/measurements",
        json={"value": 71.2},
    )
    assert r_w2_m.status_code == 200
    w2_m = r_w2_m.json()
    assert w2_m["progress_pct"] == 47
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    detail = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    linked = detail.get("linked_activities") or detail.get("goal", {}).get("linked_activities", [])
    assert len(linked) == 2
    for la in linked:
        pct = (
            la["consistency_7d_pct"]
            if "consistency_7d_pct" in la
            else la.get("consistency_7d", {}).get("pct")
        )
        assert pct == 100
        assert la["current_streak"] >= 7

    with live_stride_http_bridge(auth_client) as base_url2:
        post_ui = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-goals").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            emitResult({
              svgCount: viewRoot.querySelectorAll("svg").length,
              shows47: viewRoot.textContent.includes("47%"),
              zeroStyle: viewRoot.querySelectorAll("[style]").length === 0,
            });
            """,
            payload={"baseUrl": base_url2, "html": index_html},
        )
    assert post_ui["svgCount"] >= 1
    assert post_ui["shows47"] is True
    assert post_ui["zeroStyle"] is True


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_help_t4_scenario_05_privacy_first_household_counter_proposal_and_opt_in_sharing(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 18, 9, 0, 0, tzinfo=UTC),  # Wednesday Nov 18
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
        scheme="https",
    )
    assert "__Host-stride_session" in list(eri.http.cookies.keys())
    assert eri.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200

    eri_html = eri.get("/").text
    with live_stride_http_bridge(eri) as eri_url:
        fam_help = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-family").click();
            await flushAsync();
            const viewRoot = doc.getElementById("view-root");
            const reqTip = viewRoot.querySelector('[data-help-trigger="task-requests"]');
            reqTip.click();
            doc
              .getElementById(reqTip.getAttribute("aria-controls"))
              .querySelector('[data-help-article-link="family-and-privacy"]')
              .click();
            await flushAsync();

            const artOpen = doc.getElementById("help-article-family-and-privacy").open === true;
            doc.querySelector('[data-chapter-seconds="21.5"]').click();
            const seek215 = Number(doc.getElementById("stride-help-video").currentTime);
            doc.getElementById("help-back-btn").click();
            await flushAsync();
            const backFamily = doc.getElementById("nav-tab-family").getAttribute("aria-current") === "page";
            emitResult({ artOpen, seek215, backFamily });
            """,
            payload={"baseUrl": eri_url, "html": eri_html},
        )
    assert fam_help == {"artOpen": True, "seek215": 21.5, "backFamily": True}

    eri_cats = eri.category_map()
    eri_work = eri_cats["Core work"]["category_id"]
    eri_house = eri_cats["Housekeeping"]["category_id"]
    eri_self = eri_cats["Self-improvement"]["category_id"]
    eri_uid = eri.user["user_id"]  # type: ignore[index]

    for title_part, mins_part in (
        ("Wednesday sprint morning block", 360),
        ("Wednesday sprint afternoon block", 200),
    ):
        resp = eri.post(
            "/api/tasks",
            json={
                "title": title_part,
                "category_id": eri_work,
                "planned_date": "2026-11-18",
                "estimated_minutes": mins_part,
            },
        )
        assert resp.status_code == 200

    resp_garage = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri_uid,
            "title": "Deep garage sort",
            "estimated_minutes": 90,
            "suggested_date": "2026-11-18",
        },
    )
    assert resp_garage.status_code == 200
    r_garage = resp_garage.json()["task_request"]
    resp_pharm = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri_uid,
            "title": "Pharmacy pickup",
            "estimated_minutes": 30,
            "suggested_date": "2026-11-18",
        },
    )
    assert resp_pharm.status_code == 200
    r_pharm = resp_pharm.json()["task_request"]

    resp_cp = eri.post(
        f"/api/family/requests/{r_garage['request_id']}/decide",
        json={"decision": "counter_propose", "counter_proposed_date": "2026-11-20"},
    )
    assert resp_cp.status_code == 200
    assert (
        eri.post(
            f"/api/family/requests/{r_pharm['request_id']}/decide",
            json={"decision": "accept"},
        ).status_code
        == 422
    )
    resp_acc = eri.post(
        f"/api/family/requests/{r_pharm['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri_house,
            "planned_date": "2026-11-18",
        },
    )
    assert resp_acc.status_code == 200
    spawned = resp_acc.json()["spawned_task"]
    assert spawned["sender_name"] == "Ana"

    wed_cap = next(
        d
        for d in eri.get("/api/plan?period=today").json()["capacity_strip"]
        if d["date"] == "2026-11-18"
    )
    assert wed_cap["committed_minutes"] == 590
    assert wed_cap["overloaded"] is False

    resp_done = eri.post(
        f"/api/tasks/{spawned['task_id']}/complete",
        json={"idempotency_key": "s5-pharm-done"},
    )
    assert resp_done.status_code == 200
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 100

    ana_sent = {r["title"]: r for r in ana.get("/api/family").json()["sent_requests"]}
    assert ana_sent["Pharmacy pickup"]["sender_status"] == "done"
    assert ana_sent["Deep garage sort"]["counter_proposed_date"] == "2026-11-20"

    resp_priv = eri.post(
        "/api/tasks",
        json={
            "title": "Anniversary surprise",
            "category_id": eri_self,
            "planned_date": "2026-11-18",
        },
    )
    assert resp_priv.status_code == 200
    priv = resp_priv.json()["task"]
    resp_postp = eri.post(
        f"/api/tasks/{priv['task_id']}/postpone",
        json={"to_date": "2026-11-19", "reason_code": "low_energy"},
    )
    assert resp_postp.status_code == 200
    resp_eg = eri.post(
        "/api/goals",
        json={"title": "Fitness", "why": "Health", "target_date": "2027-03-01"},
    )
    assert resp_eg.status_code == 200
    eg = resp_eg.json()["goal"]
    resp_em = eri.post(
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
    assert resp_em.status_code == 200
    em = resp_em.json()["metric"]
    assert eri.post(f"/api/metrics/{em['metric_id']}/measurements", json={"value": 81.5}).status_code == 200

    ana_fam_res = ana.get("/api/family")
    assert "Anniversary surprise" not in ana_fam_res.text
    assert "81.5" not in ana_fam_res.text
    eri_card = next(m for m in ana_fam_res.json()["members"] if m["user_id"] == eri_uid)
    for opt_key in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert opt_key not in eri_card

    with live_stride_http_bridge(eri) as eri_url2:
        me_tip = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-me").click();
            await flushAsync();
            const btn = doc
              .getElementById("view-root")
              .querySelector('[data-help-trigger="points-freezes-sharing"]');
            btn.click();
            emitResult({ expanded: btn.getAttribute("aria-expanded") === "true" });
            """,
            payload={"baseUrl": eri_url2, "html": eri_html},
        )
    assert me_tip["expanded"] is True

    eri.update_sharing(share_discipline_score=True)
    eri_card_optin = next(
        m for m in ana.get("/api/family").json()["members"] if m["user_id"] == eri_uid
    )
    assert "discipline_score" in eri_card_optin
    for still_private in ("measurements", "task_titles", "time_entries", "postpone_reasons"):
        assert still_private not in eri_card_optin


def test_help_t4_scenario_06_iphone_pwa_offline_precache_outbox_reminders_and_online_mp4_range_streaming(
    e2e_harness: E2EHarness,
    anon_client: StrideE2EClient,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    r_set = auth_client.post(
        "/api/me/settings",
        json={
            "timezone": "America/Los_Angeles",
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
        },
    )
    assert r_set.status_code == 200
    _set_channels(auth_client, ["web_push", "email"])
    r_sub = auth_client.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": "https://push.example.com/ana-iphone",
            "keys": {"p256dh": "p256-iphone", "auth": "auth-iphone"},
        },
    )
    assert r_sub.status_code == 200

    index_html = auth_client.get("/").text
    with live_stride_http_bridge(auth_client) as base_url:
        pwa_ui = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);
            await bootStrideApp(doc, win);
            await flushAsync();

            doc.getElementById("nav-tab-me").click();
            await flushAsync();
            doc.getElementById("me-open-help-btn").click();
            await flushAsync();

            const viewRoot = doc.getElementById("view-root");
            const search =
              viewRoot.querySelector("#help-search-input") || viewRoot.querySelectorAll("input")[0];
            search.value = "iPhone";
            search.dispatchEvent({ type: "input" });
            const pwaDetails = getVisibleDetails(viewRoot).find(
              (d) => d.id === "help-article-iphone-pwa-and-reminders"
            );
            const txt = pwaDetails ? pwaDetails.textContent.toLowerCase() : "";
            emitResult({
              found: Boolean(pwaDetails),
              citesAll:
                txt.includes("home screen") &&
                (txt.includes("offline") || txt.includes("outbox")) &&
                txt.includes("quiet") &&
                (txt.includes(".ics") || txt.includes("calendar")),
            });
            """,
            payload={"baseUrl": base_url, "html": index_html},
        )
    assert pwa_ui == {"found": True, "citesAll": True}

    manifest = json.loads(anon_client.get("/manifest.webmanifest").text)
    assert manifest["display"] == "standalone"
    assert manifest["short_name"] == "Stride"
    for icon_url in (
        "/static/icons/apple-touch-icon.png",
        "/static/icons/icon-192.png",
        "/static/icons/icon-512.png",
    ):
        icon_bytes = anon_client.get(icon_url).content
        assert icon_bytes[:8] == PNG_SIGNATURE
        _, _, bit_d, col_t, _, _, _ = struct.unpack(">IIBBBBB", icon_bytes[16:29])
        assert (bit_d, col_t) == (8, 6)

    r_start = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-1023"},
    )
    assert r_start.status_code == 206 and r_start.content[4:8] == b"ftyp"
    r_scrub = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=4096-8191"},
    )
    assert r_scrub.status_code == 206 and len(r_scrub.content) == 4096
    assert "media-src 'self'" in r_scrub.headers.get("content-security-policy", "")

    sw_text = anon_client.get("/sw.js").text
    sw_check = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm({ swSource: PAYLOAD.swText });
        let w = null;
        vmSw.listeners.get("install")({ waitUntil(p) { w = p; } });
        await w;
        vmSw.setSimulatedFetch(async () => { throw new TypeError("Offline"); });

        const checks = [];
        for (const pth of [
          "/",
          "/prototype.html",
          "/static/js/views/help.js",
          "/static/media/stride-overview-poster.png",
          "/static/media/stride-overview-30s.vtt",
        ]) {
          let pr = null;
          vmSw.listeners.get("fetch")({
            request: { method: "GET", url: `https://stride.example${pth}` },
            respondWith(x) { pr = x; },
          });
          const resp = await pr;
          checks.push(resp.status === 200);
        }

        let mp4Handled = false;
        vmSw.listeners.get("fetch")({
          request: {
            method: "GET",
            url: "https://stride.example/static/media/stride-overview-30s.mp4",
          },
          respondWith() { mp4Handled = true; },
        });
        emitResult({ allOfflineOk: checks.every(Boolean), mp4Bypassed: !mp4Handled });
        """,
        payload={"swText": sw_text},
    )
    assert sw_check == {"allOfflineOk": True, "mp4Bypassed": True}
    assert node_test_runner.run_all().returncode == 0

    e2e_harness.clock.set_local("2026-11-16", "20:00", "America/Los_Angeles")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    outbox_items = [
        {
            "category_id": self_id,
            "minutes": 15,
            "local_date": "2026-11-16",
            "idempotency_key": f"s6-iphone-q-{idx}",
            "source": "offline_replay",
        }
        for idx in range(3)
    ]
    for item in outbox_items:
        r_p1 = auth_client.post("/api/log", json=item)
        assert r_p1.status_code == 200
        p1 = r_p1.json()
        assert p1["deduplicated"] is False
    for item in outbox_items:
        r_p2 = auth_client.post("/api/log", json=item)
        assert r_p2.status_code == 200
        p2 = r_p2.json()
        assert p2["deduplicated"] is True and p2["points_awarded"] == 0
    exported = auth_client.get("/api/me/export").json()
    assert len([e for e in exported["time_entries"] if e.get("source") == "offline_replay"]) == 3

    assert e2e_harness.trigger_cron("evening", bearer_token=None).status_code == 401
    e2e_harness.clock.set_local("2026-11-16", "23:00", "America/Los_Angeles")
    r_sup = e2e_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert r_sup.status_code == 200
    sup = r_sup.json()
    assert sup["suppressed_quiet_hours_count"] == 1 and sup["dispatched_count"] == 0

    e2e_harness.clock.set_local("2026-11-17", "08:00", "America/Los_Angeles")
    r_deliv = e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert r_deliv.status_code == 200
    deliv = r_deliv.json()
    assert deliv["dispatched_count"] >= 1
    assert len(e2e_harness.fake_push.sent) == 1 and len(e2e_harness.fake_email.sent) == 1

    cal_link = auth_client.get(
        "/api/calendar/link?title=Deep+work&date=2026-11-17&start_hhmm=09:00&minutes=60"
    )
    cal_ics = auth_client.get(
        "/api/calendar/ics?title=Deep+work&date=2026-11-17&start_hhmm=09:00&minutes=60"
    )
    assert cal_link.status_code == 200
    assert cal_link.json()["google_calendar_url"].startswith(
        "https://calendar.google.com/calendar/render"
    )
    assert cal_ics.status_code == 200 and "BEGIN:VCALENDAR" in cal_ics.text
