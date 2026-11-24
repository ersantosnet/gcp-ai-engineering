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
"""Tier 4 longitudinal real-world multi-day lifecycle scenarios for Stride (7 scenarios)."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import pytest

from .conftest import VALID_CRON_OIDC_TOKEN, E2EHarness, NodeTestRunner, StrideE2EClient


def _set_channels(client: StrideE2EClient, channels: list[str]) -> None:
    res = client.post("/api/me/settings", json={"reminder_channels": channels})
    if res.status_code == 422 and "web_push" in channels:
        alt = ["push" if c == "web_push" else c for c in channels]
        res = client.post("/api/me/settings", json={"reminder_channels": alt})
    assert res.status_code == 200, res.text


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_01_bootstrap_admin_14_day_solo_discipline_and_records_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 9, 10, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="America/Sao_Paulo",
    )

    plan_init = ana.get("/api/plan?period=today").json()
    assert plan_init["budget"]["tracked_hours_per_day"] == 10.0
    assert sorted(a["percent"] for a in plan_init["budget"]["allocations"]) == [10.0, 20.0, 30.0, 40.0]

    cats = ana.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]
    other_id = cats["Other"]["category_id"]

    deep = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 180,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]
    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5],
            "quick_increments": [15, 30, 60],
        },
    ).json()["activity"]
    no_sugar = ana.post(
        "/api/plan/activities",
        json={
            "title": "No sugar",
            "category_id": self_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    goal = ana.post(
        "/api/goals",
        json={
            "title": "Strong & Lean",
            "why": "Sustain energy",
            "target_date": "2027-03-01",
            "linked_activity_ids": [gym["activity_id"], no_sugar["activity_id"]],
        },
    ).json()["goal"]
    weight_metric = ana.post(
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
    m_base = ana.post(f"/api/metrics/{weight_metric['metric_id']}/measurements", json={"value": 74.0}).json()
    assert m_base["progress_pct"] == 0

    cal_link = ana.get("/api/calendar/link?title=Deep+work&date=2026-11-09&start_hhmm=09:00&minutes=90")
    cal_ics = ana.get("/api/calendar/ics?title=Deep+work&date=2026-11-09&start_hhmm=09:00&minutes=90")
    assert cal_link.status_code == 200 and "calendar.google.com" in cal_link.json()["google_calendar_url"]
    assert cal_ics.status_code == 200 and "BEGIN:VCALENDAR" in cal_ics.text

    # Week 1: Days 1-4 (Mon Nov 9 .. Thu Nov 12)
    for offset in range(4):
        d_str = (date(2026, 11, 9) + timedelta(days=offset)).isoformat()
        harness.clock.set_local(d_str, "14:30", "America/Sao_Paulo")
        mid_today = ana.get("/api/today").json()
        assert mid_today["pace"]["elapsed_fraction"] == 0.5
        assert mid_today["pace"]["status"] == "behind"
        assert mid_today["pace"]["catch_up_step"] is not None

        ana.post(
            "/api/log",
            json={"activity_id": deep["activity_id"], "category_id": work_id, "minutes": 180, "idempotency_key": f"s1-dw-{d_str}"},
        )
        gym_mins = 300 if offset == 1 else 60
        gym_log = ana.post(
            "/api/log",
            json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": gym_mins, "idempotency_key": f"s1-gym-{d_str}"},
        ).json()
        if offset == 1:
            assert gym_log["points_awarded"] == 60
        ana.post(
            "/api/log",
            json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"s1-ns-{d_str}"},
        )
        if offset == 2:
            acc = ana.post(
                "/api/log",
                json={"category_id": other_id, "minutes": 30, "idempotency_key": "s1-accidental"},
            ).json()
            assert ana.post(f"/api/log/{acc['entry']['entry_id']}/undo", json={}).status_code == 200

    # Sunday Nov 15: backdate Friday (-2d -> 0 pts) & Saturday (-1d -> 60 pts), log Sunday, weekly review
    harness.clock.set_local("2026-11-15", "20:00", "America/Sao_Paulo")
    fri_late = ana.post(
        "/api/log",
        json={
            "activity_id": deep["activity_id"],
            "category_id": work_id,
            "minutes": 180,
            "local_date": "2026-11-13",
            "idempotency_key": "s1-fri-late2",
        },
    ).json()
    assert fri_late["logged_late"] is True and fri_late["points_awarded"] == 0

    sat_late = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 60,
            "local_date": "2026-11-14",
            "idempotency_key": "s1-sat-late1",
        },
    ).json()
    assert sat_late["logged_late"] is True and sat_late["points_awarded"] >= 60

    ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "s1-sun-ns"},
    )

    rev_res = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-09",
            "wins_note": "Strong deep work mornings",
            "misses_note": "Friday travel gap",
            "adjustment_note": "Raise Core work to 45%",
            "next_week_allocations": [
                {"category_id": work_id, "percent": 45.0},
                {"category_id": cats["Housekeeping"]["category_id"], "percent": 25.0},
                {"category_id": self_id, "percent": 20.0},
                {"category_id": other_id, "percent": 10.0},
            ],
        },
    )
    assert rev_res.status_code == 200, rev_res.text

    # Week 2: Network handoff + weekly cadence check-in + hard task + slip & recovery
    ana.rotate_network_ip()
    harness.clock.set_local("2026-11-16", "09:00", "America/Sao_Paulo")
    due_w2 = {d["metric_id"] for d in ana.get("/api/today").json()["due_measurements"]}
    assert weight_metric["metric_id"] in due_w2
    w2_meas = ana.post(f"/api/metrics/{weight_metric['metric_id']}/measurements", json={"value": 71.2}).json()
    assert w2_meas["progress_pct"] == 47
    assert ana.get("/api/today").json()["due_measurements"] == []

    hard = ana.post(
        "/api/tasks",
        json={
            "title": "Quarterly tax filing",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "due_date": "2026-11-16",
            "estimated_minutes": 45,
            "is_hard_task": True,
        },
    ).json()["task"]
    ana.post(
        f"/api/tasks/{hard['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )

    for offset in range(7):
        d_obj = date(2026, 11, 16) + timedelta(days=offset)
        d_str = d_obj.isoformat()
        harness.clock.set_local(d_str, "10:00", "America/Sao_Paulo")

        if d_str == "2026-11-17":
            ana.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "start"})
            harness.clock.advance_by(seconds=605)
            tf = ana.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "finish"}).json()
            assert tf["timer_completed"] is True
            tc = ana.post(
                f"/api/tasks/{hard['task_id']}/complete",
                json={"idempotency_key": "s1-hard-done"},
            ).json()
            assert (tf["points_awarded"] + tc["points_awarded"]) == 20
            assert tc["task"]["carry_over_count"] == 1

        if d_obj.weekday() < 5:
            ana.post(
                "/api/log",
                json={"activity_id": deep["activity_id"], "category_id": work_id, "minutes": 180, "idempotency_key": f"s1-w2-dw-{d_str}"},
            )
        if d_obj.weekday() < 6:
            ana.post(
                "/api/log",
                json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": f"s1-w2-gym-{d_str}"},
            )
        if d_str == "2026-11-19":
            slip_res = ana.post(
                "/api/log",
                json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "s1-w2-slip"},
            )
            assert slip_res.status_code == 200, slip_res.text
            assert slip_res.json()["entry"]["outcome"] == "slip"
            ns_mid = next(a for a in ana.get("/api/today").json()["activities"] if a["activity_id"] == no_sugar["activity_id"])
            assert ns_mid["today_outcome"] == "slip"
            assert ns_mid["is_met_today"] is False
            assert ns_mid["current_streak"] == 0
        else:
            kept_res = ana.post(
                "/api/log",
                json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"s1-w2-ns-{d_str}"},
            )
            assert kept_res.status_code == 200, kept_res.text

    final_today = ana.get("/api/today").json()
    ns_final = next(a for a in final_today["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_final["current_streak"] == 3

    exported = ana.get("/api/me/export").json()
    persisted_slips = [
        e
        for e in exported["time_entries"]
        if e.get("activity_id") == no_sugar["activity_id"]
        and e.get("local_date") == "2026-11-19"
        and e.get("outcome") == "slip"
        and e.get("undone_at") is None
    ]
    assert len(persisted_slips) == 1

    active_minutes = sum(
        (e.get("minutes") or 0) for e in exported["time_entries"] if e.get("undone_at") is None
    )
    for period in ("today", "this_week", "last_7_days", "this_month", "last_30_days"):
        pva = ana.get(f"/api/plan?period={period}").json()["plan_vs_actual"]
        assert pva["unlogged_minutes"] == max(0, pva["total_budget_minutes"] - pva["total_logged_minutes"])
    pva_30 = ana.get("/api/plan?period=last_30_days").json()["plan_vs_actual"]
    assert pva_30["total_logged_minutes"] == active_minutes

    me = ana.get("/api/me").json()
    assert me["total_points"] == me["score_events_total_check"]
    assert me["total_points"] == sum(ev["points"] for ev in exported["score_events"])
    assert me["level"] >= 2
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
    assert me["personal_records"]["best_day_points"] > 0
    assert sum(r["percent"] for r in me["postpone_reason_breakdown"]) == 100


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_02_household_two_partner_week_collaboration_and_privacy_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 16, 10, 0, 0, tzinfo=UTC),
    )

    stranger = harness.make_actor()
    assert stranger.oauth_login(email="stranger@example.com", name="Stranger").status_code == 403
    assert stranger.get("/api/auth/session").json()["authenticated"] is False

    ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana")
    ana.post("/api/family/households", json={"name": "Casa Santos"})
    ana.post("/api/family/invitations", json={"email": "eri@example.com", "role": "member"})

    outsider_admin = harness.create_authenticated_actor(email="admin@example.com", name="Outsider")
    assert outsider_admin.post(
        "/api/family/requests",
        json={
            "recipient_user_id": ana.user["user_id"],  # type: ignore[index]
            "title": "Cross-household",
            "estimated_minutes": 20,
            "suggested_date": "2026-11-16",
        },
    ).status_code == 403

    eri = harness.make_actor(scheme="https")
    eri_cb = eri.oauth_login(email="eri@example.com", name="Eri")
    assert eri_cb.status_code in (302, 303, 307)
    sc = eri_cb.headers.get("set-cookie", "")
    assert "__Host-stride_session=" in sc and "secure" in sc.lower() and "httponly" in sc.lower()

    fam_init = ana.get("/api/family").json()
    assert len(fam_init["members"]) == 2
    eri_uid = eri.user["user_id"]  # type: ignore[index]

    r_dec = ana.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Reorganize attic", "estimated_minutes": 90, "suggested_date": "2026-11-16"},
    ).json()["task_request"]
    r_cp = ana.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Wash car", "estimated_minutes": 45, "suggested_date": "2026-11-17"},
    ).json()["task_request"]
    r_acc = ana.post(
        "/api/family/requests",
        json={"recipient_user_id": eri_uid, "title": "Grocery run", "estimated_minutes": 40, "suggested_date": "2026-11-18"},
    ).json()["task_request"]

    assert ana.post(
        f"/api/family/requests/{r_acc['request_id']}/decide",
        json={"decision": "accept", "category_id": ana.category_map()["Housekeeping"]["category_id"]},
    ).status_code == 403

    eri.post(
        f"/api/family/requests/{r_dec['request_id']}/decide",
        json={"decision": "decline", "decline_reason": "underestimated_time"},
    )
    eri.post(
        f"/api/family/requests/{r_cp['request_id']}/decide",
        json={"decision": "counter_propose", "counter_proposed_date": "2026-11-21"},
    )
    spawned = eri.post(
        f"/api/family/requests/{r_acc['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri.category_map()["Housekeeping"]["category_id"],
            "planned_date": "2026-11-18",
        },
    ).json()["spawned_task"]

    eri_self = eri.category_map()["Self-improvement"]["category_id"]
    eri_log = eri.post(
        "/api/log",
        json={"category_id": eri_self, "minutes": 30, "idempotency_key": "s2-eri-log"},
    ).json()
    priv_task = eri.post(
        "/api/tasks",
        json={"title": "Anniversary Necklace", "category_id": eri_self, "planned_date": "2026-11-17"},
    ).json()["task"]
    eri.post(
        f"/api/tasks/{priv_task['task_id']}/postpone",
        json={"to_date": "2026-11-19", "reason_code": "distracted"},
    )
    g = eri.post(
        "/api/goals",
        json={"title": "Eri Health", "why": "Fit", "target_date": "2027-04-01"},
    ).json()["goal"]
    m = eri.post(
        f"/api/goals/{g['goal_id']}/metrics",
        json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 85.0, "target": 78.0, "cadence": "weekly"},
    ).json()["metric"]
    eri.post(f"/api/metrics/{m['metric_id']}/measurements", json={"value": 81.4})

    assert ana.post(f"/api/log/{eri_log['entry']['entry_id']}/undo", json={}).status_code == 404

    harness.clock.set_local("2026-11-18", "15:00", "UTC")
    eri.post(f"/api/tasks/{spawned['task_id']}/complete", json={"idempotency_key": "s2-groc-done"})

    fam_mid = ana.get("/api/family")
    assert "Anniversary Necklace" not in fam_mid.text
    assert "81.4" not in fam_mid.text
    eri_card = next(c for c in fam_mid.json()["members"] if c["user_id"] == eri_uid)
    for pkey in ("measurements", "task_titles", "time_entries", "discipline_score", "postpone_reasons"):
        assert pkey not in eri_card

    harness.clock.set_local("2026-11-23", "11:00", "UTC")
    eri.update_sharing(share_discipline_score=True)
    eri_card_day8 = next(
        c for c in ana.get("/api/family").json()["members"] if c["user_id"] == eri_uid
    )
    assert "discipline_score" in eri_card_day8
    assert "task_titles" not in eri_card_day8 and "measurements" not in eri_card_day8


def test_t4_scenario_03_commuter_pwa_shell_offline_outbox_and_background_timer_journey(
    e2e_harness: E2EHarness,
    anon_client: StrideE2EClient,
    auth_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    for route in ("/", "/prototype.html", "/manifest.webmanifest", "/sw.js", "/static/css/tokens.css"):
        resp = anon_client.get(route)
        assert resp.status_code == 200, f"PWA shell route {route} failed: {resp.status_code}"
        csp = resp.headers.get("content-security-policy", "")
        assert "unsafe-inline" not in csp and "unsafe-eval" not in csp

    manifest = json.loads(anon_client.get("/manifest.webmanifest").text)
    assert manifest.get("short_name") == "Stride"
    assert "Stride" in str(manifest.get("name", ""))
    assert manifest["display"] == "standalone"
    node_test_runner.run_all()

    tz_res = auth_client.post("/api/me/settings", json={"timezone": "UTC"})
    assert tz_res.status_code == 200, tz_res.text
    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 8, 0, 0, tzinfo=UTC))
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    hard = auth_client.post(
        "/api/tasks",
        json={"title": "Subway strategy draft", "category_id": work_id, "planned_date": "2026-11-16", "is_hard_task": True},
    ).json()["task"]
    auth_client.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "start"})

    e2e_harness.clock.set_utc(datetime(2026, 11, 16, 8, 14, 0, tzinfo=UTC))
    fin = auth_client.post(f"/api/tasks/{hard['task_id']}/hard-timer", json={"action": "finish"}).json()
    assert abs(fin["elapsed_seconds"] - 840.0) < 1.0
    assert fin["timer_completed"] is True

    reading = auth_client.post(
        "/api/plan/activities",
        json={"title": "Commute Reading", "category_id": self_id, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/plan/activities",
        json={"title": "No pastry", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    e2e_harness.clock.set_utc(datetime(2026, 11, 17, 18, 0, 0, tzinfo=UTC))
    offline_queue = [
        {
            "activity_id": reading["activity_id"],
            "category_id": self_id,
            "minutes": 20,
            "local_date": "2026-11-16",
            "idempotency_key": "subway-q-1",
            "source": "offline_replay",
        },
        {
            "activity_id": reading["activity_id"],
            "category_id": self_id,
            "minutes": 25,
            "local_date": "2026-11-17",
            "idempotency_key": "subway-q-2",
            "source": "offline_replay",
        },
        {
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "local_date": "2026-11-17",
            "idempotency_key": "subway-q-3",
            "source": "offline_replay",
        },
    ]

    for item in offline_queue:
        r1 = auth_client.post("/api/log", json=item)
        assert r1.status_code == 200 and r1.json()["deduplicated"] is False
    for item in offline_queue:
        r2 = auth_client.post("/api/log", json=item)
        assert r2.status_code == 200 and r2.json()["deduplicated"] is True

    exported = auth_client.get("/api/me/export").json()
    replayed = [e for e in exported["time_entries"] if e.get("source") == "offline_replay"]
    assert len(replayed) == 3


def test_t4_scenario_04_31_day_goal_transformation_all_cadences_and_30d_consistency(
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name="sqlite",
        initial_utc=datetime(2026, 11, 1, 15, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana", timezone_name="UTC")
    self_id = ana.category_map()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]
    snacks = ana.post(
        "/api/plan/activities",
        json={
            "title": "No late snacks",
            "category_id": self_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    goal_a = ana.post(
        "/api/goals",
        json={
            "title": "Body Recomp",
            "why": "Health",
            "target_date": "2027-03-01",
            "linked_activity_ids": [gym["activity_id"], snacks["activity_id"]],
        },
    ).json()["goal"]
    m_weight = ana.post(
        f"/api/goals/{goal_a['goal_id']}/metrics",
        json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 74.0, "target": 68.0, "cadence": "weekly"},
    ).json()["metric"]
    m_protein = ana.post(
        f"/api/goals/{goal_a['goal_id']}/metrics",
        json={"name": "Protein Days", "unit": "days", "direction": "increase", "baseline": 0.0, "target": 30.0, "cadence": "daily"},
    ).json()["metric"]

    goal_b = ana.post(
        "/api/goals",
        json={"title": "Running Base", "why": "10K", "target_date": "2027-04-01", "linked_activity_ids": [gym["activity_id"]]},
    ).json()["goal"]
    m_5k = ana.post(
        f"/api/goals/{goal_b['goal_id']}/metrics",
        json={"name": "5K Time", "unit": "min", "direction": "decrease", "baseline": 28.0, "target": 24.0, "cadence": "every_two_weeks"},
    ).json()["metric"]
    m_miles = ana.post(
        f"/api/goals/{goal_b['goal_id']}/metrics",
        json={"name": "Monthly Km", "unit": "km", "direction": "increase", "baseline": 40.0, "target": 120.0, "cadence": "monthly"},
    ).json()["metric"]

    ana.post(f"/api/metrics/{m_weight['metric_id']}/measurements", json={"value": 74.0})
    ana.post(f"/api/metrics/{m_protein['metric_id']}/measurements", json={"value": 1.0})
    ana.post(f"/api/metrics/{m_5k['metric_id']}/measurements", json={"value": 28.0})
    ana.post(f"/api/metrics/{m_miles['metric_id']}/measurements", json={"value": 40.0})

    tempo_id: str | None = None
    for day_offset in range(31):
        if day_offset in (10, 20):
            ana.rotate_network_ip()
        cur = date(2026, 11, 1) + timedelta(days=day_offset)
        cur_str = cur.isoformat()
        harness.clock.set_local(cur_str, "15:00", "UTC")

        if cur_str == "2026-11-02":
            due = {d["metric_id"] for d in ana.get("/api/today").json()["due_measurements"]}
            assert m_protein["metric_id"] in due and m_weight["metric_id"] not in due
        elif cur_str == "2026-11-08":
            due = {d["metric_id"] for d in ana.get("/api/today").json()["due_measurements"]}
            assert m_weight["metric_id"] in due and m_5k["metric_id"] not in due
        elif cur_str == "2026-11-15":
            due = {d["metric_id"] for d in ana.get("/api/today").json()["due_measurements"]}
            assert m_5k["metric_id"] in due and m_miles["metric_id"] not in due
            mid_w = ana.post(f"/api/metrics/{m_weight['metric_id']}/measurements", json={"value": 71.2}).json()
            assert mid_w["progress_pct"] == 47
        elif cur_str == "2026-11-27":
            tempo = ana.post(
                "/api/plan/activities",
                json={"title": "Tempo Run", "category_id": self_id, "kind": "duration", "daily_target": 30},
            ).json()["activity"]
            tempo_id = tempo["activity_id"]
        elif cur_str == "2026-12-01":
            due = {d["metric_id"] for d in ana.get("/api/today").json()["due_measurements"]}
            assert m_miles["metric_id"] in due
            fin_w = ana.post(f"/api/metrics/{m_weight['metric_id']}/measurements", json={"value": 68.0}).json()
            assert fin_w["progress_pct"] == 100

        if cur.weekday() < 5:
            ana.post(
                "/api/log",
                json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": f"s4-g-{cur_str}"},
            )
        if tempo_id is not None:
            ana.post(
                "/api/log",
                json={"activity_id": tempo_id, "category_id": self_id, "minutes": 30, "idempotency_key": f"s4-t-{cur_str}"},
            )

    me_dec1 = ana.get("/api/me").json()
    c7_by_id = {c["activity_id"]: c for c in me_dec1["consistency_7d"]}
    c30_by_id = {c["activity_id"]: c for c in me_dec1["consistency_30d"]}
    assert c7_by_id[gym["activity_id"]]["days_due"] == 5
    assert c7_by_id[gym["activity_id"]]["pct"] == 100
    assert tempo_id is not None
    assert c7_by_id[tempo_id]["days_due"] <= 5
    assert c30_by_id[tempo_id]["days_due"] <= 5

    exported = ana.get("/api/me/export").json()
    window_sum = sum(
        (e.get("minutes") or 0)
        for e in exported["time_entries"]
        if e.get("undone_at") is None and "2026-11-02" <= e["local_date"] <= "2026-12-01"
    )
    pva_30 = ana.get("/api/plan?period=last_30_days").json()["plan_vs_actual"]
    assert pva_30["total_logged_minutes"] == window_sum


def test_t4_scenario_05_global_traveler_timezone_migration_and_oidc_cron_journey(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    auth_client.post(
        "/api/me/settings",
        json={"timezone": "America/Los_Angeles", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
    )
    _set_channels(auth_client, ["web_push", "email"])
    auth_client.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/traveler-la", "keys": {"p256dh": "p256-la", "auth": "auth-la"}},
    )

    assert e2e_harness.trigger_cron("morning", bearer_token=None).status_code == 401
    assert e2e_harness.trigger_cron("morning", bearer_token="forged-jwt").status_code == 401

    # 2026-11-16 23:00 LA == 2026-11-17T07:00:00Z -> quiet hours suppressed
    e2e_harness.clock.set_local("2026-11-16", "23:00", "America/Los_Angeles")
    sup_la = e2e_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert sup_la["suppressed_quiet_hours_count"] == 1 and sup_la["dispatched_count"] == 0

    e2e_harness.clock.set_local("2026-11-16", "23:30", "America/Los_Angeles")
    self_id = auth_client.category_map()["Self-improvement"]["category_id"]
    la_log = auth_client.post(
        "/api/log",
        json={"category_id": self_id, "minutes": 30, "idempotency_key": "travel-la-2330"},
    ).json()
    assert la_log["entry"]["local_date"] == "2026-11-16"

    # 2026-11-17 08:00 LA -> delivered
    e2e_harness.clock.set_local("2026-11-17", "08:00", "America/Los_Angeles")
    deliv_la = e2e_harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert deliv_la["dispatched_count"] >= 1
    assert len(e2e_harness.fake_push.sent) == 1 and len(e2e_harness.fake_email.sent) == 1

    # Fly to Tokyo (UTC+9): 2026-11-18T14:30:00Z == 2026-11-18 23:30 JST
    auth_client.post("/api/me/settings", json={"timezone": "Asia/Tokyo"})
    e2e_harness.fake_push.sent.clear()
    e2e_harness.fake_email.sent.clear()
    e2e_harness.clock.set_utc(datetime(2026, 11, 18, 14, 30, 0, tzinfo=UTC))

    today_tyo = auth_client.get("/api/today").json()
    assert today_tyo["local_date"] == "2026-11-18"
    assert today_tyo["local_time"] == "23:30"
    assert today_tyo["pace"]["elapsed_fraction"] == 1.0

    sup_tyo = e2e_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN).json()
    assert sup_tyo["suppressed_quiet_hours_count"] == 1 and sup_tyo["dispatched_count"] == 0
    assert len(e2e_harness.fake_push.sent) == 0

    exported = auth_client.get("/api/me/export").json()
    la_rollups = [r for r in exported["daily_rollups"] if r["local_date"] == "2026-11-16"]
    assert sum(r["logged_minutes"] for r in la_rollups) == 30


def test_t4_scenario_06_dev_seed_14_day_household_and_persona_switching_journey(
    make_harness: Callable[..., E2EHarness],
) -> None:
    prod_harness = make_harness(app_env="production", local_dev_auth=False)
    prod_client = prod_harness.make_actor()
    prod_sess = prod_client.get("/api/auth/session").json()
    assert prod_sess["local_dev_auth"] is False
    assert prod_sess["personas"] == []
    assert prod_client.post("/api/auth/dev-login", json={"user_id": "user_ana"}, include_csrf=False).status_code in (403, 404)

    disabled_dev = make_harness(app_env="development", local_dev_auth=False)
    dis_client = disabled_dev.make_actor()
    assert dis_client.post("/api/auth/dev-login", json={"user_id": "user_ana"}, include_csrf=False).status_code in (403, 404)

    dev_harness = make_harness(app_env="development", local_dev_auth=True)
    dev_client = dev_harness.make_actor()
    dev_sess = dev_client.get("/api/auth/session").json()
    assert dev_sess["local_dev_auth"] is True
    personas = dev_sess["personas"]
    assert len(personas) >= 2

    p1_login = dev_client.dev_login(personas[0]["user_id"])
    assert p1_login.status_code == 200
    assert dev_client.get("/api/today").status_code == 200
    assert dev_client.get("/api/plan?period=last_30_days").json()["plan_vs_actual"]["total_logged_minutes"] > 0
    assert len(dev_client.get("/api/goals").json()["goals"]) >= 1
    hh_1 = dev_client.get("/api/family").json()["household"]
    assert hh_1 is not None

    old_cookies = dict(dev_client.http.cookies)
    assert dev_client.logout().status_code == 200
    stale = dev_harness.make_actor()
    for k, v in old_cookies.items():
        stale.http.cookies.set(k, v)
    assert stale.get("/api/today").status_code == 401

    p2_login = dev_client.dev_login(personas[1]["user_id"])
    assert p2_login.status_code == 200
    hh_2 = dev_client.get("/api/family").json()["household"]
    assert hh_2["household_id"] == hh_1["household_id"]


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_07_data_portability_export_and_full_account_erasure_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 16, 9, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana", timezone_name="UTC")
    eri = harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    eri.post("/api/me/settings", json={"timezone": "UTC", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"})
    _set_channels(ana, ["web_push"])
    _set_channels(eri, ["web_push"])

    ana.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/s7-ana", "keys": {"p256dh": "a-p256", "auth": "a-auth"}},
    )
    eri.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/s7-eri", "keys": {"p256dh": "e-p256", "auth": "e-auth"}},
    )

    ana_cat = ana.category_map()["Core work"]["category_id"]
    ana.post("/api/log", json={"category_id": ana_cat, "minutes": 60, "idempotency_key": "s7-ana-log"})

    eri_cat = eri.category_map()["Self-improvement"]["category_id"]
    eri_act = eri.post(
        "/api/plan/activities",
        json={"title": "Eri Cycling", "category_id": eri_cat, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    eri.post(
        "/api/log",
        json={"activity_id": eri_act["activity_id"], "category_id": eri_cat, "minutes": 45, "idempotency_key": "s7-eri-l1"},
    )
    undo_target = eri.post(
        "/api/log",
        json={"activity_id": eri_act["activity_id"], "category_id": eri_cat, "minutes": 15, "idempotency_key": "s7-eri-l2"},
    ).json()
    eri.post(f"/api/log/{undo_target['entry']['entry_id']}/undo", json={})

    for idx, code in enumerate(("real_emergency", "distracted", "low_energy")):
        t = eri.post(
            "/api/tasks",
            json={"title": f"Eri Task {idx}", "category_id": eri_cat, "planned_date": "2026-11-16"},
        ).json()["task"]
        eri.post(f"/api/tasks/{t['task_id']}/postpone", json={"to_date": "2026-11-18", "reason_code": code})

    eri_me = eri.get("/api/me").json()
    assert sum(r["percent"] for r in eri_me["postpone_reason_breakdown"]) == 100

    g = eri.post(
        "/api/goals",
        json={"title": "Cycling FTP", "why": "Climb faster", "target_date": "2027-05-01"},
    ).json()["goal"]
    m = eri.post(
        f"/api/goals/{g['goal_id']}/metrics",
        json={"name": "FTP", "unit": "W", "direction": "increase", "baseline": 220.0, "target": 260.0, "cadence": "monthly"},
    ).json()["metric"]
    eri.post(f"/api/metrics/{m['metric_id']}/measurements", json={"value": 235.0})

    bundle = eri.get("/api/me/export").json()
    for collection_key in (
        "categories",
        "activities",
        "tasks",
        "time_entries",
        "daily_rollups",
        "score_events",
        "goals",
        "metrics",
        "measurements",
    ):
        assert len(bundle[collection_key]) >= 1, f"Expected non-empty {collection_key} in export"

    del_res = eri.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_res.status_code == 200 and del_res.json()["status"] == "deleted"

    assert eri.get("/api/today").status_code == 401
    assert eri.get("/api/me/export").status_code == 401

    harness.fake_push.sent.clear()
    harness.clock.set_local("2026-11-20", "08:30", "UTC")
    cron_res = harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200
    sent_endpoints = [p["endpoint"] for p in harness.fake_push.sent]
    assert "https://push.example.com/s7-eri" not in sent_endpoints
    assert "https://push.example.com/s7-ana" in sent_endpoints

    assert ana.get("/api/today").status_code == 200
    assert ana.get("/api/family").status_code == 200
    assert len(ana.get("/api/me/export").json()["time_entries"]) == 1
