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
"""Zero-`ALTER TABLE` v1-to-v2 SQLite upgrade, legacy JSON compatibility, and idempotent backfill tests."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from stride.models import Activity, Goal, Task, TimeEntry, User
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.migrate_v2 import (
    backfill_v2_all_users,
    backfill_v2_for_user,
)
from stride.storage.migrate_v2 import (
    main as migrate_v2_main,
)
from stride.storage.sqlite_repo import SQLiteRepository
from tests.conftest import FakeFirestoreClient

# Exact pre-v2 SQLite schema: category_id is `TEXT NOT NULL` with NO default,
# NO `goal_id` columns on activities/tasks/time_entries, and NO v2 tables.
_RAW_V1_SCHEMA_DDL = """
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    email_normalized TEXT NOT NULL UNIQUE,
    google_sub TEXT UNIQUE,
    payload_json TEXT NOT NULL
);

CREATE TABLE sessions (
    session_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE oauth_states (
    state TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE households (
    household_id TEXT PRIMARY KEY,
    created_by_user_id TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE memberships (
    household_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    joined_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (household_id, user_id)
);

CREATE TABLE invitations (
    invite_id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    invited_email_normalized TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE categories (
    user_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, category_id)
);

CREATE TABLE time_budgets (
    user_id TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL
);

CREATE TABLE activities (
    user_id TEXT NOT NULL,
    activity_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    created_local_date TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    stack_after_activity_id TEXT,
    cue_time TEXT,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, activity_id)
);

CREATE TABLE tasks (
    user_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    status TEXT NOT NULL,
    planned_date TEXT,
    due_date TEXT,
    is_hard_task INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, task_id)
);

CREATE TABLE time_entries (
    user_id TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    activity_id TEXT,
    task_id TEXT,
    local_date TEXT NOT NULL,
    minutes INTEGER NOT NULL DEFAULT 0,
    idempotency_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    undone_at TEXT,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, entry_id),
    UNIQUE (user_id, idempotency_key)
);

CREATE TABLE daily_rollups (
    user_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    category_id TEXT NOT NULL,
    logged_minutes INTEGER NOT NULL DEFAULT 0,
    entry_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, local_date, category_id)
);

CREATE TABLE weekly_reviews (
    user_id TEXT NOT NULL,
    review_id TEXT NOT NULL,
    week_start_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, review_id)
);

CREATE TABLE score_events (
    user_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    points INTEGER NOT NULL,
    reason TEXT NOT NULL,
    source_entry_id TEXT,
    source_task_id TEXT,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, event_id)
);

CREATE TABLE goals (
    user_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    status TEXT NOT NULL,
    target_date TEXT,
    identity_statement TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, goal_id)
);

CREATE TABLE metrics (
    user_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, metric_id)
);

CREATE TABLE measurements (
    user_id TEXT NOT NULL,
    measurement_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, measurement_id)
);

