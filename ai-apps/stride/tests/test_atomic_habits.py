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
"""Unit and SQLite/FakeFirestore parity tests for Stride habit-building features (F1-F11)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import (
    HardTimerRequest,
    Household,
    LogEntryRequest,
    Membership,
    TimeEntry,
)
from stride.security import CSRF_HEADER_NAME
from stride.seed import seed_development_data
from stride.services import logging_service
from stride.services.logging_service import (
    HARD_TIMER_REQUIRED_SECONDS,
    format_praise_message,
)
from stride.services.reminders_service import build_reminder_content
from stride.storage.base import StrideRepository
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-atomic-test-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-atomic-test-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 5000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _Actor:
    """Authenticated TestClient helper preserving session cookies and CSRF headers."""

    def __init__(
        self,
        app: Any,
        *,
        user_id: str = "user_ana",
        email: str = "ana@example.com",
        name: str = "Ana",
        timezone_name: str = "UTC",
    ) -> None:
        self.client = TestClient(app, raise_server_exceptions=False)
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

    def get(self, path: str) -> Any:
        return self.client.get(path)

    def post(self, path: str, json: dict[str, Any] | None = None) -> Any:
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers={CSRF_HEADER_NAME: self.csrf_token},
        )

    def categories_by_name(self) -> dict[str, dict[str, Any]]:
        res = self.get("/api/plan")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"]}


def test_preserve_on_none_vs_empty_clear_upserts_and_sqlite_pragma_migration(
    repo: StrideRepository,
    tmp_path: Path,
) -> None:
    clock = FixedClock("2026-11-16T09:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    work_cat = ana.categories_by_name()["Core work"]["category_id"]

    # 1. Create defaults when optional fields are omitted
    created_default = ana.post(
        "/api/plan/activities",
        json={"title": "Morning Writing", "category_id": work_cat, "kind": "duration", "daily_target": 45},
    )
    assert created_default.status_code == 200, created_default.text
    act_def = created_default.json()["activity"]
    assert act_def["minimum_version"] == ""
    assert act_def["identity_label"] == ""
    assert act_def["cue_time"] is None
    assert act_def["cue_location"] == ""
    assert act_def["stack_after_activity_id"] is None
    assert act_def["stack_after_text"] == ""
    assert act_def["reward_bundle"] == ""
    assert act_def["friction_plan"] == ""

    # 2. Populate all optional cue, stack, reward, friction, and minimum fields
    anchor_id = act_def["activity_id"]
    populated_res = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep Study",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 60,
            "minimum_version": "5-min outline",
            "identity_label": "Curious builder",
            "cue_time": "08:15",
            "cue_location": "Quiet study desk",
            "stack_after_activity_id": anchor_id,
            "stack_after_text": "After espresso",
            "reward_bundle": "Lo-fi jazz playlist",
            "friction_plan": "Phone in hallway charger",
        },
    )
    assert populated_res.status_code == 200, populated_res.text
    act_pop = populated_res.json()["activity"]
    pop_id = act_pop["activity_id"]
    assert act_pop["cue_time"] == "08:15"
    assert act_pop["stack_after_activity_id"] == anchor_id

    # 3. Partial update (Goldilocks-style target resize) omitting optional fields preserves them
    resized_res = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": pop_id,
            "title": "Deep Study",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 45,
        },
    )
    assert resized_res.status_code == 200, resized_res.text
    act_preserved = resized_res.json()["activity"]
    assert act_preserved["daily_target"] == 45
    assert act_preserved["minimum_version"] == "5-min outline"
    assert act_preserved["identity_label"] == "Curious builder"
    assert act_preserved["cue_time"] == "08:15"
    assert act_preserved["cue_location"] == "Quiet study desk"
    assert act_preserved["stack_after_activity_id"] == anchor_id
    assert act_preserved["stack_after_text"] == "After espresso"
    assert act_preserved["reward_bundle"] == "Lo-fi jazz playlist"
    assert act_preserved["friction_plan"] == "Phone in hallway charger"

    # 4. Explicit empty string "" clears stored strings and sets cue_time / stack_after_activity_id to None
    cleared_res = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": pop_id,
            "title": "Deep Study",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 45,
            "minimum_version": "",
            "identity_label": "",
            "cue_time": "",
            "cue_location": "",
            "stack_after_activity_id": "",
            "stack_after_text": "",
            "reward_bundle": "",
            "friction_plan": "",
        },
    )
    assert cleared_res.status_code == 200, cleared_res.text
    act_cleared = cleared_res.json()["activity"]
    assert act_cleared["minimum_version"] == ""
    assert act_cleared["identity_label"] == ""
    assert act_cleared["cue_time"] is None
    assert act_cleared["cue_location"] == ""
    assert act_cleared["stack_after_activity_id"] is None
    assert act_cleared["stack_after_text"] == ""
    assert act_cleared["reward_bundle"] == ""
    assert act_cleared["friction_plan"] == ""

    # 5. Goal preserve-on-None vs ""-clear for identity_statement
    g_create = ana.post(
        "/api/goals",
        json={
            "title": "Publish Research Notes",
            "why": "Share clear engineering insights",
            "identity_statement": "I am a consistent writer",
        },
    )
    assert g_create.status_code == 200, g_create.text
    goal_id = g_create.json()["goal"]["goal_id"]
    assert g_create.json()["goal"]["identity_statement"] == "I am a consistent writer"

    g_preserve = ana.post(
        "/api/goals",
        json={
            "goal_id": goal_id,
            "title": "Publish Weekly Notes",
            "why": "Updated why",
        },
    )
    assert g_preserve.status_code == 200
    assert g_preserve.json()["goal"]["identity_statement"] == "I am a consistent writer"

    g_clear = ana.post(
        "/api/goals",
        json={
            "goal_id": goal_id,
            "title": "Publish Weekly Notes",
            "why": "Updated why",
            "identity_statement": "",
        },
    )
    assert g_clear.status_code == 200
    assert g_clear.json()["goal"]["identity_statement"] == ""

    # 6. Pre-existing legacy SQLite database upgrades cleanly via _apply_column_migrations
    legacy_db = tmp_path / "legacy_pre_atomic.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE activities (
            user_id TEXT NOT NULL,
            activity_id TEXT NOT NULL,
            category_id TEXT NOT NULL,
            created_local_date TEXT NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            payload_json TEXT NOT NULL,
            PRIMARY KEY (user_id, activity_id)
        );
        CREATE TABLE goals (
            user_id TEXT NOT NULL,
            goal_id TEXT NOT NULL,
            status TEXT NOT NULL,
            target_date TEXT,
            payload_json TEXT NOT NULL,
            PRIMARY KEY (user_id, goal_id)
        );
        """
    )
    conn.commit()
    conn.close()

    upgraded_repo = SQLiteRepository(legacy_db)
    try:
        migrated_app = create_app(config=_make_config(), repo=upgraded_repo, clock=clock)
        mig_actor = _Actor(migrated_app, user_id="user_mig", email="mig@example.com", name="Mig")
        mig_cat = mig_actor.categories_by_name()["Core work"]["category_id"]
        r_act = mig_actor.post(
            "/api/plan/activities",
            json={"title": "Migrated Habit", "category_id": mig_cat, "cue_time": "07:45"},
        )
        assert r_act.status_code == 200
        r_goal = mig_actor.post(
            "/api/goals",
            json={"title": "Migrated Goal", "identity_statement": "I am adaptable"},
        )
        assert r_goal.status_code == 200
    finally:
        upgraded_repo.close()


