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
"""M2 tests for trailing 7d/30d consistency, streaks+freeze, 0-100 discipline score, ScoreEvent caps/bonuses/PRs, and /api/me."""

from __future__ import annotations

import gc
import time
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import ID_RE, Activity, Household, Membership, TaskRequest, TimeEntry
from stride.security import CSRF_HEADER_NAME
from stride.services.consistency_service import (
    compute_activity_consistency,
    compute_activity_streak,
    compute_discipline_score,
)
from stride.services.scoring_service import (
    CHECKPOINT_COMPLETE_POINTS,
    award_checkpoint_completion_points,
    compute_level,
    compute_personal_records,
)
from stride.storage.base import StrideRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m2-me-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m2-me-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _MeActor:
    def __init__(
        self,
        app: Any,
        *,
        user_id: str = "user_ana",
        email: str = "ana@example.com",
        name: str = "Ana",
        timezone_name: str = "UTC",
        base_url: str = "http://testserver",
    ) -> None:
        self.client = TestClient(app, base_url=base_url)
        resp = self.client.post(
            "/api/auth/dev-login",
            json={
                "user_id": user_id,
                "email": email,
                "name": name,
                "timezone": timezone_name,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        self.user_id: str = data["user"]["user_id"]
        self.csrf_token: str = data["csrf_token"]

    def get(self, path: str) -> Any:
        return self.client.get(path)

    def post(self, path: str, json: dict[str, Any] | None = None) -> Any:
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers={CSRF_HEADER_NAME: self.csrf_token},
        )

    def cats(self) -> dict[str, dict[str, Any]]:
        res = self.get("/api/me")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"]}


def test_trailing_7d_and_30d_consistency_young_activity_excludes_pre_creation() -> None:
    act = Activity(
        activity_id="act_piano",
        user_id="user_ana",
        category_id="cat_self",
        title="Piano",
        kind="duration",
        daily_target=60,
        schedule_days=[0, 1, 2, 3, 4, 5, 6],
        created_local_date="2026-11-20",
    )
    entries = [
        TimeEntry(
            user_id="user_ana",
            activity_id="act_piano",
            category_id="cat_self",
            minutes=60,
            local_date="2026-11-20",
            idempotency_key="p-1",
        ),
        TimeEntry(
            user_id="user_ana",
            activity_id="act_piano",
            category_id="cat_self",
            minutes=60,
            local_date="2026-11-21",
            idempotency_key="p-2",
        ),
    ]
    c7 = compute_activity_consistency(act, entries, "2026-11-22", window_days=7)
    c30 = compute_activity_consistency(act, entries, "2026-11-22", window_days=30)

    for item in (c7, c30):
        assert item["days_due"] == 3
        assert item["days_met"] == 2
        assert item["pct"] == 67
        assert item["logged_hours"] == 2.0
        assert item["target_hours"] == 3.0

    # 2026-11-16..2026-11-22 (Mon..Sun): Mon-Thu not_due, Fri-Sat met, Sun pending
    statuses = [d["status"] for d in c7["week_strip"]]
    assert statuses == ["not_due", "not_due", "not_due", "not_due", "met", "met", "pending"]


def test_weekday_only_schedule_and_zero_due_days_division_safety() -> None:
    deep = Activity(
        activity_id="act_deep",
        user_id="user_ana",
        category_id="cat_work",
        title="Deep Work",
        kind="duration",
        daily_target=90,
        schedule_days=[0, 1, 2, 3, 4],
        created_local_date="2026-11-16",
    )
    entries = [
        TimeEntry(
            user_id="user_ana",
            activity_id="act_deep",
            category_id="cat_work",
            minutes=90,
            local_date=f"2026-11-{16 + idx}",
            idempotency_key=f"dw-{idx}",
        )
        for idx in range(5)
    ]
    c7 = compute_activity_consistency(deep, entries, "2026-11-22", window_days=7)
    assert c7["days_due"] == 5
    assert c7["days_met"] == 5
    assert c7["pct"] == 100

    sat_new = Activity(
        activity_id="act_sat",
        user_id="user_ana",
        category_id="cat_work",
        title="New Weekday Habit",
        kind="duration",
        daily_target=30,
        schedule_days=[0, 1, 2, 3, 4],
        created_local_date="2026-11-21",
    )
    c7_zero = compute_activity_consistency(sat_new, [], "2026-11-22", window_days=7)
    assert c7_zero["days_due"] == 0
    assert c7_zero["days_met"] == 0
    assert c7_zero["pct"] == 0


def test_timezone_day_boundary_consistency_america_sao_paulo(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T02:30:00Z")  # 2026-11-21 23:30 America/Sao_Paulo
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app, timezone_name="America/Sao_Paulo")
    self_id = ana.cats()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    assert gym["created_local_date"] == "2026-11-21"

    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "sp-d1"},
    ).status_code == 200

    clock.set_utc("2026-11-22T12:00:00Z")  # 2026-11-22 09:00 America/Sao_Paulo
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "sp-d2"},
    ).status_code == 200

    today = ana.get("/api/today").json()
    card = today["activities"][0]
    assert card["consistency_7d"]["days_due"] == 2
    assert card["consistency_7d"]["days_met"] == 2
    assert card["consistency_7d"]["pct"] == 100
    assert card["current_streak"] == 2


