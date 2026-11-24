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
"""M2 tests for 100%-sum TimeBudget, active-window pace, catch-up steps, 5-period plan-vs-actual, capacity strip, and weekly review."""

from __future__ import annotations

import random
import re
from typing import Any

from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import TimeEntry, User
from stride.security import CSRF_HEADER_NAME, SESSION_COOKIE_NAME_HTTPS
from stride.storage.base import StrideRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m2-plan-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m2-plan-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _PlanActor:
    def __init__(
        self,
        app: Any,
        *,
        user_id: str = "user_ana",
        email: str = "ana@example.com",
        name: str = "Ana",
        timezone_name: str = "UTC",
    ) -> None:
        self.client = TestClient(app)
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


def test_budget_rejects_non_100_sums_and_preserves_existing(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app)
    cats = ana.cats()
    ids = [
        cats["Core work"]["category_id"],
        cats["Housekeeping"]["category_id"],
        cats["Self-improvement"]["category_id"],
        cats["Other"]["category_id"],
    ]

    invalid_sets = [
        [{"category_id": ids[0], "percent": 40}, {"category_id": ids[1], "percent": 30}, {"category_id": ids[2], "percent": 20}, {"category_id": ids[3], "percent": 9}],
        [{"category_id": ids[0], "percent": 40}, {"category_id": ids[1], "percent": 30}, {"category_id": ids[2], "percent": 20}, {"category_id": ids[3], "percent": 11}],
        [{"category_id": ids[0], "percent": 0}],
        [],
        [{"category_id": ids[0], "percent": 110}, {"category_id": ids[1], "percent": -10}],
        [{"category_id": ids[0], "percent": 50}, {"category_id": ids[0], "percent": 50}],
    ]
    for bad in invalid_sets:
        res = ana.post("/api/plan/budget", json={"tracked_hours_per_day": 10.0, "allocations": bad})
        assert res.status_code == 422

    budget = ana.get("/api/plan?period=today").json()["budget"]
    assert sorted(a["percent"] for a in budget["allocations"]) == [10.0, 20.0, 30.0, 40.0]


def test_budget_tracked_hours_bounds_and_fractional_thirds(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app)
    cats = ana.cats()
    ids = [
        cats["Core work"]["category_id"],
        cats["Housekeeping"]["category_id"],
        cats["Self-improvement"]["category_id"],
        cats["Other"]["category_id"],
    ]
    valid_allocs = [
        {"category_id": ids[0], "percent": 40.0},
        {"category_id": ids[1], "percent": 30.0},
        {"category_id": ids[2], "percent": 20.0},
        {"category_id": ids[3], "percent": 10.0},
    ]
    for bad_hours in (0.0, -2.0, 24.1):
        assert ana.post(
            "/api/plan/budget",
            json={"tracked_hours_per_day": bad_hours, "allocations": valid_allocs},
        ).status_code == 422

    thirds = [
        {"category_id": ids[0], "percent": 33.3333333},
        {"category_id": ids[1], "percent": 33.3333333},
        {"category_id": ids[2], "percent": 33.3333334},
        {"category_id": ids[3], "percent": 0.0},
    ]
    ok = ana.post("/api/plan/budget", json={"tracked_hours_per_day": 24.0, "allocations": thirds})
    assert ok.status_code == 200, ok.text
    pva = ana.get("/api/plan?period=today").json()["plan_vs_actual"]
    assert pva["total_budget_minutes"] == 1440