def test_habit_stack_validation_404_ownership_and_422_self_archived_cycle(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T09:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    bob = _Actor(app, user_id="user_bob", email="bob@example.com", name="Bob")
    ana_cat = ana.categories_by_name()["Core work"]["category_id"]
    bob_cat = bob.categories_by_name()["Core work"]["category_id"]

    bob_act = bob.post(
        "/api/plan/activities",
        json={"title": "Bob Private Habit", "category_id": bob_cat},
    ).json()["activity"]["activity_id"]

    # Unknown or foreign stack_after_activity_id -> 404
    for unknown_or_foreign in ("act_missing_404", bob_act):
        res_404 = ana.post(
            "/api/plan/activities",
            json={
                "title": "Follower",
                "category_id": ana_cat,
                "stack_after_activity_id": unknown_or_foreign,
            },
        )
        assert res_404.status_code == 404, res_404.text

    # Malformed cue_time or stack_after_activity_id -> 422
    for bad_time in ("25:00", "9:00", "08:60", "not-a-time"):
        assert (
            ana.post(
                "/api/plan/activities",
                json={"title": "Bad Time", "category_id": ana_cat, "cue_time": bad_time},
            ).status_code
            == 422
        )
    for bad_id in ("../bad", "a/b", "__reserved__", "x" * 65):
        assert (
            ana.post(
                "/api/plan/activities",
                json={
                    "title": "Bad Stack ID",
                    "category_id": ana_cat,
                    "stack_after_activity_id": bad_id,
                },
            ).status_code
            == 422
        )

    act_a = ana.post(
        "/api/plan/activities",
        json={"title": "Habit A", "category_id": ana_cat},
    ).json()["activity"]["activity_id"]
    act_b = ana.post(
        "/api/plan/activities",
        json={"title": "Habit B", "category_id": ana_cat, "stack_after_activity_id": act_a},
    ).json()["activity"]["activity_id"]
    act_c = ana.post(
        "/api/plan/activities",
        json={"title": "Habit C", "category_id": ana_cat, "stack_after_activity_id": act_b},
    ).json()["activity"]["activity_id"]

    # Self-link (a -> a) -> 422
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": act_a,
                "title": "Habit A",
                "category_id": ana_cat,
                "stack_after_activity_id": act_a,
            },
        ).status_code
        == 422
    )

    # 2-node cycle (a -> b -> a) and 3-node cycle (a -> c -> b -> a) -> 422
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": act_a,
                "title": "Habit A",
                "category_id": ana_cat,
                "stack_after_activity_id": act_b,
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": act_a,
                "title": "Habit A",
                "category_id": ana_cat,
                "stack_after_activity_id": act_c,
            },
        ).status_code
        == 422
    )

    # Archived anchor -> 422
    archived_anchor = ana.post(
        "/api/plan/activities",
        json={"title": "Old Anchor", "category_id": ana_cat, "archived": True},
    ).json()["activity"]["activity_id"]
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "title": "Cannot Stack Archived",
                "category_id": ana_cat,
                "stack_after_activity_id": archived_anchor,
            },
        ).status_code
        == 422
    )


def test_today_topological_cue_and_stack_ordering_and_label_fallback(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T09:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat = ana.categories_by_name()["Self-improvement"]["category_id"]

    untimed_root = ana.post(
        "/api/plan/activities",
        json={"title": "Untimed Reading", "category_id": cat},
    ).json()["activity"]["activity_id"]
    clock.advance(days=1)  # 2026-11-17 so untimed_root has strictly earlier created_local_date
    late_root = ana.post(
        "/api/plan/activities",
        json={"title": "Evening Stretch", "category_id": cat, "cue_time": "20:00"},
    ).json()["activity"]["activity_id"]
    early_root = ana.post(
        "/api/plan/activities",
        json={"title": "Morning Espresso", "category_id": cat, "cue_time": "07:00"},
    ).json()["activity"]["activity_id"]
    child_1 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Journal 5 Lines",
            "category_id": cat,
            "stack_after_activity_id": early_root,
            "stack_after_text": "Fallback after coffee",
        },
    ).json()["activity"]["activity_id"]
    grandchild = ana.post(
        "/api/plan/activities",
        json={
            "title": "Plan Top Priority",
            "category_id": cat,
            "stack_after_activity_id": child_1,
        },
    ).json()["activity"]["activity_id"]

    today_cards = ana.get("/api/today").json()["activities"]
    ordered_ids = [c["activity_id"] for c in today_cards]
    assert ordered_ids == [early_root, child_1, grandchild, late_root, untimed_root]

    child_card = next(c for c in today_cards if c["activity_id"] == child_1)
    assert child_card["stack_after_label"] == "Morning Espresso"

    # Archive early_root -> child_1 falls back to stack_after_text and becomes an untimed root
    # ordered after untimed_root (2026-11-16 < 2026-11-17), keeping grandchild right after child_1
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": early_root,
                "title": "Morning Espresso",
                "category_id": cat,
                "cue_time": "07:00",
                "archived": True,
            },
        ).status_code
        == 200
    )
    after_archive = ana.get("/api/today").json()["activities"]
    assert [c["activity_id"] for c in after_archive] == [
        late_root,
        untimed_root,
        child_1,
        grandchild,
    ]
    child_after = next(c for c in after_archive if c["activity_id"] == child_1)
    assert child_after["stack_after_label"] == "Fallback after coffee"


