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
"""M2 tests for timezone clock resolution, two-tap quick logging, idempotency, avoid Kept/slip, timers, tasks, and undo."""

from __future__ import annotations

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from stride.clock import FixedClock, validate_timezone
from stride.config import AppConfig
from stride.main import create_app
from stride.models import (
    ID_RE,
    Activity,
    Goal,
    GoalPhase,
    Household,
    Measurement,
    Membership,
    Metric,
    TaskRequest,
)
from stride.security import CSRF_HEADER_NAME
from stride.services.calendar_service import (
    build_google_calendar_url,
    build_ics_document,
    resolve_calendar_block,
)
from stride.services.consistency_service import next_monotonic_id
from stride.storage.base import StrideRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m2-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m2-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _AuthActor:
    """Thin TestClient wrapper maintaining session cookie and X-CSRF-Token header."""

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
        body = resp.json()
        self.user_id = body["user"]["user_id"]
        self.csrf_token: str = body["csrf_token"]

    def get(self, path: str) -> Any:
        return self.client.get(path)

    def post(self, path: str, json: dict[str, Any] | None = None) -> Any:
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers={CSRF_HEADER_NAME: self.csrf_token},
        )

    def categories_by_name(self) -> dict[str, dict[str, Any]]:
        me = self.get("/api/me")
        assert me.status_code == 200, me.text
        return {c["name"]: c for c in me.json()["categories"]}


def test_clock_sao_paulo_2330_resolves_local_date_vs_utc(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-23T02:30:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(
        app,
        user_id="user_ana",
        email="ana@example.com",
        name="Ana",
        timezone_name="America/Sao_Paulo",
    )
    utc_user = _AuthActor(
        app,
        user_id="user_utc",
        email="utc@example.com",
        name="UTC User",
        timezone_name="UTC",
    )

    today_sp = ana.get("/api/today").json()
    today_utc = utc_user.get("/api/today").json()
    assert today_sp["local_date"] == "2026-11-22"
    assert today_sp["local_time"] == "23:30"
    assert today_utc["local_date"] == "2026-11-23"
    assert today_utc["local_time"] == "02:30"

    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    log_res = ana.post(
        "/api/log",
        json={"category_id": self_id, "minutes": 20, "idempotency_key": "sp-2330-k1"},
    )
    assert log_res.status_code == 200, log_res.text
    assert log_res.json()["entry"]["local_date"] == "2026-11-22"
    assert log_res.json()["logged_late"] is False


def test_clock_multi_timezone_crossing_la_tokyo_and_invalid_tz(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T15:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app, timezone_name="America/Los_Angeles")

    today_la = ana.get("/api/today").json()
    assert today_la["local_date"] == "2026-11-22"
    assert today_la["local_time"] == "07:00"

    assert ana.post("/api/me/settings", json={"timezone": "Asia/Tokyo"}).status_code == 200
    today_tyo = ana.get("/api/today").json()
    assert today_tyo["local_date"] == "2026-11-23"
    assert today_tyo["local_time"] == "00:00"

    with pytest.raises(ValueError, match="timezone"):
        validate_timezone("Invalid/Zone")
    assert ana.post("/api/me/settings", json={"timezone": "Invalid/Zone"}).status_code == 422


def test_log_requires_valid_owned_category_id_422(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")
    eri_cat = eri.categories_by_name()["Core work"]["category_id"]

    for bad_payload in (
        {"minutes": 15, "idempotency_key": "missing-cat"},
        {"category_id": "", "minutes": 15, "idempotency_key": "blank-cat"},
        {"category_id": "cat_ghost", "minutes": 15, "idempotency_key": "ghost-cat"},
        {"category_id": eri_cat, "minutes": 15, "idempotency_key": "foreign-cat"},
    ):
        resp = ana.post("/api/log", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}"


def test_two_tap_duration_count_yes_no_and_done_remaining_minutes(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    water = ana.post(
        "/api/activities",
        json={"title": "Hydration", "category_id": self_id, "kind": "count", "daily_target": 8},
    ).json()["activity"]
    vitamins = ana.post(
        "/api/activities",
        json={"title": "Vitamins", "category_id": self_id, "kind": "yes_no", "daily_target": 1},
    ).json()["activity"]

    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 15, "idempotency_key": "g-15"},
    ).status_code == 200
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "g-30"},
    ).status_code == 200

    done_gym = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "g-done"},
    )
    assert done_gym.status_code == 200
    assert done_gym.json()["entry"]["minutes"] == 15

    assert ana.post(
        "/api/log",
        json={"activity_id": water["activity_id"], "category_id": self_id, "count_value": 3, "idempotency_key": "w-3"},
    ).status_code == 200
    vit_res = ana.post(
        "/api/log",
        json={"activity_id": vitamins["activity_id"], "category_id": self_id, "outcome": "done", "idempotency_key": "v-1"},
    )
    assert vit_res.status_code == 200
    assert vit_res.json()["points_awarded"] == 15

    today = ana.get("/api/today").json()
    by_title = {a["title"]: a for a in today["activities"]}
    assert by_title["Gym"]["logged_today_minutes"] == 60
    assert by_title["Gym"]["is_met_today"] is True
    assert by_title["Hydration"]["logged_today_count"] == 3
    assert by_title["Hydration"]["is_met_today"] is False
    assert by_title["Vitamins"]["is_met_today"] is True