def test_budget_and_activity_reject_unowned_category_422_and_foreign_activity_404(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, user_id="user_ana", email="ana@example.com")
    eri = _PlanActor(app, user_id="user_eri", email="eri@example.com")

    eri_cat = eri.cats()["Core work"]["category_id"]
    eri_act = eri.post(
        "/api/plan/activities",
        json={"title": "Eri Private", "category_id": eri_cat, "kind": "duration", "daily_target": 45},
    ).json()["activity"]

    # Anti-IDOR 404 on foreign activity_id is checked BEFORE category_id 422!
    tamper = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": eri_act["activity_id"],
            "title": "Hijack",
            "category_id": eri_cat,
            "kind": "duration",
            "daily_target": 15,
        },
    )
    assert tamper.status_code == 404

    for bad_cat in ("cat_ghost", eri_cat):
        assert ana.post(
            "/api/plan/budget",
            json={"tracked_hours_per_day": 10.0, "allocations": [{"category_id": bad_cat, "percent": 100.0}]},
        ).status_code == 422
        assert ana.post(
            "/api/plan/activities",
            json={"title": "Act", "category_id": bad_cat, "kind": "duration", "daily_target": 30},
        ).status_code == 422
        assert ana.post(
            "/api/plan/weekly-review",
            json={
                "week_start_date": "2026-11-16",
                "wins_note": "W",
                "misses_note": "M",
                "adjustment_note": "A",
                "next_week_allocations": [{"category_id": bad_cat, "percent": 100.0}],
            },
        ).status_code == 422


def test_activity_upsert_uses_user_timezone_created_local_date_and_preserves_on_edit(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-23T02:30:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _PlanActor(app, timezone_name="America/Sao_Paulo")
    self_id = ana.cats()["Self-improvement"]["category_id"]

    created = ana.post(
        "/api/plan/activities",
        json={"title": "Evening Stretch", "category_id": self_id, "kind": "duration", "daily_target": 20},
    ).json()["activity"]
    assert created["created_local_date"] == "2026-11-22"

    clock.advance(days=3)
    edited = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": created["activity_id"],
            "title": "Deep Mobility",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 25,
        },
    ).json()["activity"]
    assert edited["title"] == "Deep Mobility"
    assert edited["created_local_date"] == "2026-11-22"


def test_active_window_pace_checkpoints_0615_0700_1430_2200_2315(repo: StrideRepository) -> None:
    clock = FixedClock.from_local("2026-11-16", "06:15", "UTC")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cats = ana.cats()

    p_0615 = ana.get("/api/today").json()["pace"]
    assert p_0615["elapsed_fraction"] == 0.0
    assert p_0615["expected_minutes"] == 0
    assert p_0615["status"] == "on_pace"
    assert p_0615["catch_up_step"] is None

    clock.set_utc("2026-11-16T07:00:00Z")
    p_0700 = ana.get("/api/today").json()["pace"]
    assert p_0700["elapsed_fraction"] == 0.0
    assert p_0700["expected_minutes"] == 0
    assert p_0700["status"] == "on_pace"

    clock.set_utc("2026-11-16T14:30:00Z")
    ana.post("/api/log", json={"category_id": cats["Core work"]["category_id"], "minutes": 120, "idempotency_key": "p-w"})
    ana.post("/api/log", json={"category_id": cats["Housekeeping"]["category_id"], "minutes": 90, "idempotency_key": "p-h"})
    ana.post("/api/log", json={"category_id": cats["Self-improvement"]["category_id"], "minutes": 25, "idempotency_key": "p-s"})
    ana.post("/api/log", json={"category_id": cats["Other"]["category_id"], "minutes": 30, "idempotency_key": "p-o"})

    p_1430 = ana.get("/api/today").json()["pace"]
    assert p_1430["elapsed_fraction"] == 0.5
    assert p_1430["expected_minutes"] == 300
    assert p_1430["logged_minutes"] == 265
    assert p_1430["deficit_minutes"] == 35
    assert p_1430["unlogged_minutes"] == 335
    assert p_1430["status"] == "behind"

    clock.set_utc("2026-11-16T22:00:00Z")
    p_2200 = ana.get("/api/today").json()["pace"]
    assert p_2200["elapsed_fraction"] == 1.0
    assert p_2200["expected_minutes"] == 600

    clock.set_utc("2026-11-16T23:15:00Z")
    p_2315 = ana.get("/api/today").json()["pace"]
    assert p_2315["elapsed_fraction"] == 1.0
    assert p_2315["expected_minutes"] == 600