CREATE TABLE task_requests (
    request_id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    sender_user_id TEXT NOT NULL,
    recipient_user_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE household_cheers (
    cheer_id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    sender_user_id TEXT NOT NULL,
    recipient_user_id TEXT NOT NULL,
    cheer_code TEXT NOT NULL,
    local_date TEXT NOT NULL,
    created_at REAL NOT NULL,
    payload_json TEXT NOT NULL,
    UNIQUE (household_id, sender_user_id, recipient_user_id, local_date)
);

CREATE TABLE push_subscriptions (
    user_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, subscription_id),
    UNIQUE (user_id, endpoint)
);
"""


def _seed_raw_v1_sqlite(db_path: Path) -> None:
    """Creates a genuine pre-v2 SQLite database with legacy v1 JSON payloads."""
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(_RAW_V1_SCHEMA_DDL)

        # Legacy v1 User JSON (no weekly_capacity_hours, no share_execution_summary)
        v1_user = {
            "user_id": "user_v1",
            "email": "v1@example.com",
            "google_sub": "sub_v1",
            "name": "Legacy Ana",
            "timezone": "UTC",
            "active_window_start": "08:00",
            "active_window_end": "20:00",
            "sharing": {
                "share_points": True,
                "share_streaks": True,
                "share_plan_vs_actual": False,
                "share_sent_task_status": True,
                "share_measurements": False,
                "share_task_titles": False,
                "share_time_entries": False,
                "share_discipline_score": False,
                "share_postpone_reasons": False,
            },
            "created_at": "2026-10-01T08:00:00Z",
        }
        conn.execute(
            "INSERT INTO users (user_id, email_normalized, google_sub, payload_json) VALUES (?, ?, ?, ?)",
            ("user_v1", "v1@example.com", "sub_v1", json.dumps(v1_user)),
        )

        # Legacy Category
        v1_cat = {
            "category_id": "cat_v1_health",
            "user_id": "user_v1",
            "name": "Health",
            "color": "#6C9E78",
            "icon": "heart",
            "sort_order": 0,
            "archived": False,
        }
        conn.execute(
            "INSERT INTO categories (user_id, category_id, sort_order, archived, payload_json) VALUES (?, ?, ?, ?, ?)",
            ("user_v1", "cat_v1_health", 0, 0, json.dumps(v1_cat)),
        )

        # Legacy v1 Goals (archived goal + active goal both referencing act_run -> active must win!)
        v1_goal_archived = {
            "goal_id": "goal_v1_old",
            "user_id": "user_v1",
            "title": "Archived Run Goal",
            "why": "Old",
            "identity_statement": "",
            "target_date": "2026-10-31",
            "linked_activity_ids": ["act_v1_run"],
            "status": "archived",
            "created_at": "2026-10-01T08:00:00Z",
        }
        v1_goal_active = {
            "goal_id": "goal_v1_5k",
            "user_id": "user_v1",
            "title": "Run 5K",
            "why": "Cardio endurance",
            "identity_statement": "I am a runner",
            "target_date": "2026-12-31",
            "linked_activity_ids": ["act_v1_run", "act_v1_already_linked"],
            "status": "active",
            "created_at": "2026-10-15T08:00:00Z",
        }
        for g in (v1_goal_archived, v1_goal_active):
            conn.execute(
                """
                INSERT INTO goals (user_id, goal_id, status, target_date, identity_statement, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    g["user_id"],
                    g["goal_id"],
                    g["status"],
                    g["target_date"],
                    g["identity_statement"],
                    json.dumps(g),
                ),
            )

        # Legacy v1 Metric JSON (no measure_kind)
        v1_metric = {
            "metric_id": "met_v1_pace",
            "goal_id": "goal_v1_5k",
            "user_id": "user_v1",
            "name": "5K minutes",
            "unit": "min",
            "direction": "decrease",
            "baseline": 30.0,
            "target": 24.0,
            "min_valid": 0.0,
            "max_valid": 1000.0,
            "cadence": "weekly",
            "created_at": "2026-10-15T08:00:00Z",
        }
        conn.execute(
            "INSERT INTO metrics (user_id, metric_id, goal_id, payload_json) VALUES (?, ?, ?, ?)",
            ("user_v1", "met_v1_pace", "goal_v1_5k", json.dumps(v1_metric)),
        )

        # Legacy v1 Activities (act_v1_run has no goal_id; act_v1_already_linked keeps its explicit goal_id)
        v1_act_run = {
            "activity_id": "act_v1_run",
            "user_id": "user_v1",
            "category_id": "cat_v1_health",
            "title": "Morning Run",
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 2, 4],
            "quick_increments": [15, 30, 45],
            "minimum_version": "Put on shoes and jog 2m",
            "created_local_date": "2026-10-01",
            "archived": False,
            "created_at": "2026-10-01T08:00:00Z",
        }
        v1_act_already = {
            "activity_id": "act_v1_already_linked",
            "user_id": "user_v1",
            "category_id": "cat_v1_health",
            "goal_id": "goal_explicit_keep",
            "title": "Mobility",
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "created_local_date": "2026-10-01",
            "archived": False,
            "created_at": "2026-10-01T08:00:00Z",
        }
        for act in (v1_act_run, v1_act_already):
            conn.execute(
                """
                INSERT INTO activities (
                    user_id, activity_id, category_id, created_local_date, archived,
                    stack_after_activity_id, cue_time, payload_json
                )
                VALUES (?, ?, ?, ?, ?, NULL, NULL, ?)
                """,
                (
                    act["user_id"],
                    act["activity_id"],
                    act["category_id"],
                    act["created_local_date"],
                    0,
                    json.dumps(act),
                ),
            )

        # Legacy v1 TimeEntries across two months:
        # - 2026-10-28: minimum (2m) + full (30m) => met=True, has_minimum=True, logged_minutes=32
        # - 2026-11-02: undone entry (must be IGNORED by backfill!)
        # - 2026-11-05: 20m (< 30m target) => met=False, logged_minutes=20
        # - 2026-11-05: category-only entry (activity_id=None -> ignored by habit rollup backfill)
        v1_entries = [
            {
                "entry_id": "ent_v1_1",
                "user_id": "user_v1",
                "activity_id": "act_v1_run",
                "task_id": None,
                "category_id": "cat_v1_health",
                "minutes": 2,
                "count_value": 0,
                "outcome": "minimum",
                "local_date": "2026-10-28",
                "logged_late": False,
                "source": "quick_card",
                "idempotency_key": "k_v1_1",
                "created_at": "2026-10-28T07:00:00Z",
                "undone_at": None,
            },
            {
                "entry_id": "ent_v1_2",
                "user_id": "user_v1",
                "activity_id": "act_v1_run",
                "task_id": None,
                "category_id": "cat_v1_health",
                "minutes": 30,
                "count_value": 0,
                "outcome": "logged",
                "local_date": "2026-10-28",
                "logged_late": False,
                "source": "quick_card",
                "idempotency_key": "k_v1_2",
                "created_at": "2026-10-28T08:00:00Z",
                "undone_at": None,
            },
            {
                "entry_id": "ent_v1_undone",
                "user_id": "user_v1",
                "activity_id": "act_v1_run",
                "task_id": None,
                "category_id": "cat_v1_health",
                "minutes": 45,
                "count_value": 0,
                "outcome": "logged",
                "local_date": "2026-11-02",
                "logged_late": False,
                "source": "quick_card",
                "idempotency_key": "k_v1_undone",
                "created_at": "2026-11-02T08:00:00Z",
                "undone_at": "2026-11-02T08:15:00Z",
            },
            {
                "entry_id": "ent_v1_3",
                "user_id": "user_v1",
                "activity_id": "act_v1_run",
                "task_id": None,
                "category_id": "cat_v1_health",
                "minutes": 20,
                "count_value": 0,
                "outcome": "logged",
                "local_date": "2026-11-05",
                "logged_late": False,
                "source": "quick_card",
                "idempotency_key": "k_v1_3",
                "created_at": "2026-11-05T08:00:00Z",
                "undone_at": None,
            },
            {
                "entry_id": "ent_v1_cat_only",
                "user_id": "user_v1",
                "activity_id": None,
                "task_id": None,
                "category_id": "cat_v1_health",
                "minutes": 15,
                "count_value": 0,
                "outcome": "logged",
                "local_date": "2026-11-05",
                "logged_late": False,
                "source": "quick_card",
                "idempotency_key": "k_v1_cat_only",
                "created_at": "2026-11-05T09:00:00Z",
                "undone_at": None,
            },
        ]
        for e in v1_entries:
            conn.execute(
                """
                INSERT INTO time_entries (
                    user_id, entry_id, category_id, activity_id, task_id,
                    local_date, minutes, idempotency_key, created_at, undone_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    e["user_id"],
                    e["entry_id"],
                    e["category_id"],
                    e["activity_id"],
                    e["task_id"],
                    e["local_date"],
                    e["minutes"],
                    e["idempotency_key"],
                    e["created_at"],
                    e["undone_at"],
                    json.dumps(e),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def test_raw_v1_sqlite_upgrade_zero_alter_table_and_null_category_writes(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "legacy_v1.sqlite"
    _seed_raw_v1_sqlite(db_path)

    repo = SQLiteRepository(db_path)
    try:
        # 1. Verify ZERO ALTER TABLE added goal_id columns to legacy v1 tables
        for tbl in ("activities", "tasks", "time_entries"):
            cols = {
                row["name"]
                for row in repo._conn.execute(f"PRAGMA table_info({tbl})").fetchall()
            }
            assert "goal_id" not in cols
            assert "category_id" in cols

        # 2. Verify legacy v1 JSON records deserialize cleanly with v2 defaults
        user = repo.get_user("user_v1")
        assert user is not None
        assert user.weekly_capacity_hours == 15.0
        assert user.sharing.share_plan_vs_actual is False
        assert user.sharing.share_execution_summary is False

        goal = repo.get_goal("user_v1", "goal_v1_5k")
        assert goal is not None
        assert goal.visibility == "private"
        assert goal.checkpoint_cadence == "weekly"
        assert goal.phases == []

        metric = repo.get_metric("user_v1", "met_v1_pace")
        assert metric is not None
        assert metric.measure_kind == "number"

        # 3. Write new v2 entities with category_id=None against strict v1 `category_id TEXT NOT NULL` schema
        new_act = Activity(
            activity_id="act_v2_nocat",
            user_id="user_v1",
            category_id=None,
            goal_id="goal_v1_5k",
            title="Tempo intervals",
            kind="duration",
            daily_target=25,
            schedule_mode="times_per_week",
            frequency_target=3,
            created_local_date="2026-11-10",
        )
        new_tsk = Task(
            task_id="tsk_v2_nocat",
            user_id="user_v1",
            category_id=None,
            goal_id="goal_v1_5k",
            phase_label="Speed",
            title="Register for 5K race",
            planned_date="2026-11-12",
        )
        repo.upsert_activity("user_v1", new_act)
        repo.upsert_task("user_v1", new_tsk)

        stored_act = repo.get_activity("user_v1", "act_v2_nocat")
        assert stored_act is not None and stored_act.category_id is None and stored_act.goal_id == "goal_v1_5k"
        stored_tsk = repo.get_task("user_v1", "tsk_v2_nocat")
        assert stored_tsk is not None and stored_tsk.category_id is None and stored_tsk.goal_id == "goal_v1_5k"

        # Write TimeEntry with category_id=None -> zero IntegrityError, daily_rollups skipped, habit_month_rollups populated
        new_entry = TimeEntry(
            entry_id="ent_v2_nocat",
            user_id="user_v1",
            activity_id="act_v2_nocat",
            category_id=None,
            minutes=25,
            local_date="2026-11-12",
            idempotency_key="k_v2_nocat",
            created_at="2026-11-12T08:00:00Z",
        )
        stored_ent, created = repo.record_time_entry("user_v1", new_entry)
        assert created is True and stored_ent.category_id is None
        assert repo.list_daily_rollups("user_v1") == []

        hmr = repo.get_habit_month_rollup("user_v1", "act_v2_nocat", "2026-11")
        assert hmr is not None and hmr.days["2026-11-12"].is_met is True
    finally:
        repo.close()


def test_backfill_v2_sqlite_dry_run_apply_and_idempotency(tmp_path: Path) -> None:
    db_path = tmp_path / "backfill_v1.sqlite"
    _seed_raw_v1_sqlite(db_path)

    repo = SQLiteRepository(db_path)
    try:
        # 1. Dry-run previews exact counts with ZERO mutations
        preview = backfill_v2_all_users(repo, dry_run=True)
        assert preview == {
            "users_scanned": 1,
            "activities_linked_to_goals": 1,
            "rollups_upserted": 2,
            "rollups_unchanged": 0,
            "rollup_days_written": 2,
        }
        assert repo.get_activity("user_v1", "act_v1_run").goal_id is None  # type: ignore[union-attr]
        assert repo.list_habit_month_rollups("user_v1") == []

        # 2. Apply backfill -> links active goal (not archived), preserves explicit goal_id, builds accurate month rollups
        applied = backfill_v2_all_users(repo, dry_run=False)
        assert applied == preview

        linked_run = repo.get_activity("user_v1", "act_v1_run")
        assert linked_run is not None and linked_run.goal_id == "goal_v1_5k"
        kept_explicit = repo.get_activity("user_v1", "act_v1_already_linked")
        assert kept_explicit is not None and kept_explicit.goal_id == "goal_explicit_keep"

        oct_rollup = repo.get_habit_month_rollup("user_v1", "act_v1_run", "2026-10")
        assert oct_rollup is not None
        assert list(oct_rollup.days.keys()) == ["2026-10-28"]
        oct_day = oct_rollup.days["2026-10-28"]
        assert oct_day.logged_minutes == 32
        assert oct_day.has_minimum is True
        assert oct_day.is_met is True
        assert oct_day.entry_count == 2

        nov_rollup = repo.get_habit_month_rollup("user_v1", "act_v1_run", "2026-11")
        assert nov_rollup is not None
        # Undone entry on 2026-11-02 MUST NOT appear in rollup
        assert list(nov_rollup.days.keys()) == ["2026-11-05"]
        nov_day = nov_rollup.days["2026-11-05"]
        assert nov_day.logged_minutes == 20
        assert nov_day.is_met is False
        assert nov_day.entry_count == 1

        # 3. Re-running backfill is 100% idempotent
        rerun = backfill_v2_all_users(repo, dry_run=False)
        assert rerun == {
            "users_scanned": 1,
            "activities_linked_to_goals": 0,
            "rollups_upserted": 0,
            "rollups_unchanged": 2,
            "rollup_days_written": 0,
        }
    finally:
        repo.close()


def test_backfill_v2_firestore_parity_and_idempotency() -> None:
    fake_db = FakeFirestoreClient()
    repo = FirestoreRepository(firestore_client=fake_db, collection_prefix="stride_mig_test")

    repo.upsert_user(User(user_id="user_fs", email="fs@example.com", name="FS Ana"))
    repo.upsert_goal(
        "user_fs",
        Goal(
            goal_id="goal_fs_1",
            user_id="user_fs",
            title="Read 12 books",
            linked_activity_ids=["act_fs_read"],
        ),
    )
    repo.upsert_activity(
        "user_fs",
        Activity(
            activity_id="act_fs_read",
            user_id="user_fs",
            title="Read before bed",
            kind="duration",
            daily_target=20,
            created_local_date="2026-11-01",
        ),
    )

    # Seed a legacy TimeEntry directly into Firestore subcollection (simulating pre-v2 data with no HabitMonthRollup)
    legacy_entry = TimeEntry(
        entry_id="ent_fs_legacy",
        user_id="user_fs",
        activity_id="act_fs_read",
        category_id=None,
        minutes=25,
        local_date="2026-11-10",
        idempotency_key="k_fs_legacy",
        created_at="2026-11-10T21:00:00Z",
    )
    repo._user_subcol("user_fs", "time_entries").document(legacy_entry.entry_id).set(
        legacy_entry.model_dump()
    )
    assert repo.list_habit_month_rollups("user_fs") == []

    # Dry run -> no writes
    dry_counts = backfill_v2_for_user(repo, "user_fs", dry_run=True)
    assert dry_counts["activities_linked_to_goals"] == 1
    assert dry_counts["rollups_upserted"] == 1
    assert repo.get_activity("user_fs", "act_fs_read").goal_id is None  # type: ignore[union-attr]
    assert repo.list_habit_month_rollups("user_fs") == []

    # Apply -> links goal_id and creates rollup
    apply_counts = backfill_v2_all_users(repo, dry_run=False)
    assert apply_counts == {
        "users_scanned": 1,
        "activities_linked_to_goals": 1,
        "rollups_upserted": 1,
        "rollups_unchanged": 0,
        "rollup_days_written": 1,
    }
    assert repo.get_activity("user_fs", "act_fs_read").goal_id == "goal_fs_1"  # type: ignore[union-attr]
    hmr = repo.get_habit_month_rollup("user_fs", "act_fs_read", "2026-11")
    assert hmr is not None and hmr.days["2026-11-10"].is_met is True

    # Repeat -> 100% idempotent
    repeat_counts = backfill_v2_all_users(repo, dry_run=False)
    assert repeat_counts == {
        "users_scanned": 1,
        "activities_linked_to_goals": 0,
        "rollups_upserted": 0,
        "rollups_unchanged": 1,
        "rollup_days_written": 0,
    }


def test_migrate_v2_cli_dry_run_and_apply(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_path = tmp_path / "cli_v1.sqlite"
    _seed_raw_v1_sqlite(db_path)

    rc_dry = migrate_v2_main(
        ["--backend", "sqlite", "--sqlite-path", str(db_path), "--dry-run"]
    )
    assert rc_dry == 0
    out_dry = json.loads(capsys.readouterr().out)
    assert out_dry["backend"] == "sqlite"
    assert out_dry["dry_run"] is True
    assert out_dry["activities_linked_to_goals"] == 1
    assert out_dry["rollups_upserted"] == 2

    rc_apply = migrate_v2_main(
        [
            "--backend",
            "sqlite",
            "--sqlite-path",
            str(db_path),
            "--user-id",
            "user_v1",
            "--apply",
        ]
    )
    assert rc_apply == 0
    out_apply = json.loads(capsys.readouterr().out)
    assert out_apply["dry_run"] is False
    assert out_apply["activities_linked_to_goals"] == 1
    assert out_apply["rollups_upserted"] == 2

    rc_repeat = migrate_v2_main(
        ["--backend", "sqlite", "--sqlite-path", str(db_path), "--apply"]
    )
    assert rc_repeat == 0
    out_repeat = json.loads(capsys.readouterr().out)
    assert out_repeat["activities_linked_to_goals"] == 0
    assert out_repeat["rollups_upserted"] == 0
    assert out_repeat["rollups_unchanged"] == 2