def test_praise_message_untouched_and_post_log_feedback_across_all_return_sites(
    repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Exact praise_message invariance across all 3 tones and outcomes
    assert (
        format_praise_message(
            label="Deep work",
            minutes=30,
            outcome="logged",
            points_awarded=30,
            total_points=120,
            tone="supportive",
        )
        == "Nice work on Deep work: +30 min logged (+30 pts, 120 pts total)."
    )
    assert (
        format_praise_message(
            label="Deep work",
            minutes=30,
            outcome="logged",
            points_awarded=30,
            total_points=120,
            tone="direct",
        )
        == "Deep work: +30 min, +30 pts (120 pts total)."
    )
    assert (
        format_praise_message(
            label="No sugar",
            minutes=0,
            outcome="slip",
            points_awarded=0,
            total_points=120,
            tone="balanced",
        )
        == "Slip recorded on No sugar (+0 pts, 120 pts total). Streak reset."
    )

    clock = FixedClock("2026-11-16T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    anchor = ana.post(
        "/api/plan/activities",
        json={
            "title": "Run",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "quick_increments": [15, 30],
            "identity_label": "Runner fallback",
        },
    ).json()["activity"]
    follower = ana.post(
        "/api/plan/activities",
        json={
            "title": "Mobility",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 15,
            "quick_increments": [10, 15],
            "minimum_version": "2-min calf stretch",
            "stack_after_activity_id": anchor["activity_id"],
        },
    ).json()["activity"]
    standalone_plain = ana.post(
        "/api/plan/activities",
        json={"title": "Plain Check", "category_id": cat_id, "kind": "yes_no"},
    ).json()["activity"]
    avoid_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Soda",
            "category_id": cat_id,
            "kind": "avoid",
            "identity_label": "Clean hydration",
        },
    ).json()["activity"]

    # Goal with empty identity_statement inherits activity.identity_label while keeping goal_id/title
    goal_empty_stmt = ana.post(
        "/api/goals",
        json={
            "title": "Cardio Base",
            "linked_activity_ids": [anchor["activity_id"]],
        },
    ).json()["goal"]

    # Return site #4: Fresh insert
    log_1 = ana.post(
        "/api/log",
        json={
            "activity_id": anchor["activity_id"],
            "category_id": cat_id,
            "minutes": 30,
            "outcome": "done",
            "idempotency_key": "run-k1",
        },
    )
    assert log_1.status_code == 200, log_1.text
    b1 = log_1.json()
    assert b1["deduplicated"] is False
    assert b1["identity_vote"] == {
        "goal_id": goal_empty_stmt["goal_id"],
        "goal_title": "Cardio Base",
        "identity_statement": "Runner fallback",
        "votes_30d": 1,
        "votes_total": 1,
    }
    assert b1["next_stacked_activity"] == {
        "activity_id": follower["activity_id"],
        "title": "Mobility",
        "category_id": cat_id,
        "kind": "duration",
        "suggested_minutes": 10,
        "minimum_version": "2-min calf stretch",
    }

    # Now set Goal.identity_statement -> overrides activity.identity_label
    ana.post(
        "/api/goals",
        json={
            "goal_id": goal_empty_stmt["goal_id"],
            "title": "Cardio Base",
            "identity_statement": "I am an endurance athlete",
            "linked_activity_ids": [anchor["activity_id"]],
        },
    )

    # Return site #2: Fast-path idempotency_key replay
    replay = ana.post(
        "/api/log",
        json={
            "activity_id": anchor["activity_id"],
            "category_id": cat_id,
            "minutes": 30,
            "outcome": "done",
            "idempotency_key": "run-k1",
        },
    ).json()
    assert replay["deduplicated"] is True
    assert replay["identity_vote"]["identity_statement"] == "I am an endurance athlete"
    assert replay["next_stacked_activity"]["activity_id"] == follower["activity_id"]

    # Return site #1: _bind_deduplicated_idempotency_alias (already-met duration `done` with new key)
    alias_dedup = ana.post(
        "/api/log",
        json={
            "activity_id": anchor["activity_id"],
            "category_id": cat_id,
            "outcome": "done",
            "idempotency_key": "run-k2-alias",
        },
    ).json()
    assert alias_dedup["deduplicated"] is True
    assert alias_dedup["identity_vote"]["votes_total"] == 1
    assert alias_dedup["next_stacked_activity"]["activity_id"] == follower["activity_id"]

    # Complete follower -> next_stacked_activity becomes None
    ana.post(
        "/api/log",
        json={
            "activity_id": follower["activity_id"],
            "category_id": cat_id,
            "minutes": 15,
            "outcome": "done",
            "idempotency_key": "mob-k1",
        },
    )
    replay_after_follower = ana.post(
        "/api/log",
        json={
            "activity_id": anchor["activity_id"],
            "category_id": cat_id,
            "minutes": 30,
            "outcome": "done",
            "idempotency_key": "run-k1",
        },
    ).json()
    assert replay_after_follower["next_stacked_activity"] is None

    # Return site #3: Concurrent `!created` replay inside log_time_entry
    user_obj = repo.get_user(ana.user_id)
    assert user_obj is not None
    existing_run_entry = repo.get_time_entry_by_idempotency_key(ana.user_id, "run-k1")
    assert existing_run_entry is not None
    monkeypatch.setattr(repo, "get_time_entry_by_idempotency_key", lambda *_a, **_kw: None)
    monkeypatch.setattr(
        repo,
        "record_time_entry",
        lambda _uid, _ent: (existing_run_entry, False),
    )
    race_resp = logging_service.log_time_entry(
        repo,
        clock,
        user_obj,
        LogEntryRequest(
            activity_id=anchor["activity_id"],
            category_id=cat_id,
            minutes=30,
            outcome="done",
            idempotency_key="run-k1",
        ),
    )
    assert race_resp.deduplicated is True
    assert race_resp.identity_vote is not None
    assert race_resp.identity_vote.identity_statement == "I am an endurance athlete"
    monkeypatch.undo()

    # Plain activity without goal or identity_label -> identity_vote is None; avoid slip -> None
    plain_log = ana.post(
        "/api/log",
        json={
            "activity_id": standalone_plain["activity_id"],
            "category_id": cat_id,
            "outcome": "done",
            "idempotency_key": "plain-k1",
        },
    ).json()
    assert plain_log["identity_vote"] is None

    slip_log = ana.post(
        "/api/log",
        json={
            "activity_id": avoid_act["activity_id"],
            "category_id": cat_id,
            "outcome": "slip",
            "idempotency_key": "soda-slip-1",
        },
    ).json()
    assert slip_log["identity_vote"] is None