def test_streaks_2min_minimum_freeze_bridge_exhaustion_and_avoid_slip_reset() -> None:
    run_act = Activity(
        activity_id="act_run",
        user_id="user_ana",
        category_id="cat_self",
        title="Run",
        kind="duration",
        daily_target=60,
        created_local_date="2026-11-16",
    )
    entries_min_and_freeze = [
        TimeEntry(user_id="user_ana", activity_id="act_run", category_id="cat_self", minutes=60, local_date="2026-11-16", idempotency_key="r1"),
        TimeEntry(user_id="user_ana", activity_id="act_run", category_id="cat_self", minutes=2, outcome="minimum", local_date="2026-11-17", idempotency_key="r2"),
        # 2026-11-18 missed -> bridged by 1 freeze without incrementing
        TimeEntry(user_id="user_ana", activity_id="act_run", category_id="cat_self", minutes=60, local_date="2026-11-19", idempotency_key="r4"),
    ]
    s_bridged = compute_activity_streak(run_act, entries_min_and_freeze, "2026-11-19", streak_freezes_available=1)
    assert s_bridged["current_streak"] == 3
    assert s_bridged["freezes_used"] == 1

    # Two missed days (Nov 20 & Nov 21) exhaust freeze -> Nov 22 resets current_streak to 1 while longest_streak remains 3
    entries_exhausted = [
        *entries_min_and_freeze,
        TimeEntry(user_id="user_ana", activity_id="act_run", category_id="cat_self", minutes=60, local_date="2026-11-22", idempotency_key="r7"),
    ]
    s_exhausted = compute_activity_streak(run_act, entries_exhausted, "2026-11-22", streak_freezes_available=1)
    assert s_exhausted["current_streak"] == 1
    assert s_exhausted["longest_streak"] == 3

    # Avoid activity: explicit `slip` overrides same-day `kept` and is NEVER bridged by a streak freeze!
    no_sugar = Activity(
        activity_id="act_ns",
        user_id="user_ana",
        category_id="cat_self",
        title="No sugar",
        kind="avoid",
        daily_target=1,
        created_local_date="2026-11-16",
    )
    ns_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-16", idempotency_key="n1"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-17", idempotency_key="n2"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-18", idempotency_key="n3"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-19", idempotency_key="n4k"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="slip", local_date="2026-11-19", idempotency_key="n4s"),
    ]
    s_on_slip = compute_activity_streak(no_sugar, ns_entries, "2026-11-19", streak_freezes_available=3)
    assert s_on_slip["current_streak"] == 0

    ns_recovery = [
        *ns_entries,
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-20", idempotency_key="n5"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-21", idempotency_key="n6"),
        TimeEntry(user_id="user_ana", activity_id="act_ns", category_id="cat_self", outcome="kept", local_date="2026-11-22", idempotency_key="n7"),
    ]
    s_recovered = compute_activity_streak(no_sugar, ns_recovery, "2026-11-22", streak_freezes_available=3)
    assert s_recovered["current_streak"] == 3


def test_weighted_discipline_score_hand_computed_fixtures_and_half_up_rounding() -> None:
    empty_score, empty_disp = compute_discipline_score([], [], "2026-11-22")
    assert empty_score == 0
    assert empty_disp.total_weight == 0

    # Fixture 1: Gym (60m, 5/7) + Reading (count -> 15m weight, 4/5) + No sugar (avoid -> 15m weight, 6/7) => 47400/630 = 75
    gym = Activity(activity_id="a_gym", user_id="u", category_id="c", title="Gym", kind="duration", daily_target=60, created_local_date="2026-11-16")
    reading = Activity(activity_id="a_read", user_id="u", category_id="c", title="Reading", kind="count", daily_target=20, schedule_days=[0, 1, 2, 3, 4], created_local_date="2026-11-16")
    no_sugar = Activity(activity_id="a_ns", user_id="u", category_id="c", title="No sugar", kind="avoid", daily_target=1, created_local_date="2026-11-16")

    entries_f1: list[TimeEntry] = []
    for idx in range(5):
        entries_f1.append(TimeEntry(user_id="u", activity_id="a_gym", category_id="c", minutes=60, local_date=f"2026-11-{16 + idx}", idempotency_key=f"g{idx}"))
    for idx in range(4):
        entries_f1.append(TimeEntry(user_id="u", activity_id="a_read", category_id="c", count_value=20, local_date=f"2026-11-{16 + idx}", idempotency_key=f"r{idx}"))
    for idx in range(6):
        entries_f1.append(TimeEntry(user_id="u", activity_id="a_ns", category_id="c", outcome="kept", local_date=f"2026-11-{16 + idx}", idempotency_key=f"n{idx}"))

    score_1, disp_1 = compute_discipline_score([gym, reading, no_sugar], entries_f1, "2026-11-22")
    assert score_1 == 75
    assert disp_1.total_weight == 90

    # Fixture 2: Exact rational half-up rounding 93.75 -> 94 (Gym 45m 4/4 + No sugar 15m 3/4)
    gym_45 = Activity(activity_id="a_g45", user_id="u", category_id="c", title="Gym", kind="duration", daily_target=45, created_local_date="2026-11-19")
    ns_4 = Activity(activity_id="a_ns4", user_id="u", category_id="c", title="No sugar", kind="avoid", daily_target=1, created_local_date="2026-11-19")
    entries_f2 = [
        *(
            TimeEntry(user_id="u", activity_id="a_g45", category_id="c", minutes=45, local_date=f"2026-11-{19 + i}", idempotency_key=f"g45-{i}")
            for i in range(4)
        ),
        *(
            TimeEntry(user_id="u", activity_id="a_ns4", category_id="c", outcome="kept", local_date=f"2026-11-{19 + i}", idempotency_key=f"ns4-{i}")
            for i in range(3)
        ),
        TimeEntry(user_id="u", activity_id="a_ns4", category_id="c", outcome="slip", local_date="2026-11-22", idempotency_key="ns4-slip"),
    ]
    score_2, disp_2 = compute_discipline_score([gym_45, ns_4], entries_f2, "2026-11-22")
    assert score_2 == 94
    assert disp_2.total_weight == 60