def test_log_minutes_bounds_and_zero_duration_rejected_422(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    for idx, bad_minutes in enumerate((-5, 1441, 0, True)):
        resp = ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": bad_minutes,
                "outcome": "logged",
                "idempotency_key": f"bad-min-{idx}",
            },
        )
        assert resp.status_code == 422


def test_idempotency_key_deduplication_and_cross_tenant_isolation(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")

    ana_cat = ana.categories_by_name()["Self-improvement"]["category_id"]
    eri_cat = eri.categories_by_name()["Self-improvement"]["category_id"]
    ana_gym = ana.post(
        "/api/activities",
        json={"title": "Gym A", "category_id": ana_cat, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    eri_gym = eri.post(
        "/api/activities",
        json={"title": "Gym B", "category_id": eri_cat, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    first = ana.post(
        "/api/log",
        json={"activity_id": ana_gym["activity_id"], "category_id": ana_cat, "minutes": 30, "idempotency_key": "idem-1"},
    ).json()
    second = ana.post(
        "/api/log",
        json={"activity_id": ana_gym["activity_id"], "category_id": ana_cat, "minutes": 30, "idempotency_key": "idem-1"},
    ).json()
    peer = eri.post(
        "/api/log",
        json={"activity_id": eri_gym["activity_id"], "category_id": eri_cat, "minutes": 15, "idempotency_key": "idem-1"},
    ).json()

    assert first["deduplicated"] is False
    assert first["points_awarded"] == 30
    assert second["deduplicated"] is True
    assert second["points_awarded"] == 0
    assert second["entry"]["entry_id"] == first["entry"]["entry_id"]
    assert ana.get("/api/today").json()["activities"][0]["logged_today_minutes"] == 30
    assert ana.get("/api/today").json()["total_points"] == 30

    assert peer["deduplicated"] is False
    assert peer["entry"]["entry_id"] != first["entry"]["entry_id"]


def test_backdating_gate_future_and_3d_422_vs_1d_pts_vs_2d_zero_pts(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-19T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    reading = ana.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]

    clock.set_utc("2026-11-22T12:00:00Z")
    assert ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "local_date": "2026-11-23", "idempotency_key": "bd-fut"},
    ).status_code == 422
    assert ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "local_date": "2026-11-19", "idempotency_key": "bd-3d"},
    ).status_code == 422

    # 2 days ago (-2d) meets the sole due activity on 2026-11-20, yet earns strictly 0 points (zero bonus too)
    late_2d = ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "local_date": "2026-11-20", "idempotency_key": "bd-2d"},
    ).json()
    assert late_2d["logged_late"] is True
    assert late_2d["entry"]["logged_late"] is True
    assert late_2d["points_awarded"] == 0
    assert ana.get("/api/me").json()["total_points"] == 0
    rollup_2d = repo.get_daily_rollup(ana.user_id, "2026-11-20", self_id)
    assert rollup_2d is not None and rollup_2d.logged_minutes == 30

    # Yesterday (-1d) earns activity points + all_due_met_bonus (30 + 20 = 50)
    late_1d = ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "local_date": "2026-11-21", "idempotency_key": "bd-1d"},
    ).json()
    assert late_1d["logged_late"] is True
    assert late_1d["points_awarded"] == 50


def test_avoid_activity_daily_idempotent_kept_across_distinct_keys(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    k1 = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "k1"},
    ).json()
    k2 = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "k2"},
    ).json()

    assert k1["deduplicated"] is False
    assert k1["points_awarded"] == 35  # 15 check + 20 all_due_met_bonus
    assert k2["deduplicated"] is True
    assert k2["points_awarded"] == 0
    assert k2["entry"]["entry_id"] == k1["entry"]["entry_id"]

    active_entries = repo.list_time_entries(ana.user_id, activity_id=no_sugar["activity_id"], include_undone=False)
    assert len(active_entries) == 1
    card = ana.get("/api/today").json()["activities"][0]
    assert card["is_met_today"] is True
    assert card["current_streak"] == 1


def test_avoid_activity_log_slip_resets_streak_and_outcome_kind_guards_422(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-19T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    for day in range(3):
        assert ana.post(
            "/api/log",
            json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": f"ns-d{day}"},
        ).status_code == 200
        clock.advance(days=1)

    # Day 4: log Kept first, then Log slip on the same day
    assert ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "ns-d3-kept"},
    ).status_code == 200
    slip = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "ns-d3-slip"},
    )
    assert slip.status_code == 200
    assert slip.json()["points_awarded"] == 0

    today = ana.get("/api/today").json()
    ns_card = next(a for a in today["activities"] if a["activity_id"] == no_sugar["activity_id"])
    assert ns_card["today_outcome"] == "slip"
    assert ns_card["is_met_today"] is False
    assert ns_card["current_streak"] == 0

    # Invalid outcome/kind combinations -> 422
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "outcome": "slip", "idempotency_key": "bad-1"},
    ).status_code == 422
    assert ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "outcome": "kept", "idempotency_key": "bad-2"},
    ).status_code == 422
    assert ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "logged", "idempotency_key": "bad-3"},
    ).status_code == 422
    assert ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": self_id, "outcome": "kept", "minutes": 10, "idempotency_key": "bad-4"},
    ).status_code == 422