def test_full_history_one_vote_per_day_avoid_kept_ratio_and_undo_reversal_past_day_30(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-10-01T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    build_id = ana.post(
        "/api/plan/activities",
        json={
            "title": "Guitar Practice",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 60,
            "identity_label": "Musician",
        },
    ).json()["activity"]["activity_id"]
    avoid_id = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Late Scrolling",
            "category_id": cat_id,
            "kind": "avoid",
            "identity_label": "Rested reader",
            "friction_plan": "Leave phone in kitchen at 21:30",
        },
    ).json()["activity"]["activity_id"]
    goal_id = ana.post(
        "/api/goals",
        json={
            "title": "Evening Craft",
            "identity_statement": "I protect calm creative evenings",
            "linked_activity_ids": [build_id],
        },
    ).json()["goal"]["goal_id"]

    # Simulate 45 days:
    # - Day 0: +15m x 4 chunks on build_id (= 1 vote, met) + kept on avoid_id
    # - Days 1..43: partial +20m (< 60m target!) on build_id (= 1 vote/day while is_met=False!)
    #   and kept on avoid_id on all days except day 10 (slip after kept -> 0 votes)
    # - Day 44 (today): 1 minimum log on build_id + kept on avoid_id -> then undo both!
    last_build_entry_id = ""
    last_avoid_entry_id = ""
    for day_idx in range(45):
        if day_idx == 0:
            for chunk in range(4):
                r = ana.post(
                    "/api/log",
                    json={
                        "activity_id": build_id,
                        "category_id": cat_id,
                        "minutes": 15,
                        "outcome": "logged",
                        "idempotency_key": f"b-0-{chunk}",
                    },
                )
                assert r.status_code == 200
            assert r.json()["identity_vote"]["votes_total"] == 1
        elif day_idx < 44:
            r = ana.post(
                "/api/log",
                json={
                    "activity_id": build_id,
                    "category_id": cat_id,
                    "minutes": 20,
                    "outcome": "logged",
                    "idempotency_key": f"b-{day_idx}",
                },
            )
            assert r.status_code == 200
        else:
            r = ana.post(
                "/api/log",
                json={
                    "activity_id": build_id,
                    "category_id": cat_id,
                    "minutes": 2,
                    "outcome": "minimum",
                    "idempotency_key": f"b-{day_idx}-min",
                },
            )
            assert r.status_code == 200
            last_build_entry_id = r.json()["entry"]["entry_id"]

        rk = ana.post(
            "/api/log",
            json={
                "activity_id": avoid_id,
                "category_id": cat_id,
                "outcome": "kept",
                "idempotency_key": f"a-{day_idx}-kept",
            },
        )
        assert rk.status_code == 200
        if day_idx == 10:
            rs = ana.post(
                "/api/log",
                json={
                    "activity_id": avoid_id,
                    "category_id": cat_id,
                    "outcome": "slip",
                    "idempotency_key": f"a-{day_idx}-slip",
                },
            )
            assert rs.status_code == 200
        if day_idx == 44:
            last_avoid_entry_id = rk.json()["entry"]["entry_id"]

        if day_idx < 44:
            clock.advance(days=1)

    # On Day 44: build_id has 45 total vote-days (30 in trailing 30d), while trailing 7d had 0 full targets met!
    goals_view = ana.get(f"/api/goals/{goal_id}").json()
    assert goals_view["identity_votes_total"] == 45
    assert goals_view["identity_votes_30d"] == 30

    today_payload = ana.get("/api/today").json()
    build_card = next(c for c in today_payload["activities"] if c["activity_id"] == build_id)
    avoid_card = next(c for c in today_payload["activities"] if c["activity_id"] == avoid_id)
    assert build_card["consistency_7d"]["days_met"] == 0
    assert avoid_card["avoid_days_due"] == 45
    assert avoid_card["avoid_days_kept"] == 44

    # Immediate reversal on undo
    assert ana.post(f"/api/log/{last_build_entry_id}/undo").status_code == 200
    assert ana.post(f"/api/log/{last_avoid_entry_id}/undo").status_code == 200

    goals_after_undo = ana.get(f"/api/goals/{goal_id}").json()
    assert goals_after_undo["identity_votes_total"] == 44
    assert goals_after_undo["identity_votes_30d"] == 29

    today_after_undo = ana.get("/api/today").json()
    avoid_after_undo = next(
        c for c in today_after_undo["activities"] if c["activity_id"] == avoid_id
    )
    assert avoid_after_undo["avoid_days_due"] == 45
    assert avoid_after_undo["avoid_days_kept"] == 43