def test_pace_catch_up_step_largest_deficit_reallocation_and_category_fallback(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T14:30:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cats = ana.cats()

    # Initially 0 logged across all categories -> Core work (120m expected) has largest deficit and 0 activities
    fallback_step = ana.get("/api/today").json()["pace"]["catch_up_step"]
    assert fallback_step is not None
    assert fallback_step["category_name"] == "Core work"
    assert fallback_step["target_type"] == "category"
    assert fallback_step["target_id"] == ""

    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": cats["Self-improvement"]["category_id"],
            "kind": "duration",
            "daily_target": 60,
            "quick_increments": [15, 30, 60],
        },
    ).json()["activity"]
    ana.post("/api/log", json={"category_id": cats["Core work"]["category_id"], "minutes": 120, "idempotency_key": "c-w"})
    ana.post("/api/log", json={"category_id": cats["Housekeeping"]["category_id"], "minutes": 90, "idempotency_key": "c-h"})

    step_self = ana.get("/api/today").json()["pace"]["catch_up_step"]
    assert step_self["category_name"] == "Self-improvement"
    assert step_self["target_type"] == "activity"
    assert step_self["target_id"] == gym["activity_id"]
    assert step_self["suggested_minutes"] == 15

    # Reallocate budget to 20/20/10/50 -> Other becomes largest deficit
    assert ana.post(
        "/api/plan/budget",
        json={
            "tracked_hours_per_day": 8.0,
            "allocations": [
                {"category_id": cats["Core work"]["category_id"], "percent": 20.0},
                {"category_id": cats["Housekeeping"]["category_id"], "percent": 20.0},
                {"category_id": cats["Self-improvement"]["category_id"], "percent": 10.0},
                {"category_id": cats["Other"]["category_id"], "percent": 50.0},
            ],
        },
    ).status_code == 200
    step_other = ana.get("/api/today").json()["pace"]["catch_up_step"]
    assert step_other["category_name"] == "Other"