def test_minimum_two_minute_version_preserves_streak_without_faking_target(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-21T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    walk = ana.post(
        "/api/activities",
        json={
            "title": "Morning run",
            "category_id": self_id,
            "kind": "duration",
            "daily_target": 30,
            "minimum_version": "2-min walk",
        },
    ).json()["activity"]

    assert ana.post(
        "/api/log",
        json={"activity_id": walk["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "min-1"},
    ).status_code == 200
    clock.advance(days=1)

    min_res = ana.post(
        "/api/log",
        json={"activity_id": walk["activity_id"], "category_id": self_id, "outcome": "minimum", "idempotency_key": "min-2"},
    )
    assert min_res.status_code == 200
    assert min_res.json()["entry"]["minutes"] == 2

    card = ana.get("/api/today").json()["activities"][0]
    assert card["logged_today_minutes"] == 2
    assert card["is_met_today"] is False
    assert card["current_streak"] == 2
    rollup = sqlite_repo.get_daily_rollup(ana.user_id, "2026-11-22", self_id)
    assert rollup is not None and rollup.logged_minutes == 2


def test_activity_timestamp_timer_started_at_computes_minutes_and_rejects_future(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    ok = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "started_at": "2026-11-22T11:45:00Z",
            "idempotency_key": "timer-15m",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["entry"]["minutes"] == 15

    future = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "started_at": "2026-11-22T13:00:00Z",
            "idempotency_key": "timer-fut",
        },
    )
    assert future.status_code == 422


def test_hard_task_10_min_timer_no_ticks_599s_vs_600s_and_idempotent_finish(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    normal_task = ana.post(
        "/api/tasks",
        json={"title": "Normal", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": False},
    ).json()["task"]
    assert ana.post(f"/api/tasks/{normal_task['task_id']}/hard-timer", json={"action": "start"}).status_code == 422

    hard_task = ana.post(
        "/api/tasks",
        json={"title": "Hard Migration", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    tid = hard_task["task_id"]

    assert ana.post(
        f"/api/tasks/{tid}/hard-timer",
        json={"action": "start", "started_at": "2026-11-22T10:05:00Z"},
    ).status_code == 422
    assert ana.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"}).status_code == 422

    start_res = ana.post(f"/api/tasks/{tid}/hard-timer", json={"action": "start"})
    assert start_res.status_code == 200
    assert start_res.json()["points_awarded"] == 0

    clock.advance(seconds=599)
    early = ana.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"}).json()
    assert early["timer_completed"] is False
    assert early["elapsed_seconds"] == 599.0
    assert early["points_awarded"] == 0

    clock.advance(seconds=1)
    done_1 = ana.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"}).json()
    assert done_1["timer_completed"] is True
    assert done_1["elapsed_seconds"] == 600.0
    assert done_1["points_awarded"] == 10

    done_2 = ana.post(f"/api/tasks/{tid}/hard-timer", json={"action": "finish"}).json()
    assert done_2["timer_completed"] is True
    assert done_2["points_awarded"] == 0


def test_task_create_requires_category_and_enforces_single_hard_task_per_day(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")

    work_id = ana.categories_by_name()["Core work"]["category_id"]
    eri_cat = eri.categories_by_name()["Core work"]["category_id"]

    assert ana.post("/api/tasks", json={"title": "Missing cat"}).status_code == 422
    assert ana.post("/api/tasks", json={"title": "Foreign cat", "category_id": eri_cat}).status_code == 422

    first_hard = ana.post(
        "/api/tasks",
        json={"title": "Hard 1", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    )
    assert first_hard.status_code == 200
    second_hard = ana.post(
        "/api/tasks",
        json={"title": "Hard 2", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    )
    assert second_hard.status_code == 422


def test_task_postpone_requires_reason_code_422_and_increments_carry_over(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    task = ana.post(
        "/api/tasks",
        json={"title": "Tax prep", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    tid = task["task_id"]

    assert ana.post(f"/api/tasks/{tid}/postpone", json={"to_date": "2026-11-23"}).status_code == 422
    assert ana.post(
        f"/api/tasks/{tid}/postpone",
        json={"to_date": "2026-11-23", "reason_code": "invalid_excuse"},
    ).status_code == 422

    p1 = ana.post(
        f"/api/tasks/{tid}/postpone",
        json={"to_date": "2026-11-23", "reason_code": "avoiding_discomfort"},
    ).json()["task"]
    assert p1["carry_over_count"] == 1
    assert p1["planned_date"] == "2026-11-23"

    p2 = ana.post(
        f"/api/tasks/{tid}/postpone",
        json={"to_date": "2026-11-24", "reason_code": "low energy"},
    ).json()["task"]
    assert p2["carry_over_count"] == 2
    assert p2["postponements"][1]["reason_code"] == "low_energy"


def test_task_complete_standard_10_pts_vs_hard_task_20_pts_conservation(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    std = ana.post(
        "/api/tasks",
        json={"title": "Standard", "category_id": work_id, "planned_date": "2026-11-22", "estimated_minutes": 25},
    ).json()["task"]
    hard_direct = ana.post(
        "/api/tasks",
        json={"title": "Hard Direct", "category_id": work_id, "planned_date": "2026-11-22", "is_hard_task": True},
    ).json()["task"]
    hard_timed = ana.post(
        "/api/tasks",
        json={"title": "Hard Timed", "category_id": work_id, "planned_date": "2026-11-23", "is_hard_task": True},
    ).json()["task"]

    r_std = ana.post(f"/api/tasks/{std['task_id']}/complete", json={"idempotency_key": "c-std"}).json()
    assert r_std["points_awarded"] == 10
    rollup = repo.get_daily_rollup(ana.user_id, "2026-11-22", work_id)
    assert rollup is not None and rollup.logged_minutes == 25

    r_hd = ana.post(f"/api/tasks/{hard_direct['task_id']}/complete", json={"idempotency_key": "c-hd"}).json()
    assert r_hd["points_awarded"] == 20
    # Repeat completion is idempotent
    r_hd_dup = ana.post(f"/api/tasks/{hard_direct['task_id']}/complete", json={"idempotency_key": "c-hd-2"}).json()
    assert r_hd_dup["points_awarded"] == 0

    clock.advance(days=1)
    assert ana.post(f"/api/tasks/{hard_timed['task_id']}/hard-timer", json={"action": "start"}).status_code == 200
    clock.advance(minutes=10)
    r_timer = ana.post(f"/api/tasks/{hard_timed['task_id']}/hard-timer", json={"action": "finish"}).json()
    r_ht = ana.post(f"/api/tasks/{hard_timed['task_id']}/complete", json={"idempotency_key": "c-ht"}).json()
    assert r_timer["points_awarded"] == 10
    assert r_ht["points_awarded"] == 10
    assert r_timer["points_awarded"] + r_ht["points_awarded"] == 20


def test_undo_entry_404_cross_tenant_and_reverses_rollup_and_all_due_bonus(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    reading = ana.post(
        "/api/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]

    l1 = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 60, "idempotency_key": "u-gym"},
    ).json()
    assert l1["points_awarded"] == 60
    l2 = ana.post(
        "/api/log",
        json={"activity_id": reading["activity_id"], "category_id": self_id, "minutes": 30, "idempotency_key": "u-read"},
    ).json()
    assert l2["points_awarded"] == 50  # 30 + 20 all_due_met_bonus
    assert l2["total_points"] == 110
    read_eid = l2["entry"]["entry_id"]

    assert ana.post("/api/log/ent_nonexistent/undo").status_code == 404
    assert eri.post(f"/api/log/{read_eid}/undo").status_code == 404

    u1 = ana.post(f"/api/log/{read_eid}/undo")
    assert u1.status_code == 200
    assert u1.json()["points_reversed"] == 50
    assert u1.json()["total_points"] == 60

    u2 = ana.post(f"/api/log/{read_eid}/undo")
    assert u2.status_code == 200
    assert u2.json()["points_reversed"] == 0

    rollup = repo.get_daily_rollup(ana.user_id, "2026-11-22", self_id)
    assert rollup is not None and rollup.logged_minutes == 60


def test_undo_over_cap_partial_and_surplus_entries_preserves_cap_invariant(sqlite_repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    e_a = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 40, "idempotency_key": "oc-a"},
    ).json()
    assert e_a["points_awarded"] == 40

    e_b = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 40, "idempotency_key": "oc-b"},
    ).json()
    assert e_b["points_awarded"] == 40  # 20 remaining cap + 20 all_due_met_bonus = 80 total

    e_surplus = ana.post(
        "/api/log",
        json={"activity_id": gym["activity_id"], "category_id": self_id, "minutes": 25, "idempotency_key": "oc-c"},
    ).json()
    assert e_surplus["points_awarded"] == 0

    # Undoing 0-pt surplus while 80m remains keeps 80 pts
    u_surplus = ana.post(f"/api/log/{e_surplus['entry']['entry_id']}/undo").json()
    assert u_surplus["points_reversed"] == 0
    assert u_surplus["total_points"] == 80

    # Undoing Entry A (40m) leaves 40m (< 60m target), reversing 20 cap pts + 20 bonus = 40 pts reversed -> 40 pts net
    u_a = ana.post(f"/api/log/{e_a['entry']['entry_id']}/undo").json()
    assert u_a["points_reversed"] == 40
    assert u_a["total_points"] == 40
    assert sum(ev.points for ev in sqlite_repo.list_score_events(ana.user_id)) == 40


def test_today_endpoint_praise_tones_new_records_inbox_count_and_due_metrics(repo: StrideRepository) -> None:
    clock = FixedClock("2026-10-20T09:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    run_5k = ana.post(
        "/api/activities",
        json={"title": "5K Run", "category_id": self_id, "kind": "duration", "daily_target": 120},
    ).json()["activity"]

    # Seed household + pending inbox TaskRequest + active Goal & 4 cadence Metrics directly via repository
    hh = repo.upsert_household(Household(name="Santos Home", created_by_user_id=eri.user_id))
    repo.upsert_membership(Membership(household_id=hh.household_id, user_id=eri.user_id, role="admin"))
    repo.upsert_membership(Membership(household_id=hh.household_id, user_id=ana.user_id, role="member"))
    repo.upsert_task_request(
        TaskRequest(
            household_id=hh.household_id,
            sender_user_id=eri.user_id,
            sender_name="Eri",
            recipient_user_id=ana.user_id,
            title="Pick up fruit",
            estimated_minutes=20,
            suggested_date="2026-10-20",
        )
    )

    goal = repo.upsert_goal(
        ana.user_id,
        Goal(user_id=ana.user_id, title="Endurance", why="10K", target_date="2027-03-01"),
    )
    metric_by_cad: dict[str, Metric] = {}
    for cad in ("daily", "weekly", "every_two_weeks", "monthly"):
        m = repo.upsert_metric(
            ana.user_id,
            Metric(
                goal_id=goal.goal_id,
                user_id=ana.user_id,
                name=f"Metric-{cad}",
                unit="u",
                direction="increase",
                baseline=10.0,
                target=50.0,
                cadence=cad,
            ),
        )
        metric_by_cad[cad] = m
        repo.add_measurement(
            ana.user_id,
            Measurement(
                metric_id=m.metric_id,
                goal_id=goal.goal_id,
                user_id=ana.user_id,
                value=15.0,
                local_date="2026-10-20",
            ),
        )

    # First log triggers `new_records`, and praise messages across 3 tones share identical digit order
    praise_digits: list[list[str]] = []
    praise_texts: list[str] = []
    for idx, tone in enumerate(("supportive", "balanced", "direct")):
        assert ana.post("/api/me/settings", json={"tone": tone}).status_code == 200
        res = ana.post(
            "/api/log",
            json={
                "activity_id": run_5k["activity_id"],
                "category_id": self_id,
                "minutes": 15,
                "idempotency_key": f"tone-log-{idx}",
            },
        ).json()
        if idx == 0:
            assert len(res["new_records"]) >= 1
        praise_texts.append(res["praise_message"])
        # Compare `[label_digits, minutes, points_awarded]` (first 3 numeric tokens; total_points grows by +15/call)
        praise_digits.append(re.findall(r"\d+", res["praise_message"])[:3])

    assert praise_digits[0] == praise_digits[1] == praise_digits[2] == ["5", "15", "15"]
    assert len(set(praise_texts)) == 3

    # Verify inbox_pending_count and exact day-delta cadence prompts (1d, 7d, 14d, 30d)
    today_0 = ana.get("/api/today").json()
    assert today_0["inbox_pending_count"] == 1
    assert today_0["due_measurements"] == []

    # 14 days later (2026-11-03 crosses calendar month boundary, yet monthly requires >= 30d!)
    clock.set_utc("2026-11-03T09:00:00Z")
    due_14d = {d["cadence"] for d in ana.get("/api/today").json()["due_measurements"]}
    assert due_14d == {"daily", "weekly", "every_two_weeks"}

    clock.set_utc("2026-11-19T09:00:00Z")
    due_30d = {d["cadence"] for d in ana.get("/api/today").json()["due_measurements"]}
    assert due_30d == {"daily", "weekly", "every_two_weeks", "monthly"}


def test_same_second_fixed_clock_logs_preserve_fifo_order_and_today_outcome(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T14:30:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    minted = [next_monotonic_id("ent", suffix="p1") for _ in range(32)]
    assert all(ID_RE.fullmatch(mid) is not None and len(mid) <= 64 for mid in minted)
    assert minted == sorted(minted)

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    batch = [
        {
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "idem-fifo-1",
            "source": "offline_replay",
        },
        {
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 28,
            "outcome": "logged",
            "idempotency_key": "idem-fifo-2",
            "source": "offline_replay",
        },
        {
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 30,
            "outcome": "done",
            "idempotency_key": "idem-fifo-3",
            "source": "offline_replay",
        },
        {
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "idem-fifo-4",
            "source": "offline_replay",
        },
    ]
    for item in batch:
        res = ana.post("/api/log", json=item)
        assert res.status_code == 200, res.text
        assert res.json()["deduplicated"] is False

    exported = ana.get("/api/me/export").json()
    active_keys = [
        e["idempotency_key"] for e in exported["time_entries"] if e.get("undone_at") is None
    ]
    assert active_keys == ["idem-fifo-1", "idem-fifo-2", "idem-fifo-3", "idem-fifo-4"]

    gym_card = next(
        a
        for a in ana.get("/api/today").json()["activities"]
        if a["activity_id"] == gym["activity_id"]
    )
    assert gym_card["today_outcome"] == "done"


def test_duration_zero_minute_done_rejected_422_and_already_met_done_undo_clears_met(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    # Case 1a: explicit minutes=0 on duration outcome="done" is strictly rejected (422)
    zero_done = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "outcome": "done",
            "minutes": 0,
            "idempotency_key": "zero-min-done",
        },
    )
    assert zero_done.status_code == 422

    # Case 1b: log 60m (+80 pts) -> tap Done(minutes=None) -> Undo(60m) restores 0 pts and is_met_today=False
    log_60 = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 60,
            "idempotency_key": "gym-60",
        },
    ).json()
    assert log_60["points_awarded"] == 80

    done_after_60 = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "outcome": "done",
            "idempotency_key": "done-after-60",
        },
    )
    assert done_after_60.status_code == 200, done_after_60.text
    assert done_after_60.json()["deduplicated"] is True
    assert done_after_60.json()["points_awarded"] == 0

    undo_res = ana.post(f"/api/log/{log_60['entry']['entry_id']}/undo")
    assert undo_res.status_code == 200
    assert undo_res.json()["points_reversed"] == 80
    assert undo_res.json()["total_points"] == 0

    today = ana.get("/api/today").json()
    card = today["activities"][0]
    assert card["logged_today_minutes"] == 0
    assert card["today_outcome"] is None
    assert card["is_met_today"] is False
    assert card["current_streak"] == 0
    assert today["discipline_score"] == 0

    # Replaying the bound Done idempotency_key after undo remains deduplicated with 0 points
    replay_done = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "outcome": "done",
            "idempotency_key": "done-after-60",
        },
    ).json()
    assert replay_done["deduplicated"] is True
    assert replay_done["points_awarded"] == 0


def test_secondary_avoid_kept_binds_idempotency_key_across_undo_and_midnight(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T23:50:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    no_sugar = ana.post(
        "/api/activities",
        json={"title": "No sugar", "category_id": self_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]

    k1 = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "kept-k1",
        },
    ).json()
    k2 = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "kept-k2",
        },
    ).json()
    assert k1["deduplicated"] is False and k1["points_awarded"] == 35
    assert k2["deduplicated"] is True and k2["points_awarded"] == 0
    assert k2["entry"]["entry_id"] == k1["entry"]["entry_id"]

    exported = ana.get("/api/me/export").json()
    active_kept = [
        e
        for e in exported["time_entries"]
        if e["activity_id"] == no_sugar["activity_id"]
        and e["outcome"] == "kept"
        and e.get("undone_at") is None
    ]
    assert len(active_kept) == 1

    # Undo k1 and replay k2 on the same day -> k2 remains bound and awards 0 points
    u1 = ana.post(f"/api/log/{k1['entry']['entry_id']}/undo").json()
    assert u1["points_reversed"] == 35 and u1["total_points"] == 0

    k2_after_undo = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "kept-k2",
        },
    ).json()
    assert k2_after_undo["deduplicated"] is True
    assert k2_after_undo["points_awarded"] == 0
    assert ana.get("/api/me").json()["total_points"] == 0

    # Advance past UTC midnight and replay k2 (with local_date omitted) -> still deduplicated
    clock.advance(minutes=20)
    k2_next_day = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "kept-k2",
        },
    ).json()
    assert k2_next_day["deduplicated"] is True
    assert k2_next_day["points_awarded"] == 0
    assert ana.get("/api/me").json()["total_points"] == 0