def test_never_miss_twice_skips_rest_days_rescues_chain_and_prioritizes_evening_reminder(
    repo: StrideRepository,
) -> None:
    # Thursday 2026-11-12 -> create two weekday habits (Mon-Fri: [0,1,2,3,4])
    clock = FixedClock("2026-11-12T18:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Core work"]["category_id"]

    steady_id = ana.post(
        "/api/plan/activities",
        json={
            "title": "Alpha Steady",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4],
            "minimum_version": "2-min review",
        },
    ).json()["activity"]["activity_id"]
    at_risk_id = ana.post(
        "/api/plan/activities",
        json={
            "title": "Zeta BounceBack",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4],
            "minimum_version": "2-min outline",
        },
    ).json()["activity"]["activity_id"]

    # Log both on Thursday 2026-11-12; on Friday 2026-11-13 log ONLY steady_id (at_risk_id misses Friday!)
    ana.post("/api/log", json={"activity_id": steady_id, "category_id": cat_id, "minutes": 30, "idempotency_key": "thu-s"})
    ana.post("/api/log", json={"activity_id": at_risk_id, "category_id": cat_id, "minutes": 30, "idempotency_key": "thu-z"})

    clock.set_utc("2026-11-13T18:00:00Z")  # Friday
    ana.post("/api/log", json={"activity_id": steady_id, "category_id": cat_id, "minutes": 30, "idempotency_key": "fri-s"})

    # Saturday 2026-11-14 (rest day): due_today is False, at_risk_of_miss_twice is False
    clock.set_utc("2026-11-14T18:00:00Z")
    sat_card = next(
        c for c in ana.get("/api/today").json()["activities"] if c["activity_id"] == at_risk_id
    )
    assert sat_card["due_today"] is False
    assert sat_card["previous_due_date"] == "2026-11-13"
    assert sat_card["at_risk_of_miss_twice"] is False
    assert sat_card["rescued_miss_twice_today"] is False

    # Monday 2026-11-16 (next scheduled due day, skipping Sat/Sun rest days!):
    clock.set_utc("2026-11-16T19:00:00Z")
    mon_cards = {c["activity_id"]: c for c in ana.get("/api/today").json()["activities"]}
    assert mon_cards[steady_id]["at_risk_of_miss_twice"] is False
    assert mon_cards[at_risk_id]["previous_due_date"] == "2026-11-13"
    assert mon_cards[at_risk_id]["at_risk_of_miss_twice"] is True
    assert mon_cards[at_risk_id]["rescued_miss_twice_today"] is False

    # Evening reminder places Zeta BounceBack ahead of Alpha Steady
    user_obj = repo.get_user(ana.user_id)
    assert user_obj is not None
    _title, evening_body, _push = build_reminder_content(repo, clock, user_obj, "evening")
    assert "Zeta BounceBack" in evening_body
    assert "2-min minimum (2-min outline)" in evening_body

    # Rescue chain with 2-min minimum -> flips to rescued_miss_twice_today=True
    rescue_log = ana.post(
        "/api/log",
        json={
            "activity_id": at_risk_id,
            "category_id": cat_id,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "mon-rescue",
        },
    ).json()
    after_rescue = next(
        c for c in ana.get("/api/today").json()["activities"] if c["activity_id"] == at_risk_id
    )
    assert after_rescue["at_risk_of_miss_twice"] is False
    assert after_rescue["rescued_miss_twice_today"] is True

    # Undo -> reverts back to at_risk_of_miss_twice=True
    ana.post(f"/api/log/{rescue_log['entry']['entry_id']}/undo")
    after_undo = next(
        c for c in ana.get("/api/today").json()["activities"] if c["activity_id"] == at_risk_id
    )
    assert after_undo["at_risk_of_miss_twice"] is True
    assert after_undo["rescued_miss_twice_today"] is False


