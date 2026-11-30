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
"""Tier 3 opaque-box pairwise cross-feature E2E tests (15 interactions across FA1..FA10)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

from .conftest import VALID_CRON_OIDC_TOKEN, E2EHarness, NodeTestRunner, StrideE2EClient


def _configure_channels(client: StrideE2EClient, channels: list[str]) -> None:
    res = client.post("/api/me/settings", json={"reminder_channels": channels})
    if res.status_code == 422 and "web_push" in channels:
        alt = ["push" if c == "web_push" else c for c in channels]
        res = client.post("/api/me/settings", json={"reminder_channels": alt})
    assert res.status_code == 200, res.text


def test_t3_01_logging_undo_reverses_all_due_bonus_rollups_execution_reality_and_discipline(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "14:30", "UTC")
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]

    gym = auth_client.post(
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    before_today = auth_client.get("/api/today").json()
    assert "pace" not in before_today
    assert before_today["discipline_score"] == 0
    assert before_today["execution_reality"]["done_actions"] == 0

    log_res = auth_client.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_cat,
            "minutes": 60,
            "idempotency_key": "t3-01-k1",
        },
    ).json()
    entry_id = log_res["entry"]["entry_id"]

    mid_today = auth_client.get("/api/today").json()
    mid_me = auth_client.get("/api/me").json()
    mid_exp = auth_client.get("/api/me/export").json()
    assert mid_me["total_points"] == 80
    assert mid_me["score_events_total_check"] == 80
    assert mid_today["discipline_score"] == 100
    assert mid_today["execution_reality"]["done_actions"] == 1
    assert sum(r["logged_minutes"] for r in mid_exp["daily_rollups"]) == 60
    mid_hmr = next(r for r in mid_exp["habit_month_rollups"] if r["activity_id"] == gym["activity_id"])
    assert mid_hmr["days"]["2026-11-16"]["logged_minutes"] == 60
    assert mid_hmr["days"]["2026-11-16"]["is_met"] is True

    undo_res = auth_client.post(f"/api/log/{entry_id}/undo", json={})
    assert undo_res.status_code == 200, undo_res.text

    after_today = auth_client.get("/api/today").json()
    after_me = auth_client.get("/api/me").json()
    after_exp = auth_client.get("/api/me/export").json()
    assert after_me["total_points"] == 0
    assert after_me["score_events_total_check"] == 0
    assert after_today["discipline_score"] == 0
    assert after_today["execution_reality"]["done_actions"] == 0
    assert sum(r["logged_minutes"] for r in after_exp["daily_rollups"]) == 0
    after_hmr = [r for r in after_exp["habit_month_rollups"] if r["activity_id"] == gym["activity_id"]]
    if after_hmr and "2026-11-16" in after_hmr[0]["days"]:
        assert after_hmr[0]["days"]["2026-11-16"]["logged_minutes"] == 0
        assert after_hmr[0]["days"]["2026-11-16"]["is_met"] is False


def test_t3_02_offline_outbox_double_replay_idempotency_point_cap_and_rollups(
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_cat, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_cat, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    auth_client.post(
        "/api/activities",
        json={"title": "Anchor Unlogged", "category_id": self_cat, "kind": "duration", "daily_target": 30},
    )

    outbox_batch = [
        {
            "activity_id": gym["activity_id"],
            "category_id": self_cat,
            "minutes": 30,
            "idempotency_key": "outbox-seq-1",
            "source": "offline_replay",
        },
        {
            "activity_id": gym["activity_id"],
            "category_id": self_cat,
            "minutes": 45,
            "idempotency_key": "outbox-seq-2",
            "source": "offline_replay",
        },
        {
            "activity_id": no_sugar["activity_id"],
            "category_id": self_cat,
            "outcome": "kept",
            "idempotency_key": "outbox-seq-3",
            "source": "offline_replay",
        },
    ]

    p1 = [auth_client.post("/api/log", json=item).json() for item in outbox_batch]
    assert all(r["deduplicated"] is False for r in p1)
    assert p1[0]["points_awarded"] == 30
    assert p1[1]["points_awarded"] == 30
    pts_pass1 = auth_client.get("/api/me").json()["total_points"]

    p2 = [auth_client.post("/api/log", json=item).json() for item in outbox_batch]
    assert all(r["deduplicated"] is True and r["points_awarded"] == 0 for r in p2)

    exported = auth_client.get("/api/me/export").json()
    assert sum(r["logged_minutes"] for r in exported["daily_rollups"]) == 75
    gym_hmr = next(r for r in exported["habit_month_rollups"] if r["activity_id"] == gym["activity_id"])
    assert sum(d["logged_minutes"] for d in gym_hmr["days"].values()) == 75

    me = auth_client.get("/api/me").json()
    assert me["total_points"] == pts_pass1 == me["score_events_total_check"]
    node_test_runner.run_all()


def test_t3_03_capacity_guardrail_and_tone_switch_preserve_numbers_shift_diagnostic_prose(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    e2e_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    cats = auth_client.category_map()
    self_id = cats["Self-improvement"]["category_id"]

    plan = auth_client.post(
        "/api/goals/plan",
        json={
            "title": "Build Gym Consistency",
            "why": "Energy",
            "target_date": "2027-02-15",
            "metrics": [
                {
                    "name": "Gym Sessions",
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
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]

    # Default 15h/week capacity vs 7h committed -> under capacity; lowering to 5h flags over_capacity.
    chk_1 = auth_client.get("/api/checkins?period=this_week").json()["weekly_capacity"]
    assert chk_1["total_committed_minutes"] == 420
    assert chk_1["over_capacity"] is False

    cap_res = auth_client.post("/api/me/capacity", json={"weekly_capacity_hours": 5.0})
    assert cap_res.status_code == 200, cap_res.text
    assert cap_res.json()["weekly_capacity"]["over_capacity"] is True
    assert cap_res.json()["weekly_capacity"]["over_by_minutes"] == 120

    e2e_harness.clock.set_local("2026-11-18", "14:30", "UTC")
    tuples_by_tone: list[tuple[int, int, int, int, list[str]]] = []
    messages: list[str] = []
    for tone in ("supportive", "balanced", "direct"):
        auth_client.post("/api/me/settings", json={"tone": tone})
        t_resp = auth_client.get("/api/today").json()
        g_resp = auth_client.get(f"/api/goals/{goal_id}").json()
        assert t_resp["user"]["tone"] == tone
        summary = g_resp["diagnostic"]["summary"]
        tuples_by_tone.append(
            (
                t_resp["execution_reality"]["planned_actions"],
                t_resp["execution_reality"]["done_actions"],
                t_resp["discipline_score"],
                t_resp["total_points"],
                re.findall(r"\d+", summary),
            )
        )
        messages.append(summary)

    assert tuples_by_tone[0] == tuples_by_tone[1] == tuples_by_tone[2]
    assert len(set(messages)) == 3


def test_t3_04_late_backdating_updates_consistency_and_rollups_with_zero_point_gate(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    e2e_harness.clock.set_local("2026-11-19", "12:00", "America/Sao_Paulo")
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]

    reading = auth_client.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_cat, "kind": "duration", "daily_target": 30},
    ).json()["activity"]

    e2e_harness.clock.set_local("2026-11-22", "23:30", "America/Sao_Paulo")
    assert auth_client.get("/api/today").json()["local_date"] == "2026-11-22"

    assert auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_cat, "minutes": 30, "local_date": "2026-11-19", "idempotency_key": "t3-bd-3"},
    ).status_code == 422
    assert auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_cat, "minutes": 30, "local_date": "2026-11-23", "idempotency_key": "t3-bd-f"},
    ).status_code == 422

    r_2d = auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_cat, "minutes": 30, "local_date": "2026-11-20", "idempotency_key": "t3-bd-2"},
    ).json()
    assert r_2d["logged_late"] is True
    assert r_2d["points_awarded"] == 0
    assert auth_client.get("/api/today").json()["discipline_score"] == 25
    exp_1 = auth_client.get("/api/me/export").json()
    assert sum(r["logged_minutes"] for r in exp_1["daily_rollups"]) == 30

    r_1d = auth_client.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_cat, "minutes": 30, "local_date": "2026-11-21", "idempotency_key": "t3-bd-1"},
    ).json()
    assert r_1d["logged_late"] is True
    assert r_1d["points_awarded"] >= 30
    assert auth_client.get("/api/today").json()["discipline_score"] == 50
    exp_2 = auth_client.get("/api/me/export").json()
    assert sum(r["logged_minutes"] for r in exp_2["daily_rollups"]) == 60


def test_t3_05_hard_task_postpone_carryover_capacity_shift_10min_timer_and_2x_points(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    work_id = auth_client.category_map()["Core work"]["category_id"]

    hard_task = auth_client.post(
        "/api/tasks",
        json={
            "title": "Hard Q4 architecture",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "due_date": "2026-11-16",
            "estimated_minutes": 60,
            "is_hard_task": True,
        },
    ).json()["task"]
    normal_task = auth_client.post(
        "/api/tasks",
        json={
            "title": "Normal PR review",
            "category_id": work_id,
            "planned_date": "2026-11-17",
            "due_date": "2026-11-17",
            "estimated_minutes": 60,
            "is_hard_task": False,
        },
    ).json()["task"]

    wk_before = auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()["weekly_capacity"]
    assert wk_before["task_minutes"] == 120

    assert auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/postpone",
        json={"to_date": "2026-11-17"},
    ).status_code == 422

    post_ok = auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )
    assert post_ok.status_code == 200
    assert post_ok.json()["task"]["carry_over_count"] == 1
    assert post_ok.json()["task"]["planned_date"] == "2026-11-17"

    wk_after = auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()["weekly_capacity"]
    assert wk_after["task_minutes"] == 120

    e2e_harness.clock.set_local("2026-11-17", "10:00", "UTC")
    normal_pts = auth_client.post(
        f"/api/tasks/{normal_task['task_id']}/complete",
        json={"idempotency_key": "t3-05-norm"},
    ).json()["points_awarded"]

    auth_client.post(f"/api/tasks/{hard_task['task_id']}/hard-timer", json={"action": "start"})
    e2e_harness.clock.advance_by(minutes=11)
    timer_fin = auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/hard-timer",
        json={"action": "finish"},
    ).json()
    assert timer_fin["timer_completed"] is True
    assert timer_fin["elapsed_seconds"] >= 660.0

    hard_comp = auth_client.post(
        f"/api/tasks/{hard_task['task_id']}/complete",
        json={"idempotency_key": "t3-05-hard"},
    ).json()
    assert (timer_fin["points_awarded"] + hard_comp["points_awarded"]) == 2 * normal_pts

    bd = {
        r["reason_code"]: r["percent"]
        for r in auth_client.get("/api/me").json()["postpone_reason_breakdown"]
        if r["count"] > 0
    }
    assert bd == {"avoiding_discomfort": 100}


def test_t3_06_avoid_activity_linked_to_goal_kept_dedup_and_slip_streak_reset(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]

    no_sugar = auth_client.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_cat, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    gym = auth_client.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_cat, "kind": "duration", "daily_target": 45},
    ).json()["activity"]

    goal = auth_client.post(
        "/api/goals",
        json={
            "title": "Lean & Sharp",
            "why": "Vitality",
            "target_date": "2027-02-15",
            "linked_activity_ids": [no_sugar["activity_id"], gym["activity_id"]],
        },
    ).json()["goal"]
    metric = auth_client.post(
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

    for d in range(3):
        auth_client.post(
            "/api/log",
            json={"activity_id": gym["activity_id"], "category_id": self_cat, "minutes": 45, "idempotency_key": f"t36-g-{d}"},
        )
        auth_client.post(
            "/api/log",
            json={"activity_id": no_sugar["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": f"t36-ns-{d}"},
        )
        if d == 2:
            dup = auth_client.post(
                "/api/log",
                json={"activity_id": no_sugar["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "t36-ns-dup"},
            ).json()
            assert dup["points_awarded"] == 0
        else:
            e2e_harness.clock.advance_by(days=1)

    meas = auth_client.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 71.2}).json()
    assert meas["progress_pct"] == 47

    g_day3 = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    ns_linked_3 = next(a for a in g_day3["linked_activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_linked_3["current_streak"] == 3 and ns_linked_3["consistency_7d_pct"] == 100

    e2e_harness.clock.advance_by(days=1)
    g3_res = auth_client.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_cat, "minutes": 45, "idempotency_key": "t36-g-3"},
    )
    assert g3_res.status_code == 200, g3_res.text
    slip_res = auth_client.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_cat, "outcome": "slip", "idempotency_key": "t36-ns-slip"},
    )
    assert slip_res.status_code == 200, slip_res.text
    slip_body = slip_res.json()
    assert slip_body["entry"]["outcome"] == "slip"
    assert slip_body["deduplicated"] is False

    today_4 = auth_client.get("/api/today").json()
    g_day4 = auth_client.get(f"/api/goals/{goal['goal_id']}").json()
    ns_today_4 = next(a for a in today_4["activities"] if a["activity_id"] == no_sugar["activity_id"])
    ns_linked_4 = next(a for a in g_day4["linked_activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_today_4["today_outcome"] == "slip"
    assert ns_today_4["is_met_today"] is False
    assert ns_today_4["current_streak"] == 0
    assert ns_linked_4["current_streak"] == 0
    assert today_4["discipline_score"] == 94
    weights = {t["title"]: t["weight"] for t in today_4["formula_display"]["terms"]}
    assert weights == {"Gym": 45, "No sugar": 15}

    exported_4 = auth_client.get("/api/me/export").json()
    persisted_slips = [
        e
        for e in exported_4["time_entries"]
        if e.get("activity_id") == no_sugar["activity_id"]
        and e.get("outcome") == "slip"
        and e.get("undone_at") is None
    ]
    assert len(persisted_slips) == 1
    assert persisted_slips[0]["entry_id"] == slip_body["entry"]["entry_id"]


def test_t3_07_family_request_counter_accept_capacity_overload_and_on_time_rate(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-18", "09:00", "UTC")
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    assert eri.post("/api/me/capacity", json={"weekly_capacity_hours": 10.0}).status_code == 200
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    eri_cats = eri.category_map()

    for sprint_title, sprint_mins in (("Deep release sprint AM", 300), ("Deep release sprint PM", 250)):
        setup_res = eri.post(
            "/api/tasks",
            json={
                "title": sprint_title,
                "category_id": eri_cats["Core work"]["category_id"],
                "planned_date": "2026-11-18",
                "due_date": "2026-11-18",
                "estimated_minutes": sprint_mins,
            },
        )
        assert setup_res.status_code == 200, setup_res.text

    rc_res = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Paint hallway", "estimated_minutes": 60, "suggested_date": "2026-11-18"},
    )
    assert rc_res.status_code == 200, rc_res.text
    req_counter = rc_res.json()["task_request"]

    ro_res = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "School pickup", "estimated_minutes": 90, "suggested_date": "2026-11-18"},
    )
    assert ro_res.status_code == 200, ro_res.text
    req_ontime = ro_res.json()["task_request"]

    rl_res = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Fix faucet", "estimated_minutes": 30, "suggested_date": "2026-11-18"},
    )
    assert rl_res.status_code == 200, rl_res.text
    req_late = rl_res.json()["task_request"]

    cp_res = eri.post(
        f"/api/family/requests/{req_counter['request_id']}/decide",
        json={"decision": "counter_propose", "counter_proposed_date": "2026-11-20"},
    )
    assert cp_res.status_code == 200, cp_res.text
    sent_map_1 = {r["request_id"]: r for r in auth_client.get("/api/family").json()["sent_requests"]}
    assert sent_map_1[req_counter["request_id"]]["counter_proposed_date"] == "2026-11-20"

    assert eri.post(
        f"/api/family/requests/{req_ontime['request_id']}/decide",
        json={"decision": "accept", "category_id": "cat_nonexistent_bad", "planned_date": "2026-11-18"},
    ).status_code == 422

    acc_1_res = eri.post(
        f"/api/family/requests/{req_ontime['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri_cats["Housekeeping"]["category_id"],
            "planned_date": "2026-11-18",
        },
    )
    assert acc_1_res.status_code == 200, acc_1_res.text
    acc_1 = acc_1_res.json()

    acc_2_res = eri.post(
        f"/api/family/requests/{req_late['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri_cats["Housekeeping"]["category_id"],
            "planned_date": "2026-11-18",
        },
    )
    assert acc_2_res.status_code == 200, acc_2_res.text
    acc_2 = acc_2_res.json()

    eri_wk = eri.get("/api/checkins?period=this_week&week_start=2026-11-16").json()["weekly_capacity"]
    assert eri_wk["total_committed_minutes"] == 670
    assert eri_wk["over_capacity"] is True

    c1_res = eri.post(
        f"/api/tasks/{acc_1['spawned_task']['task_id']}/complete",
        json={"idempotency_key": "t37-ontime"},
    )
    assert c1_res.status_code == 200, c1_res.text
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 100

    e2e_harness.clock.set_local("2026-11-20", "14:00", "UTC")
    sent_map_2 = {r["request_id"]: r for r in auth_client.get("/api/family").json()["sent_requests"]}
    assert sent_map_2[req_late["request_id"]]["sender_status"] == "overdue"

    c2_res = eri.post(
        f"/api/tasks/{acc_2['spawned_task']['task_id']}/complete",
        json={"idempotency_key": "t37-late"},
    )
    assert c2_res.status_code == 200, c2_res.text
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 50


def test_t3_08_family_privacy_sharing_toggles_gate_measurements_discipline_and_reasons(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    self_cat = eri.category_map()["Self-improvement"]["category_id"]

    act = eri.post(
        "/api/activities",
        json={"title": "Eri Mobility", "category_id": self_cat, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    eri.post("/api/log", json={"activity_id": act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "t38-l"})
    t = eri.post(
        "/api/tasks",
        json={"title": "Private Surprise Gift", "category_id": self_cat, "planned_date": "2026-11-16"},
    ).json()["task"]
    eri.post(f"/api/tasks/{t['task_id']}/postpone", json={"to_date": "2026-11-17", "reason_code": "low_energy"})
    priv_goal = eri.post(
        "/api/goals",
        json={"title": "Private Health", "why": "Private", "target_date": "2027-02-01", "visibility": "private"},
    ).json()["goal"]
    priv_metric = eri.post(
        f"/api/goals/{priv_goal['goal_id']}/metrics",
        json={"name": "Private Weight", "unit": "kg", "direction": "decrease", "baseline": 85.0, "target": 78.0, "cadence": "weekly"},
    ).json()["metric"]
    eri.post(f"/api/metrics/{priv_metric['metric_id']}/measurements", json={"value": 82.9})

    hh_goal = eri.post(
        "/api/goals",
        json={
            "title": "Household 10K",
            "why": "Shared run",
            "target_date": "2027-02-01",
            "visibility": "household",
            "share_measurements_with_household": False,
        },
    ).json()["goal"]
    hh_metric = eri.post(
        f"/api/goals/{hh_goal['goal_id']}/metrics",
        json={"name": "Distance", "unit": "km", "direction": "increase", "baseline": 4.0, "target": 10.0, "cadence": "weekly"},
    ).json()["metric"]
    eri.post(f"/api/metrics/{hh_metric['metric_id']}/measurements", json={"value": 7.4})

    fam_default = auth_client.get("/api/family")
    assert "Private Surprise Gift" not in fam_default.text
    assert "Private Health" not in fam_default.text
    assert "82.9" not in fam_default.text
    assert "7.4" not in fam_default.text
    card_default = next(m for m in fam_default.json()["members"] if m["user_id"] == eri_uid)
    for priv_key in ("measurements", "task_titles", "time_entries", "discipline_score", "postpone_reasons"):
        assert priv_key not in card_default

    assert eri.update_sharing(share_discipline_score=True, share_postpone_reasons=True).status_code == 200
    card_optin = next(m for m in auth_client.get("/api/family").json()["members"] if m["user_id"] == eri_uid)
    assert "discipline_score" in card_optin
    assert "postpone_reasons" in card_optin
    for still_off in ("measurements", "task_titles", "time_entries"):
        assert still_off not in card_optin

    assert eri.update_sharing(
        share_discipline_score=False,
        share_postpone_reasons=False,
        share_measurements=True,
        share_task_titles=True,
        share_time_entries=True,
    ).status_code == 200
    fam_optin_rest = auth_client.get("/api/family")
    assert "82.9" not in fam_optin_rest.text  # private goal NEVER exposed even when share_measurements=True
    card_optin_rest = next(m for m in fam_optin_rest.json()["members"] if m["user_id"] == eri_uid)
    for enabled_key in ("measurements", "task_titles", "time_entries"):
        assert enabled_key in card_optin_rest
    assert any(m["value"] == 7.4 for m in card_optin_rest["measurements"])
    for disabled_key in ("discipline_score", "postpone_reasons"):
        assert disabled_key not in card_optin_rest

    assert eri.update_sharing(
        share_measurements=False,
        share_task_titles=False,
        share_time_entries=False,
    ).status_code == 200
    card_revoked = next(m for m in auth_client.get("/api/family").json()["members"] if m["user_id"] == eri_uid)
    for priv_key in ("measurements", "task_titles", "time_entries", "discipline_score", "postpone_reasons"):
        assert priv_key not in card_revoked


def test_t3_09_weekly_review_places_flexible_habits_and_rejects_invalid_weekdays(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-22", "19:00", "UTC")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]

    run_act = auth_client.post(
        "/api/activities",
        json={
            "title": "Flexible Run",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 40,
            "schedule_mode": "times_per_week",
            "frequency_target": 3,
            "planned_week_days": [0, 2, 4],
        },
    ).json()["activity"]

    bad = auth_client.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Bad",
            "misses_note": "Bad",
            "adjustment_note": "Bad",
            "planned_week_days_by_activity": {run_act["activity_id"]: [0, 9]},
        },
    )
    assert bad.status_code == 422
    assert auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()["latest_weekly_review"] is None

    ok = auth_client.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Deep focus streak",
            "misses_note": "Skipped Wed run",
            "adjustment_note": "Move runs to Tue/Thu/Sun",
            "planned_week_days_by_activity": {run_act["activity_id"]: [1, 3, 6]},
        },
    )
    assert ok.status_code == 200, ok.text

    chk = auth_client.get("/api/checkins?period=this_week&week_start=2026-11-16").json()
    assert chk["latest_weekly_review"]["wins_note"] == "Deep focus streak"
    flex = next(a for a in chk["flexible_habits"] if a["activity_id"] == run_act["activity_id"])
    assert flex["planned_week_days"] == [1, 3, 6]


def test_t3_10_multi_timezone_household_oidc_cron_quiet_hours_push_and_smtp(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "America/Sao_Paulo", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _configure_channels(auth_client, ["web_push", "email"])
    auth_client.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/ana", "keys": {"p256dh": "k-ana-p256", "auth": "k-ana-auth"}},
    )

    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri.post(
        "/api/me/settings",
        json={"timezone": "Europe/London", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _configure_channels(eri, ["web_push", "email"])
    eri.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/eri", "keys": {"p256dh": "k-eri-p256", "auth": "k-eri-auth"}},
    )

    e2e_harness.clock.set_utc(datetime(2026, 11, 17, 1, 30, 0, tzinfo=UTC))
    t1 = e2e_harness.trigger_cron("evening").json()
    assert t1["suppressed_quiet_hours_count"] == 2
    assert t1["dispatched_count"] == 0
    assert len(e2e_harness.fake_push.sent) == 0

    e2e_harness.clock.set_utc(datetime(2026, 11, 17, 8, 30, 0, tzinfo=UTC))
    t2 = e2e_harness.trigger_cron("morning").json()
    assert t2["suppressed_quiet_hours_count"] == 1
    assert t2["dispatched_count"] >= 1
    assert [p["endpoint"] for p in e2e_harness.fake_push.sent] == ["https://push.example.com/eri"]

    e2e_harness.fake_push.sent.clear()
    e2e_harness.fake_email.sent.clear()
    e2e_harness.clock.set_utc(datetime(2026, 11, 17, 11, 30, 0, tzinfo=UTC))
    t3 = e2e_harness.trigger_cron("morning").json()
    assert t3["suppressed_quiet_hours_count"] == 0
    assert {p["endpoint"] for p in e2e_harness.fake_push.sent} == {
        "https://push.example.com/ana",
        "https://push.example.com/eri",
    }
    assert len(e2e_harness.fake_email.sent) == 2


def test_t3_11_goal_cadences_due_prompts_on_today_across_timezone_midnight(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post("/api/me/settings", json={"timezone": "America/Los_Angeles"})
    e2e_harness.clock.set_local("2026-11-01", "10:00", "America/Los_Angeles")

    goal = auth_client.post(
        "/api/goals",
        json={"title": "LA Cadences", "why": "Precision", "target_date": "2027-06-01"},
    ).json()["goal"]
    m_ids: dict[str, str] = {}
    for cad in ("daily", "weekly", "every_two_weeks", "monthly"):
        m = auth_client.post(
            f"/api/goals/{goal['goal_id']}/metrics",
            json={"name": f"LA-{cad}", "unit": "u", "direction": "increase", "baseline": 0.0, "target": 100.0, "cadence": cad},
        ).json()["metric"]
        m_ids[cad] = m["metric_id"]

    assert set(m_ids.values()).issubset({d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]})
    for mid in m_ids.values():
        auth_client.post(f"/api/metrics/{mid}/measurements", json={"value": 10.0})
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    e2e_harness.clock.set_utc(datetime(2026, 11, 2, 6, 30, 0, tzinfo=UTC))
    assert auth_client.get("/api/today").json()["due_measurements"] == []

    e2e_harness.clock.set_utc(datetime(2026, 11, 2, 8, 30, 0, tzinfo=UTC))
    assert {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]} == {m_ids["daily"]}

    e2e_harness.clock.set_local("2026-11-08", "10:00", "America/Los_Angeles")
    assert {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]} == {
        m_ids["daily"],
        m_ids["weekly"],
    }

    e2e_harness.clock.set_local("2026-11-15", "10:00", "America/Los_Angeles")
    assert {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]} == {
        m_ids["daily"],
        m_ids["weekly"],
        m_ids["every_two_weeks"],
    }

    e2e_harness.clock.set_local("2026-12-01", "10:00", "America/Los_Angeles")
    assert {d["metric_id"] for d in auth_client.get("/api/today").json()["due_measurements"]} == set(m_ids.values())


def test_t3_12_minimum_2min_version_and_streak_freeze_interaction_with_rollups(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    e2e_harness.clock.set_local("2026-11-16", "12:00", "UTC")
    self_cat = auth_client.category_map()["Self-improvement"]["category_id"]
    mob = auth_client.post(
        "/api/activities",
        json={"title": "Mobility", "category_id": self_cat, "kind": "duration", "daily_target": 60, "minimum_version": "2-min foam roll"},
    ).json()["activity"]

    auth_client.post("/api/log", json={"activity_id": mob["activity_id"], "category_id": self_cat, "minutes": 60, "idempotency_key": "m12-1"})
    e2e_harness.clock.advance_by(days=1)
    auth_client.post("/api/log", json={"activity_id": mob["activity_id"], "category_id": self_cat, "minutes": 60, "idempotency_key": "m12-2"})

    e2e_harness.clock.advance_by(days=1)
    auth_client.post(
        "/api/log",
        json={"activity_id": mob["activity_id"], "category_id": self_cat, "minutes": 2, "outcome": "minimum", "idempotency_key": "m12-3"},
    )
    day3_today = auth_client.get("/api/today").json()
    day3_exp = auth_client.get("/api/me/export").json()
    assert day3_today["activities"][0]["current_streak"] >= 2
    assert day3_today["execution_reality"]["minimum_rescued_actions"] >= 1
    mob_hmr = next(r for r in day3_exp["habit_month_rollups"] if r["activity_id"] == mob["activity_id"])
    assert mob_hmr["days"]["2026-11-18"]["logged_minutes"] == 2
    assert mob_hmr["days"]["2026-11-18"]["has_minimum"] is True

    e2e_harness.clock.advance_by(days=2)
    auth_client.post("/api/log", json={"activity_id": mob["activity_id"], "category_id": self_cat, "minutes": 60, "idempotency_key": "m12-5"})
    day5_today = auth_client.get("/api/today").json()
    assert day5_today["activities"][0]["current_streak"] >= 3


def test_t3_13_calendar_link_and_ics_for_spawned_family_task_tz_and_idor_guard(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    tz_res = eri.post("/api/me/settings", json={"timezone": "America/Sao_Paulo"})
    assert tz_res.status_code == 200, tz_res.text
    eri_uid = eri.user["user_id"]  # type: ignore[index]
    eri_house_cat = eri.category_map()["Housekeeping"]["category_id"]

    req_res = auth_client.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Vet appointment", "estimated_minutes": 45, "suggested_date": "2026-11-22"},
    )
    assert req_res.status_code == 200, req_res.text
    req = req_res.json()["task_request"]

    acc_res = eri.post(
        f"/api/family/requests/{req['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri_house_cat,
            "planned_date": "2026-11-22",
        },
    )
    assert acc_res.status_code == 200, acc_res.text
    spawned_id = acc_res.json()["spawned_task"]["task_id"]

    link_res = eri.get(f"/api/calendar/link?task_id={spawned_id}&date=2026-11-22&start_hhmm=09:00")
    assert link_res.status_code == 200, link_res.text
    gcal_url = link_res.json()["google_calendar_url"]
    parsed_gcal = urlparse(gcal_url)
    q = parse_qs(parsed_gcal.query)
    assert f"{parsed_gcal.scheme}://{parsed_gcal.netloc}{parsed_gcal.path}" == (
        "https://calendar.google.com/calendar/render"
    )
    assert q.get("action") == ["TEMPLATE"]
    assert "Vet" in q.get("text", [""])[0]
    assert q["dates"][0] in (
        "20261122T120000Z/20261122T124500Z",
        "20261122T090000/20261122T094500",
    )

    ics_res = eri.get(f"/api/calendar/ics?task_id={spawned_id}&date=2026-11-22&start_hhmm=09:00")
    assert ics_res.status_code == 200, ics_res.text
    assert ics_res.headers.get("content-type", "").startswith("text/calendar")
    ics_body = ics_res.text
    assert "\r\n" in ics_body
    has_utc_times = (
        "DTSTART:20261122T120000Z" in ics_body
        and "DTEND:20261122T124500Z" in ics_body
    )
    has_tzid_times = (
        "DTSTART;TZID=America/Sao_Paulo:20261122T090000" in ics_body
        and "DTEND;TZID=America/Sao_Paulo:20261122T094500" in ics_body
    )
    assert has_utc_times or has_tzid_times, f"Unexpected DTSTART/DTEND in .ics:\n{ics_body}"
    assert "SUMMARY:Vet appointment" in ics_body

    walk_act = eri.post(
        "/api/activities",
        json={"title": "Dog walk", "category_id": eri_house_cat, "kind": "duration", "daily_target": 30},
    )
    assert walk_act.status_code == 200, walk_act.text
    walk_id = walk_act.json()["activity"]["activity_id"]
    act_link = eri.get(f"/api/calendar/link?activity_id={walk_id}&date=2026-11-22&start_hhmm=10:00")
    act_ics = eri.get(f"/api/calendar/ics?activity_id={walk_id}&date=2026-11-22&start_hhmm=10:00")
    assert act_link.status_code == 200 and "Dog" in act_link.json()["google_calendar_url"]
    assert act_ics.status_code == 200 and "SUMMARY:Dog walk" in act_ics.text

    assert auth_client.get(f"/api/calendar/link?task_id={spawned_id}&date=2026-11-22&start_hhmm=09:00").status_code == 404
    assert auth_client.get(f"/api/calendar/ics?task_id={spawned_id}&date=2026-11-22&start_hhmm=09:00").status_code == 404
    assert auth_client.get(f"/api/calendar/ics?activity_id={walk_id}&date=2026-11-22&start_hhmm=10:00").status_code == 404


def test_t3_14_export_and_account_deletion_cascade_across_sessions_and_family(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    eri_http = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    eri_https = e2e_harness.make_actor(scheme="https")
    cb_https = eri_https.oauth_login(email="eri@example.com", name="Eri")
    assert cb_https.status_code in (302, 303, 307)

    ana_uid = auth_client.user["user_id"]  # type: ignore[index]
    eri_cat = eri_http.category_map()["Self-improvement"]["category_id"]
    act = eri_http.post(
        "/api/activities",
        json={"title": "Eri Run", "category_id": eri_cat, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    eri_http.post("/api/log", json={"activity_id": act["activity_id"], "category_id": eri_cat, "minutes": 30, "idempotency_key": "e14-l"})
    goal = eri_http.post(
        "/api/goals",
        json={"title": "Eri 5K", "why": "Speed", "target_date": "2027-03-01"},
    ).json()["goal"]
    metric = eri_http.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "5K", "unit": "min", "direction": "decrease", "baseline": 27.0, "target": 23.0, "cadence": "weekly"},
    ).json()["metric"]
    eri_http.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 25.5})
    eri_http.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/eri-del", "keys": {"p256dh": "p256", "auth": "auth"}},
    )

    exported = eri_http.get("/api/me/export").json()
    for key in (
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
    ):
        assert key in exported
    assert "budget" not in exported
    assert len(exported["time_entries"]) == 1
    assert all(e["user_id"] != ana_uid for e in exported["time_entries"])

    assert eri_http.post("/api/me/delete-account", json={"confirm": "WRONG"}).status_code == 422
    del_ok = eri_http.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_ok.status_code == 200 and del_ok.json()["status"] == "deleted"

    assert eri_http.get("/api/today").status_code == 401
    assert eri_https.get("/api/today").status_code == 401
    assert auth_client.get("/api/family").status_code == 200


def test_t3_15_dual_storage_sqlite_and_firestore_cross_feature_parity(
    make_harness: Callable[..., E2EHarness],
) -> None:
    projections: dict[str, tuple[Any, ...]] = {}
    for backend in ("sqlite", "firestore"):
        harness = make_harness(
            backend_name=backend,
            initial_utc=datetime(2026, 11, 22, 14, 30, 0, tzinfo=UTC),
        )
        ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana", timezone_name="UTC")
        cats = ana.category_map()
        self_id = cats["Self-improvement"]["category_id"]

        gym = ana.post(
            "/api/activities",
            json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
        ).json()["activity"]
        ns = ana.post(
            "/api/activities",
            json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
        ).json()["activity"]

        ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "idempotency_key": "p-1"})
        ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 45, "idempotency_key": "p-1"})
        extra = ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "p-2"}).json()
        ana.post(f"/api/log/{extra['entry']['entry_id']}/undo", json={})
        ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "p-3"})
        ana.post("/api/log", json={"activity_id": ns["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "p-4"})

        goal = ana.post(
            "/api/goals",
            json={"title": "Parity Goal", "why": "Test", "target_date": "2027-02-01", "linked_activity_ids": [gym["activity_id"]]},
        ).json()["goal"]
        metric = ana.post(
            f"/api/goals/{goal['goal_id']}/metrics",
            json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 74.0, "target": 68.0, "cadence": "weekly"},
        ).json()["metric"]
        ana.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 71.2})

        eri = harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
        req = ana.post(
            "/api/family/requests",
            json={"recipient_user_id": eri.user["user_id"], "title": "Trash out", "estimated_minutes": 15, "suggested_date": "2026-11-22"},  # type: ignore[index]
        ).json()["task_request"]
        acc = eri.post(
            f"/api/family/requests/{req['request_id']}/decide",
            json={"decision": "accept", "category_id": eri.category_map()["Housekeeping"]["category_id"], "planned_date": "2026-11-22"},
        ).json()
        eri.post(f"/api/tasks/{acc['spawned_task']['task_id']}/complete", json={"idempotency_key": "p-eri-c"})

        ana.post(
            "/api/checkins/weekly-review",
            json={
                "week_start_date": "2026-11-16",
                "wins_note": "Solid",
                "misses_note": "None",
                "adjustment_note": "Hold steady",
            },
        )

        today = ana.get("/api/today").json()
        checkins = ana.get("/api/checkins?period=this_week&week_start=2026-11-16").json()
        goals = ana.get("/api/goals").json()
        me = ana.get("/api/me").json()
        eri_fam = eri.get("/api/family").json()

        projections[backend] = (
            today["discipline_score"],
            today["execution_reality"]["planned_actions"],
            today["execution_reality"]["done_actions"],
            today["execution_reality"]["adherence_pct"],
            checkins["weekly_capacity"]["total_committed_minutes"],
            me["total_points"],
            me["score_events_total_check"],
            goals["goals"][0]["metrics"][0]["progress_pct"],
            eri_fam["my_on_time_rate_pct"],
        )

    assert projections["sqlite"] == projections["firestore"]


def test_t3_16_phases_checkpoints_family_privacy_sunday_digest_and_rollup_undo_dual_backend(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    eri.post(
        "/api/me/settings",
        json={
            "timezone": "UTC",
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
            "weekly_accountability_digest": True,
        },
    )
    _configure_channels(eri, ["web_push", "email"])
    eri.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/eri-digest", "keys": {"p256dh": "k-p256", "auth": "k-auth"}},
    )

    ana_self = ana.category_map()["Self-improvement"]["category_id"]

    # Private objective: must NEVER appear on Eri's /api/family or Sunday digest.
    priv = ana.post(
        "/api/goals/plan",
        json={
            "title": "Private Weight Reset",
            "why": "Personal health",
            "start_date": "2026-11-16",
            "target_date": "2027-02-07",
            "visibility": "private",
            "metrics": [
                {
                    "name": "Weight",
                    "unit": "kg",
                    "direction": "decrease",
                    "baseline": 75.0,
                    "target": 69.0,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    ana.post(f"/api/metrics/{priv['metrics'][0]['metric_id']}/measurements", json={"value": 73.7})

    # Household objective with phases + habit + measurement sharing.
    hh = ana.post(
        "/api/goals/plan",
        json={
            "title": "Shared 10K Training",
            "why": "Run spring 10K together",
            "start_date": "2026-11-16",
            "target_date": "2027-01-10",
            "visibility": "household",
            "share_measurements_with_household": True,
            "checkpoint_cadence": "weekly",
            "phases": [
                {"title": "Base Build", "start_date": "2026-11-16", "end_date": "2026-12-13"},
                {"title": "Race Prep", "start_date": "2026-12-14", "end_date": "2027-01-10"},
            ],
            "metrics": [
                {
                    "name": "Long Run",
                    "unit": "km",
                    "direction": "increase",
                    "baseline": 4.0,
                    "target": 10.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Tempo Run",
                    "category_id": ana_self,
                    "kind": "duration",
                    "daily_target": 35,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 3,
                    "planned_week_days": [0, 2, 5],
                }
            ],
        },
    ).json()
    hh_goal_id = hh["goal"]["goal_id"]
    hh_metric_id = hh["metrics"][0]["metric_id"]
    hh_act_id = hh["activities"][0]["activity_id"]
    base_phase_id = hh["goal"]["phases"][0]["phase_id"]

    # Log 2 sessions + 1 erroneous log then undo it -> verify HabitMonthRollup exact reversal.
    assert ana.post(
        "/api/log",
        json={"activity_id": hh_act_id, "category_id": ana_self, "minutes": 35, "idempotency_key": "t316-r1"},
    ).status_code == 200
    dual_backend_harness.clock.set_local("2026-11-18", "09:00", "UTC")
    assert ana.post(
        "/api/log",
        json={"activity_id": hh_act_id, "category_id": ana_self, "minutes": 35, "idempotency_key": "t316-r2"},
    ).status_code == 200
    mistake = ana.post(
        "/api/log",
        json={"activity_id": hh_act_id, "category_id": ana_self, "minutes": 90, "idempotency_key": "t316-err"},
    ).json()
    assert ana.post(f"/api/log/{mistake['entry']['entry_id']}/undo", json={}).status_code == 200

    exp_undo = ana.get("/api/me/export").json()
    run_hmr = next(r for r in exp_undo["habit_month_rollups"] if r["activity_id"] == hh_act_id)
    assert run_hmr["days"]["2026-11-18"]["logged_minutes"] == 35

    # Extend Base Build phase by 7 days & submit a guided checkpoint on Sunday Nov 22.
    ext = ana.post(
        f"/api/goals/{hh_goal_id}/phases/extend",
        json={"phase_id": base_phase_id, "extra_days": 7, "shift_target_date": True},
    )
    assert ext.status_code == 200 and ext.json()["goal"]["phases"][0]["end_date"] == "2026-12-20"

    dual_backend_harness.clock.set_local("2026-11-22", "08:00", "UTC")  # Sunday morning
    cp = ana.post(
        f"/api/goals/{hh_goal_id}/checkpoints",
        json={
            "idempotency_key": "t316-cp-w1",
            "measurements": [{"metric_id": hh_metric_id, "value": 5.5}],
            "reflection_note": "Base runs feeling smooth",
        },
    )
    assert cp.status_code == 200 and cp.json()["points_awarded"] == 15

    # Partner Eri checks /api/family: sees ONLY Shared 10K Training, zero Private Weight Reset.
    eri_fam = eri.get("/api/family")
    assert "Shared 10K Training" in eri_fam.text
    assert "Private Weight Reset" not in eri_fam.text
    assert "73.7" not in eri_fam.text

    # Trigger Sunday morning cron -> Eri receives Weekly Household Accountability Digest (household only!).
    cron_res = dual_backend_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200, cron_res.text
    digest_emails = [
        e for e in dual_backend_harness.fake_email.sent
        if "Weekly Household Digest" in str(e.get("subject", ""))
    ]
    assert len(digest_emails) >= 1
    digest_body = str(digest_emails[0].get("body", ""))
    assert "Shared 10K Training" in digest_body
    assert "5.5" in digest_body
    assert "Private Weight Reset" not in digest_body
    assert "73.7" not in digest_body