def test_daily_activity_point_cap_300_min_on_60_min_target_and_overcap_undo(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    ana.post(
        "/api/activities",
        json={"title": "Unlogged Anchor", "category_id": self_id, "kind": "duration", "daily_target": 30},
    )

    r1 = ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 40, "idempotency_key": "c1"}).json()
    r2 = ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 260, "idempotency_key": "c2"}).json()
    r3 = ana.post("/api/log", json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "c3"}).json()

    assert r1["points_awarded"] == 40
    assert r2["points_awarded"] == 20
    assert r3["points_awarded"] == 0
    gym_card = next(
        a
        for a in ana.get("/api/today").json()["activities"]
        if a["activity_id"] == gym["activity_id"]
    )
    assert gym_card["logged_today_minutes"] == 330
    assert ana.get("/api/me").json()["total_points"] == 60

    # Undoing the 40m entry still leaves 290m >= 60m -> keeps 60 pts!
    u1 = ana.post(f"/api/log/{r1['entry']['entry_id']}/undo").json()
    assert u1["points_reversed"] == 0
    assert u1["total_points"] == 60

    # Undoing remaining two entries restores 0 pts
    ana.post(f"/api/log/{r2['entry']['entry_id']}/undo")
    ana.post(f"/api/log/{r3['entry']['entry_id']}/undo")
    me = ana.get("/api/me").json()
    assert me["total_points"] == me["score_events_total_check"] == 0

    # Avoid Kept (+15) followed by same-day Log slip (0) immediately reconciles Kept (-15) and leaves sibling Gym (+60) intact
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    assert ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "ns-k"},
    ).json()["points_awarded"] == 15
    slip_res = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "ns-s"},
    ).json()
    assert slip_res["points_awarded"] == 0
    assert slip_res["total_points"] == 0
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "g-after-slip"},
    ).json()["points_awarded"] == 60
    me_after_slip = ana.get("/api/me").json()
    assert me_after_slip["total_points"] == me_after_slip["score_events_total_check"] == 60


def test_all_due_met_bonus_award_undo_reversal_and_reaward_ledger_parity(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    reading = ana.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]

    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "b-g"},
    ).json()["points_awarded"] == 60
    r_read1 = ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "b-r1"},
    ).json()
    assert r_read1["points_awarded"] == 50
    assert r_read1["total_points"] == 110

    u_read1 = ana.post(f"/api/log/{r_read1['entry']['entry_id']}/undo").json()
    assert u_read1["points_reversed"] == 50
    assert u_read1["total_points"] == 60

    task = ana.post(
        "/api/tasks",
        json={"title": "Errand", "category_id": self_id, "planned_date": "2026-11-22"},
    ).json()["task"]
    assert ana.post(f"/api/tasks/{task['task_id']}/complete", json={"idempotency_key": "b-t"}).json()["points_awarded"] == 10

    r_read2 = ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "b-r2"},
    ).json()
    assert r_read2["points_awarded"] == 50

    me = ana.get("/api/me").json()
    exported = ana.get("/api/me/export").json()
    assert me["total_points"] == me["score_events_total_check"] == sum(e["points"] for e in exported["score_events"]) == 120


def test_hard_task_2x_points_direct_vs_10min_start_timer_no_triple_count(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-21T10:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _MeActor(app)
    work_id = ana.cats()["Core work"]["category_id"]

    t_std = ana.post("/api/tasks", json={"title": "Std", "category_id": work_id, "planned_date": "2026-11-21"}).json()["task"]
    t_h1 = ana.post("/api/tasks", json={"title": "Hard 1", "category_id": work_id, "planned_date": "2026-11-21", "is_hard_task": True}).json()["task"]
    t_h2 = ana.post("/api/tasks", json={"title": "Hard 2", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True}).json()["task"]

    assert ana.post(f"/api/tasks/{t_std['task_id']}/complete", json={"idempotency_key": "s"}).json()["points_awarded"] == 10
    assert ana.post(f"/api/tasks/{t_h1['task_id']}/complete", json={"idempotency_key": "h1"}).json()["points_awarded"] == 20

    clock.advance(days=1)
    ana.post(f"/api/tasks/{t_h2['task_id']}/hard-timer", json={"action": "start"})
    clock.advance(seconds=605)
    tf = ana.post(f"/api/tasks/{t_h2['task_id']}/hard-timer", json={"action": "finish"}).json()
    tf_dup = ana.post(f"/api/tasks/{t_h2['task_id']}/hard-timer", json={"action": "finish"}).json()
    tc = ana.post(f"/api/tasks/{t_h2['task_id']}/complete", json={"idempotency_key": "h2"}).json()
    assert tf["points_awarded"] == 10
    assert tf_dup["points_awarded"] == 0
    assert tc["points_awarded"] == 10
    assert ana.get("/api/me").json()["total_points"] == 50


def test_backdating_point_gate_yesterday_earns_points_vs_2d_zero_points_vs_3d_rejected(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-19T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    clock.set_utc("2026-11-22T15:00:00Z")
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "local_date": "2026-11-19", "idempotency_key": "b3"},
    ).status_code == 422
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "local_date": "2026-11-23", "idempotency_key": "bf"},
    ).status_code == 422

    r_2d = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "local_date": "2026-11-20", "idempotency_key": "b2"},
    ).json()
    assert r_2d["logged_late"] is True and r_2d["points_awarded"] == 0

    r_1d = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "local_date": "2026-11-21", "idempotency_key": "b1"},
    ).json()
    assert r_1d["logged_late"] is True and r_1d["points_awarded"] == 80  # 60 + 20 all_due_met_bonus