def test_me_30d_chain_statuses_and_consistency_7d_delta_cold_start(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-10T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    # Cold-start: created on 2026-11-10 -> prior 7d has 0 due days -> consistency_7d_delta_pct is None
    build_id = ana.post(
        "/api/plan/activities",
        json={"title": "Mobility", "category_id": cat_id, "kind": "duration", "daily_target": 20},
    ).json()["activity"]["activity_id"]
    avoid_id = ana.post(
        "/api/plan/activities",
        json={"title": "No Caffeine Late", "category_id": cat_id, "kind": "avoid"},
    ).json()["activity"]["activity_id"]

    me_cold = ana.get("/api/me").json()
    assert len(me_cold["chain_30d"]) == 30
    assert me_cold["consistency_7d_delta_pct"] is None
    assert me_cold["chain_30d"][0]["status"] == "not_due"
    assert me_cold["chain_30d"][-1]["status"] == "pending"

    # Day 0 (2026-11-10): met both -> "met"
    ana.post("/api/log", json={"activity_id": build_id, "category_id": cat_id, "minutes": 20, "idempotency_key": "d0-b"})
    ana.post("/api/log", json={"activity_id": avoid_id, "category_id": cat_id, "outcome": "kept", "idempotency_key": "d0-a"})

    # Day 1 (2026-11-11): minimum on build + kept on avoid -> "minimum"
    clock.set_utc("2026-11-11T12:00:00Z")
    ana.post("/api/log", json={"activity_id": build_id, "category_id": cat_id, "minutes": 2, "outcome": "minimum", "idempotency_key": "d1-b"})
    ana.post("/api/log", json={"activity_id": avoid_id, "category_id": cat_id, "outcome": "kept", "idempotency_key": "d1-a"})

    # Day 2 (2026-11-12): slip on avoid -> "slip"
    clock.set_utc("2026-11-12T12:00:00Z")
    ana.post("/api/log", json={"activity_id": avoid_id, "category_id": cat_id, "outcome": "slip", "idempotency_key": "d2-s"})

    # Day 3..6 (2026-11-13..16): missed (no logs)
    # Days 7..13 (2026-11-17..23): log full target + kept on days 7..12, leave day 13 (today) pending
    for day_num in range(17, 23):
        clock.set_utc(f"2026-11-{day_num:02d}T12:00:00Z")
        ana.post("/api/log", json={"activity_id": build_id, "category_id": cat_id, "minutes": 20, "idempotency_key": f"d{day_num}-b"})
        ana.post("/api/log", json={"activity_id": avoid_id, "category_id": cat_id, "outcome": "kept", "idempotency_key": f"d{day_num}-a"})

    clock.set_utc("2026-11-23T12:00:00Z")
    me_after = ana.get("/api/me").json()
    by_date = {item["local_date"]: item["status"] for item in me_after["chain_30d"]}
    assert by_date["2026-11-09"] == "not_due"
    assert by_date["2026-11-10"] == "met"
    assert by_date["2026-11-11"] == "minimum"
    assert by_date["2026-11-12"] == "slip"
    assert by_date["2026-11-13"] == "missed"
    assert by_date["2026-11-23"] == "pending"
    assert isinstance(me_after["consistency_7d_delta_pct"], int)
    assert me_after["consistency_7d_delta_pct"] > 0


def test_goal_momentum_signal_all_five_states_on_list_and_detail(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-01T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    high_effort_id = ana.post(
        "/api/plan/activities",
        json={"title": "Steady Training", "category_id": cat_id, "kind": "yes_no"},
    ).json()["activity"]["activity_id"]
    low_effort_id = ana.post(
        "/api/plan/activities",
        json={"title": "Sporadic Drill", "category_id": cat_id, "kind": "yes_no"},
    ).json()["activity"]["activity_id"]

    # 1. getting_started on Day 1 (< 5 due days)
    g_plateau = ana.post(
        "/api/goals",
        json={"title": "Plateau Goal", "linked_activity_ids": [high_effort_id]},
    ).json()["goal"]["goal_id"]
    m_plateau = ana.post(
        f"/api/goals/{g_plateau}/metrics",
        json={"name": "Jump Height", "unit": "cm", "direction": "increase", "baseline": 40.0, "target": 60.0},
    ).json()["metric"]["metric_id"]
    ana.post(f"/api/metrics/{m_plateau}/measurements", json={"value": 46.0, "local_date": "2026-11-01"})

    assert ana.get(f"/api/goals/{g_plateau}").json()["momentum_signal"]["state"] == "getting_started"

    g_compound = ana.post(
        "/api/goals",
        json={"title": "Compounding Goal", "linked_activity_ids": [high_effort_id]},
    ).json()["goal"]["goal_id"]
    m_compound = ana.post(
        f"/api/goals/{g_compound}/metrics",
        json={"name": "VO2", "unit": "ml", "direction": "increase", "baseline": 40.0, "target": 50.0},
    ).json()["metric"]["metric_id"]

    g_gap = ana.post(
        "/api/goals",
        json={"title": "Effort Gap Goal", "linked_activity_ids": [low_effort_id]},
    ).json()["goal"]["goal_id"]
    m_gap = ana.post(
        f"/api/goals/{g_gap}/metrics",
        json={"name": "Plank", "unit": "sec", "direction": "increase", "baseline": 30.0, "target": 120.0},
    ).json()["metric"]["goal_id"]
    assert m_gap == g_gap

    g_achieved = ana.post(
        "/api/goals",
        json={"title": "Achieved By Metric", "linked_activity_ids": [low_effort_id]},
    ).json()["goal"]["goal_id"]
    m_achieved = ana.post(
        f"/api/goals/{g_achieved}/metrics",
        json={"name": "Pull-ups", "unit": "reps", "direction": "increase", "baseline": 2.0, "target": 10.0},
    ).json()["metric"]["metric_id"]

    # Advance across 10 days (2026-11-01 .. 2026-11-10):
    # - high_effort_id logged 9/10 days (90% >= 75%)
    # - low_effort_id logged 2/10 days (20% < 60%)
    for day in range(1, 11):
        clock.set_utc(f"2026-11-{day:02d}T12:00:00Z")
        if day <= 9:
            ana.post(
                "/api/log",
                json={"activity_id": high_effort_id, "category_id": cat_id, "outcome": "done", "idempotency_key": f"hi-{day}"},
            )
        if day <= 2:
            ana.post(
                "/api/log",
                json={"activity_id": low_effort_id, "category_id": cat_id, "outcome": "done", "idempotency_key": f"lo-{day}"},
            )

    # Record flat 30% measurement on m_plateau (46.0 -> still 46.0 = 30%, delta 0 <= 0 while < 50%),
    # 40% rising measurement on m_compound (44.0 = 40%), and 100% measurement on m_achieved (10.0 = 100%)
    ana.post(f"/api/metrics/{m_plateau}/measurements", json={"value": 46.0, "local_date": "2026-11-10"})
    ana.post(f"/api/metrics/{m_compound}/measurements", json={"value": 44.0, "local_date": "2026-11-10"})
    ana.post(f"/api/metrics/{m_achieved}/measurements", json={"value": 10.0, "local_date": "2026-11-10"})

    g_unlinked = ana.post(
        "/api/goals",
        json={"title": "Unlinked Fresh Goal"},
    ).json()["goal"]["goal_id"]

    listed = {g["goal"]["goal_id"]: g for g in ana.get("/api/goals").json()["goals"]}
    expected_states = {
        g_achieved: "achieved",
        g_unlinked: "getting_started",
        g_plateau: "plateau_stay_course",
        g_compound: "compounding",
        g_gap: "effort_gap",
    }
    for gid, exp_state in expected_states.items():
        assert listed[gid]["momentum_signal"]["state"] == exp_state
        detail = ana.get(f"/api/goals/{gid}").json()
        assert detail["momentum_signal"]["state"] == exp_state


def test_plan_review_digest_and_goldilocks_three_rules_cold_start_and_noop_guards(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-09T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app)
    cat_id = ana.categories_by_name()["Core work"]["category_id"]

    # 1. Habits covering scale_down, add_minimum, level_up, plus floor (10m) & cap (180m) no-op guards
    scale_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Overambitious Reading",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 60,
            "minimum_version": "Read 1 page",
        },
    ).json()["activity"]["activity_id"]
    min_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Daily Sketch",
            "category_id": cat_id,
            "kind": "yes_no",
            "minimum_version": "",
        },
    ).json()["activity"]["activity_id"]
    level_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Steady Coding",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 50,
            "minimum_version": "5-min kata",
        },
    ).json()["activity"]["activity_id"]
    floor_noop = ana.post(
        "/api/plan/activities",
        json={
            "title": "Floor Habit",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 10,
            "minimum_version": "1-min breath",
        },
    ).json()["activity"]["activity_id"]
    cap_noop = ana.post(
        "/api/plan/activities",
        json={
            "title": "Cap Habit",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 180,
            "minimum_version": "5-min sprint",
        },
    ).json()["activity"]["activity_id"]

    # Cold start on Day 1: 0 suggestions
    assert ana.get("/api/plan").json()["goldilocks_suggestions"] == []

    # Simulate 14 days (2026-11-09 .. 2026-11-22):
    # - level_act & cap_noop met on all 13 prior days (days 0..12), 0 entries yet on today (day 13 = 2026-11-22) -> 13/14 = 93% >= 90%, last 5 completed due days all met!
    # - scale_act met on only 2 days (days 0, 2; missed day 1 -> rescued on day 2; missed day 11 -> rescued on day 12!) -> < 50%
    # - min_act met on 8/14 days (57% < 65%)
    # - floor_noop met on 0/14 days (0% < 50%, but at 10m floor -> no-op guarded!)
    for offset in range(14):
        d_str = f"2026-11-{9 + offset:02d}"
        clock.set_utc(f"{d_str}T12:00:00Z")
        if offset < 13:
            ana.post("/api/log", json={"activity_id": level_act, "category_id": cat_id, "minutes": 50, "idempotency_key": f"lv-{offset}"})
            ana.post("/api/log", json={"activity_id": cap_noop, "category_id": cat_id, "minutes": 180, "idempotency_key": f"cp-{offset}"})
        if offset in (0, 2, 12):
            ana.post("/api/log", json={"activity_id": scale_act, "category_id": cat_id, "minutes": 60, "idempotency_key": f"sc-{offset}"})
        if offset < 8:
            ana.post("/api/log", json={"activity_id": min_act, "category_id": cat_id, "outcome": "done", "idempotency_key": f"mn-{offset}"})

    # Postpone a task twice in the trailing 7d window with "low_energy"
    tsk = ana.post(
        "/api/tasks",
        json={"title": "Write Retro", "category_id": cat_id, "planned_date": "2026-11-20"},
    ).json()["task"]["task_id"]
    ana.post(f"/api/tasks/{tsk}/postpone", json={"to_date": "2026-11-21", "reason_code": "low_energy"})
    ana.post(f"/api/tasks/{tsk}/postpone", json={"to_date": "2026-11-22", "reason_code": "low_energy"})

    plan = ana.get("/api/plan").json()
    digest = plan["review_digest"]
    assert digest["chains_rescued_7d"] >= 1
    assert digest["identity_votes_7d"] > 0
    assert digest["top_postpone_reason"] == "low_energy"

    suggestions = plan["goldilocks_suggestions"]
    assert len(suggestions) == 3
    by_act = {s["activity_id"]: s for s in suggestions}
    assert floor_noop not in by_act
    assert cap_noop not in by_act

    assert by_act[scale_act]["rule"] == "scale_down"
    assert by_act[scale_act]["suggested_target"] == 45
    assert by_act[min_act]["rule"] == "add_minimum"
    assert by_act[min_act]["suggested_minimum_version"] == "2-min starter: Daily Sketch"
    assert by_act[level_act]["rule"] == "level_up"
    assert by_act[level_act]["suggested_target"] == 55