def test_activity_timer_rejects_subsecond_and_one_second_future_started_at_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T14:30:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    for idx, fut_ts in enumerate(("2026-11-22T14:30:00.500Z", "2026-11-22T14:30:01Z")):
        resp = ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "started_at": fut_ts,
                "idempotency_key": f"fut-timer-{idx}",
            },
        )
        assert resp.status_code == 422

    exact_now = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "started_at": "2026-11-22T14:30:00Z",
            "idempotency_key": "now-timer-ok",
        },
    )
    assert exact_now.status_code == 200
    assert exact_now.json()["entry"]["minutes"] == 1


def test_count_activity_minimum_version_defaults_zero_count_without_faking_target(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-21T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    plunge = ana.post(
        "/api/activities",
        json={
            "title": "Cold Plunge",
            "category_id": self_id,
            "kind": "count",
            "daily_target": 1,
            "minimum_version": "30-sec cold rinse",
        },
    ).json()["activity"]

    assert ana.post(
        "/api/log",
        json={
            "activity_id": plunge["activity_id"],
            "category_id": self_id,
            "count_value": 1,
            "outcome": "done",
            "idempotency_key": "cp-d1",
        },
    ).status_code == 200
    clock.advance(days=1)

    min_res = ana.post(
        "/api/log",
        json={
            "activity_id": plunge["activity_id"],
            "category_id": self_id,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "cp-d2-min",
        },
    )
    assert min_res.status_code == 200, min_res.text
    assert min_res.json()["entry"]["count_value"] == 0
    assert min_res.json()["points_awarded"] == 2

    card = ana.get("/api/today").json()["activities"][0]
    assert card["logged_today_count"] == 0
    assert card["is_met_today"] is False
    assert card["current_streak"] == 2


def test_today_consistency_7d_preserves_duration_logged_and_target_minutes_and_hours(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]
    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]

    for day in range(7):
        mins = 60 if day == 6 else 45
        assert ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": mins,
                "idempotency_key": f"c7-hrs-{day}",
            },
        ).status_code == 200
        if day < 6:
            clock.advance(days=1)

    today_c7 = ana.get("/api/today").json()["activities"][0]["consistency_7d"]
    me_c7 = ana.get("/api/me").json()["consistency_7d"][0]
    assert today_c7["days_met"] == 1
    assert today_c7["days_due"] == 7
    assert today_c7["logged_minutes"] == me_c7["logged_minutes"] == 330
    assert today_c7["target_minutes"] == me_c7["target_minutes"] == 420
    assert today_c7["logged_hours"] == me_c7["logged_hours"] == 5.5
    assert today_c7["target_hours"] == me_c7["target_hours"] == 7.0