def test_levels_monotonic_and_all_seven_personal_records_plus_frontend_aliases(
    sqlite_repo: StrideRepository,
) -> None:
    assert compute_level(0) == (1, 250)
    assert compute_level(249) == (1, 250)
    assert compute_level(250) == (2, 500)
    assert compute_level(1480) == (6, 1500)

    clock = FixedClock("2026-11-20T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Deep Build", "category_id": self_id, "kind": "duration", "daily_target": 150},
    ).json()["activity"]

    first_log = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 150, "idempotency_key": "pr-d1"},
    ).json()
    assert "best_day_points" in first_log["new_records"]

    clock.advance(days=1)
    second_log = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 150, "idempotency_key": "pr-d2"},
    ).json()

    me = ana.get("/api/me").json()
    assert me["level"] == 2
    assert me["next_level_points"] == 500
    prs = me["personal_records"]
    for key in (
        "best_day_points",
        "best_week_points",
        "longest_activity_streak",
        "most_weekly_activity_minutes",
        "longest_all_targets_met_run",
        "best_discipline_score",
        "longest_no_postpone_run",
        "most_minutes_week_activity",
        "longest_all_targets_run",
    ):
        assert key in prs
        assert prs[key] > 0
    assert prs["most_minutes_week_activity"] == prs["most_weekly_activity_minutes"] == 300
    assert prs["longest_all_targets_run"] == prs["longest_all_targets_met_run"] == 2

    # Undo both entries -> all PRs remain non-negative and level >= 1
    ana.post(f"/api/log/{first_log['entry']['entry_id']}/undo")
    ana.post(f"/api/log/{second_log['entry']['entry_id']}/undo")
    me_after = ana.get("/api/me").json()
    assert me_after["level"] == 1
    assert all(v >= 0 for v in me_after["personal_records"].values())


def test_postpone_reason_breakdown_zero_state_and_largest_remainder_100_sum(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app, user_id="user_ana", email="ana@example.com")
    eri = _MeActor(app, user_id="user_eri", email="eri@example.com")
    work_id = ana.cats()["Core work"]["category_id"]

    empty_bd = ana.get("/api/me").json()["postpone_reason_breakdown"]
    assert len(empty_bd) == 5
    assert sum(item["percent"] for item in empty_bd) == 0

    task = ana.post("/api/tasks", json={"title": "Memo", "category_id": work_id, "planned_date": "2026-11-22"}).json()["task"]
    ana.post(f"/api/tasks/{task['task_id']}/postpone", json={"to_date": "2026-11-23", "reason_code": "avoiding_discomfort"})
    ana.post(f"/api/tasks/{task['task_id']}/postpone", json={"to_date": "2026-11-24", "reason_code": "distracted"})

    # Also include a declined household TaskRequest (1 + 1 + 1 = 3-way tie -> 34, 33, 33 = 100%)
    hh = repo.upsert_household(Household(name="Home", created_by_user_id=eri.user_id))
    repo.upsert_membership(Membership(household_id=hh.household_id, user_id=eri.user_id, role="admin"))
    repo.upsert_membership(Membership(household_id=hh.household_id, user_id=ana.user_id, role="member"))
    repo.upsert_task_request(
        TaskRequest(
            household_id=hh.household_id,
            sender_user_id=eri.user_id,
            sender_name="Eri",
            recipient_user_id=ana.user_id,
            title="Garage",
            estimated_minutes=60,
            suggested_date="2026-11-22",
            status="declined",
            decline_reason="low_energy",
        )
    )

    bd = ana.get("/api/me").json()["postpone_reason_breakdown"]
    assert sum(item["count"] for item in bd) == 3
    assert sum(item["percent"] for item in bd) == 100
    assert sorted(item["percent"] for item in bd if item["count"] > 0) == [33, 33, 34]