def test_pace_catch_up_message_three_tones_identical_ordered_numbers(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T14:30:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cats = ana.cats()
    work_cat = cats["Core work"]

    # Rename Core work to include a digit ("Q4 Work") and create an activity with a digit ("5K Run")
    assert ana.post(
        "/api/me/categories",
        json={
            "category_id": work_cat["category_id"],
            "name": "Q4 Work",
            "color": work_cat["color"],
            "icon": work_cat["icon"],
        },
    ).status_code == 200
    assert ana.post(
        "/api/plan/activities",
        json={
            "title": "5K Run",
            "category_id": work_cat["category_id"],
            "kind": "duration",
            "daily_target": 60,
            "quick_increments": [15, 30, 60],
        },
    ).status_code == 200

    digit_lists: list[list[str]] = []
    messages: list[str] = []
    for tone in ("supportive", "balanced", "direct"):
        assert ana.post("/api/me/settings", json={"tone": tone}).status_code == 200
        msg = ana.get("/api/today").json()["pace"]["catch_up_step"]["message"]
        messages.append(msg)
        digit_lists.append(re.findall(r"\d+", msg))

    assert digit_lists[0] == digit_lists[1] == digit_lists[2] == ["4", "120", "15", "5"]
    assert len(set(messages)) == 3


def test_plan_vs_actual_five_periods_overlog_clamp_and_invalid_query_422(repo: StrideRepository) -> None:
    clock = FixedClock("2026-12-01T15:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    work_id = ana.cats()["Core work"]["category_id"]

    assert ana.get("/api/plan?period=decade").status_code == 422
    assert ana.get("/api/plan?period=this_week&week_start=2026-99-99").status_code == 422

    # Over-log 750 min on a 600-min day -> unlogged_minutes clamps to 0
    assert ana.post(
        "/api/log",
        json={"category_id": work_id, "minutes": 750, "idempotency_key": "over-750"},
    ).status_code == 200

    expected_days = {
        "today": 1,
        "this_week": 7,
        "last_7_days": 7,
        "this_month": 31,  # December has 31 days
        "last_30_days": 30,
    }
    for period, days in expected_days.items():
        pva = ana.get(f"/api/plan?period={period}").json()["plan_vs_actual"]
        assert pva["days_in_period"] == days
        assert pva["total_budget_minutes"] == days * 600
        assert sum(c["logged_minutes"] for c in pva["categories"]) == pva["total_logged_minutes"] == 750
        assert pva["unlogged_minutes"] == max(0, days * 600 - 750)


def test_capacity_strip_mon_to_sun_exact_boundary_duration_only_and_task_date_shift(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T09:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    work_id = ana.cats()["Core work"]["category_id"]

    # Duration activity adds 300m/day; count, yes_no, and avoid add 0m/day
    ana.post(
        "/api/plan/activities",
        json={"title": "Core", "category_id": work_id, "kind": "duration", "daily_target": 300},
    )
    ana.post(
        "/api/plan/activities",
        json={"title": "Steps", "category_id": work_id, "kind": "count", "daily_target": 8000},
    )
    ana.post(
        "/api/plan/activities",
        json={"title": "No sugar", "category_id": work_id, "kind": "avoid", "daily_target": 1},
    )

    t_exact = ana.post(
        "/api/tasks",
        json={"title": "Exact 600", "category_id": work_id, "planned_date": "2026-11-16", "due_date": "2026-11-16", "estimated_minutes": 300},
    ).json()["task"]
    ana.post(
        "/api/tasks",
        json={"title": "Over 601", "category_id": work_id, "planned_date": "2026-11-17", "estimated_minutes": 301},
    )

    strip_1 = {
        d["date"]: d
        for d in ana.get("/api/plan?period=this_week&week_start=2026-11-16").json()["capacity_strip"]
    }
    assert len(strip_1) == 7
    assert [d["weekday"] for d in strip_1.values()] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert strip_1["2026-11-16"]["committed_minutes"] == 600
    assert strip_1["2026-11-16"]["overloaded"] is False
    assert strip_1["2026-11-17"]["committed_minutes"] == 601
    assert strip_1["2026-11-17"]["overloaded"] is True

    # Postpone t_exact from Mon 2026-11-16 to Wed 2026-11-18 -> shifts 300m off Monday onto Wednesday
    assert ana.post(
        f"/api/tasks/{t_exact['task_id']}/postpone",
        json={"to_date": "2026-11-18", "reason_code": "underestimated_time"},
    ).status_code == 200
    strip_2 = {
        d["date"]: d
        for d in ana.get("/api/plan?period=this_week&week_start=2026-11-16").json()["capacity_strip"]
    }
    assert strip_2["2026-11-16"]["committed_minutes"] == 300
    assert strip_2["2026-11-18"]["committed_minutes"] == 600


def test_sunday_weekly_review_persists_updates_budget_and_rolls_back_on_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T19:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cats = ana.cats()

    bad = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "W",
            "misses_note": "M",
            "adjustment_note": "A",
            "next_week_allocations": [
                {"category_id": cats["Core work"]["category_id"], "percent": 50.0},
                {"category_id": cats["Housekeeping"]["category_id"], "percent": 40.0},
            ],
        },
    )
    assert bad.status_code == 422
    assert ana.get("/api/plan?period=today").json()["latest_weekly_review"] is None

    good_allocs = [
        {"category_id": cats["Core work"]["category_id"], "percent": 35.0},
        {"category_id": cats["Housekeeping"]["category_id"], "percent": 25.0},
        {"category_id": cats["Self-improvement"]["category_id"], "percent": 30.0},
        {"category_id": cats["Other"]["category_id"], "percent": 10.0},
    ]
    ok = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "5 gym sessions",
            "misses_note": "Late nights",
            "adjustment_note": "Lift Self-improvement to 30%",
            "next_week_allocations": good_allocs,
        },
    )
    assert ok.status_code == 200, ok.text
    plan_today = ana.get("/api/plan?period=today").json()
    assert plan_today["latest_weekly_review"]["wins_note"] == "5 gym sessions"
    pct_by_id = {a["category_id"]: a["percent"] for a in plan_today["budget"]["allocations"]}
    assert pct_by_id[cats["Self-improvement"]["category_id"]] == 30.0

    # Review without `next_week_allocations` preserves current budget
    ok_no_alloc = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-23",
            "wins_note": "Steady",
            "misses_note": "None",
            "adjustment_note": "Keep 35/25/30/10",
        },
    )
    assert ok_no_alloc.status_code == 200
    pct_after = {
        a["category_id"]: a["percent"]
        for a in ana.get("/api/plan?period=today").json()["budget"]["allocations"]
    }
    assert pct_after[cats["Self-improvement"]["category_id"]] == 30.0