def test_log_rejects_simultaneous_activity_and_task_422_and_complete_task_binds_secondary_alias(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    cats = ana.categories_by_name()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    task = ana.post(
        "/api/tasks",
        json={
            "title": "Quarterly Report",
            "category_id": work_id,
            "planned_date": "2026-11-22",
            "estimated_minutes": 25,
        },
    ).json()["task"]
    tid = task["task_id"]

    # 1. Simultaneous non-null activity_id and task_id -> HTTP 422 (even with unowned/missing IDs)
    for idx, t_candidate in enumerate((tid, "tsk_missing_or_foreign")):
        hybrid_res = ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "task_id": t_candidate,
                "category_id": self_id,
                "minutes": 15,
                "idempotency_key": f"hybrid-422-{idx}",
            },
        )
        assert hybrid_res.status_code == 422

    assert repo.list_time_entries(ana.user_id, include_undone=True) == []

    # 2. Whitespace-only idempotency_key on complete_task -> HTTP 422 (never 500)
    assert ana.post(f"/api/tasks/{tid}/complete", json={"idempotency_key": "   "}).status_code == 422

    # 3. Complete task with key tc-k1, then call complete_task while done with secondary key tc-k2
    c1 = ana.post(f"/api/tasks/{tid}/complete", json={"idempotency_key": "tc-k1"}).json()
    assert c1["points_awarded"] == 10
    assert c1["task"]["status"] == "done"
    e1_id = c1["entry"]["entry_id"]

    c2 = ana.post(f"/api/tasks/{tid}/complete", json={"idempotency_key": "tc-k2"}).json()
    assert c2["points_awarded"] == 0
    assert c2["entry"]["entry_id"] == e1_id
    assert repo.get_time_entry_by_idempotency_key(ana.user_id, "tc-k2") is not None

    rollup = repo.get_daily_rollup(ana.user_id, "2026-11-22", work_id)
    assert rollup is not None and rollup.logged_minutes == 25 and rollup.entry_count == 1
    assert len(repo.list_time_entries(ana.user_id, task_id=tid, include_undone=False)) == 1

    # 4. Undo canonical entry e1 -> task reverts to todo (0 pts), and replaying bound tc-k2 remains a no-op
    u1 = ana.post(f"/api/log/{e1_id}/undo").json()
    assert u1["points_reversed"] == 10 and u1["total_points"] == 0
    stored_after_undo = repo.get_task(ana.user_id, tid)
    assert stored_after_undo is not None and stored_after_undo.status == "todo"

    c2_replay = ana.post(f"/api/tasks/{tid}/complete", json={"idempotency_key": "tc-k2"}).json()
    assert c2_replay["points_awarded"] == 0
    assert c2_replay["entry"]["entry_id"] == e1_id
    stored_after_replay = repo.get_task(ana.user_id, tid)
    assert stored_after_replay is not None and stored_after_replay.status == "todo"
    assert ana.get("/api/me").json()["total_points"] == 0

    # 5. Re-completing with omitted (None) idempotency_key mints next_monotonic_id("tcomp") cleanly
    c3 = ana.post(f"/api/tasks/{tid}/complete", json={}).json()
    assert c3["points_awarded"] == 10
    assert c3["task"]["status"] == "done"
    assert c3["entry"]["idempotency_key"].startswith("tcomp_")
    assert ana.get("/api/me").json()["total_points"] == 10