def test_me_router_settings_categories_push_export_and_delete_account_http(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana_http = _MeActor(app, user_id="user_ana", email="ana@example.com", base_url="http://testserver")
    ana_https = _MeActor(app, user_id="user_ana", email="ana@example.com", base_url="https://testserver")
    eri = _MeActor(app, user_id="user_eri", email="eri@example.com")

    # Settings validation: weekly_capacity_hours bounds, drift_alert_threshold_pct bounds, bad timezone 422
    assert ana_http.post("/api/me/settings", json={"weekly_capacity_hours": 0.5}).status_code == 422
    assert ana_http.post("/api/me/settings", json={"weekly_capacity_hours": 200.0}).status_code == 422
    assert ana_http.post("/api/me/settings", json={"drift_alert_threshold_pct": 101}).status_code == 422
    assert ana_http.post("/api/me/settings", json={"timezone": "Not/A_Zone"}).status_code == 422

    set_ok = ana_http.post(
        "/api/me/settings",
        json={
            "tone": "direct",
            "theme": "dark",
            "weekly_capacity_hours": 18.0,
            "drift_alert_threshold_pct": 65,
            "weekly_accountability_digest": False,
            "sharing": {"share_discipline_score": True},
            "share_postpone_reasons": True,
            "reminder_channels": ["web_push", "email", "web_push"],
        },
    )
    assert set_ok.status_code == 200
    assert set_ok.json()["sharing"]["share_discipline_score"] is True
    assert set_ok.json()["sharing"]["share_postpone_reasons"] is True
    assert set_ok.json()["user"]["reminder_channels"] == ["web_push", "email"]
    assert set_ok.json()["user"]["weekly_capacity_hours"] == 18.0
    assert set_ok.json()["user"]["drift_alert_threshold_pct"] == 65
    assert set_ok.json()["user"]["weekly_accountability_digest"] is False

    # Omitting weekly_capacity_hours preserves 18.0; explicit null clears it to None
    keep_cap = ana_http.post("/api/me/settings", json={"tone": "balanced"})
    assert keep_cap.status_code == 200
    assert keep_cap.json()["user"]["weekly_capacity_hours"] == 18.0
    clear_cap = ana_http.post("/api/me/settings", json={"weekly_capacity_hours": None})
    assert clear_cap.status_code == 200
    assert clear_cap.json()["user"]["weekly_capacity_hours"] is None

    # Categories: cross-tenant 404; owned categories archive cleanly (TimeBudget removed in v2)
    eri_cat = eri.cats()["Core work"]["category_id"]
    assert ana_http.post(
        "/api/me/categories",
        json={"category_id": eri_cat, "name": "Tamper", "color": "#112233", "icon": "lock"},
    ).status_code == 404

    custom_cat = ana_http.post(
        "/api/me/categories",
        json={"name": "Side Project", "color": "#7A4B9E", "icon": "rocket"},
    ).json()["category"]
    assert ana_http.post(
        "/api/me/categories",
        json={
            "category_id": custom_cat["category_id"],
            "name": "Side Project",
            "color": "#7A4B9E",
            "icon": "rocket",
            "archived": True,
        },
    ).status_code == 200

    # Push subscriptions: valid https -> 200, non-https remote -> 422
    assert ana_http.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "http://insecure.example.com/sub", "keys": {"p256dh": "k1", "auth": "k2"}},
    ).status_code == 422
    push_ok = ana_http.post(
        "/api/me/push-subscriptions",
        json={"endpoint": "https://push.example.com/sub/ana1", "keys": {"p256dh": "k1", "auth": "k2"}},
    )
    assert push_ok.status_code == 200 and push_ok.json()["subscription_id"].startswith("sub_")

    # Export: masked email + complete tenant collections (no legacy budget key)
    exported = ana_http.get("/api/me/export").json()
    assert exported["user"]["email_masked"] == "a***@example.com"
    assert "email" not in exported["user"]
    assert "budget" not in exported
    for key in ("categories", "activities", "tasks", "time_entries", "daily_rollups", "habit_month_rollups", "score_events", "checkpoints"):
        assert key in exported

    # Delete account: confirm != "DELETE" -> 422; "DELETE" -> 200, revoking both HTTP and HTTPS sessions
    assert ana_http.post("/api/me/delete-account", json={"confirm": "NO"}).status_code == 422
    del_res = ana_http.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    assert ana_http.get("/api/today").status_code == 401
    assert ana_https.get("/api/today").status_code == 401
    assert eri.get("/api/me").status_code == 200