def test_randomized_multiday_logs_and_undos_daily_rollup_equals_raw_entries(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T15:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cat_ids = [c["category_id"] for c in ana.cats().values()]

    rng = random.Random(20261122)
    dates = [f"2026-11-{day:02d}" for day in range(5, 23)]
    recorded_ids: list[str] = []

    for idx in range(60):
        idem_key = f"rnd-{idx if idx % 10 != 9 else idx - 1}"
        mins = 0 if idx % 12 == 0 else rng.randint(5, 90)
        entry = TimeEntry(
            user_id=ana.user_id,
            category_id=rng.choice(cat_ids),
            minutes=mins,
            outcome="done" if mins == 0 else "logged",
            local_date=rng.choice(dates),
            idempotency_key=idem_key,
            created_at=clock.now_utc_iso(),
        )
        stored, _created = repo.record_time_entry(ana.user_id, entry)
        recorded_ids.append(stored.entry_id)

    for undo_target in rng.choices(recorded_ids, k=20):
        repo.mark_time_entry_undone(ana.user_id, undo_target, clock.now_utc_iso())

    raw_active_sums: dict[tuple[str, str], int] = {}
    for entry in repo.list_time_entries(ana.user_id, include_undone=False):
        if entry.minutes > 0:
            pair = (entry.local_date, entry.category_id)
            raw_active_sums[pair] = raw_active_sums.get(pair, 0) + int(entry.minutes)

    rollup_sums = {
        (r.local_date, r.category_id): int(r.logged_minutes)
        for r in repo.list_daily_rollups(ana.user_id)
        if r.logged_minutes > 0
    }
    assert rollup_sums == raw_active_sums

    pva_30 = ana.get("/api/plan?period=last_30_days").json()["plan_vs_actual"]
    assert pva_30["total_logged_minutes"] == sum(raw_active_sums.values())


def test_plan_routes_enforce_auth_401_csrf_403_and_method_allowlist_405(
    sqlite_repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    anon = TestClient(app)
    ana = _PlanActor(app)
    work_id = ana.cats()["Core work"]["category_id"]

    assert anon.get("/api/plan").status_code == 401
    assert anon.post("/api/plan/budget", json={}).status_code == 401
    assert ana.client.post(
        "/api/plan/budget",
        json={"tracked_hours_per_day": 10.0, "allocations": [{"category_id": work_id, "percent": 100.0}]},
    ).status_code == 403
    assert ana.client.post(
        "/api/plan/budget",
        json={"tracked_hours_per_day": 10.0, "allocations": [{"category_id": work_id, "percent": 100.0}]},
        headers={CSRF_HEADER_NAME: "tampered-token"},
    ).status_code == 403
    assert ana.client.put("/api/plan/budget", json={}).status_code == 405


def test_pace_catch_up_step_skips_avoid_activity_and_falls_back_to_loggable_category(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T14:30:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")
    cats = ana.cats()
    self_id = cats["Self-improvement"]["category_id"]

    ana.post("/api/log", json={"category_id": cats["Core work"]["category_id"], "minutes": 120, "idempotency_key": "av-w"})
    ana.post("/api/log", json={"category_id": cats["Housekeeping"]["category_id"], "minutes": 90, "idempotency_key": "av-h"})
    ana.post("/api/log", json={"category_id": cats["Other"]["category_id"], "minutes": 30, "idempotency_key": "av-o"})

    no_sugar = ana.post(
        "/api/plan/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    today_1 = ana.get("/api/today").json()
    step_1 = today_1["pace"]["catch_up_step"]
    assert step_1 is not None
    assert step_1["category_id"] == self_id
    assert step_1["target_type"] == "category"
    assert step_1["target_id"] == ""
    assert step_1["target_id"] != no_sugar["activity_id"]

    # Simulate M4 static/js/views/today.js:183-193 catch-up button click payload
    step_min_1 = max(5, round(step_1["suggested_minutes"]))
    click_payload_1: dict[str, Any] = {
        **(
            {"activity_id": step_1["target_id"]}
            if step_1["target_type"] == "activity" and step_1["target_id"]
            else {}
        ),
        "category_id": step_1["category_id"],
        "minutes": step_min_1,
        "outcome": "logged",
        "local_date": today_1["local_date"],
        "source": "catch_up",
    }
    log_res_1 = ana.post("/api/log", json={**click_payload_1, "idempotency_key": "av-catchup-1"})
    assert log_res_1.status_code == 200, log_res_1.text

    # Adding an unfinished count activity alongside `avoid` selects the count activity and still logs 200 OK
    pushups = ana.post(
        "/api/plan/activities",
        json={"title": "Pushups", "category_id": self_id, "kind": "count", "daily_target": 20},
    ).json()["activity"]
    today_2 = ana.get("/api/today").json()
    step_2 = today_2["pace"]["catch_up_step"]
    assert step_2 is not None
    assert step_2["target_type"] == "activity"
    assert step_2["target_id"] == pushups["activity_id"]

    step_min_2 = max(5, round(step_2["suggested_minutes"]))
    log_res_2 = ana.post(
        "/api/log",
        json={
            "activity_id": step_2["target_id"],
            "category_id": step_2["category_id"],
            "minutes": step_min_2,
            "outcome": "logged",
            "local_date": today_2["local_date"],
            "source": "catch_up",
            "idempotency_key": "av-catchup-2",
        },
    )
    assert log_res_2.status_code == 200, log_res_2.text


def test_weekly_review_validates_time_budget_before_persisting_no_ghost_review_on_51_categories(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T19:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _PlanActor(app, timezone_name="UTC")

    for idx in range(47):
        created = ana.post(
            "/api/me/categories",
            json={"name": f"Extra Cat {idx:02d}", "color": "#2F66D0", "icon": "circle"},
        )
        assert created.status_code == 200, created.text

    all_cats = ana.get("/api/me").json()["categories"]
    assert len(all_cats) == 51
    allocs_51 = [
        {"category_id": cat["category_id"], "percent": 100.0 if i == 0 else 0.0}
        for i, cat in enumerate(all_cats)
    ]

    bad_51 = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "GhostPartialCommit",
            "misses_note": "M",
            "adjustment_note": "A",
            "next_week_allocations": allocs_51,
        },
    )
    assert bad_51.status_code == 422
    assert ana.get("/api/plan?period=this_week&week_start=2026-11-16").json()["latest_weekly_review"] is None
    assert repo.list_weekly_reviews(ana.user_id) == []
    assert repo.get_weekly_review_by_week(ana.user_id, "2026-11-16") is None
    assert sorted(a["percent"] for a in ana.get("/api/plan?period=today").json()["budget"]["allocations"]) == [
        10.0,
        20.0,
        30.0,
        40.0,
    ]


def test_push_subscriptions_urlsplit_and_ipaddress_ssrf_hardening_dev_and_prod(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    dev_app = create_app(config=_make_config(app_env="test"), repo=repo, clock=clock)
    ana = _PlanActor(dev_app, timezone_name="UTC")
    keys = {"p256dh": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFg", "auth": "UUxI4O8-FbRouAevSmBQ6o"}

    valid_non_prod = (
        "https://fcm.googleapis.com/fcm/send/token-1",
        "https://web.push.apple.com/QH123/token-2",
        "https://push.example.com/sub/ana-1",
        "https://push.example.test/sub/test-1",
        "http://localhost:8086/push/local-1",
        "http://127.0.0.1:9000/push/loopback-1",
        "http://testserver/push/inproc-1",
        "https://[::1]:8443/push/ipv6-loopback",
    )
    for url in valid_non_prod:
        ok = ana.post("/api/me/push-subscriptions", json={"endpoint": url, "keys": keys})
        assert ok.status_code == 200, f"Expected 200 in non-prod for {url}, got {ok.status_code}: {ok.text}"

    rejected_ssrf_and_malformed = (
        "https:///",
        "https://:443/sub",
        "https://user:pass@fcm.googleapis.com/fcm/send/1",
        "https://token@push.example.com/sub",
        "http://localhost.evil.com/pwn",
        "http://127.0.0.1.evil.com/pwn",
        "http://testserver.evil.com/pwn",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://metadata.google.internal./computeMetadata/v1/",
        "https://metadata/computeMetadata/v1/",
        "https://service.internal/push",
        "https://printer.local/push",
        "https://169.254.169.254/computeMetadata/v1/",
        "https://10.1.2.3/push",
        "https://172.16.0.1/push",
        "https://192.168.1.10/push",
        "https://100.64.0.1/push",
        "https://0.0.0.0/push",
        "https://[::]/push",
        "https://[fe80::1]/push",
        "https://[::ffff:169.254.169.254]/push",
        "https://224.0.0.1/push",
    )
    for bad_url in rejected_ssrf_and_malformed:
        res = ana.post("/api/me/push-subscriptions", json={"endpoint": bad_url, "keys": keys})
        assert res.status_code == 422, f"Expected 422 for {bad_url}, got {res.status_code}: {res.text}"

    assert {s.endpoint for s in repo.list_push_subscriptions(ana.user_id)} == set(valid_non_prod)

    # Production mode: reject all http:// and loopback/local hosts while accepting public HTTPS push endpoints
    prod_cfg = AppConfig(
        app_env="production",
        local_dev_auth=False,
        session_secret_key="prod_sess_key_0123456789abcdef",
        csrf_secret_key="prod_csrf_key_0123456789abcdef",
        google_oauth_client_id="stride-prod.apps.googleusercontent.com",
        google_oauth_client_secret="stride-prod-secret-0123456789",
        bootstrap_admin_emails=("prod@example.com",),
        rate_limit_max_requests=2000,
    )
    prod_app = create_app(config=prod_cfg, repo=repo, clock=clock)
    prod_user = repo.upsert_user(User(user_id="user_prod", email="prod@example.com", name="Prod"))
    repo.initialize_user_defaults(prod_user.user_id)
    raw_sid, sess = prod_app.state.security.create_session(prod_user.user_id)
    prod_client = TestClient(prod_app, base_url="https://stride.example.com")
    prod_client.cookies.set(SESSION_COOKIE_NAME_HTTPS, raw_sid)
    prod_headers = {CSRF_HEADER_NAME: sess.csrf_token}

    for prod_ok_url in (
        "https://fcm.googleapis.com/fcm/send/prod-1",
        "https://web.push.apple.com/QH123/prod-2",
        "https://push.example.com/sub/prod-3",
        "https://push.example.test/sub/prod-4",
    ):
        r_ok = prod_client.post(
            "/api/me/push-subscriptions",
            json={"endpoint": prod_ok_url, "keys": keys},
            headers=prod_headers,
        )
        assert r_ok.status_code == 200, f"Expected 200 in prod for {prod_ok_url}, got {r_ok.status_code}"

    for prod_bad_url in (
        "http://localhost:8086/push/1",
        "http://127.0.0.1:9000/push/1",
        "http://testserver/push/1",
        "https://127.0.0.1:8443/push/1",
        "https://[::1]:8443/push/1",
        "https://localhost/push/1",
        "https://testserver/push/1",
    ):
        r_bad = prod_client.post(
            "/api/me/push-subscriptions",
            json={"endpoint": prod_bad_url, "keys": keys},
            headers=prod_headers,
        )
        assert r_bad.status_code == 422, f"Expected 422 in prod for {prod_bad_url}, got {r_bad.status_code}"
