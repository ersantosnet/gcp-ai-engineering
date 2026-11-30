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
"""Tier 4 longitudinal real-world multi-day lifecycle scenarios for Stride (11 scenarios)."""

from __future__ import annotations

import json
import re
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

    assert ana.get("/api/plan?period=today").status_code == 404
    assert ana.post("/api/plan/budget", json={}).status_code == 404
    me_init = ana.get("/api/me").json()
    assert me_init["user"]["weekly_capacity_hours"] == 15.0

    cats = ana.category_map()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]
    other_id = cats["Other"]["category_id"]

    deep = ana.post(
        "/api/activities",
        json={
            "title": "Deep work",
            "category_id": work_id,
            "kind": "duration",
            "daily_target": 180,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]
    gym = ana.post(
        "/api/activities",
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
        "/api/activities",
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
        assert "pace" not in mid_today
        assert mid_today["execution_reality"]["planned_actions"] >= 3
        assert mid_today["execution_reality"]["next_best_action"] is not None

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
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-09",
            "wins_note": "Strong deep work mornings",
            "misses_note": "Friday travel gap",
            "adjustment_note": "Keep weekly rhythm steady",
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
    assert sum(r["logged_minutes"] for r in exported["daily_rollups"]) == active_minutes
    for period in ("this_week", "last_7_days", "last_14_days", "last_30_days"):
        chk = ana.get(f"/api/checkins?period={period}")
        assert chk.status_code == 200, chk.text
        assert chk.json()["weekly_capacity"] is not None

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
    for route in ("/", "/manifest.webmanifest", "/sw.js", "/static/css/tokens.css", "/api/health"):
        resp = anon_client.get(route)
        assert resp.status_code == 200, f"PWA shell route {route} failed: {resp.status_code}"
        csp = resp.headers.get("content-security-policy", "")
        assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert anon_client.get("/unknown-shell.html").status_code == 404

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
        "/api/activities",
        json={"title": "Commute Reading", "category_id": self_id, "kind": "duration", "daily_target": 45},
    ).json()["activity"]
    no_sugar = auth_client.post(
        "/api/activities",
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
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]
    snacks = ana.post(
        "/api/activities",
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
                "/api/activities",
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
    rollup_window_sum = sum(
        r["logged_minutes"]
        for r in exported["daily_rollups"]
        if "2026-11-02" <= r["local_date"] <= "2026-12-01"
    )
    assert rollup_window_sum == window_sum
    assert ana.get("/api/checkins?period=last_30_days").status_code == 200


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
    assert "pace" not in today_tyo
    assert "execution_reality" in today_tyo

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
    chk_30 = dev_client.get("/api/checkins?period=last_30_days").json()
    assert len(chk_30["objective_execution"]) >= 2
    assert chk_30["weekly_capacity"]["total_committed_minutes"] > 0
    assert len(dev_client.get("/api/goals").json()["goals"]) >= 2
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
    fam_2 = dev_client.get("/api/family")
    assert "Lose 6 kg" not in fam_2.text
    hh_2 = fam_2.json()["household"]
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
        "/api/activities",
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
    assert "budget" not in bundle
    for collection_key in (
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
    ):
        assert len(bundle[collection_key]) >= 1, f"Expected non-empty {collection_key} in export"
    assert "checkpoints" in bundle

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


# ===========================================================================
# Stride v2 Multi-Week Objective Lifecycle Journeys (Scenarios 08..11)
# ===========================================================================


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_08_phased_half_marathon_ramp_taper_dip_and_extend_phase(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 10, 5, 9, 0, 0, tzinfo=UTC),  # Monday Oct 5
    )
    eri = harness.create_authenticated_actor(email="ana@example.com", name="Eri", timezone_name="UTC")

    # 1. Customize curated run_marathon blueprint (Base -> Build -> Peak -> Taper with Taper dip).
    cust_res = eri.post(
        "/api/blueprints/run_marathon/customize",
        json={
            "start_date": "2026-10-05",
            "target_weeks": 12,
            "availability_days_per_week": 4,
        },
    )
    assert cust_res.status_code == 200, cust_res.text
    draft = cust_res.json()["draft"]
    assert len(draft["phases"]) == 4
    phase_titles = [p["title"].lower() for p in draft["phases"]]
    assert any("base" in t for t in phase_titles)
    assert any("build" in t for t in phase_titles)
    assert any("peak" in t for t in phase_titles)
    assert any("taper" in t for t in phase_titles)

    # Verify Taper phase intentionally dips target load below Peak phase.
    peak_ph = draft["phases"][2]
    taper_ph = draft["phases"][3]
    peak_targets = [
        o["daily_target"] for o in peak_ph.get("habit_overrides", []) if o.get("daily_target") is not None
    ]
    taper_targets = [
        o["daily_target"] for o in taper_ph.get("habit_overrides", []) if o.get("daily_target") is not None
    ]
    if peak_targets and taper_targets:
        assert min(taper_targets) < max(peak_targets)

    # Commit the customized blueprint atomically via POST /api/goals/plan.
    commit_res = eri.post("/api/goals/plan", json=draft)
    assert commit_res.status_code == 200, commit_res.text
    committed = commit_res.json()
    goal = committed["goal"]
    goal_id = goal["goal_id"]
    phases = goal["phases"]
    assert len(phases) == 4
    base_ph, build_ph, peak_ph_saved, taper_ph_saved = phases

    run_act = committed["activities"][0]
    self_id = eri.category_map()["Self-improvement"]["category_id"]

    # 2. Execute Base phase sessions and verify active phase surfaces on /api/today.
    today_base = eri.get("/api/today").json()
    run_card_base = next(a for a in today_base["activities"] if a["activity_id"] == run_act["activity_id"])
    assert run_card_base["phase_id"] == base_ph["phase_id"]
    assert run_card_base["phase_title"] == base_ph["title"]

    assert eri.post(
        "/api/log",
        json={
            "activity_id": run_act["activity_id"],
            "category_id": self_id,
            "minutes": max(30, run_act["daily_target"]),
            "idempotency_key": "s8-base-r1",
        },
    ).status_code == 200

    # 3. Advance into Build phase (past Base end_date) -> Base is now completed & immutable!
    build_start_dt = date.fromisoformat(build_ph["start_date"])
    harness.clock.set_local(build_start_dt.isoformat(), "09:00", "UTC")
    today_build = eri.get("/api/today").json()
    run_card_build = next(a for a in today_build["activities"] if a["activity_id"] == run_act["activity_id"])
    assert run_card_build["phase_id"] == build_ph["phase_id"]

    # Extending completed Base phase must fail 422.
    assert (
        eri.post(
            f"/api/goals/{goal_id}/phases/extend",
            json={"phase_id": base_ph["phase_id"], "extra_days": 7},
        ).status_code
        == 422
    )

    # 4. 1-tap Extend Current Phase (Build +7 days) shifts Build end, Peak/Taper windows, and target_date.
    orig_build_end = date.fromisoformat(build_ph["end_date"])
    orig_peak_start = date.fromisoformat(peak_ph_saved["start_date"])
    orig_taper_start = date.fromisoformat(taper_ph_saved["start_date"])
    orig_target_date = date.fromisoformat(goal["target_date"])

    ext_res = eri.post(
        f"/api/goals/{goal_id}/phases/extend",
        json={"phase_id": build_ph["phase_id"], "extra_days": 7, "shift_target_date": True},
    )
    assert ext_res.status_code == 200, ext_res.text
    ext_goal = ext_res.json()["goal"]
    assert ext_goal["phases"][0]["end_date"] == base_ph["end_date"]  # Base untouched
    assert ext_goal["phases"][1]["end_date"] == (orig_build_end + timedelta(days=7)).isoformat()
    assert ext_goal["phases"][2]["start_date"] == (orig_peak_start + timedelta(days=7)).isoformat()
    assert ext_goal["phases"][3]["start_date"] == (orig_taper_start + timedelta(days=7)).isoformat()
    assert ext_goal["target_date"] == (orig_target_date + timedelta(days=7)).isoformat()

    # 5. Advance into shifted Taper phase -> re-authenticate past 30d session TTL and confirm Taper active.
    shifted_taper_start = ext_goal["phases"][3]["start_date"]
    harness.clock.set_local(shifted_taper_start, "09:00", "UTC")
    assert eri.oauth_login(email="ana@example.com", name="Eri").status_code in (302, 303, 307)
    today_taper_res = eri.get("/api/today")
    assert today_taper_res.status_code == 200, today_taper_res.text
    today_taper = today_taper_res.json()
    run_card_taper = next(a for a in today_taper["activities"] if a["activity_id"] == run_act["activity_id"])
    assert run_card_taper["phase_id"] == ext_goal["phases"][3]["phase_id"]
    assert "taper" in run_card_taper["phase_title"].lower()


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_09_private_weight_loss_on_track_excluded_from_family_and_sunday_digest(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 9, 9, 0, 0, tzinfo=UTC),  # Monday Nov 9
    )
    ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana", timezone_name="UTC")
    eri = harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    eri.post(
        "/api/me/settings",
        json={
            "timezone": "UTC",
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
            "weekly_accountability_digest": True,
        },
    )
    _set_channels(eri, ["web_push", "email"])
    eri.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/s9-eri", "keys": {"p256dh": "s9-p256", "auth": "s9-auth"}},
    )

    ana_self = ana.category_map()["Self-improvement"]["category_id"]

    # Private Weight Loss objective (visibility='private' MUST never leak anywhere).
    priv_wl = ana.post(
        "/api/goals/plan",
        json={
            "title": "Private Weight Loss",
            "why": "Joint health and stamina",
            "start_date": "2026-11-09",
            "target_date": "2027-02-01",
            "visibility": "private",
            "checkpoint_cadence": "weekly",
            "expected_lag_days": 7,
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
                    "title": "Morning Walk",
                    "category_id": ana_self,
                    "kind": "duration",
                    "daily_target": 30,
                    "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                }
            ],
        },
    ).json()
    wl_goal_id = priv_wl["goal"]["goal_id"]
    wl_metric_id = priv_wl["metrics"][0]["metric_id"]
    wl_act_id = priv_wl["activities"][0]["activity_id"]

    # Companion household objective so Sunday digest fires with genuine partner content.
    hh_plan = ana.post(
        "/api/goals/plan",
        json={
            "title": "Shared Evening Stretching",
            "why": "Wind down together",
            "start_date": "2026-11-09",
            "target_date": "2027-02-01",
            "visibility": "household",
            "share_measurements_with_household": False,
            "metrics": [
                {
                    "name": "Stretch Sessions",
                    "unit": "sessions",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 30.0,
                    "cadence": "weekly",
                }
            ],
        },
    ).json()
    assert hh_plan["goal"]["visibility"] == "household"

    # Execute 2 full weeks of Morning Walks + weekly weigh-ins (74.0 -> 72.8 -> 71.6 kg).
    for day_offset in range(14):
        d_str = (date(2026, 11, 9) + timedelta(days=day_offset)).isoformat()
        harness.clock.set_local(d_str, "08:30", "UTC")
        assert ana.post(
            "/api/log",
            json={
                "activity_id": wl_act_id,
                "category_id": ana_self,
                "minutes": 30,
                "idempotency_key": f"s9-walk-{d_str}",
            },
        ).status_code == 200
        if d_str == "2026-11-15":
            cp1 = ana.post(
                f"/api/goals/{wl_goal_id}/checkpoints",
                json={
                    "idempotency_key": "s9-cp-w1",
                    "measurements": [{"metric_id": wl_metric_id, "value": 72.8}],
                    "reflection_note": "Week 1 on track",
                },
            )
            assert cp1.status_code == 200, cp1.text
            assert cp1.json()["diagnostic"]["verdict"] == "working_on_track"
        elif d_str == "2026-11-22":
            # Verify live GET /api/goals/{id} shows working_on_track across the full 7-day Week 2 window before CP2 resets the window.
            pre_cp2_detail = ana.get(f"/api/goals/{wl_goal_id}").json()
            assert pre_cp2_detail["diagnostic"]["verdict"] == "working_on_track"
            cp2 = ana.post(
                f"/api/goals/{wl_goal_id}/checkpoints",
                json={
                    "idempotency_key": "s9-cp-w2",
                    "measurements": [{"metric_id": wl_metric_id, "value": 71.6}],
                    "reflection_note": "Week 2 steady drop",
                },
            )
            assert cp2.status_code == 200, cp2.text
            assert cp2.json()["diagnostic"]["verdict"] == "working_on_track"

    # Across the 14-day period view on /api/checkins, the private objective is working_on_track.
    ck14 = ana.get("/api/checkins?period=last_14_days").json()
    wl_row = next(r for r in ck14["objective_execution"] if r["goal_id"] == wl_goal_id)
    assert wl_row["verdict"] == "working_on_track"

    # Even if Ana opts into legacy share_measurements=True, private weight loss stays strictly hidden!
    assert ana.update_sharing(share_measurements=True, share_discipline_score=True).status_code == 200
    eri_fam = eri.get("/api/family")
    assert "Shared Evening Stretching" in eri_fam.text
    for secret in ("Private Weight Loss", "72.8", "71.6", "Body Weight"):
        assert secret not in eri_fam.text

    # Sunday Nov 22 morning cron -> Eri receives Weekly Household Accountability Digest (zero private data!).
    harness.clock.set_local("2026-11-22", "08:30", "UTC")
    cron_res = harness.trigger_cron("morning", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200, cron_res.text
    digest_emails = [
        e for e in harness.fake_email.sent
        if "Weekly Household Digest" in str(e.get("subject", ""))
    ]
    digest_pushes = [
        p for p in harness.fake_push.sent
        if "weekly_accountability_digest" in json.dumps(p, default=str)
    ]
    assert len(digest_emails) >= 1
    assert len(digest_pushes) >= 1
    combined_digest = (
        str(digest_emails[0].get("body", ""))
        + " "
        + json.dumps(digest_pushes[0], default=str)
    )
    assert "Shared Evening Stretching" in combined_digest
    for secret in ("Private Weight Loss", "72.8", "71.6", "Body Weight"):
        assert secret not in combined_digest


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_10_shared_spanish_b1_slippage_cheer_effective_dated_resize_and_7d_recovery(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC),  # Monday Nov 2 (Week 1)
    )
    ana = harness.create_authenticated_actor(email="ana@example.com", name="Ana", timezone_name="UTC")
    eri = harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    ana_uid = ana.user["user_id"]  # type: ignore[index]
    ana_self = ana.category_map()["Self-improvement"]["category_id"]

    plan = ana.post(
        "/api/goals/plan",
        json={
            "title": "Conversational Spanish B1",
            "why": "Speak fluently with family",
            "start_date": "2026-11-02",
            "target_date": "2026-11-30",
            "visibility": "household",
            "share_measurements_with_household": False,
            "checkpoint_cadence": "weekly",
            "metrics": [
                {
                    "name": "CEFR Level",
                    "unit": "level",
                    "measure_kind": "ordinal",
                    "ordinal_labels": ["A1", "A2", "B1"],
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 2.0,
                    "cadence": "every_two_weeks",
                }
            ],
            "habits": [
                {
                    "title": "Spanish Practice",
                    "category_id": ana_self,
                    "kind": "duration",
                    "daily_target": 30,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 5,
                    "minimum_version": "5-min flashcards",
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    spanish_act_id = plan["activities"][0]["activity_id"]

    # Week 1 (Nov 2 .. Nov 8): Ana slips — only 2 of 5 planned sessions completed (40% adherence).
    for d_str in ("2026-11-02", "2026-11-04"):
        harness.clock.set_local(d_str, "10:00", "UTC")
        assert ana.post(
            "/api/log",
            json={
                "activity_id": spanish_act_id,
                "category_id": ana_self,
                "minutes": 30,
                "idempotency_key": f"s10-w1-{d_str}",
            },
        ).status_code == 200

    harness.clock.set_local("2026-11-08", "18:00", "UTC")  # Sunday end of Week 1
    w1_checkins_before = ana.get("/api/checkins?period=this_week&week_start=2026-11-02").json()
    w1_row_before = next(r for r in w1_checkins_before["objective_execution"] if r["goal_id"] == goal_id)
    assert w1_row_before["planned_actions"] == 5
    assert w1_row_before["completed_actions"] == 2
    assert w1_row_before["verdict"] == "execution_gap"

    # Partner Eri sees slippage on shared household objective and sends a cheer.
    eri_fam = eri.get("/api/family").json()
    ana_card = next(m for m in eri_fam["members"] if m["user_id"] == ana_uid)
    assert ana_card["can_cheer"] is True
    assert any(o["goal_id"] == goal_id and o["verdict"] == "execution_gap" for o in ana_card["shared_objectives"])
    cheer_res = eri.post(
        "/api/family/cheers",
        json={"recipient_user_id": ana_uid, "cheer_code": "keep_going"},
    )
    assert cheer_res.status_code == 200, cheer_res.text

    # Week 2 Monday (Nov 9): Ana submits guided checkpoint resizing 5x -> 3x + entering 7-day recovery.
    harness.clock.set_local("2026-11-09", "09:00", "UTC")
    cp_res = ana.post(
        f"/api/goals/{goal_id}/checkpoints",
        json={
            "idempotency_key": "s10-cp-resize-recovery",
            "reflection_note": "5x was too steep during travel week",
            "obstacle_note": "Late meetings",
            "adjustments": [
                {
                    "action": "adjust_frequency",
                    "activity_id": spanish_act_id,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 3,
                },
                {
                    "action": "enter_7d_recovery",
                    "activity_id": spanish_act_id,
                },
            ],
        },
    )
    assert cp_res.status_code == 200, cp_res.text

    # Verify effective-dated frequency_history appended (zero retroactive mutation of Week 1!).
    exp_mid = ana.get("/api/me/export").json()
    act_mid = next(a for a in exp_mid["activities"] if a["activity_id"] == spanish_act_id)
    assert act_mid["frequency_target"] == 3
    assert act_mid["recovery_until_date"] == "2026-11-15"
    assert len(act_mid["frequency_history"]) >= 2
    assert act_mid["frequency_history"][0]["frequency_target"] == 5
    assert act_mid["frequency_history"][-1]["frequency_target"] == 3
    assert act_mid["frequency_history"][-1]["effective_date"] == "2026-11-09"

    # Re-query Week 1 (Nov 2): planned_actions MUST remain 5 (zero retroactive drift!).
    w1_checkins_after = ana.get("/api/checkins?period=this_week&week_start=2026-11-02").json()
    w1_row_after = next(r for r in w1_checkins_after["objective_execution"] if r["goal_id"] == goal_id)
    assert w1_row_after["planned_actions"] == 5
    assert w1_row_after["completed_actions"] == 2

    # Week 2 (Nov 9 .. Nov 15, inside 7-day recovery): 3 minimum rescues count as 1.0 weight -> 100% adherence!
    for d_str in ("2026-11-09", "2026-11-11", "2026-11-13"):
        harness.clock.set_local(d_str, "10:00", "UTC")
        assert ana.post(
            "/api/log",
            json={
                "activity_id": spanish_act_id,
                "category_id": ana_self,
                "minutes": 5,
                "outcome": "minimum",
                "idempotency_key": f"s10-w2-min-{d_str}",
            },
        ).status_code == 200

    harness.clock.set_local("2026-11-15", "18:00", "UTC")
    today_w2 = ana.get("/api/today").json()
    assert today_w2["execution_reality"]["recovery_active"] is True
    assert today_w2["execution_reality"]["planned_actions"] == 3
    assert today_w2["execution_reality"]["minimum_rescued_actions"] == 3
    assert today_w2["execution_reality"]["adherence_pct"] == 100.0

    # Week 3 (Nov 16 .. Nov 22, AFTER 7-day recovery expired): 3 minimum rescues revert to 0.5 weight -> 50% adherence!
    for d_str in ("2026-11-16", "2026-11-18", "2026-11-20"):
        harness.clock.set_local(d_str, "10:00", "UTC")
        assert ana.post(
            "/api/log",
            json={
                "activity_id": spanish_act_id,
                "category_id": ana_self,
                "minutes": 5,
                "outcome": "minimum",
                "idempotency_key": f"s10-w3-min-{d_str}",
            },
        ).status_code == 200

    harness.clock.set_local("2026-11-22", "18:00", "UTC")
    today_w3 = ana.get("/api/today").json()
    assert today_w3["execution_reality"]["recovery_active"] is False
    assert today_w3["execution_reality"]["planned_actions"] == 3
    assert today_w3["execution_reality"]["minimum_rescued_actions"] == 3
    assert today_w3["execution_reality"]["adherence_pct"] == 50.0


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_t4_scenario_11_career_cert_plan_adjustment_needed_after_two_checkpoints_and_lag_days(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 10, 5, 9, 0, 0, tzinfo=UTC),  # Monday Oct 5
    )
    eri = harness.create_authenticated_actor(email="ana@example.com", name="Eri", timezone_name="UTC")
    self_id = eri.category_map()["Self-improvement"]["category_id"]

    plan = eri.post(
        "/api/goals/plan",
        json={
            "title": "Cloud Architect Cert",
            "why": "Career switch into cloud architecture",
            "start_date": "2026-10-05",
            "target_date": "2027-01-10",
            "visibility": "private",
            "checkpoint_cadence": "weekly",
            "expected_lag_days": 14,
            "metrics": [
                {
                    "name": "Mock Exam Score",
                    "unit": "%",
                    "direction": "increase",
                    "baseline": 58.0,
                    "target": 85.0,
                    "cadence": "weekly",
                }
            ],
            "habits": [
                {
                    "title": "Architecture Study Block",
                    "category_id": self_id,
                    "kind": "duration",
                    "daily_target": 45,
                    "schedule_days": [0, 1, 2, 3, 4],
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    exam_metric_id = plan["metrics"][0]["metric_id"]
    study_act_id = plan["activities"][0]["activity_id"]

    # Week 1 (Oct 5 .. Oct 9): 5/5 weekday study blocks completed (100% adherence), flat 58% mock score.
    for offset in range(5):
        d_str = (date(2026, 10, 5) + timedelta(days=offset)).isoformat()
        harness.clock.set_local(d_str, "08:00", "UTC")
        assert eri.post(
            "/api/log",
            json={
                "activity_id": study_act_id,
                "category_id": self_id,
                "minutes": 45,
                "idempotency_key": f"s11-w1-{d_str}",
            },
        ).status_code == 200

    # Checkpoint 1 on Oct 11 (only 7 active days < expected_lag_days=14 & only 1 checkpoint) -> plateau_early!
    harness.clock.set_local("2026-10-11", "18:00", "UTC")
    cp1 = eri.post(
        f"/api/goals/{goal_id}/checkpoints",
        json={
            "idempotency_key": "s11-cp-1",
            "measurements": [{"metric_id": exam_metric_id, "value": 58.0, "note": "Mock 1 flat"}],
            "reflection_note": "Read docs all week, score stayed flat",
        },
    )
    assert cp1.status_code == 200, cp1.text
    assert cp1.json()["diagnostic"]["verdict"] == "plateau_early"

    # Week 2 (Oct 12 .. Oct 16): another 5/5 weekday study blocks (100% adherence).
    for offset in range(5):
        d_str = (date(2026, 10, 12) + timedelta(days=offset)).isoformat()
        harness.clock.set_local(d_str, "08:00", "UTC")
        assert eri.post(
            "/api/log",
            json={
                "activity_id": study_act_id,
                "category_id": self_id,
                "minutes": 45,
                "idempotency_key": f"s11-w2-{d_str}",
            },
        ).status_code == 200

    # Checkpoint 2 on Oct 19 (>= 14 active days & >= 2 checkpoints, high adherence, flat 58% score) -> plan_adjustment_needed!
    harness.clock.set_local("2026-10-19", "18:00", "UTC")
    cp2 = eri.post(
        f"/api/goals/{goal_id}/checkpoints",
        json={
            "idempotency_key": "s11-cp-2",
            "measurements": [{"metric_id": exam_metric_id, "value": 58.0, "note": "Mock 2 still flat"}],
            "reflection_note": "Passive reading isn't moving mock exam score",
            "obstacle_note": "Need timed practice labs instead of passive notes",
        },
    )
    assert cp2.status_code == 200, cp2.text
    assert cp2.json()["diagnostic"]["verdict"] == "plan_adjustment_needed"
    assert len(eri.get(f"/api/goals/{goal_id}/checkpoints").json()["checkpoints"]) == 2

    # Week 3 (Oct 20 .. Oct 22): 3/3 study blocks in the post-CP2 window still show plan_adjustment_needed until strategy changes.
    for d_str in ("2026-10-20", "2026-10-21", "2026-10-22"):
        harness.clock.set_local(d_str, "08:00", "UTC")
        assert eri.post(
            "/api/log",
            json={
                "activity_id": study_act_id,
                "category_id": self_id,
                "minutes": 45,
                "idempotency_key": f"s11-w3-{d_str}",
            },
        ).status_code == 200

    # Verify all 3 tones render distinct summaries with identical numeric tokens for plan_adjustment_needed.
    summaries: list[str] = []
    num_sigs: list[list[str]] = []
    for tone in ("supportive", "balanced", "direct"):
        assert eri.post("/api/me/settings", json={"tone": tone}).status_code == 200
        g_detail = eri.get(f"/api/goals/{goal_id}").json()
        assert g_detail["diagnostic"]["verdict"] == "plan_adjustment_needed"
        summary = g_detail["diagnostic"]["summary"]
        summaries.append(summary)
        num_sigs.append(re.findall(r"\d+", summary))
    assert num_sigs[0] == num_sigs[1] == num_sigs[2]
    assert len(set(summaries)) == 3