def test_hard_task_undo_reopens_todo_status_and_restores_2x_points_on_recomplete(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-21T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    work_id = ana.cats()["Core work"]["category_id"]

    # Untimed hard task: complete (+20) -> undo (-20, reopens todo) -> postpone (200) -> re-complete (+20)
    hard_1 = ana.post(
        "/api/tasks",
        json={"title": "Hard Untimed", "category_id": work_id, "planned_date": "2026-11-21", "is_hard_task": True},
    ).json()["task"]
    c1 = ana.post(f"/api/tasks/{hard_1['task_id']}/complete", json={"idempotency_key": "hu-c1"}).json()
    assert c1["points_awarded"] == 20
    assert c1["total_points"] == 20

    u1 = ana.post(f"/api/log/{c1['entry']['entry_id']}/undo").json()
    assert u1["points_reversed"] == 20
    assert u1["total_points"] == 0

    reopened = repo.get_task(ana.user_id, hard_1["task_id"])
    assert reopened is not None
    assert reopened.status == "todo"
    assert reopened.completed_at is None
    assert reopened.completed_local_date is None
    assert ana.get("/api/today").json()["hard_task"]["task_id"] == hard_1["task_id"]
    assert (
        ana.post(
            f"/api/tasks/{hard_1['task_id']}/postpone",
            json={"to_date": "2026-11-21", "reason_code": "low_energy"},
        ).status_code
        == 200
    )

    c2 = ana.post(f"/api/tasks/{hard_1['task_id']}/complete", json={"idempotency_key": "hu-c2"}).json()
    assert c2["points_awarded"] == 20
    assert c2["total_points"] == 20

    # Timed hard task on next day: start_timer_bonus (+10) -> complete (+10 = 20) -> undo (-10 = 10) -> re-complete (+10 = 20, never 30)
    clock.advance(days=1)
    hard_2 = ana.post(
        "/api/tasks",
        json={"title": "Hard Timed", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    ana.post(f"/api/tasks/{hard_2['task_id']}/hard-timer", json={"action": "start"})
    clock.advance(seconds=605)
    tf = ana.post(f"/api/tasks/{hard_2['task_id']}/hard-timer", json={"action": "finish"}).json()
    assert tf["points_awarded"] == 10

    tc1 = ana.post(f"/api/tasks/{hard_2['task_id']}/complete", json={"idempotency_key": "ht-c1"}).json()
    assert tc1["points_awarded"] == 10
    assert tc1["total_points"] == 40

    tu1 = ana.post(f"/api/log/{tc1['entry']['entry_id']}/undo").json()
    assert tu1["points_reversed"] == 10
    assert tu1["total_points"] == 30
    assert repo.get_task(ana.user_id, hard_2["task_id"]).status == "todo"  # type: ignore[union-attr]

    tc2 = ana.post(f"/api/tasks/{hard_2['task_id']}/complete", json={"idempotency_key": "ht-c2"}).json()
    assert tc2["points_awarded"] == 10
    assert tc2["total_points"] == 40


def test_daily_hard_task_bonus_capped_at_one_per_day_and_postpone_onto_done_hard_day_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    work_id = ana.cats()["Core work"]["category_id"]

    h1 = ana.post(
        "/api/tasks",
        json={"title": "Hard Today", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    h2 = ana.post(
        "/api/tasks",
        json={"title": "Hard Future 1", "category_id": work_id, "planned_date": "2026-11-24", "is_hard_task": True},
    ).json()["task"]
    h3 = ana.post(
        "/api/tasks",
        json={"title": "Hard Future 2", "category_id": work_id, "planned_date": "2026-11-25", "is_hard_task": True},
    ).json()["task"]
    std = ana.post(
        "/api/tasks",
        json={"title": "Standard", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": False},
    ).json()["task"]

    assert ana.post(f"/api/tasks/{h1['task_id']}/complete", json={"idempotency_key": "cap-h1"}).json()["points_awarded"] == 20

    # Undoing an unrelated standard task must NOT free the daily 10-pt hard-task bonus cap
    std_comp = ana.post(f"/api/tasks/{std['task_id']}/complete", json={"idempotency_key": "cap-std"}).json()
    ana.post(f"/api/log/{std_comp['entry']['entry_id']}/undo")

    # Creating or postponing another hard task onto 2026-11-22 (where h1 is done) is rejected with 422
    assert (
        ana.post(
            "/api/tasks",
            json={"title": "Hard Dup", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            f"/api/tasks/{h3['task_id']}/postpone",
            json={"to_date": "2026-11-22", "reason_code": "avoiding_discomfort"},
        ).status_code
        == 422
    )

    # Completing h2 early on 2026-11-22 earns 10 standard points (0 second daily hard-task bonus)
    h2_comp = ana.post(f"/api/tasks/{h2['task_id']}/complete", json={"idempotency_key": "cap-h2"}).json()
    assert h2_comp["points_awarded"] == 10
    assert h2_comp["total_points"] == 30

    # Running 10-min start timer on h3 on 2026-11-22 also respects the 1-per-day hard-task bonus cap
    ana.post(f"/api/tasks/{h3['task_id']}/hard-timer", json={"action": "start"})
    clock.advance(seconds=605)
    h3_timer = ana.post(f"/api/tasks/{h3['task_id']}/hard-timer", json={"action": "finish"}).json()
    assert h3_timer["timer_completed"] is True
    assert h3_timer["points_awarded"] == 0
    assert ana.get("/api/me").json()["total_points"] == 30


def test_same_day_kept_then_log_slip_reconciles_immediately_and_zero_point_undo_is_invariant(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    kept = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "inv-k"},
    ).json()
    gym_60 = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "inv-g60"},
    ).json()
    assert kept["points_awarded"] == 15
    assert gym_60["points_awarded"] == 80
    assert gym_60["total_points"] == 95

    slip_1 = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "inv-s1"},
    ).json()
    assert slip_1["points_awarded"] == 0
    assert slip_1["total_points"] == 60

    surplus = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 15, "idempotency_key": "inv-surp"},
    ).json()
    assert surplus["points_awarded"] == 0
    u_surplus = ana.post(f"/api/log/{surplus['entry']['entry_id']}/undo").json()
    assert u_surplus["points_reversed"] == 0
    assert u_surplus["total_points"] == 60

    slip_2 = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "inv-s2"},
    ).json()
    assert slip_2["points_awarded"] == 0
    u_slip_2 = ana.post(f"/api/log/{slip_2['entry']['entry_id']}/undo").json()
    assert u_slip_2["points_reversed"] == 0
    assert u_slip_2["total_points"] == 60

    u_slip_1 = ana.post(f"/api/log/{slip_1['entry']['entry_id']}/undo").json()
    assert u_slip_1["points_reversed"] == 0
    assert u_slip_1["total_points"] == 95

    exported = ana.get("/api/me/export").json()
    allowed_reasons = {
        "activity_minutes",
        "activity_check",
        "task_complete",
        "hard_task_bonus",
        "start_timer_bonus",
        "all_due_met_bonus",
        "undo_reversal",
    }
    assert {ev["reason"] for ev in exported["score_events"]}.issubset(allowed_reasons)
    me = ana.get("/api/me").json()
    assert me["total_points"] == me["score_events_total_check"] == sum(ev["points"] for ev in exported["score_events"]) == 95


