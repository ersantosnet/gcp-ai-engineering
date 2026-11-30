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
"""M3 tests for Goal CRUD, effort/avoid activity links, directional Metrics, 4 cadences, and Measurement bounds."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from stride.api.goals import _sanitize_nonfinite_json_data
from stride.clock import Clock, FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import MeasurementCreateRequest, Metric
from stride.security import CSRF_HEADER_NAME
from stride.services import goals_service
from stride.services.goals_service import (
    GoalsValidationError,
    build_shared_measurements_summary,
    compute_metric_progress_pct,
    record_measurement,
)
from stride.storage.base import StrideRepository
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m3-goals-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m3-goals-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _AuthActor:
    """TestClient wrapper maintaining session cookie and X-CSRF-Token header."""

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

    def first_category_id(self) -> str:
        me = self.get("/api/me")
        assert me.status_code == 200, me.text
        return str(me.json()["categories"][0]["category_id"])


def test_goal_crud_upsert_and_linked_duration_and_avoid_activities(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)
    cat_id = ana.first_category_id()

    gym_res = ana.post(
        "/api/activities",
        json={
            "title": "Gym",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert gym_res.status_code == 200, gym_res.text
    gym_id = gym_res.json()["activity"]["activity_id"]

    sugar_res = ana.post(
        "/api/activities",
        json={
            "title": "No refined sugar",
            "category_id": cat_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert sugar_res.status_code == 200, sugar_res.text
    sugar_id = sugar_res.json()["activity"]["activity_id"]

    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym_id,
                "category_id": cat_id,
                "minutes": 60,
                "outcome": "logged",
                "idempotency_key": "gym-d1",
            },
        ).status_code
        == 200
    )
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": sugar_id,
                "category_id": cat_id,
                "outcome": "kept",
                "idempotency_key": "sugar-d1",
            },
        ).status_code
        == 200
    )

    create_res = ana.post(
        "/api/goals",
        json={
            "title": "Feel energized",
            "why": "Keep up with family hikes",
            "target_date": "2026-12-31",
            "linked_activity_ids": [gym_id, sugar_id, gym_id],
        },
    )
    assert create_res.status_code == 200, create_res.text
    created_goal = create_res.json()["goal"]
    goal_id = created_goal["goal_id"]
    created_at = created_goal["created_at"]
    assert created_goal["linked_activity_ids"] == [gym_id, sugar_id]

    detail_res = ana.get(f"/api/goals/{goal_id}")
    assert detail_res.status_code == 200, detail_res.text
    detail = detail_res.json()
    linked = {a["activity_id"]: a for a in detail["linked_activities"]}
    assert linked[gym_id]["consistency_7d_pct"] == 100
    assert linked[gym_id]["consistency_30d_pct"] == 100
    assert linked[gym_id]["current_streak"] == 1
    assert linked[sugar_id]["kind"] == "avoid"
    assert linked[sugar_id]["consistency_7d_pct"] == 100
    assert linked[sugar_id]["current_streak"] == 1

    clock.advance(days=1)
    upd_res = ana.post(
        "/api/goals",
        json={
            "goal_id": goal_id,
            "title": "Feel energized & strong",
            "why": "Updated motivation",
            "target_date": "2026-12-31",
            "linked_activity_ids": [gym_id, sugar_id],
        },
    )
    assert upd_res.status_code == 200, upd_res.text
    assert upd_res.json()["goal"]["title"] == "Feel energized & strong"
    assert upd_res.json()["goal"]["created_at"] == created_at

    # Log a slip on the avoid activity on day 2 -> resets streak to 0 and drops 7d consistency to 50%
    slip_res = ana.post(
        "/api/log",
        json={
            "activity_id": sugar_id,
            "category_id": cat_id,
            "outcome": "slip",
            "idempotency_key": "sugar-d2-slip",
        },
    )
    assert slip_res.status_code == 200, slip_res.text

    list_res = ana.get("/api/goals")
    assert list_res.status_code == 200, list_res.text
    goals = list_res.json()["goals"]
    assert len(goals) == 1
    sugar_card = next(
        a for a in goals[0]["linked_activities"] if a["activity_id"] == sugar_id
    )
    assert sugar_card["current_streak"] == 0
    assert sugar_card["consistency_7d_pct"] == 50


def test_goal_linked_activity_ids_malformed_422_and_unowned_404_never_500(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _AuthActor(app, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_cat = bob.first_category_id()
    bob_act = bob.post(
        "/api/activities",
        json={
            "title": "Bob secret run",
            "category_id": bob_cat,
            "kind": "duration",
            "daily_target": 30,
        },
    ).json()["activity"]["activity_id"]

    for bad_id in ("", "..", "../etc", "a/b", "__reserved__", "a" * 65):
        bad_res = ana.post(
            "/api/goals",
            json={
                "title": "Bad linked ID",
                "why": "Validation check",
                "target_date": "2026-12-31",
                "linked_activity_ids": [bad_id],
            },
        )
        assert bad_res.status_code == 422, f"Expected 422 for {bad_id!r}, got {bad_res.status_code}"

    for missing_or_foreign in ("act_missing_999", bob_act):
        not_found = ana.post(
            "/api/goals",
            json={
                "title": "Foreign or missing linked ID",
                "why": "Ownership check",
                "target_date": "2026-12-31",
                "linked_activity_ids": [missing_or_foreign],
            },
        )
        assert not_found.status_code == 404, not_found.text


def test_goal_archive_and_achieve_filtering_and_due_prompt_suppression(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Sleep consistency", "why": "Recovery", "target_date": "2026-12-15"},
    ).json()["goal"]["goal_id"]
    ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Sleep hours",
            "unit": "hr",
            "direction": "increase",
            "baseline": 6.5,
            "target": 8.0,
            "cadence": "daily",
        },
    )

    assert len(ana.get("/api/today").json()["due_measurements"]) == 1

    # Achieve goal -> still visible in /api/goals, but is_due=False and suppressed on /api/today
    ana.post(
        "/api/goals",
        json={
            "goal_id": goal_id,
            "title": "Sleep consistency",
            "why": "Recovery",
            "target_date": "2026-12-15",
            "status": "achieved",
        },
    )
    assert ana.get("/api/today").json()["due_measurements"] == []
    achieved_list = ana.get("/api/goals").json()["goals"]
    assert len(achieved_list) == 1
    assert achieved_list[0]["metrics"][0]["is_due"] is False

    # Archive goal -> omitted from default /api/goals, included with ?include_archived=true
    ana.post(
        "/api/goals",
        json={
            "goal_id": goal_id,
            "title": "Sleep consistency",
            "why": "Recovery",
            "target_date": "2026-12-15",
            "status": "archived",
        },
    )
    assert ana.get("/api/goals").json()["goals"] == []
    with_archived = ana.get("/api/goals?include_archived=true").json()["goals"]
    assert len(with_archived) == 1
    assert with_archived[0]["goal"]["status"] == "archived"
    assert ana.get("/api/today").json()["due_measurements"] == []


def test_decreasing_metric_nearest_integer_progress_47_and_clamping_0_100(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Healthy weight", "why": "Endurance", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    metric_id = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Body weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "min_valid": 40.0,
            "max_valid": 200.0,
            "cadence": "weekly",
        },
    ).json()["metric"]["metric_id"]

    initial = ana.get(f"/api/goals/{goal_id}").json()["metrics"][0]
    assert initial["progress_pct"] == 0
    assert initial["latest_value"] is None

    # Post multiple measurements at the exact same FixedClock timestamp to verify monotonic ordering
    for value, expected_pct in (
        (74.0, 0),
        (71.2, 47),
        (75.5, 0),
        (68.0, 100),
        (67.0, 100),
    ):
        res = ana.post(
            f"/api/metrics/{metric_id}/measurements",
            json={"value": value},
        )
        assert res.status_code == 200, res.text
        assert res.json()["progress_pct"] == expected_pct

    enriched_metric = ana.get(f"/api/goals/{goal_id}").json()["metrics"][0]
    assert enriched_metric["latest_value"] == 67.0
    assert enriched_metric["progress_pct"] == 100
    assert [m["value"] for m in enriched_metric["measurements"]] == [
        74.0,
        71.2,
        75.5,
        68.0,
        67.0,
    ]


def test_increasing_metric_nearest_integer_progress_and_half_up_midpoints(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Strength gain", "why": "Power", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]

    m1 = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Lean mass",
            "unit": "kg",
            "direction": "increase",
            "baseline": 68.0,
            "target": 74.0,
            "cadence": "weekly",
        },
    ).json()["metric"]["metric_id"]
    assert (
        ana.post(f"/api/metrics/{m1}/measurements", json={"value": 70.8}).json()["progress_pct"]
        == 47
    )

    m2 = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Squat 1RM",
            "unit": "kg",
            "direction": "increase",
            "baseline": 60.0,
            "target": 100.0,
            "cadence": "weekly",
        },
    ).json()["metric"]["metric_id"]
    for val, pct in ((50.0, 0), (70.0, 25), (80.0, 50), (115.0, 100)):
        assert (
            ana.post(f"/api/metrics/{m2}/measurements", json={"value": val}).json()["progress_pct"]
            == pct
        )

    # Exact .5% midpoint: 0.0 -> 200.0 at 1.0 == 0.5% -> half-up rounds to 1 (not banker's 0)
    m3 = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Reading pages",
            "unit": "pages",
            "direction": "increase",
            "baseline": 0.0,
            "target": 200.0,
            "cadence": "daily",
        },
    ).json()["metric"]["metric_id"]
    assert (
        ana.post(f"/api/metrics/{m3}/measurements", json={"value": 1.0}).json()["progress_pct"]
        == 1
    )


def test_metric_schema_direction_inversion_equal_target_and_invalid_cadence_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Metric guards", "why": "Validation", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]

    invalid_payloads = [
        {"name": "M", "unit": "kg", "direction": "decrease", "baseline": 65.0, "target": 70.0},
        {"name": "M", "unit": "kg", "direction": "decrease", "baseline": 70.0, "target": 70.0},
        {"name": "M", "unit": "kg", "direction": "increase", "baseline": 70.0, "target": 65.0},
        {"name": "M", "unit": "kg", "direction": "increase", "baseline": 70.0, "target": 70.0},
        {
            "name": "M",
            "unit": "kg",
            "direction": "increase",
            "baseline": 70.0,
            "target": 80.0,
            "min_valid": 90.0,
            "max_valid": 50.0,
        },
        {
            "name": "M",
            "unit": "kg",
            "direction": "increase",
            "baseline": 30.0,
            "target": 80.0,
            "min_valid": 40.0,
            "max_valid": 100.0,
        },
        {
            "name": "M",
            "unit": "kg",
            "direction": "increase",
            "baseline": 60.0,
            "target": 80.0,
            "cadence": "quarterly",
        },
    ]
    for bad in invalid_payloads:
        res = ana.post(f"/api/goals/{goal_id}/metrics", json=bad)
        assert res.status_code == 422, f"Expected 422 for {bad}, got {res.status_code}"

    for alias in ("every two weeks", "biweekly"):
        ok = ana.post(
            f"/api/goals/{goal_id}/metrics",
            json={
                "name": f"Alias {alias}",
                "unit": "km",
                "direction": "increase",
                "baseline": 5.0,
                "target": 10.0,
                "cadence": alias,
            },
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["metric"]["cadence"] == "every_two_weeks"


def test_measurement_bounds_inclusive_edges_non_numeric_null_bool_and_nan_inf_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Bounds check", "why": "Safety", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    metric_id = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "min_valid": 40.0,
            "max_valid": 200.0,
        },
    ).json()["metric"]["metric_id"]

    assert ana.post(f"/api/metrics/{metric_id}/measurements", json={"value": 40.0}).status_code == 200
    assert ana.post(f"/api/metrics/{metric_id}/measurements", json={"value": 200.0}).status_code == 200

    for bad_val in (39.99, 200.01, "not-a-number", "", None, True, False, {}, "NaN", "Infinity", "-Infinity"):
        res = ana.post(f"/api/metrics/{metric_id}/measurements", json={"value": bad_val})
        assert res.status_code == 422, f"Expected 422 for {bad_val!r}, got {res.status_code}"

    # Direct service-level check bypassing JSON parser with raw float('nan') / float('inf')
    user = repo.get_user(ana.user_id)
    assert user is not None
    for non_finite in (float("nan"), float("inf"), float("-inf")):
        bypass_req = MeasurementCreateRequest.model_construct(
            value=non_finite,
            local_date=None,
            note="",
        )
        with pytest.raises(GoalsValidationError):
            record_measurement(repo, clock, user, metric_id, bypass_req)


def test_measurement_local_date_timezone_resolution_historical_backfill_and_future_422(
    repo: StrideRepository,
) -> None:
    # 2026-11-23T02:30:00Z == 2026-11-22 23:30 in America/Sao_Paulo (UTC-3)
    clock = FixedClock("2026-11-23T02:30:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, timezone_name="America/Sao_Paulo")

    goal_id = ana.post(
        "/api/goals",
        json={"title": "TZ goal", "why": "Local date test", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    metric_id = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Body weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]

    omitted = ana.post(f"/api/metrics/{metric_id}/measurements", json={"value": 71.2})
    assert omitted.status_code == 200, omitted.text
    assert omitted.json()["measurement"]["local_date"] == "2026-11-22"
    assert omitted.json()["progress_pct"] == 47

    # Future date relative to user's local date (even though UTC is already 2026-11-23!) -> 422
    future = ana.post(
        f"/api/metrics/{metric_id}/measurements",
        json={"value": 70.0, "local_date": "2026-11-23"},
    )
    assert future.status_code == 422

    # Historical backfill succeeds and keeps 2026-11-22 (71.2 -> 47%) as latest_value
    hist = ana.post(
        f"/api/metrics/{metric_id}/measurements",
        json={"value": 73.5, "local_date": "2026-11-15"},
    )
    assert hist.status_code == 200, hist.text
    assert hist.json()["progress_pct"] == 47

    metric_view = ana.get(f"/api/goals/{goal_id}").json()["metrics"][0]
    assert metric_view["latest_value"] == 71.2
    assert [m["local_date"] for m in metric_view["measurements"]] == [
        "2026-11-15",
        "2026-11-22",
    ]


def test_four_cadences_exact_day_boundaries_on_today_and_goals_views(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-01T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    goal_id = ana.post(
        "/api/goals",
        json={"title": "Cadence matrix", "why": "All 4 cadences", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]

    metric_ids: dict[str, str] = {}
    for cadence in ("daily", "weekly", "every_two_weeks", "monthly"):
        m_res = ana.post(
            f"/api/goals/{goal_id}/metrics",
            json={
                "name": f"Metric {cadence}",
                "unit": "pts",
                "direction": "increase",
                "baseline": 10.0,
                "target": 20.0,
                "cadence": cadence,
            },
        )
        assert m_res.status_code == 200, m_res.text
        metric_ids[cadence] = m_res.json()["metric"]["metric_id"]

    def due_cadences() -> set[str]:
        today_due = {d["cadence"] for d in ana.get("/api/today").json()["due_measurements"]}
        goals_due = {
            m["metric"]["cadence"]
            for m in ana.get(f"/api/goals/{goal_id}").json()["metrics"]
            if m["is_due"]
        }
        assert today_due == goals_due
        return today_due

    # Unmeasured -> all 4 due
    assert due_cadences() == {"daily", "weekly", "every_two_weeks", "monthly"}

    for mid in metric_ids.values():
        assert ana.post(f"/api/metrics/{mid}/measurements", json={"value": 12.0}).status_code == 200

    # Day 0 -> none due
    assert due_cadences() == set()

    # Day 1 (Nov 2) -> daily only
    clock.set_utc("2026-11-02T12:00:00Z")
    assert due_cadences() == {"daily"}

    # Day 6 (Nov 7) -> weekly still not due
    clock.set_utc("2026-11-07T12:00:00Z")
    assert due_cadences() == {"daily"}

    # Day 7 (Nov 8) -> daily + weekly
    clock.set_utc("2026-11-08T12:00:00Z")
    assert due_cadences() == {"daily", "weekly"}

    # Day 13 (Nov 14) -> every_two_weeks still not due
    clock.set_utc("2026-11-14T12:00:00Z")
    assert due_cadences() == {"daily", "weekly"}

    # Day 14 (Nov 15) -> daily + weekly + every_two_weeks
    clock.set_utc("2026-11-15T12:00:00Z")
    assert due_cadences() == {"daily", "weekly", "every_two_weeks"}

    # Day 29 (Nov 30) -> monthly still not due
    clock.set_utc("2026-11-30T12:00:00Z")
    assert due_cadences() == {"daily", "weekly", "every_two_weeks"}

    # Day 30 (Dec 1) -> all 4 due
    clock.set_utc("2026-12-01T12:00:00Z")
    assert due_cadences() == {"daily", "weekly", "every_two_weeks", "monthly"}

    # Calendar month boundary regression: Oct 20 -> Nov 3 (14 days) must NOT trigger monthly
    clock.set_utc("2026-10-20T12:00:00Z")
    g2 = ana.post(
        "/api/goals",
        json={"title": "Month cross", "why": "30-day rule", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    m_month = ana.post(
        f"/api/goals/{g2}/metrics",
        json={
            "name": "Monthly Lab",
            "unit": "mg",
            "direction": "decrease",
            "baseline": 100.0,
            "target": 80.0,
            "cadence": "monthly",
        },
    ).json()["metric"]["metric_id"]
    assert ana.post(f"/api/metrics/{m_month}/measurements", json={"value": 95.0}).status_code == 200
    clock.set_utc("2026-11-03T12:00:00Z")
    assert ana.get(f"/api/goals/{g2}").json()["metrics"][0]["is_due"] is False


def test_cadence_due_prompts_across_timezone_midnight_and_today_hook_delegation(
    repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 2026-11-01 10:00 PDT (UTC-7 -> 17:00Z; DST ends Nov 1 at 02:00 local -> PST UTC-8 -> 18:00Z)
    clock = FixedClock("2026-11-01T18:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, timezone_name="America/Los_Angeles")

    goal_id = ana.post(
        "/api/goals",
        json={"title": "LA midnight", "why": "Timezone boundary", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    metric_id = ana.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Morning pulse",
            "unit": "bpm",
            "direction": "decrease",
            "baseline": 70.0,
            "target": 58.0,
            "cadence": "daily",
        },
    ).json()["metric"]["metric_id"]
    assert ana.post(f"/api/metrics/{metric_id}/measurements", json={"value": 66.0}).status_code == 200

    calls: list[str | None] = []
    orig_fn = goals_service.list_due_measurements

    def spy_list_due(
        repo: StrideRepository,
        clock: Clock,
        user: Any,
        local_date: str | None = None,
    ) -> Any:
        calls.append(local_date)
        return orig_fn(repo, clock, user, local_date=local_date)

    monkeypatch.setattr(goals_service, "list_due_measurements", spy_list_due)

    # 2026-11-02T06:30:00Z is still 2026-11-01 22:30 PST in Los Angeles -> NOT due
    clock.set_utc("2026-11-02T06:30:00Z")
    assert ana.get("/api/today").json()["due_measurements"] == []
    assert calls[-1] == "2026-11-01"

    # 2026-11-02T08:30:00Z is 2026-11-02 00:30 PST in Los Angeles -> DUE!
    clock.set_utc("2026-11-02T08:30:00Z")
    due = ana.get("/api/today").json()["due_measurements"]
    assert calls[-1] == "2026-11-02"
    assert len(due) == 1
    assert due[0]["metric_id"] == metric_id
    assert due[0]["last_measured_date"] == "2026-11-01"


def test_cross_tenant_idor_isolation_404_across_goals_metrics_measurements_and_unsafe_path_ids(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _AuthActor(app, user_id="user_bob", email="bob@example.com", name="Bob")

    b_goal_id = bob.post(
        "/api/goals",
        json={"title": "Bob private goal", "why": "Private", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    b_metric_id = bob.post(
        f"/api/goals/{b_goal_id}/metrics",
        json={
            "name": "Bob metric",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 85.0,
            "target": 78.0,
        },
    ).json()["metric"]["metric_id"]

    assert ana.get(f"/api/goals/{b_goal_id}").status_code == 404
    assert (
        ana.post(
            "/api/goals",
            json={
                "goal_id": b_goal_id,
                "title": "Hijack",
                "why": "Hijack",
                "target_date": "2026-12-31",
            },
        ).status_code
        == 404
    )
    assert (
        ana.post(
            f"/api/goals/{b_goal_id}/metrics",
            json={
                "name": "Inject",
                "unit": "kg",
                "direction": "decrease",
                "baseline": 85.0,
                "target": 78.0,
            },
        ).status_code
        == 404
    )
    assert (
        ana.post(f"/api/metrics/{b_metric_id}/measurements", json={"value": 82.0}).status_code
        == 404
    )

    for unsafe_seg in ("__reserved__", "%2E", "%2E%2E", "bad..id"):
        assert ana.get(f"/api/goals/{unsafe_seg}").status_code == 404
        assert ana.post(f"/api/metrics/{unsafe_seg}/measurements", json={"value": 80.0}).status_code == 404


def test_goals_csrf_auth_and_method_allow_list_guards(
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    anon = TestClient(app)

    assert anon.get("/api/goals").status_code == 401
    assert anon.get("/api/goals/goal_1").status_code == 401
    assert anon.post("/api/goals", json={"title": "X", "why": "Y"}).status_code == 401
    assert anon.post("/api/goals/goal_1/metrics", json={}).status_code == 401
    assert anon.post("/api/metrics/met_1/measurements", json={"value": 1.0}).status_code == 401

    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _AuthActor(app, user_id="user_bob", email="bob@example.com", name="Bob")

    for path, body in (
        ("/api/goals", {"title": "G", "why": "W"}),
        (
            "/api/goals/goal_1/metrics",
            {"name": "M", "unit": "kg", "direction": "decrease", "baseline": 80.0, "target": 70.0},
        ),
        ("/api/metrics/met_1/measurements", {"value": 75.0}),
    ):
        assert ana.client.post(path, json=body).status_code == 403
        assert (
            ana.client.post(path, json=body, headers={CSRF_HEADER_NAME: "tampered-token"}).status_code
            == 403
        )
        assert (
            ana.client.post(path, json=body, headers={CSRF_HEADER_NAME: bob.csrf_token}).status_code
            == 403
        )

    assert ana.client.put("/api/goals", json={}).status_code == 405
    assert ana.client.delete("/api/goals").status_code == 405
    assert ana.client.patch("/api/goals", json={}).status_code == 405

    ok = ana.get("/api/goals")
    assert ok.status_code == 200
    assert "no-store" in ok.headers.get("cache-control", "")


def test_export_and_delete_account_include_and_purge_goals_metrics_measurements(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _AuthActor(app, user_id="user_bob", email="bob@example.com", name="Bob")

    a_goal = ana.post(
        "/api/goals",
        json={"title": "Ana export goal", "why": "Export", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    a_met = ana.post(
        f"/api/goals/{a_goal}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]
    ana.post(f"/api/metrics/{a_met}/measurements", json={"value": 71.2})

    b_goal = bob.post(
        "/api/goals",
        json={"title": "Bob surviving goal", "why": "Keep", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]

    exp = ana.get("/api/me/export")
    assert exp.status_code == 200
    bundle = exp.json()
    assert len(bundle["goals"]) == 1
    assert len(bundle["metrics"]) == 1
    assert len(bundle["measurements"]) == 1

    del_res = ana.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_res.status_code == 200
    assert repo.list_goals("user_ana", include_archived=True) == []
    assert repo.list_metrics("user_ana") == []
    assert repo.list_measurements("user_ana") == []
    assert len(bob.get("/api/goals").json()["goals"]) == 1
    assert bob.get(f"/api/goals/{b_goal}").status_code == 200


def test_shared_measurements_summary_helper_for_family_opt_in(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _AuthActor(app)

    g_active = ana.post(
        "/api/goals",
        json={"title": "Active goal", "why": "Share", "target_date": "2026-12-31"},
    ).json()["goal"]["goal_id"]
    m_active = ana.post(
        f"/api/goals/{g_active}/metrics",
        json={
            "name": "Body weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]
    ana.post(f"/api/metrics/{m_active}/measurements", json={"value": 71.2})

    g_arch = ana.post(
        "/api/goals",
        json={
            "title": "Archived goal",
            "why": "Hidden",
            "target_date": "2026-12-31",
            "status": "archived",
        },
    ).json()["goal"]["goal_id"]
    ana.post(
        f"/api/goals/{g_arch}/metrics",
        json={
            "name": "Old metric",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 80.0,
            "target": 75.0,
        },
    )

    summary = build_shared_measurements_summary(repo, ana.user_id)
    assert len(summary) == 1
    assert summary[0]["goal_id"] == g_active
    assert summary[0]["progress_pct"] == 47
    assert summary[0]["latest_value"] == 71.2


def test_sqlite_and_firestore_exact_projection_parity(
    sqlite_repo: SQLiteRepository,
    firestore_repo: FirestoreRepository,
) -> None:
    def run_scenario(target_repo: StrideRepository) -> tuple[Any, ...]:
        clock = FixedClock("2026-11-01T10:00:00Z")
        app = create_app(config=_make_config(), repo=target_repo, clock=clock)
        actor = _AuthActor(app)
        cat_id = actor.first_category_id()

        act1 = actor.post(
            "/api/activities",
            json={
                "title": "Run",
                "category_id": cat_id,
                "kind": "duration",
                "daily_target": 45,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).json()["activity"]["activity_id"]
        act2 = actor.post(
            "/api/activities",
            json={
                "title": "No soda",
                "category_id": cat_id,
                "kind": "avoid",
                "daily_target": 1,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).json()["activity"]["activity_id"]

        goal_id = actor.post(
            "/api/goals",
            json={
                "title": "Endurance",
                "why": "Parity",
                "target_date": "2026-12-31",
                "linked_activity_ids": [act1, act2],
            },
        ).json()["goal"]["goal_id"]
        met_id = actor.post(
            f"/api/goals/{goal_id}/metrics",
            json={
                "name": "Weight",
                "unit": "kg",
                "direction": "decrease",
                "baseline": 74.0,
                "target": 68.0,
                "cadence": "weekly",
            },
        ).json()["metric"]["metric_id"]

        actor.post(
            "/api/log",
            json={"activity_id": act1, "category_id": cat_id, "minutes": 45, "idempotency_key": "k1"},
        )
        actor.post(
            "/api/log",
            json={"activity_id": act2, "category_id": cat_id, "outcome": "kept", "idempotency_key": "k2"},
        )
        actor.post(f"/api/metrics/{met_id}/measurements", json={"value": 71.2})

        clock.advance(days=7)
        actor.post(
            "/api/log",
            json={"activity_id": act2, "category_id": cat_id, "outcome": "slip", "idempotency_key": "k3"},
        )
        g_view = actor.get(f"/api/goals/{goal_id}").json()
        m_view = g_view["metrics"][0]
        acts = [
            (a["kind"], a["consistency_7d_pct"], a["consistency_30d_pct"], a["current_streak"])
            for a in g_view["linked_activities"]
        ]
        return (m_view["progress_pct"], m_view["is_due"], m_view["latest_value"], acts)

    assert run_scenario(sqlite_repo) == run_scenario(firestore_repo)


@pytest.mark.parametrize(
    ("direction", "baseline", "target", "value", "expected"),
    [
        ("decrease", 74.0, 68.0, None, 0),
        ("decrease", 74.0, 68.0, 74.0, 0),
        ("decrease", 74.0, 68.0, 75.5, 0),
        ("decrease", 74.0, 68.0, 71.2, 47),
        ("decrease", 74.0, 68.0, 68.0, 100),
        ("decrease", 74.0, 68.0, 66.0, 100),
        ("increase", 68.0, 74.0, 70.8, 47),
        ("increase", 0.0, 200.0, 1.0, 1),
        ("increase", -10.0, 10.0, 0.0, 50),
    ],
)
def test_pure_compute_metric_progress_pct_unit_table(
    direction: Any,
    baseline: float,
    target: float,
    value: float | None,
    expected: int,
) -> None:
    metric = Metric(
        goal_id="goal_1",
        user_id="user_ana",
        name="Unit test metric",
        unit="u",
        direction=direction,
        baseline=baseline,
        target=target,
        min_valid=-1000.0,
        max_valid=1000.0,
    )
    assert compute_metric_progress_pct(metric, value) == expected
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(GoalsValidationError):
            compute_metric_progress_pct(metric, bad)


def test_sanitize_nonfinite_json_data_recursive_helper() -> None:
    payload: dict[Any, Any] = {
        "pos_inf": float("inf"),
        "neg_inf": float("-inf"),
        "nan_val": float("nan"),
        "finite_float": 71.2,
        "flag": True,
        "count": 42,
        "none_val": None,
        "nested_list": [1.5, {"inner_tuple": (float("nan"), float("inf"), "ok")}],
        "nested_set": frozenset({float("-inf")}),
        float("nan"): "nan_key",
    }
    sanitized = _sanitize_nonfinite_json_data(payload)
    serialized = json.dumps(sanitized, allow_nan=False)
    round_tripped = json.loads(serialized)
    assert round_tripped["pos_inf"] == "inf"
    assert round_tripped["neg_inf"] == "-inf"
    assert round_tripped["nan_val"] == "nan"
    assert round_tripped["finite_float"] == 71.2
    assert round_tripped["flag"] is True
    assert round_tripped["count"] == 42
    assert round_tripped["nested_list"][1]["inner_tuple"] == ["nan", "inf", "ok"]
    assert round_tripped["nested_set"] == ["-inf"]
    assert round_tripped["nan"] == "nan_key"


def test_raw_nonfinite_json_bodies_return_422_never_500_across_goals_and_metrics_routes(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    client = TestClient(app, raise_server_exceptions=False)
    login_res = client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert login_res.status_code == 200, login_res.text
    csrf = login_res.json()["csrf_token"]
    headers = {CSRF_HEADER_NAME: csrf, "Content-Type": "application/json"}

    goal_res = client.post(
        "/api/goals",
        json={
            "title": "Goal with literal 1e500 NaN Infinity in text",
            "why": "Strings containing non-finite tokens remain valid",
            "target_date": "2027-01-01",
        },
        headers=headers,
    )
    assert goal_res.status_code == 200, goal_res.text
    goal_id = goal_res.json()["goal"]["goal_id"]

    metric_res = client.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
        headers=headers,
    )
    assert metric_res.status_code == 200, metric_res.text
    metric_id = metric_res.json()["metric"]["metric_id"]

    nonfinite_probes: list[tuple[str, bytes]] = [
        ("/api/goals", b'{"unknown": 1e500}'),
        ("/api/goals", b'{"unknown": -1e500}'),
        ("/api/goals", b'{"unknown": NaN}'),
        ("/api/goals", b'{"unknown": Infinity}'),
        ("/api/goals", b'{"unknown": -Infinity}'),
        (
            "/api/goals",
            b'{"title": "Valid", "why": "W", "target_date": "2027-01-01", "unknown": 1e500}',
        ),
        (
            "/api/goals",
            b'{"title": "Valid", "extra": {"nested": [1, NaN, Infinity, -Infinity]}}',
        ),
        ("/api/goals", b'{"title": "Valid", "linked_activity_ids": [1e500]}'),
        ("/api/goals", b"[1e500, NaN]"),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":0.0,"target":1e500}',
        ),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":-1e500,"target":10.0}',
        ),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":NaN,"target":10.0}',
        ),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":0.0,"target":Infinity}',
        ),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":0.0,"target":10.0,"min_valid":-Infinity}',
        ),
        (
            f"/api/goals/{goal_id}/metrics",
            b'{"name":"M","unit":"u","direction":"increase","baseline":0.0,"target":10.0,"max_valid":Infinity}',
        ),
        (f"/api/goals/{goal_id}/metrics", b'{"unknown": 1e500}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": 1e500}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": -1e500}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": NaN}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": Infinity}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": -Infinity}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": [1e500, NaN]}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": {"nested": -Infinity}}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": 71.2, "unknown": 1e500}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"unknown": -1e500}'),
        (f"/api/metrics/{metric_id}/measurements", b'{"value": ' + b"9" * 400 + b"}"),
        (f"/api/metrics/{metric_id}/measurements", b"[" * 300 + b"1e500" + b"]" * 300),
    ]

    def _reject_nonfinite_constant(token: str) -> Any:
        raise AssertionError(f"422 error response leaked non-RFC-8259 token: {token}")

    for path, raw_body in nonfinite_probes:
        resp = client.post(path, content=raw_body, headers=headers)
        assert resp.status_code == 422, (
            f"Expected 422 for {path} with {raw_body[:60]!r}, got {resp.status_code}: {resp.text}"
        )
        assert "no-store" in resp.headers.get("cache-control", "")
        parsed = json.loads(resp.text, parse_constant=_reject_nonfinite_constant)
        assert isinstance(parsed.get("detail"), list)
        assert len(parsed["detail"]) >= 1

    assert len(repo.list_goals("user_ana", include_archived=True)) == 1
    assert len(repo.list_metrics("user_ana")) == 1
    assert repo.list_measurements("user_ana") == []


def test_v2_update_metric_ownership_bounds_and_measure_kind_upgrades(
    repo: StrideRepository,
) -> None:
    from stride.models import (
        Activity,
        GoalDraftHabit,
        GoalDraftMetric,
        GoalDraftPlan,
        MetricUpdateRequest,
        User,
    )
    from stride.services.goals_service import (
        ResourceNotFoundError,
        create_objective_plan,
        update_metric,
    )

    clock = FixedClock("2026-11-10T10:00:00Z")
    ana = repo.upsert_user(
        User(user_id="user_ana", email="ana@example.com", name="Ana", timezone="UTC")
    )
    bob = repo.upsert_user(
        User(user_id="user_bob", email="bob@example.com", name="Bob", timezone="UTC")
    )
    bob_act = repo.upsert_activity(
        bob.user_id,
        Activity(
            activity_id="act_bob_secret",
            user_id=bob.user_id,
            title="Bob Practice",
            kind="duration",
            daily_target=30,
            created_local_date="2026-11-10",
        ),
    )

    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Learn Spanish",
            start_date="2026-11-10",
            target_date="2027-02-10",
            metrics=[
                GoalDraftMetric(
                    name="CEFR Level",
                    unit="level",
                    measure_kind="ordinal",
                    direction="increase",
                    baseline=0.0,
                    target=2.0,
                    ordinal_labels=["A1", "A2", "B1", "B2"],
                    cadence="monthly",
                )
            ],
            habits=[
                GoalDraftHabit(
                    title="Spanish Speaking",
                    kind="duration",
                    daily_target=30,
                    schedule_mode="times_per_week",
                    frequency_target=4,
                    schedule_days=[],
                )
            ],
        ),
    )
    goal = committed.goal
    metric = committed.metrics[0]
    habit = committed.activities[0]

    # Update target, ordinal_labels, cadence, and bounds cleanly
    updated = update_metric(
        repo,
        clock,
        ana,
        goal.goal_id,
        metric.metric_id,
        MetricUpdateRequest(
            name="Spanish Fluency",
            target=3.0,
            ordinal_labels=["A1", "A2", "B1", "B2"],
            cadence="every_two_weeks",
        ),
    )
    assert updated.name == "Spanish Fluency"
    assert updated.target == 3.0
    assert updated.cadence == "every_two_weeks"

    # Switch to cumulative metric linked to owned habit
    cum_updated = update_metric(
        repo,
        clock,
        ana,
        goal.goal_id,
        metric.metric_id,
        MetricUpdateRequest(
            measure_kind="cumulative",
            unit="hrs",
            baseline=0.0,
            target=50.0,
            source_activity_ids=[habit.activity_id],
            cumulative_source_field="hours",
        ),
    )
    assert cum_updated.measure_kind == "cumulative"
    assert cum_updated.cumulative_source_field == "hours"
    assert cum_updated.source_activity_ids == [habit.activity_id]

    # Cross-tenant 404 (Bob trying to update Ana's metric; Ana using Bob's activity or wrong goal)
    with pytest.raises(ResourceNotFoundError):
        update_metric(
            repo, clock, bob, goal.goal_id, metric.metric_id, MetricUpdateRequest(target=60.0)
        )
    with pytest.raises(ResourceNotFoundError):
        update_metric(
            repo,
            clock,
            ana,
            goal.goal_id,
            metric.metric_id,
            MetricUpdateRequest(source_activity_ids=[bob_act.activity_id]),
        )
    with pytest.raises(ResourceNotFoundError):
        update_metric(
            repo, clock, ana, "goal_missing", metric.metric_id, MetricUpdateRequest(target=60.0)
        )

    # Validation error 422 on inverted direction (target <= baseline for increase)
    with pytest.raises(GoalsValidationError):
        update_metric(
            repo, clock, ana, goal.goal_id, metric.metric_id, MetricUpdateRequest(baseline=80.0)
        )


def test_v2_archive_or_pause_goal_zero_denominator_penalty_and_every_n_days_reanchor(
    repo: StrideRepository,
) -> None:
    from stride.models import (
        GoalDraftHabit,
        GoalDraftMetric,
        GoalDraftPlan,
        User,
    )
    from stride.services.consistency_service import compute_activity_period_stats
    from stride.services.goals_service import (
        archive_or_pause_goal,
        create_objective_plan,
        list_due_checkpoints,
    )

    clock = FixedClock("2026-11-02T09:00:00Z")
    ana = repo.upsert_user(
        User(user_id="user_ana", email="ana@example.com", name="Ana", timezone="UTC")
    )
    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Strength Base",
            start_date="2026-11-02",
            target_date="2026-12-28",
            metrics=[
                GoalDraftMetric(
                    name="Deadlift",
                    unit="kg",
                    direction="increase",
                    baseline=80.0,
                    target=120.0,
                )
            ],
            habits=[
                GoalDraftHabit(
                    title="Barbell Session",
                    kind="duration",
                    daily_target=45,
                    schedule_mode="every_n_days",
                    frequency_target=3,
                    schedule_days=[],
                ),
                GoalDraftHabit(
                    title="Daily Mobility",
                    kind="yes_no",
                    daily_target=1,
                    schedule_mode="fixed_days",
                    schedule_days=[0, 1, 2, 3, 4, 5, 6],
                ),
            ],
        ),
    )
    goal_id = committed.goal.goal_id
    barbell_id = committed.activities[0].activity_id
    mobility_id = committed.activities[1].activity_id
    assert committed.activities[0].cycle_anchor_date == "2026-11-02"

    # Pause goal -> linked habits become paused (0 denominator penalty!) and due checkpoints suppressed
    clock.set_utc("2026-11-10T09:00:00Z")
    paused_goal = archive_or_pause_goal(repo, clock, ana, goal_id, "paused")
    assert paused_goal.status == "paused"
    assert list_due_checkpoints(repo, clock, ana) == []

    paused_barbell = repo.get_activity(ana.user_id, barbell_id)
    paused_mobility = repo.get_activity(ana.user_id, mobility_id)
    assert paused_barbell is not None and paused_barbell.habit_state == "paused"
    assert paused_mobility is not None and paused_mobility.habit_state == "paused"

    # Zero denominator penalty while paused
    stats_paused = compute_activity_period_stats(
        paused_mobility, [], "2026-11-10", "2026-11-16", as_of_date="2026-11-16"
    )
    assert stats_paused.planned_actions == 0
    assert stats_paused.missed_actions == 0

    # Resume goal on 2026-11-17 -> habits restored to 'building' and every_n_days re-anchored to today_local!
    clock.set_utc("2026-11-17T09:00:00Z")
    resumed_goal = archive_or_pause_goal(repo, clock, ana, goal_id, "active")
    assert resumed_goal.status == "active"
    assert resumed_goal.next_checkpoint_date is not None
    assert resumed_goal.next_checkpoint_date > "2026-11-17"

    resumed_barbell = repo.get_activity(ana.user_id, barbell_id)
    resumed_mobility = repo.get_activity(ana.user_id, mobility_id)
    assert resumed_barbell is not None and resumed_barbell.habit_state == "building"
    assert resumed_barbell.cycle_anchor_date == "2026-11-17"
    assert resumed_mobility is not None and resumed_mobility.habit_state == "building"


def test_v2_enriched_goal_attaches_diagnostic_piecewise_curve_and_zero_book_jargon(
    repo: StrideRepository,
) -> None:
    from stride.models import (
        DraftPhaseHabitOverride,
        DraftPhaseMetricTarget,
        GoalDraftHabit,
        GoalDraftMetric,
        GoalDraftPhase,
        GoalDraftPlan,
        GoalDraftTask,
        User,
    )
    from stride.services.goals_service import (
        create_objective_plan,
        get_enriched_goal,
        list_enriched_goals,
    )

    clock = FixedClock("2026-11-02T09:00:00Z")
    ana = repo.upsert_user(
        User(user_id="user_ana", email="ana@example.com", name="Ana", timezone="UTC")
    )
    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Half Marathon",
            start_date="2026-11-02",
            target_date="2026-12-27",
            metrics=[
                GoalDraftMetric(
                    name="Weekly km",
                    unit="km",
                    direction="increase",
                    baseline=15.0,
                    target=30.0,
                )
            ],
            phases=[
                GoalDraftPhase(
                    title="Base",
                    start_date="2026-11-02",
                    end_date="2026-11-29",
                    metric_targets=[
                        DraftPhaseMetricTarget(metric_name="Weekly km", target_value=25.0)
                    ],
                    habit_overrides=[
                        DraftPhaseHabitOverride(habit_title="Easy Run", daily_target=35)
                    ],
                ),
                GoalDraftPhase(
                    title="Peak",
                    start_date="2026-11-30",
                    end_date="2026-12-27",
                    metric_targets=[
                        DraftPhaseMetricTarget(metric_name="Weekly km", target_value=30.0)
                    ],
                    habit_overrides=[
                        DraftPhaseHabitOverride(habit_title="Easy Run", daily_target=50)
                    ],
                ),
            ],
            habits=[
                GoalDraftHabit(
                    title="Easy Run",
                    kind="duration",
                    daily_target=35,
                    schedule_mode="times_per_week",
                    frequency_target=3,
                    schedule_days=[],
                )
            ],
            tasks=[
                GoalDraftTask(
                    title="Register for race",
                    due_offset_days=5,
                    phase_label="Base",
                )
            ],
        ),
    )
    goal_id = committed.goal.goal_id
    met_id = committed.metrics[0].metric_id

    clock.set_utc("2026-11-16T09:00:00Z")
    detail = get_enriched_goal(repo, clock, ana, goal_id)
    listed = list_enriched_goals(repo, clock, ana).goals
    assert len(listed) == 1
    for view in (detail, listed[0]):
        assert view.diagnostic is not None
        assert view.active_phase is not None and view.active_phase.title == "Base"
        assert view.checkpoints_count == 0
        assert met_id in view.expected_curve
        assert len(view.expected_curve[met_id]) >= 3
        assert len(view.linked_tasks) == 1
        assert view.linked_tasks[0].phase_id == committed.goal.phases[0].phase_id
        for text_blob in (
            view.diagnostic.headline,
            view.diagnostic.summary,
            view.momentum_signal.summary,
        ):
            lowered = text_blob.lower()
            assert "atomic habits" not in lowered
            assert "james clear" not in lowered
            assert "plateau of latent potential" not in lowered

