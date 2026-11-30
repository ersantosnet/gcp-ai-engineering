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
"""Phase 5A HTTP integration tests for Stride v2 Check-ins, Diagnostics, Checkpoints, Blueprints, Capacity, and AI Planner routes."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.security import CSRF_HEADER_NAME
from stride.storage.base import StrideRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _Actor:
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
        self.user_id: str = body["user"]["user_id"]
        self.csrf_token: str = body["csrf_token"]

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.client.get(path, **kwargs)

    def post(self, path: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Any:
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault(CSRF_HEADER_NAME, self.csrf_token)
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers=headers,
            **kwargs,
        )


def test_deleted_plan_budget_and_legacy_routes_return_404(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)

    assert ana.get("/api/plan").status_code == 404
    assert ana.post("/api/plan/budget", json={"tracked_hours_per_day": 10}).status_code == 404
    assert ana.post("/api/plan/activities", json={"title": "Old"}).status_code == 404
    assert (
        ana.post("/api/plan/weekly-review", json={"week_start_date": "2026-11-16"}).status_code
        == 404
    )


def test_goals_plan_atomic_commit_pause_resume_metrics_and_phase_extend(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _Actor(app, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_cat = bob.get("/api/me").json()["categories"][0]["category_id"]

    # Foreign category_id rejected with 404 and zero partial writes
    bad_cat_res = ana.post(
        "/api/goals/plan",
        json={
            "title": "Bad Cat Plan",
            "category_id": bob_cat,
            "metrics": [
                {"name": "Steps", "unit": "steps", "direction": "increase", "baseline": 5000, "target": 10000}
            ],
        },
    )
    assert bad_cat_res.status_code == 404
    assert ana.get("/api/goals").json()["goals"] == []

    # Atomic multi-phase objective plan commit
    plan_res = ana.post(
        "/api/goals/plan",
        json={
            "title": "Run Half-Marathon",
            "why": "Finish strong and healthy",
            "start_date": "2026-11-02",
            "target_date": "2026-12-27",
            "visibility": "household",
            "share_measurements_with_household": True,
            "checkpoint_cadence": "weekly",
            "checkpoint_weekday": 6,
            "phases": [
                {"phase_id": "ph_base", "title": "Base", "start_date": "2026-11-02", "end_date": "2026-11-15"},
                {"phase_id": "ph_build", "title": "Build", "start_date": "2026-11-16", "end_date": "2026-12-06"},
                {"phase_id": "ph_taper", "title": "Taper", "start_date": "2026-12-07", "end_date": "2026-12-27"},
            ],
            "metrics": [
                {
                    "name": "5K time",
                    "unit": "sec",
                    "measure_kind": "duration_sec",
                    "direction": "decrease",
                    "baseline": 1680.0,
                    "target": 1440.0,
                }
            ],
            "habits": [
                {
                    "title": "Interval Run",
                    "kind": "duration",
                    "daily_target": 40,
                    "schedule_mode": "every_n_days",
                    "frequency_target": 2,
                    "minimum_version": "10-min easy jog",
                    "if_then_plans": [
                        {"trigger": "If it rains", "action": "Run 20m indoors on treadmill"}
                    ],
                }
            ],
            "tasks": [
                {
                    "title": "Register for race",
                    "phase_id": "ph_base",
                    "phase_label": "Base",
                    "due_date": "2026-11-08",
                    "estimated_minutes": 15,
                }
            ],
        },
    )
    assert plan_res.status_code == 200, plan_res.text
    committed = plan_res.json()
    goal_id = committed["goal"]["goal_id"]
    metric_id = committed["metrics"][0]["metric_id"]
    act_id = committed["activities"][0]["activity_id"]
    phase_0_id = committed["goal"]["phases"][0]["phase_id"]
    phase_1_id = committed["goal"]["phases"][1]["phase_id"]
    assert committed["activities"][0]["category_id"] is None
    assert committed["tasks"][0]["phase_id"] == phase_0_id

    # GET /api/goals exposes weekly_capacity & ai_planner_enabled
    goals_list = ana.get("/api/goals").json()
    assert len(goals_list["goals"]) == 1
    assert goals_list["weekly_capacity"]["weekly_capacity_hours"] == 15.0
    assert goals_list["ai_planner_enabled"] is False

    # POST /api/goals pause -> pauses linked habit; resume -> restores building + re-anchors every_n_days
    pause_res = ana.post(
        "/api/goals",
        json={"goal_id": goal_id, "title": "Run Half-Marathon", "status": "paused"},
    )
    assert pause_res.status_code == 200, pause_res.text
    assert pause_res.json()["goal"]["status"] == "paused"
    paused_act = repo.get_activity(ana.user_id, act_id)
    assert paused_act is not None and paused_act.habit_state == "paused"

    clock.set_utc("2026-11-05T10:00:00Z")
    resume_res = ana.post(
        "/api/goals",
        json={"goal_id": goal_id, "title": "Run Half-Marathon", "status": "active"},
    )
    assert resume_res.status_code == 200, resume_res.text
    resumed_act = repo.get_activity(ana.user_id, act_id)
    assert resumed_act is not None
    assert resumed_act.habit_state == "building"
    assert resumed_act.cycle_anchor_date == "2026-11-05"

    # POST /api/goals/{goal_id}/metrics/{metric_id}
    upd_met = ana.post(
        f"/api/goals/{goal_id}/metrics/{metric_id}",
        json={"name": "5K Benchmark", "target": 1380.0, "cadence": "every_two_weeks"},
    )
    assert upd_met.status_code == 200, upd_met.text
    assert upd_met.json()["metric"]["name"] == "5K Benchmark"
    assert upd_met.json()["metric"]["target"] == 1380.0
    assert bob.post(f"/api/goals/{goal_id}/metrics/{metric_id}", json={"target": 1200.0}).status_code == 404

    # POST /api/goals/{goal_id}/phases/extend: shift active phase + reject immutable completed phase
    ext_ok = ana.post(
        f"/api/goals/{goal_id}/phases/extend",
        json={"phase_id": phase_0_id, "extra_days": 7, "shift_target_date": True},
    )
    assert ext_ok.status_code == 200, ext_ok.text
    assert ext_ok.json()["goal"]["phases"][0]["end_date"] == "2026-11-22"
    assert ext_ok.json()["goal"]["phases"][1]["start_date"] == "2026-11-23"
    assert ext_ok.json()["goal"]["target_date"] == "2027-01-03"
    assert (
        bob.post(
            f"/api/goals/{goal_id}/phases/extend",
            json={"phase_id": phase_0_id, "extra_days": 7},
        ).status_code
        == 404
    )

    # Advance past phase 0 (2026-11-25) -> extending completed phase 0 returns 422, extending active phase 1 returns 200
    clock.set_utc("2026-11-25T10:00:00Z")
    assert (
        ana.post(
            f"/api/goals/{goal_id}/phases/extend",
            json={"phase_id": phase_0_id, "extra_days": 7},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            f"/api/goals/{goal_id}/phases/extend",
            json={"phase_id": phase_1_id, "extra_days": 5},
        ).status_code
        == 200
    )


def test_checkpoints_preview_submit_idempotency_list_and_today_integration(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-09T10:00:00Z")  # Monday
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _Actor(app, user_id="user_bob", email="bob@example.com", name="Bob")

    plan = ana.post(
        "/api/goals/plan",
        json={
            "title": "Spanish B1",
            "start_date": "2026-11-09",
            "target_date": "2027-01-31",
            "checkpoint_cadence": "weekly",
            "checkpoint_weekday": 6,  # Sunday 2026-11-15
            "metrics": [
                {
                    "name": "CEFR level",
                    "unit": "level",
                    "measure_kind": "ordinal",
                    "direction": "increase",
                    "baseline": 0.0,
                    "target": 2.0,
                    "ordinal_labels": ["A1", "A2", "B1", "B2"],
                }
            ],
            "habits": [
                {
                    "title": "Daily Spanish",
                    "kind": "duration",
                    "daily_target": 30,
                    "schedule_mode": "fixed_days",
                    "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                    "minimum_version": "5-min voice memo",
                }
            ],
        },
    ).json()
    goal_id = plan["goal"]["goal_id"]
    metric_id = plan["metrics"][0]["metric_id"]
    act_id = plan["activities"][0]["activity_id"]

    # Log 2 days out of 6 in the Mon-Sun week (2 done, 4 missed, 1 remaining today = 7 planned)
    for d_off in (0, 2):
        clock.set_utc(f"2026-11-{9 + d_off:02d}T12:00:00Z")
        ana.post(
            "/api/log",
            json={"activity_id": act_id, "minutes": 30, "idempotency_key": f"es-{d_off}"},
        )

    clock.set_utc("2026-11-15T14:00:00Z")  # Sunday (due checkpoint!)
    today_before = ana.get("/api/today").json()
    assert "pace" not in today_before
    assert any(c["goal_id"] == goal_id for c in today_before["due_checkpoints"])
    er = today_before["execution_reality"]
    assert er["planned_actions"] == 7
    assert er["done_actions"] == 2
    assert er["missed_actions"] == 4
    assert er["remaining_actions"] == 1
    assert er["drift_alert"] is True

    # Preview endpoint (+ foreign 404)
    prev_res = ana.get(f"/api/goals/{goal_id}/checkpoint-preview")
    assert prev_res.status_code == 200, prev_res.text
    assert prev_res.json()["goal_id"] == goal_id
    assert bob.get(f"/api/goals/{goal_id}/checkpoint-preview").status_code == 404

    # Submit checkpoint with measurement + adjustments -> +15 pts, idempotent replay -> 0 duplicate pts
    chk_body = {
        "idempotency_key": "chk-es-2026-11-15",
        "measurements": [{"metric_id": metric_id, "value": 1.0, "note": "Reached A2!"}],
        "reflection_note": "Work weeks made 30m tough; shrinking slightly and adding backup cue.",
        "obstacle_note": "Late meetings",
        "adjustments": [
            {"action": "shrink_targets", "activity_id": act_id, "daily_target": 20},
            {
                "action": "add_if_then",
                "activity_id": act_id,
                "if_then_plan": {
                    "trigger": "If meetings run past 6pm",
                    "action": "Record a 5-min Spanish voice memo during dinner prep",
                },
            },
            {
                "action": "add_corrective_task",
                "task_title": "Schedule 20-min tutor call",
                "task_due_date": "2026-11-18",
            },
        ],
    }
    sub1 = ana.post(f"/api/goals/{goal_id}/checkpoints", json=chk_body)
    assert sub1.status_code == 200, sub1.text
    d1 = sub1.json()
    assert d1["deduplicated"] is False
    assert d1["points_awarded"] == 15
    assert d1["next_checkpoint_date"] == "2026-11-22"

    # Replay exact same idempotency key -> deduplicated=True, 0 extra points, 0 extra tasks
    sub2 = ana.post(f"/api/goals/{goal_id}/checkpoints", json=chk_body)
    assert sub2.status_code == 200, sub2.text
    d2 = sub2.json()
    assert d2["deduplicated"] is True
    assert d2["points_awarded"] == 0
    assert d2["checkpoint"]["checkpoint_id"] == d1["checkpoint"]["checkpoint_id"]
    assert len(repo.list_tasks(ana.user_id, goal_id=goal_id)) == 1

    # Today clears the completed due checkpoint and shows updated target + surfaced If-Then cue
    today_after = ana.get("/api/today").json()
    assert all(c["goal_id"] != goal_id for c in today_after["due_checkpoints"])
    es_card = next(a for a in today_after["activities"] if a["activity_id"] == act_id)
    assert es_card["daily_target"] == 20
    assert len(es_card["surfaced_if_then_plans"]) == 1

    # List checkpoints endpoint (+ foreign 404)
    lst = ana.get(f"/api/goals/{goal_id}/checkpoints")
    assert lst.status_code == 200
    assert len(lst.json()["checkpoints"]) == 1
    assert bob.get(f"/api/goals/{goal_id}/checkpoints").status_code == 404


def test_blueprints_list_customize_and_commit_http(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-16T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)

    bp_res = ana.get("/api/blueprints")
    assert bp_res.status_code == 200, bp_res.text
    bps = bp_res.json()["blueprints"]
    assert len(bps) == 6
    bp_ids = {b["blueprint_id"] for b in bps}
    assert {
        "weight_loss",
        "eat_better",
        "gym_habit",
        "run_marathon",
        "new_profession",
        "new_language",
    } == bp_ids

    # Unknown blueprint -> 404; invalid target_weeks -> 422
    assert ana.post("/api/blueprints/bp_unknown/customize", json={}).status_code == 404
    assert (
        ana.post(
            "/api/blueprints/weight_loss/customize",
            json={"target_weeks": 1},
        ).status_code
        == 422
    )

    # Customize Half-Marathon / Marathon blueprint -> returns valid draft + capacity impact -> commit via /api/goals/plan
    cust = ana.post(
        "/api/blueprints/run_marathon/customize",
        json={
            "start_date": "2026-11-16",
            "target_weeks": 16,
            "availability_days_per_week": 4,
        },
    )
    assert cust.status_code == 200, cust.text
    cust_data = cust.json()
    assert len(cust_data["draft"]["phases"]) == 4
    assert cust_data["weekly_capacity_impact"]["weekly_capacity_hours"] == 15.0

    commit_res = ana.post("/api/goals/plan", json=cust_data["draft"])
    assert commit_res.status_code == 200, commit_res.text
    assert len(commit_res.json()["goal"]["phases"]) == 4


def test_ai_goal_draft_503_fallbacks_happy_path_429_cap_502_and_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")

    # 1. Disabled by default -> 503 with top-3 keyword-ranked fallback_blueprints & security headers
    app_off = create_app(config=_make_config(enable_ai_planner=False), repo=repo, clock=clock)
    ana_off = _Actor(app_off)
    res_503 = ana_off.post(
        "/api/goals/ai-draft",
        json={"user_goal": "Help me train for a 10K in 10 weeks"},
    )
    assert res_503.status_code == 503, res_503.text
    body_503 = res_503.json()
    assert len(body_503["fallback_blueprints"]) == 3
    assert body_503["fallback_blueprints"][0]["blueprint_id"] == "run_marathon"
    assert "content-security-policy" in {k.lower() for k in res_503.headers}
    assert "no-store" in res_503.headers.get("cache-control", "")

    # 2. Enabled with mocked genai client factory -> 200, 422, 429 daily cap, 502 upstream error
    valid_draft_json = json.dumps(
        {
            "title": "Train for 10K",
            "why": "Build aerobic stamina",
            "start_date": "2026-11-18",
            "target_date": "2027-01-27",
            "checkpoint_cadence": "weekly",
            "checkpoint_weekday": 6,
            "expected_lag_days": 14,
            "metrics": [
                {
                    "name": "Longest run",
                    "unit": "km",
                    "measure_kind": "number",
                    "direction": "increase",
                    "baseline": 3.0,
                    "target": 10.0,
                }
            ],
            "phases": [
                {"title": "Base", "duration_weeks": 5, "metric_targets": [{"metric_name": "Longest run", "target_value": 6.5}]},
                {"title": "Build", "duration_weeks": 5, "metric_targets": [{"metric_name": "Longest run", "target_value": 10.0}]},
            ],
            "habits": [
                {
                    "title": "Easy Run",
                    "kind": "duration",
                    "daily_target": 35,
                    "schedule_mode": "times_per_week",
                    "frequency_target": 3,
                    "minimum_version": "10-min brisk jog",
                }
            ],
            "tasks": [{"title": "Sign up for local 10K", "estimated_minutes": 15}],
        }
    )

    state = {"mode": "ok"}

    class _FakeModels:
        def generate_content(self, **_kwargs: Any) -> Any:
            if state["mode"] == "bad_json":
                return SimpleNamespace(text="{not valid json")
            return SimpleNamespace(text=valid_draft_json)

    app_on = create_app(
        config=_make_config(
            enable_ai_planner=True,
            ai_planner_max_requests_per_day=2,
            google_genai_use_vertexai=True,
            google_cloud_project="demo-project",
        ),
        repo=repo,
        clock=clock,
    )
    app_on.state.genai_client_factory = lambda **_kw: SimpleNamespace(models=_FakeModels())
    ana = _Actor(app_on)
    assert ana.get("/api/me").json()["ai_planner_enabled"] is True

    # Validation error -> 422
    assert ana.post("/api/goals/ai-draft", json={"user_goal": "   "}).status_code == 422

    # 1st call -> 200 (1 remaining)
    r1 = ana.post("/api/goals/ai-draft", json={"user_goal": "Run a 10K in 10 weeks"})
    assert r1.status_code == 200, r1.text
    assert r1.json()["draft"]["title"] == "Train for 10K"
    assert r1.json()["remaining_requests_today"] == 1

    # Upstream malformed JSON -> 502 (quota counted)
    state["mode"] = "bad_json"
    r_502 = ana.post("/api/goals/ai-draft", json={"user_goal": "Learn piano basics"})
    assert r_502.status_code == 502, r_502.text

    # 3rd call same day exceeds ai_planner_daily_limit=2 -> 429
    state["mode"] = "ok"
    r_429 = ana.post("/api/goals/ai-draft", json={"user_goal": "Third attempt today"})
    assert r_429.status_code == 429, r_429.text


def test_checkins_four_periods_weekly_review_v2_capacity_and_activities_http(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _Actor(app, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_act = bob.post("/api/activities", json={"title": "Bob Run", "kind": "yes_no"}).json()[
        "activity"
    ]["activity_id"]

    # Create category-less flexible habit via POST /api/activities
    act_res = ana.post(
        "/api/activities",
        json={
            "title": "Strength Session",
            "kind": "duration",
            "daily_target": 45,
            "schedule_mode": "times_per_week",
            "frequency_target": 3,
            "schedule_days": [],
            "planned_week_days": [0, 2, 4],
            "minimum_version": "5-min bodyweight warmup",
        },
    )
    assert act_res.status_code == 200, act_res.text
    act_id = act_res.json()["activity"]["activity_id"]
    assert act_res.json()["activity"]["category_id"] is None

    # Foreign goal_id -> 404
    bob_goal = bob.post("/api/goals", json={"title": "Bob Goal"}).json()["goal"]["goal_id"]
    assert (
        ana.post(
            "/api/activities",
            json={"title": "Sneak", "kind": "yes_no", "goal_id": bob_goal},
        ).status_code
        == 404
    )

    # All 4 check-ins periods + explicit week_start + invalid period 422
    for period in ("this_week", "last_7_days", "last_14_days", "last_30_days"):
        chk_res = ana.get(f"/api/checkins?period={period}")
        assert chk_res.status_code == 200, (period, chk_res.text)
        data = chk_res.json()
        assert data["period"] == period
        assert "objective_execution" in data
        assert "weekly_capacity" in data
        assert "due_checkpoints" in data
        assert "upcoming_checkpoints" in data
        assert "weekday_miss_hotspots" in data
        assert "goldilocks_suggestions" in data
        assert "flexible_habits" in data

    assert ana.get("/api/checkins?period=this_week&week_start=2026-11-16").status_code == 200
    assert ana.get("/api/checkins?period=invalid_period").status_code == 422

    # POST /api/checkins/weekly-review with flexible habit day placement + foreign activity 404
    rev_res = ana.post(
        "/api/checkins/weekly-review",
        json={
            "week_start_date": "2026-11-16",
            "wins_note": "Hit all strength sessions",
            "misses_note": "Skipped mobility on Tuesday",
            "adjustment_note": "Shift workouts to Tue/Thu/Sat",
            "planned_week_days_by_activity": {act_id: [1, 3, 5]},
        },
    )
    assert rev_res.status_code == 200, rev_res.text
    assert rev_res.json()["updated_activities"][0]["planned_week_days"] == [1, 3, 5]
    assert (
        ana.post(
            "/api/checkins/weekly-review",
            json={
                "week_start_date": "2026-11-16",
                "planned_week_days_by_activity": {bob_act: [0, 2]},
            },
        ).status_code
        == 404
    )

    # POST /api/me/capacity: update 1..112, clear with null, reject out-of-range 422
    cap_ok = ana.post("/api/me/capacity", json={"weekly_capacity_hours": 12.5})
    assert cap_ok.status_code == 200, cap_ok.text
    assert cap_ok.json()["user"]["weekly_capacity_hours"] == 12.5
    assert cap_ok.json()["weekly_capacity"]["weekly_capacity_hours"] == 12.5

    cap_clear = ana.post("/api/me/capacity", json={"weekly_capacity_hours": None})
    assert cap_clear.status_code == 200, cap_clear.text
    assert cap_clear.json()["user"]["weekly_capacity_hours"] is None
    assert cap_clear.json()["weekly_capacity"]["weekly_capacity_hours"] is None
    assert cap_clear.json()["weekly_capacity"]["over_capacity"] is False

    assert ana.post("/api/me/capacity", json={"weekly_capacity_hours": 0.5}).status_code == 422
    assert ana.post("/api/me/capacity", json={"weekly_capacity_hours": 113.0}).status_code == 422

    # GET /api/me exposes all v2 settings top-level
    me_body = ana.get("/api/me").json()
    assert me_body["weekly_capacity_hours"] is None
    assert me_body["drift_alert_threshold_pct"] == 60
    assert me_body["weekly_accountability_digest"] is True
    assert me_body["ai_planner_enabled"] is False


def test_v2_routes_enforce_auth_401_and_csrf_403_strictly(repo: StrideRepository) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    anon = TestClient(app)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _Actor(app, user_id="user_bob", email="bob@example.com", name="Bob")

    get_routes = (
        "/api/checkins",
        "/api/blueprints",
        "/api/goals/goal_1/checkpoint-preview",
        "/api/goals/goal_1/checkpoints",
    )
    for route in get_routes:
        assert anon.get(route).status_code == 401, route

    post_routes: tuple[tuple[str, dict[str, Any]], ...] = (
        ("/api/activities", {"title": "Habit", "kind": "yes_no"}),
        (
            "/api/goals/plan",
            {
                "title": "Plan",
                "metrics": [{"name": "M", "unit": "u", "direction": "increase", "baseline": 0, "target": 10}],
            },
        ),
        ("/api/goals/ai-draft", {"user_goal": "Run 5K"}),
        ("/api/goals/goal_1/metrics/met_1", {"name": "Updated"}),
        ("/api/goals/goal_1/phases/extend", {"phase_id": "ph_1", "extra_days": 7}),
        ("/api/goals/goal_1/checkpoints", {"idempotency_key": "k-1"}),
        ("/api/blueprints/weight_loss/customize", {}),
        ("/api/checkins/weekly-review", {"week_start_date": "2026-11-16"}),
        ("/api/me/capacity", {"weekly_capacity_hours": 15.0}),
    )
    for route, payload in post_routes:
        assert anon.post(route, json=payload).status_code == 401, f"401 failed on {route}"
        assert ana.client.post(route, json=payload).status_code == 403, f"missing CSRF failed on {route}"
        assert (
            ana.client.post(
                route,
                json=payload,
                headers={CSRF_HEADER_NAME: bob.csrf_token},
            ).status_code
            == 403
        ), f"wrong CSRF failed on {route}"