def test_creation_time_backdate_eligibility_invariant_across_westward_and_eastward_tz_switches(
    repo: StrideRepository,
) -> None:
    # 1. Westward TZ switch (Asia/Tokyo -> America/Los_Angeles): -2d 0-pt entry stays 0-pt
    clock = FixedClock("2026-11-22T03:00:00Z")  # 2026-11-22 12:00 Asia/Tokyo
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app, user_id="user_ana", email="ana@example.com", timezone_name="Asia/Tokyo")
    self_id = ana.cats()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    late_2d = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 59, "local_date": "2026-11-20", "idempotency_key": "tz-w-2d"},
    ).json()
    assert late_2d["points_awarded"] == 0
    assert ID_RE.fullmatch(late_2d["entry"]["entry_id"]) is not None
    assert late_2d["entry"]["entry_id"].endswith("_z0")

    assert ana.post("/api/me/settings", json={"timezone": "America/Los_Angeles"}).status_code == 200
    follow_1m = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 1, "local_date": "2026-11-20", "idempotency_key": "tz-w-1m"},
    ).json()
    assert follow_1m["points_awarded"] == 1
    assert ana.get("/api/me").json()["total_points"] == 1

    # 2. Eastward TZ switch (America/Los_Angeles -> Asia/Tokyo): -1d over-cap surplus entry retains _p1 eligibility
    eri = _MeActor(app, user_id="user_eri", email="eri@example.com", timezone_name="America/Los_Angeles")
    eri_self = eri.cats()["Self-improvement"]["category_id"]
    eri_gym = eri.post(
        "/api/activities",
        json={"title": "Eri Gym", "category_id": eri_self, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    eri.post(
        "/api/activities",
        json={"title": "Eri Anchor", "category_id": eri_self, "kind": "duration", "daily_target": 30},
    )

    e_60 = eri.post(
        "/api/log",
        json={"activity_id": eri_gym["activity_id"], "category_id": eri_self, "minutes": 60, "local_date": "2026-11-20", "idempotency_key": "tz-e-60"},
    ).json()
    e_40 = eri.post(
        "/api/log",
        json={"activity_id": eri_gym["activity_id"], "category_id": eri_self, "minutes": 40, "local_date": "2026-11-20", "idempotency_key": "tz-e-40"},
    ).json()
    assert e_60["points_awarded"] == 60
    assert e_40["points_awarded"] == 0
    assert e_40["entry"]["entry_id"].endswith("_p1")

    assert eri.post("/api/me/settings", json={"timezone": "Asia/Tokyo"}).status_code == 200
    u_60 = eri.post(f"/api/log/{e_60['entry']['entry_id']}/undo").json()
    assert u_60["points_reversed"] == 20
    assert u_60["total_points"] == 40


def test_personal_records_365_day_fast_preindexed_latency_and_archived_streak_preservation(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2025-11-23T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    seasonal = ana.post(
        "/api/activities",
        json={"title": "Seasonal Swim", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    for day_idx in range(5):
        d_iso = (date(2025, 11, 23) + timedelta(days=day_idx)).isoformat()
        clock.set_utc(f"{d_iso}T12:00:00Z")
        assert (
            ana.post(
                "/api/log",
                json={"activity_id": seasonal["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": f"swim-{day_idx}"},
            ).status_code
            == 200
        )

    assert ana.get("/api/me").json()["personal_records"]["longest_activity_streak"] == 5

    # Archiving Seasonal Swim preserves historical longest_activity_streak == 5
    assert (
        ana.post(
            "/api/activities",
            json={
                "activity_id": seasonal["activity_id"],
                "title": "Seasonal Swim",
                "category_id": self_id,
                "kind": "duration",
                "daily_target": 30,
                "archived": True,
            },
        ).status_code
        == 200
    )
    assert ana.get("/api/me").json()["personal_records"]["longest_activity_streak"] == 5

    # Seed 10 active activities x 365 days (3,650 entries) and verify fast pre-indexed latency
    start_d = date(2025, 11, 23)
    clock.set_utc("2025-11-23T12:00:00Z")
    acts: list[dict[str, Any]] = []
    for idx in range(10):
        act = ana.post(
            "/api/activities",
            json={"title": f"Bench Act {idx}", "category_id": self_id, "kind": "duration", "daily_target": 60},
        ).json()["activity"]
        acts.append(act)

    seq = 0
    for day_off in range(365):
        d_iso = (start_d + timedelta(days=day_off)).isoformat()
        for act in acts:
            seq += 1
            sqlite_repo.record_time_entry(
                ana.user_id,
                TimeEntry(
                    entry_id=f"ent_bench_{seq:08x}_p1",
                    user_id=ana.user_id,
                    activity_id=act["activity_id"],
                    category_id=self_id,
                    minutes=60,
                    outcome="logged",
                    local_date=d_iso,
                    idempotency_key=f"bench-{seq}",
                    created_at="2026-11-21T12:00:00Z",
                ),
            )

    clock.set_utc("2026-11-22T12:00:00Z")
    ana = _MeActor(app)
    user_obj = sqlite_repo.get_user(ana.user_id)
    assert user_obj is not None
    preloaded_events = sqlite_repo.list_score_events(ana.user_id)
    preloaded_entries = sqlite_repo.list_time_entries(ana.user_id, include_undone=False)
    preloaded_acts = sqlite_repo.list_activities(ana.user_id, include_archived=True)
    preloaded_tasks = sqlite_repo.list_tasks(ana.user_id)

    gc.collect()
    t_pr0 = time.perf_counter()
    prs = compute_personal_records(
        sqlite_repo,
        clock,
        user_obj,
        today_local="2026-11-22",
        score_events=preloaded_events,
        active_entries=preloaded_entries,
        all_activities=preloaded_acts,
        tasks=preloaded_tasks,
    )
    pr_compute_ms = (time.perf_counter() - t_pr0) * 1000.0
    assert pr_compute_ms < 25.0, f"Expected <25ms pre-indexed PR compute, took {pr_compute_ms:.2f}ms"
    assert prs.longest_activity_streak == 365
    assert prs.best_discipline_score == 100

    gc.collect()
    t_http0 = time.perf_counter()
    quick_res = ana.post(
        "/api/log",
        json={"activity_id": acts[0]["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "bench-live-tap"},
    )
    http_ms = (time.perf_counter() - t_http0) * 1000.0
    assert quick_res.status_code == 200
    assert http_ms < 150.0, f"Expected fast <150ms POST /api/log on 3,650 rows, took {http_ms:.2f}ms"


def test_award_checkpoint_completion_points_and_daily_reconciliation_isolation(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    assert CHECKPOINT_COMPLETE_POINTS == 15
    ev = award_checkpoint_completion_points(
        user_id=ana.user_id,
        checkpoint_id="chk_phase1_done",
        local_date="2026-11-22",
        now_iso="2026-11-22T12:00:00Z",
    )
    assert ev.points == 15
    assert ev.reason == "checkpoint_complete"
    assert ev.source_entry_id == "chk_phase1_done"
    assert ev.source_task_id is None
    assert ID_RE.fullmatch(ev.event_id) is not None
    repo.append_score_event(ana.user_id, ev)
    assert repo.sum_score_points(ana.user_id) == 15

    # Same-day activity log + undo reconciliation must never reverse checkpoint_complete points
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    logged = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "chk-iso-1"},
    ).json()
    assert logged["points_awarded"] == 50  # 30m + 20 all_due_met_bonus
    assert logged["total_points"] == 65

    undone = ana.post(f"/api/log/{logged['entry']['entry_id']}/undo").json()
    assert undone["points_reversed"] == 50
    assert undone["total_points"] == 15
    assert repo.sum_score_points(ana.user_id) == 15


def test_compute_personal_records_from_habit_month_rollups_parity(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _MeActor(app)
    self_id = ana.cats()["Self-improvement"]["category_id"]

    run_act = ana.post(
        "/api/activities",
        json={"title": "Run", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No Sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    meditate = ana.post(
        "/api/activities",
        json={"title": "Meditate", "category_id": self_id, "kind": "yes_no", "daily_target": 1},
    ).json()["activity"]

    for day_idx in range(4):
        d_iso = (date(2026, 11, 18) + timedelta(days=day_idx)).isoformat()
        clock.set_utc(f"{d_iso}T12:00:00Z")
        assert ana.post(
            "/api/log",
            json={"activity_id": run_act["activity_id"], "category_id": self_id, "minutes": 35, "idempotency_key": f"rpr-run-{day_idx}"},
        ).status_code == 200
        assert ana.post(
            "/api/log",
            json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"rpr-ns-{day_idx}"},
        ).status_code == 200
        outcome = "minimum" if day_idx == 2 else "done"
        assert ana.post(
            "/api/log",
            json={"activity_id": meditate["activity_id"], "category_id": self_id, "outcome": outcome, "idempotency_key": f"rpr-med-{day_idx}"},
        ).status_code == 200

    # Archive meditate to verify archived-activity streak preservation via rollups too
    assert ana.post(
        "/api/activities",
        json={
            "activity_id": meditate["activity_id"],
            "title": "Meditate",
            "category_id": self_id,
            "kind": "yes_no",
            "daily_target": 1,
            "archived": True,
        },
    ).status_code == 200

    user_obj = repo.get_user(ana.user_id)
    assert user_obj is not None
    events = repo.list_score_events(ana.user_id)
    entries = repo.list_time_entries(ana.user_id, include_undone=False)
    rollups = repo.list_habit_month_rollups(ana.user_id)
    all_acts = repo.list_activities(ana.user_id, include_archived=True)
    tasks = repo.list_tasks(ana.user_id)

    assert len(rollups) >= 3
    prs_entries = compute_personal_records(
        repo,
        clock,
        user_obj,
        today_local="2026-11-21",
        score_events=events,
        active_entries=entries,
        all_activities=all_acts,
        tasks=tasks,
    )
    prs_rollups = compute_personal_records(
        repo,
        clock,
        user_obj,
        today_local="2026-11-21",
        score_events=events,
        active_entries=None,
        month_rollups=rollups,
        all_activities=all_acts,
        tasks=tasks,
    )
    assert prs_rollups == prs_entries
    assert prs_rollups.longest_activity_streak == 4
    assert prs_rollups.most_weekly_activity_minutes == 140
    assert prs_rollups.best_discipline_score > 0


def test_app_config_diagnostic_thresholds_env_and_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    default_cfg = _make_config()
    assert default_cfg.diag_adherence_cutoff_pct == 70
    assert default_cfg.diag_on_pace_tolerance_pct == -10

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOCAL_DEV_AUTH", "true")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("DIAG_ADHERENCE_CUTOFF_PCT", "75")
    monkeypatch.setenv("DIAG_ON_PACE_TOLERANCE_PCT", "-5")
    env_cfg = AppConfig()
    assert env_cfg.diag_adherence_cutoff_pct == 75
    assert env_cfg.diag_on_pace_tolerance_pct == -5

    with pytest.raises(ValueError, match="diag_adherence_cutoff_pct"):
        _make_config(diag_adherence_cutoff_pct=101)
    with pytest.raises(ValueError, match="diag_adherence_cutoff_pct"):
        _make_config(diag_adherence_cutoff_pct=-1)
    with pytest.raises(ValueError, match="diag_on_pace_tolerance_pct"):
        _make_config(diag_on_pace_tolerance_pct=101)
    with pytest.raises(ValueError, match="diag_on_pace_tolerance_pct"):
        _make_config(diag_on_pace_tolerance_pct=-101)