def test_task_goal_id_404_phase_id_validation_and_category_none_logging_and_calendar_export(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-22T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com")
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    ana_goal = repo.upsert_goal(
        ana.user_id,
        Goal(
            goal_id="goal_ana_marathon",
            user_id=ana.user_id,
            title="Sub-4h Marathon",
            why="Build endurance",
            target_date="2027-04-15",
            phases=[
                GoalPhase(
                    phase_id="phs_base",
                    title="Base",
                    start_date="2026-11-01",
                    end_date="2026-12-31",
                    order=1,
                ),
                GoalPhase(
                    phase_id="phs_build",
                    title="Build",
                    start_date="2027-01-01",
                    end_date="2027-03-15",
                    order=2,
                ),
            ],
        ),
    )
    eri_goal = repo.upsert_goal(
        eri.user_id,
        Goal(
            goal_id="goal_eri_private",
            user_id=eri.user_id,
            title="Eri Private Goal",
            why="Private",
            target_date="2027-05-01",
        ),
    )

    # 1. Unknown or foreign goal_id on POST /api/tasks -> HTTP 404
    assert (
        ana.post(
            "/api/tasks",
            json={"title": "Ghost goal task", "goal_id": "goal_nonexistent"},
        ).status_code
        == 404
    )
    assert (
        ana.post(
            "/api/tasks",
            json={"title": "Foreign goal task", "goal_id": eri_goal.goal_id},
        ).status_code
        == 404
    )

    # 2. phase_id without goal_id or unknown phase_id for owned goal -> HTTP 422
    assert (
        ana.post(
            "/api/tasks",
            json={"title": "Orphan phase", "category_id": work_id, "phase_id": "phs_base"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/tasks",
            json={
                "title": "Unknown phase",
                "goal_id": ana_goal.goal_id,
                "phase_id": "phs_unknown",
            },
        ).status_code
        == 422
    )

    # 3. Valid goal-linked task with category_id=None succeeds, auto-fills phase_label, completes (+10) & undoes (-10)
    goal_task_resp = ana.post(
        "/api/tasks",
        json={
            "title": "Register for half-marathon tune-up",
            "goal_id": ana_goal.goal_id,
            "phase_id": "phs_base",
            "planned_date": "2026-11-22",
            "estimated_minutes": 20,
        },
    )
    assert goal_task_resp.status_code == 200, goal_task_resp.text
    goal_task = goal_task_resp.json()["task"]
    assert goal_task["category_id"] is None
    assert goal_task["goal_id"] == ana_goal.goal_id
    assert goal_task["phase_id"] == "phs_base"
    assert goal_task["phase_label"] == "Base"

    comp = ana.post(
        f"/api/tasks/{goal_task['task_id']}/complete",
        json={"idempotency_key": "goal-task-comp-1"},
    )
    assert comp.status_code == 200, comp.text
    comp_body = comp.json()
    assert comp_body["points_awarded"] == 10
    assert comp_body["entry"]["category_id"] is None

    undone_task = ana.post(f"/api/log/{comp_body['entry']['entry_id']}/undo")
    assert undone_task.status_code == 200, undone_task.text
    assert undone_task.json()["points_reversed"] == 10
    assert undone_task.json()["total_points"] == 0

    # 4. Habit Activity with category_id=None logs, replays idempotently, updates HabitMonthRollup, and undoes cleanly
    catless_act = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_easy_run_nocat",
            user_id=ana.user_id,
            category_id=None,
            goal_id=ana_goal.goal_id,
            title="Easy Run",
            kind="duration",
            daily_target=40,
            schedule_mode="times_per_week",
            frequency_target=4,
            created_local_date="2026-11-01",
        ),
    )

    log_1 = ana.post(
        "/api/log",
        json={
            "activity_id": catless_act.activity_id,
            "minutes": 40,
            "idempotency_key": "nocat-run-1",
        },
    )
    assert log_1.status_code == 200, log_1.text
    log_1_body = log_1.json()
    assert log_1_body["entry"]["category_id"] is None
    assert log_1_body["deduplicated"] is False
    assert log_1_body["points_awarded"] == 60  # 40m + 20 all_due_met_bonus

    # Idempotency replay with category_id=None
    log_replay = ana.post(
        "/api/log",
        json={
            "activity_id": catless_act.activity_id,
            "category_id": None,
            "minutes": 40,
            "idempotency_key": "nocat-run-1",
        },
    )
    assert log_replay.status_code == 200
    assert log_replay.json()["deduplicated"] is True
    assert log_replay.json()["points_awarded"] == 0

    # HabitMonthRollup populated cleanly
    rollup = repo.get_habit_month_rollup(ana.user_id, catless_act.activity_id, "2026-11")
    assert rollup is not None
    assert "2026-11-22" in rollup.days
    assert rollup.days["2026-11-22"].logged_minutes == 40
    assert rollup.days["2026-11-22"].is_met is True

    # Undo reverses cleanly and preserves category_id=None safety
    undo_act = ana.post(f"/api/log/{log_1_body['entry']['entry_id']}/undo")
    assert undo_act.status_code == 200, undo_act.text
    assert undo_act.json()["points_reversed"] == 60
    assert undo_act.json()["total_points"] == 0

    # 5. calendar_service safely exports both category_id=None task and category_id=None activity
    ana_user = repo.get_user(ana.user_id)
    assert ana_user is not None
    task_block = resolve_calendar_block(
        repo=repo,
        clock=clock,
        user=ana_user,
        task_id=goal_task["task_id"],
        date_str="2026-11-22",
        start_hhmm="08:00",
    )
    assert "Stride task (Task)" in task_block.details
    assert "calendar.google.com/calendar/render" in build_google_calendar_url(task_block)
    assert "BEGIN:VEVENT" in build_ics_document(task_block, clock)

    act_block = resolve_calendar_block(
        repo=repo,
        clock=clock,
        user=ana_user,
        activity_id=catless_act.activity_id,
        date_str="2026-11-22",
        start_hhmm="06:30",
    )
    assert "Stride activity (Activity)" in act_block.details
    assert "calendar.google.com/calendar/render" in build_google_calendar_url(act_block)
    assert "BEGIN:VEVENT" in build_ics_document(act_block, clock)