def test_household_cheers_csrf_privacy_idempotency_export_and_delete_account_parity(
    repo: StrideRepository,
    sqlite_repo: SQLiteRepository,
    firestore_repo: FirestoreRepository,
) -> None:
    # 1. Seed invariance check first on empty repo? Use separate fresh SQLite/Firestore check at end;
    # here exercise full household cheers lifecycle on `repo`.
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana = _Actor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    eri = _Actor(app, user_id="user_eri", email="eri@example.com", name="Eri")
    outsider = _Actor(app, user_id="user_out", email="out@example.com", name="Outsider")

    # Missing CSRF -> 403
    assert (
        ana.client.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )

    # Self-cheer -> 422; extra free-text field -> 422; invalid cheer_code -> 422
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana.user_id, "cheer_code": "streak"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/family/cheers",
            json={
                "recipient_user_id": eri.user_id,
                "cheer_code": "streak",
                "message": "Free text disallowed",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "invalid_code"},
        ).status_code
        == 422
    )

    # Solo sender (not in household yet) -> 403
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )

    # Form household with Ana + Eri + 4 extra peers to test <= 5 Family & <= 3 Today caps
    hh_id = ana.post("/api/family/households", json={"name": "Casa Santos"}).json()[
        "household"
    ]["household_id"]
    repo.upsert_membership(
        Membership(
            household_id=hh_id,
            user_id=eri.user_id,
            role="member",
            joined_at=clock.now_utc_iso(),
        )
    )

    # Cross-household outsider -> 403
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": outsider.user_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )
    assert (
        outsider.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana.user_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )

    # Initial Family member cards: self omits can_cheer/cheered_today; peer includes can_cheer=True, cheered_today=False
    fam_before = ana.get("/api/family").json()
    self_card = next(m for m in fam_before["members"] if m["user_id"] == ana.user_id)
    eri_card = next(m for m in fam_before["members"] if m["user_id"] == eri.user_id)
    assert "can_cheer" not in self_card and "cheered_today" not in self_card
    assert eri_card["can_cheer"] is True and eri_card["cheered_today"] is False

    # Send cheer 1/day/pair -> deduplicated=False, repeat -> deduplicated=True
    c1 = ana.post(
        "/api/family/cheers",
        json={"recipient_user_id": eri.user_id, "cheer_code": "streak"},
    )
    assert c1.status_code == 200, c1.text
    assert c1.json()["deduplicated"] is False
    cheer_id = c1.json()["cheer"]["cheer_id"]

    c1_dup = ana.post(
        "/api/family/cheers",
        json={"recipient_user_id": eri.user_id, "cheer_code": "milestone"},
    )
    assert c1_dup.status_code == 200
    assert c1_dup.json()["deduplicated"] is True
    assert c1_dup.json()["cheer"]["cheer_id"] == cheer_id
    assert c1_dup.json()["cheer"]["cheer_code"] == "streak"

    # Eri also cheers Ana (so Eri both sent and received cheers -> tests FakeWriteBatch dedup on delete!)
    assert (
        eri.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana.user_id, "cheer_code": "keep_going"},
        ).status_code
        == 200
    )

    # Add 4 more household peers cheering Eri so Eri has 5 received cheers (> 3 Today cap) and household has 6 (> 5 Family cap)
    for idx in range(4):
        clock.advance(seconds=10.0)
        peer = _Actor(
            app,
            user_id=f"user_peer_{idx}",
            email=f"peer{idx}@example.com",
            name=f"Peer {idx}",
        )
        repo.upsert_membership(
            Membership(
                household_id=hh_id,
                user_id=peer.user_id,
                role="member",
                joined_at=clock.now_utc_iso(),
            )
        )
        res_p = peer.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "consistency"},
        )
        assert res_p.status_code == 200

    fam_caps = ana.get("/api/family").json()
    assert len(fam_caps["recent_cheers"]) == 5
    eri_today = eri.get("/api/today").json()
    assert len(eri_today["recent_cheers"]) == 3

    # Export includes sent_household_cheers and received_household_cheers
    eri_export = eri.get("/api/me/export").json()
    assert len(eri_export["sent_household_cheers"]) == 1
    assert len(eri_export["received_household_cheers"]) == 5

    # Lock down Eri's summary sharing -> can_cheer/cheered_today omitted, new cheer returns 403, Today recent_cheers empty
    assert (
        eri.post(
            "/api/me/settings",
            json={
                "sharing": {
                    "share_points": False,
                    "share_streaks": False,
                    "share_plan_vs_actual": False,
                }
            },
        ).status_code
        == 200
    )
    fam_locked = ana.get("/api/family").json()
    eri_locked_card = next(
        m for m in fam_locked["members"] if m["user_id"] == eri.user_id
    )
    assert "can_cheer" not in eri_locked_card
    assert "cheered_today" not in eri_locked_card
    assert all(
        c["recipient_user_id"] != eri.user_id for c in fam_locked["recent_cheers"]
    )
    assert eri.get("/api/today").json()["recent_cheers"] == []
    clock.advance(days=1)
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )

    # Delete Eri's account -> cascades sent & received cheers without FakeWriteBatch duplicate-path errors
    assert eri.post("/api/me/delete-account", json={"confirm": "DELETE"}).status_code == 200
    assert repo.list_household_cheers_for_sender(eri.user_id) == []
    assert repo.list_household_cheers_for_recipient(eri.user_id) == []

    # Malformed ID parity + seed_development_data ledger/entry invariance across fresh SQLite & Firestore
    for bad_id in ("", "..", "a/b", "__reserved__"):
        assert sqlite_repo.list_household_cheers(bad_id) == firestore_repo.list_household_cheers(bad_id) == []
        assert (
            sqlite_repo.list_household_cheers_for_sender(bad_id)
            == firestore_repo.list_household_cheers_for_sender(bad_id)
            == []
        )
        assert (
            sqlite_repo.list_household_cheers_for_recipient(bad_id)
            == firestore_repo.list_household_cheers_for_recipient(bad_id)
            == []
        )

    seed_clock = FixedClock("2026-11-22T16:00:00Z")
    for fresh_repo in (sqlite_repo, firestore_repo):
        seeded = seed_development_data(fresh_repo, seed_clock, app_env="development")
        assert seeded["seeded"] is True
        cheers = fresh_repo.list_household_cheers("hh_casa_santos")
        assert len(cheers) == 1
        assert cheers[0].sender_user_id == "user_eri"
        assert cheers[0].recipient_user_id == "user_ana"
        for uid in ("user_ana", "user_eri"):
            pts = fresh_repo.sum_score_points(uid)
            ev_sum = sum(int(ev.points) for ev in fresh_repo.list_score_events(uid))
            assert pts == ev_sum > 0


def test_excluded_optional_modules_n1_and_n2_absent(
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=sqlite_repo, clock=clock)
    ana = _Actor(app)

    # Optional module N1 (HabitContract) must not be mounted
    res_contracts = ana.post("/api/family/contracts", json={})
    assert res_contracts.status_code in (404, 405)

    # Optional module N2 (120s gateway timer) must be absent; single 600s timer retained
    assert HARD_TIMER_REQUIRED_SECONDS == 600.0
    assert "target_seconds" not in HardTimerRequest.model_fields
    assert not hasattr(Household, "contracts")
    assert not hasattr(TimeEntry, "gateway_completed")
