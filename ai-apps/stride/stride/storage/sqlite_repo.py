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
"""Thread-safe, parameterized SQLite implementation of `StrideRepository`."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Sequence
from pathlib import Path

from stride.clock import parse_iso_date
from stride.models import (
    Activity,
    AiDraftUsage,
    Category,
    Checkpoint,
    DailyRollup,
    Goal,
    HabitMonthRollup,
    Household,
    HouseholdCheer,
    HouseholdInvitation,
    Measurement,
    Membership,
    Metric,
    OAuthPendingState,
    PushSubscription,
    ScoreEvent,
    SessionRecord,
    Task,
    TaskRequest,
    TimeEntry,
    User,
    WeeklyReview,
    validate_safe_id,
)
from stride.storage.base import (
    StrideRepository,
    build_default_categories,
    compute_habit_day_summary,
    deterministic_household_cheer_id,
    normalize_email_key,
    validate_checkpoint_batch,
    validate_objective_plan_batch,
    verify_owner,
)

_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email_normalized TEXT NOT NULL UNIQUE,
    google_sub TEXT UNIQUE,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);

CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS households (
    household_id TEXT PRIMARY KEY,
    created_by_user_id TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memberships (
    household_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    joined_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (household_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_memberships_user ON memberships (user_id, joined_at);

CREATE TABLE IF NOT EXISTS invitations (
    invite_id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    invited_email_normalized TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_invitations_email ON invitations (invited_email_normalized, status);
CREATE INDEX IF NOT EXISTS idx_invitations_household ON invitations (household_id, status);

CREATE TABLE IF NOT EXISTS categories (
    user_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, category_id)
);

CREATE TABLE IF NOT EXISTS activities (
    user_id TEXT NOT NULL,
    activity_id TEXT NOT NULL,
    category_id TEXT NOT NULL DEFAULT '',
    created_local_date TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    stack_after_activity_id TEXT,
    cue_time TEXT,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, activity_id)
);
CREATE INDEX IF NOT EXISTS idx_activities_user_cat ON activities (user_id, category_id);

CREATE TABLE IF NOT EXISTS tasks (
    user_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    category_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    planned_date TEXT,
    due_date TEXT,
    is_hard_task INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, task_id)
);
CREATE INDEX IF NOT EXISTS idx_tasks_user_planned ON tasks (user_id, planned_date, status);

CREATE TABLE IF NOT EXISTS time_entries (
    user_id TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    category_id TEXT NOT NULL DEFAULT '',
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
CREATE INDEX IF NOT EXISTS idx_time_entries_user_date ON time_entries (user_id, local_date);
CREATE INDEX IF NOT EXISTS idx_time_entries_user_activity ON time_entries (user_id, activity_id, local_date);

CREATE TABLE IF NOT EXISTS daily_rollups (
    user_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    category_id TEXT NOT NULL,
    logged_minutes INTEGER NOT NULL DEFAULT 0,
    entry_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, local_date, category_id)
);

CREATE TABLE IF NOT EXISTS habit_month_rollups (
    user_id TEXT NOT NULL,
    activity_id TEXT NOT NULL,
    year_month TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, activity_id, year_month)
);

CREATE TABLE IF NOT EXISTS weekly_reviews (
    user_id TEXT NOT NULL,
    review_id TEXT NOT NULL,
    week_start_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, review_id)
);
CREATE INDEX IF NOT EXISTS idx_weekly_reviews_user_week ON weekly_reviews (user_id, week_start_date);

CREATE TABLE IF NOT EXISTS score_events (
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
CREATE INDEX IF NOT EXISTS idx_score_events_user_date ON score_events (user_id, local_date);
CREATE INDEX IF NOT EXISTS idx_score_events_source_entry ON score_events (user_id, source_entry_id);

CREATE TABLE IF NOT EXISTS goals (
    user_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    status TEXT NOT NULL,
    target_date TEXT,
    identity_statement TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, goal_id)
);

CREATE TABLE IF NOT EXISTS metrics (
    user_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, metric_id)
);
CREATE INDEX IF NOT EXISTS idx_metrics_user_goal ON metrics (user_id, goal_id);

CREATE TABLE IF NOT EXISTS measurements (
    user_id TEXT NOT NULL,
    measurement_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, measurement_id)
);
CREATE INDEX IF NOT EXISTS idx_measurements_user_metric ON measurements (user_id, metric_id, local_date);

CREATE TABLE IF NOT EXISTS checkpoints (
    user_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    goal_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, checkpoint_id),
    UNIQUE (user_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_checkpoints_user_goal_date
    ON checkpoints (user_id, goal_id, local_date);

CREATE TABLE IF NOT EXISTS ai_draft_usage (
    user_id TEXT NOT NULL,
    local_date TEXT NOT NULL,
    request_count INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, local_date)
);

CREATE TABLE IF NOT EXISTS task_requests (
    request_id TEXT PRIMARY KEY,
    household_id TEXT NOT NULL,
    sender_user_id TEXT NOT NULL,
    recipient_user_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_task_requests_recipient ON task_requests (recipient_user_id, status, created_at);
CREATE INDEX IF NOT EXISTS idx_task_requests_sender ON task_requests (sender_user_id, status, created_at);

CREATE TABLE IF NOT EXISTS household_cheers (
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
CREATE INDEX IF NOT EXISTS idx_household_cheers_hh_date
    ON household_cheers (household_id, local_date, created_at);
CREATE INDEX IF NOT EXISTS idx_household_cheers_recipient
    ON household_cheers (recipient_user_id, local_date, created_at);
CREATE INDEX IF NOT EXISTS idx_household_cheers_sender
    ON household_cheers (sender_user_id, created_at);

CREATE TABLE IF NOT EXISTS push_subscriptions (
    user_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (user_id, subscription_id),
    UNIQUE (user_id, endpoint)
);
"""


class SQLiteRepository(StrideRepository):
    """Thread-safe, purely parameterized SQLite repository backing local development and tests."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._lock = threading.RLock()
        self._closed = False
        raw_path = str(db_path).strip()
        if raw_path != ":memory:":
            resolved = Path(raw_path).resolve()
            resolved.parent.mkdir(parents=True, exist_ok=True)
            conn_target = str(resolved)
        else:
            conn_target = ":memory:"

        self._db_path = conn_target
        self._conn = sqlite3.connect(conn_target, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("PRAGMA busy_timeout = 5000;")
            if conn_target != ":memory:":
                self._conn.execute("PRAGMA journal_mode = WAL;")
            self._conn.executescript(_SCHEMA_DDL)
            self._apply_column_migrations()
            self._conn.commit()

    def _apply_column_migrations(self) -> None:
        migrations: tuple[tuple[str, str, str], ...] = (
            ("activities", "stack_after_activity_id", "TEXT"),
            ("activities", "cue_time", "TEXT"),
            ("goals", "identity_statement", "TEXT NOT NULL DEFAULT ''"),
        )
        for table_name, col_name, col_ddl in migrations:
            existing_cols = {
                str(row["name"])
                for row in self._conn.execute(f"PRAGMA table_info({table_name})").fetchall()
            }
            if col_name not in existing_cols:
                self._conn.execute(
                    f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"
                )

    @property
    def backend_name(self) -> str:
        return "sqlite"

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._conn.close()
                self._closed = True

    # ── 1. Users ──────────────────────────────────────────────────────────────

    def count_users(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
            return int(row["cnt"]) if row is not None else 0

    def upsert_user(self, user: User) -> User:
        email_norm = normalize_email_key(user.email)
        sub = (user.google_sub or "").strip() or None
        clean_user = user.model_copy(update={"email": email_norm, "google_sub": sub})
        with self._lock, self._conn:
            existing_email = self._conn.execute(
                "SELECT user_id FROM users WHERE email_normalized = ? AND user_id != ?",
                (email_norm, clean_user.user_id),
            ).fetchone()
            if existing_email is not None:
                raise ValueError("Email already bound to another user.")

            if sub is not None:
                existing_sub = self._conn.execute(
                    "SELECT user_id FROM users WHERE google_sub = ? AND user_id != ?",
                    (sub, clean_user.user_id),
                ).fetchone()
                if existing_sub is not None:
                    raise ValueError("Google subject already bound to another user.")

            self._conn.execute(
                """
                INSERT INTO users (user_id, email_normalized, google_sub, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    email_normalized = excluded.email_normalized,
                    google_sub = excluded.google_sub,
                    payload_json = excluded.payload_json
                """,
                (clean_user.user_id, email_norm, sub, clean_user.model_dump_json()),
            )
        return clean_user

    def get_user(self, user_id: str) -> User | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return User.model_validate_json(row["payload_json"]) if row is not None else None

    def get_user_by_email(self, email: str) -> User | None:
        if not email or not email.strip():
            return None
        email_norm = normalize_email_key(email)
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM users WHERE email_normalized = ?",
                (email_norm,),
            ).fetchone()
            return User.model_validate_json(row["payload_json"]) if row is not None else None

    def get_user_by_google_sub(self, google_sub: str) -> User | None:
        sub = (google_sub or "").strip()
        if not sub:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM users WHERE google_sub = ?",
                (sub,),
            ).fetchone()
            return User.model_validate_json(row["payload_json"]) if row is not None else None

    def list_users(self) -> list[User]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload_json FROM users ORDER BY user_id ASC"
            ).fetchall()
            return [User.model_validate_json(r["payload_json"]) for r in rows]

    # ── 2. Persisted SHA-256 Sessions & OAuth Pending States ──────────────────

    def upsert_session(self, session: SessionRecord) -> SessionRecord:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO sessions (session_hash, user_id, expires_at, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_hash) DO UPDATE SET
                    user_id = excluded.user_id,
                    expires_at = excluded.expires_at,
                    payload_json = excluded.payload_json
                """,
                (
                    session.session_hash,
                    session.user_id,
                    str(session.expires_at),
                    session.model_dump_json(),
                ),
            )
        return session

    def get_session(self, session_hash: str) -> SessionRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM sessions WHERE session_hash = ?",
                (session_hash,),
            ).fetchone()
            return (
                SessionRecord.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def touch_session(
        self, session_hash: str, expires_at: float
    ) -> SessionRecord | None:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload_json FROM sessions WHERE session_hash = ?",
                (session_hash,),
            ).fetchone()
            if row is None:
                return None
            current = SessionRecord.model_validate_json(row["payload_json"])
            updated = current.model_copy(update={"expires_at": float(expires_at)})
            self._conn.execute(
                "UPDATE sessions SET expires_at = ?, payload_json = ? WHERE session_hash = ?",
                (str(updated.expires_at), updated.model_dump_json(), session_hash),
            )
            return updated

    def delete_session(self, session_hash: str) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM sessions WHERE session_hash = ?",
                (session_hash,),
            )
            return cur.rowcount > 0

    def delete_user_sessions(self, user_id: str) -> int:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM sessions WHERE user_id = ?",
                (user_id,),
            )
            return int(cur.rowcount)

    def save_oauth_state(self, pending: OAuthPendingState) -> OAuthPendingState:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO oauth_states (state, expires_at, payload_json)
                VALUES (?, ?, ?)
                ON CONFLICT(state) DO UPDATE SET
                    expires_at = excluded.expires_at,
                    payload_json = excluded.payload_json
                """,
                (pending.state, str(pending.expires_at), pending.model_dump_json()),
            )
        return pending

    def get_oauth_state(self, state: str) -> OAuthPendingState | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM oauth_states WHERE state = ?",
                (state,),
            ).fetchone()
            return (
                OAuthPendingState.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def consume_oauth_state(self, state: str) -> OAuthPendingState | None:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload_json FROM oauth_states WHERE state = ?",
                (state,),
            ).fetchone()
            if row is None:
                return None
            self._conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
            return OAuthPendingState.model_validate_json(row["payload_json"])

    # ── 3. Households, Memberships & Invitations ──────────────────────────────

    def upsert_household(self, household: Household) -> Household:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO households (household_id, created_by_user_id, payload_json)
                VALUES (?, ?, ?)
                ON CONFLICT(household_id) DO UPDATE SET
                    created_by_user_id = excluded.created_by_user_id,
                    payload_json = excluded.payload_json
                """,
                (
                    household.household_id,
                    household.created_by_user_id,
                    household.model_dump_json(),
                ),
            )
        return household

    def get_household(self, household_id: str) -> Household | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM households WHERE household_id = ?",
                (household_id,),
            ).fetchone()
            return (
                Household.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def upsert_membership(self, membership: Membership) -> Membership:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO memberships (household_id, user_id, role, joined_at, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(household_id, user_id) DO UPDATE SET
                    role = excluded.role,
                    joined_at = excluded.joined_at,
                    payload_json = excluded.payload_json
                """,
                (
                    membership.household_id,
                    membership.user_id,
                    membership.role,
                    membership.joined_at,
                    membership.model_dump_json(),
                ),
            )
        return membership

    def get_membership(self, household_id: str, user_id: str) -> Membership | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM memberships WHERE household_id = ? AND user_id = ?",
                (household_id, user_id),
            ).fetchone()
            return (
                Membership.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_household_memberships(self, household_id: str) -> list[Membership]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM memberships
                WHERE household_id = ?
                ORDER BY joined_at ASC, user_id ASC
                """,
                (household_id,),
            ).fetchall()
            return [Membership.model_validate_json(r["payload_json"]) for r in rows]

    def list_user_memberships(self, user_id: str) -> list[Membership]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM memberships
                WHERE user_id = ?
                ORDER BY joined_at ASC, household_id ASC
                """,
                (user_id,),
            ).fetchall()
            return [Membership.model_validate_json(r["payload_json"]) for r in rows]

    def delete_membership(self, household_id: str, user_id: str) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM memberships WHERE household_id = ? AND user_id = ?",
                (household_id, user_id),
            )
            return cur.rowcount > 0

    def upsert_invitation(
        self, invitation: HouseholdInvitation
    ) -> HouseholdInvitation:
        email_norm = normalize_email_key(invitation.invited_email_normalized)
        clean_inv = invitation.model_copy(update={"invited_email_normalized": email_norm})
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO invitations (
                    invite_id, household_id, invited_email_normalized, status, created_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(invite_id) DO UPDATE SET
                    household_id = excluded.household_id,
                    invited_email_normalized = excluded.invited_email_normalized,
                    status = excluded.status,
                    created_at = excluded.created_at,
                    payload_json = excluded.payload_json
                """,
                (
                    clean_inv.invite_id,
                    clean_inv.household_id,
                    email_norm,
                    clean_inv.status,
                    clean_inv.created_at,
                    clean_inv.model_dump_json(),
                ),
            )
        return clean_inv

    def get_invitation(self, invite_id: str) -> HouseholdInvitation | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM invitations WHERE invite_id = ?",
                (invite_id,),
            ).fetchone()
            return (
                HouseholdInvitation.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_household_invitations(
        self, household_id: str, status: str | None = None
    ) -> list[HouseholdInvitation]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM invitations
                WHERE household_id = ?
                  AND (? IS NULL OR status = ?)
                ORDER BY created_at ASC, invite_id ASC
                """,
                (household_id, status, status),
            ).fetchall()
            return [
                HouseholdInvitation.model_validate_json(r["payload_json"])
                for r in rows
            ]

    def list_invitations_by_email(
        self, email: str, status: str | None = "pending"
    ) -> list[HouseholdInvitation]:
        if not email or not email.strip():
            return []
        email_norm = normalize_email_key(email)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM invitations
                WHERE invited_email_normalized = ?
                  AND (? IS NULL OR status = ?)
                ORDER BY created_at ASC, invite_id ASC
                """,
                (email_norm, status, status),
            ).fetchall()
            return [
                HouseholdInvitation.model_validate_json(r["payload_json"])
                for r in rows
            ]

    # ── 4. Categories ─────────────────────────────────────────────────────────

    def upsert_category(self, user_id: str, category: Category) -> Category:
        verify_owner(user_id, category.user_id)
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO categories (user_id, category_id, sort_order, archived, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, category_id) DO UPDATE SET
                    sort_order = excluded.sort_order,
                    archived = excluded.archived,
                    payload_json = excluded.payload_json
                """,
                (
                    user_id,
                    category.category_id,
                    int(category.sort_order),
                    1 if category.archived else 0,
                    category.model_dump_json(),
                ),
            )
        return category

    def get_category(self, user_id: str, category_id: str) -> Category | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM categories WHERE user_id = ? AND category_id = ?",
                (user_id, category_id),
            ).fetchone()
            return (
                Category.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_categories(
        self, user_id: str, include_archived: bool = False
    ) -> list[Category]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM categories
                WHERE user_id = ?
                  AND (? = 1 OR archived = 0)
                ORDER BY sort_order ASC, category_id ASC
                """,
                (user_id, 1 if include_archived else 0),
            ).fetchall()
            return [Category.model_validate_json(r["payload_json"]) for r in rows]

    # ── 5. Activities, Tasks & Postponements ──────────────────────────────────

    def _upsert_activity_locked(self, user_id: str, activity: Activity) -> None:
        self._conn.execute(
            """
            INSERT INTO activities (
                user_id, activity_id, category_id, created_local_date, archived,
                stack_after_activity_id, cue_time, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, activity_id) DO UPDATE SET
                category_id = excluded.category_id,
                created_local_date = excluded.created_local_date,
                archived = excluded.archived,
                stack_after_activity_id = excluded.stack_after_activity_id,
                cue_time = excluded.cue_time,
                payload_json = excluded.payload_json
            """,
            (
                user_id,
                activity.activity_id,
                activity.category_id or "",
                activity.created_local_date,
                1 if activity.archived else 0,
                activity.stack_after_activity_id,
                activity.cue_time,
                activity.model_dump_json(),
            ),
        )

    def upsert_activity(self, user_id: str, activity: Activity) -> Activity:
        verify_owner(user_id, activity.user_id)
        with self._lock, self._conn:
            self._upsert_activity_locked(user_id, activity)
        return activity

    def get_activity(self, user_id: str, activity_id: str) -> Activity | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM activities WHERE user_id = ? AND activity_id = ?",
                (user_id, activity_id),
            ).fetchone()
            return (
                Activity.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_activities(
        self,
        user_id: str,
        include_archived: bool = False,
        category_id: str | None = None,
        goal_id: str | None = None,
    ) -> list[Activity]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM activities
                WHERE user_id = ?
                  AND (? = 1 OR archived = 0)
                  AND (? IS NULL OR category_id = ?)
                ORDER BY created_local_date ASC, activity_id ASC
                """,
                (user_id, 1 if include_archived else 0, category_id, category_id),
            ).fetchall()
            items = [Activity.model_validate_json(r["payload_json"]) for r in rows]
            if goal_id is not None:
                items = [a for a in items if a.goal_id == goal_id]
            return items

    def _upsert_task_locked(self, user_id: str, task: Task) -> None:
        self._conn.execute(
            """
            INSERT INTO tasks (
                user_id, task_id, category_id, status, planned_date, due_date, is_hard_task, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, task_id) DO UPDATE SET
                category_id = excluded.category_id,
                status = excluded.status,
                planned_date = excluded.planned_date,
                due_date = excluded.due_date,
                is_hard_task = excluded.is_hard_task,
                payload_json = excluded.payload_json
            """,
            (
                user_id,
                task.task_id,
                task.category_id or "",
                task.status,
                task.planned_date,
                task.due_date,
                1 if task.is_hard_task else 0,
                task.model_dump_json(),
            ),
        )

    def upsert_task(self, user_id: str, task: Task) -> Task:
        verify_owner(user_id, task.user_id)
        with self._lock, self._conn:
            self._upsert_task_locked(user_id, task)
        return task

    def get_task(self, user_id: str, task_id: str) -> Task | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM tasks WHERE user_id = ? AND task_id = ?",
                (user_id, task_id),
            ).fetchone()
            return (
                Task.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_tasks(
        self,
        user_id: str,
        status: str | None = None,
        planned_date: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: str | None = None,
        goal_id: str | None = None,
    ) -> list[Task]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM tasks
                WHERE user_id = ?
                  AND (? IS NULL OR status = ?)
                  AND (? IS NULL OR planned_date = ?)
                  AND (? IS NULL OR (planned_date IS NOT NULL AND planned_date != '' AND planned_date >= ?))
                  AND (? IS NULL OR (planned_date IS NOT NULL AND planned_date != '' AND planned_date <= ?))
                ORDER BY COALESCE(NULLIF(planned_date, ''), '9999-99-99') ASC,
                         COALESCE(NULLIF(due_date, ''), '9999-99-99') ASC,
                         task_id ASC
                """,
                (
                    user_id,
                    status,
                    status,
                    planned_date,
                    planned_date,
                    start_date,
                    start_date,
                    end_date,
                    end_date,
                ),
            ).fetchall()
            items = [Task.model_validate_json(r["payload_json"]) for r in rows]
            if category_id is not None:
                items = [t for t in items if t.category_id == category_id]
            if goal_id is not None:
                items = [t for t in items if t.goal_id == goal_id]
            return items

    # ── 6. Append-Only TimeEntry, Soft Undo & Transactional Rollups ───────────

    def _recompute_habit_month_rollup_locked(
        self,
        user_id: str,
        activity_id: str,
        local_date: str,
        updated_at: str,
    ) -> None:
        """Atomically recomputes `(activity_id, local_date)` inside `habit_month_rollups`."""
        act_row = self._conn.execute(
            "SELECT payload_json FROM activities WHERE user_id = ? AND activity_id = ?",
            (user_id, activity_id),
        ).fetchone()
        activity = (
            Activity.model_validate_json(act_row["payload_json"])
            if act_row is not None
            else None
        )
        goal_phases = ()
        if activity is not None and activity.goal_id is not None:
            goal_row = self._conn.execute(
                "SELECT payload_json FROM goals WHERE user_id = ? AND goal_id = ?",
                (user_id, activity.goal_id),
            ).fetchone()
            if goal_row is not None:
                goal_phases = tuple(
                    Goal.model_validate_json(goal_row["payload_json"]).phases
                )

        active_rows = self._conn.execute(
            """
            SELECT payload_json
            FROM time_entries
            WHERE user_id = ?
              AND activity_id = ?
              AND local_date = ?
              AND undone_at IS NULL
            ORDER BY created_at ASC, entry_id ASC
            """,
            (user_id, activity_id, local_date),
        ).fetchall()
        active_entries = [
            TimeEntry.model_validate_json(r["payload_json"]) for r in active_rows
        ]
        summary = compute_habit_day_summary(
            local_date,
            active_entries,
            activity,
            goal_phases=goal_phases,
        )

        year_month = local_date[:7]
        hmr_row = self._conn.execute(
            """
            SELECT payload_json FROM habit_month_rollups
            WHERE user_id = ? AND activity_id = ? AND year_month = ?
            """,
            (user_id, activity_id, year_month),
        ).fetchone()
        days = (
            dict(HabitMonthRollup.model_validate_json(hmr_row["payload_json"]).days)
            if hmr_row is not None
            else {}
        )

        if summary is None:
            days.pop(local_date, None)
            if not days:
                self._conn.execute(
                    """
                    DELETE FROM habit_month_rollups
                    WHERE user_id = ? AND activity_id = ? AND year_month = ?
                    """,
                    (user_id, activity_id, year_month),
                )
                return
        else:
            days[local_date] = summary

        rollup = HabitMonthRollup(
            user_id=user_id,
            activity_id=activity_id,
            year_month=year_month,
            days=days,
            updated_at=updated_at,
        )
        self._conn.execute(
            """
            INSERT INTO habit_month_rollups (user_id, activity_id, year_month, payload_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, activity_id, year_month) DO UPDATE SET
                payload_json = excluded.payload_json
            """,
            (user_id, activity_id, year_month, rollup.model_dump_json()),
        )

    def record_time_entry(
        self, user_id: str, entry: TimeEntry
    ) -> tuple[TimeEntry, bool]:
        verify_owner(user_id, entry.user_id)
        with self._lock, self._conn:
            existing_idem = self._conn.execute(
                "SELECT payload_json FROM time_entries WHERE user_id = ? AND idempotency_key = ?",
                (user_id, entry.idempotency_key),
            ).fetchone()
            if existing_idem is not None:
                return TimeEntry.model_validate_json(existing_idem["payload_json"]), False

            existing_id = self._conn.execute(
                "SELECT 1 FROM time_entries WHERE user_id = ? AND entry_id = ?",
                (user_id, entry.entry_id),
            ).fetchone()
            if existing_id is not None:
                raise ValueError(f"Duplicate TimeEntry entry_id '{entry.entry_id}'.")

            self._conn.execute(
                """
                INSERT INTO time_entries (
                    user_id, entry_id, category_id, activity_id, task_id,
                    local_date, minutes, idempotency_key, created_at, undone_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    entry.entry_id,
                    entry.category_id or "",
                    entry.activity_id,
                    entry.task_id,
                    entry.local_date,
                    int(entry.minutes),
                    entry.idempotency_key,
                    entry.created_at,
                    entry.undone_at,
                    entry.model_dump_json(),
                ),
            )

            if entry.undone_at is None:
                if entry.category_id is not None:
                    rollup_row = self._conn.execute(
                        """
                        SELECT payload_json FROM daily_rollups
                        WHERE user_id = ? AND local_date = ? AND category_id = ?
                        """,
                        (user_id, entry.local_date, entry.category_id),
                    ).fetchone()
                    if rollup_row is not None:
                        prev = DailyRollup.model_validate_json(rollup_row["payload_json"])
                        new_minutes = prev.logged_minutes + int(entry.minutes)
                        new_count = prev.entry_count + 1
                    else:
                        new_minutes = int(entry.minutes)
                        new_count = 1
                    rollup = DailyRollup(
                        user_id=user_id,
                        local_date=entry.local_date,
                        category_id=entry.category_id,
                        logged_minutes=new_minutes,
                        entry_count=new_count,
                        updated_at=entry.created_at,
                    )
                    self._conn.execute(
                        """
                        INSERT INTO daily_rollups (
                            user_id, local_date, category_id, logged_minutes, entry_count, updated_at, payload_json
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(user_id, local_date, category_id) DO UPDATE SET
                            logged_minutes = excluded.logged_minutes,
                            entry_count = excluded.entry_count,
                            updated_at = excluded.updated_at,
                            payload_json = excluded.payload_json
                        """,
                        (
                            user_id,
                            entry.local_date,
                            entry.category_id,
                            rollup.logged_minutes,
                            rollup.entry_count,
                            rollup.updated_at,
                            rollup.model_dump_json(),
                        ),
                    )
                if entry.activity_id is not None:
                    self._recompute_habit_month_rollup_locked(
                        user_id,
                        entry.activity_id,
                        entry.local_date,
                        entry.created_at,
                    )
            return entry, True

    def get_time_entry(self, user_id: str, entry_id: str) -> TimeEntry | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM time_entries WHERE user_id = ? AND entry_id = ?",
                (user_id, entry_id),
            ).fetchone()
            return (
                TimeEntry.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def get_time_entry_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> TimeEntry | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM time_entries WHERE user_id = ? AND idempotency_key = ?",
                (user_id, idempotency_key),
            ).fetchone()
            return (
                TimeEntry.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def mark_time_entry_undone(
        self, user_id: str, entry_id: str, undone_at: str
    ) -> tuple[TimeEntry, bool] | None:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload_json FROM time_entries WHERE user_id = ? AND entry_id = ?",
                (user_id, entry_id),
            ).fetchone()
            if row is None:
                return None
            existing = TimeEntry.model_validate_json(row["payload_json"])
            if existing.undone_at is not None:
                return existing, False

            updated = existing.model_copy(update={"undone_at": undone_at})
            self._conn.execute(
                "UPDATE time_entries SET undone_at = ?, payload_json = ? WHERE user_id = ? AND entry_id = ?",
                (undone_at, updated.model_dump_json(), user_id, entry_id),
            )

            if existing.category_id is not None:
                rollup_row = self._conn.execute(
                    """
                    SELECT payload_json FROM daily_rollups
                    WHERE user_id = ? AND local_date = ? AND category_id = ?
                    """,
                    (user_id, existing.local_date, existing.category_id),
                ).fetchone()
                if rollup_row is not None:
                    prev = DailyRollup.model_validate_json(rollup_row["payload_json"])
                    new_count = prev.entry_count - 1
                    new_minutes = max(0, prev.logged_minutes - int(existing.minutes))
                    if new_count <= 0:
                        self._conn.execute(
                            "DELETE FROM daily_rollups WHERE user_id = ? AND local_date = ? AND category_id = ?",
                            (user_id, existing.local_date, existing.category_id),
                        )
                    else:
                        rollup = DailyRollup(
                            user_id=user_id,
                            local_date=existing.local_date,
                            category_id=existing.category_id,
                            logged_minutes=new_minutes,
                            entry_count=new_count,
                            updated_at=undone_at,
                        )
                        self._conn.execute(
                            """
                            UPDATE daily_rollups
                            SET logged_minutes = ?, entry_count = ?, updated_at = ?, payload_json = ?
                            WHERE user_id = ? AND local_date = ? AND category_id = ?
                            """,
                            (
                                rollup.logged_minutes,
                                rollup.entry_count,
                                rollup.updated_at,
                                rollup.model_dump_json(),
                                user_id,
                                existing.local_date,
                                existing.category_id,
                            ),
                        )

            if existing.activity_id is not None:
                self._recompute_habit_month_rollup_locked(
                    user_id,
                    existing.activity_id,
                    existing.local_date,
                    undone_at,
                )
            return updated, True

    def list_time_entries(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        activity_id: str | None = None,
        task_id: str | None = None,
        category_id: str | None = None,
        include_undone: bool = False,
    ) -> list[TimeEntry]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM time_entries
                WHERE user_id = ?
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                  AND (? IS NULL OR activity_id = ?)
                  AND (? IS NULL OR task_id = ?)
                  AND (? IS NULL OR category_id = ?)
                  AND (? = 1 OR undone_at IS NULL)
                ORDER BY local_date ASC, created_at ASC, entry_id ASC
                """,
                (
                    user_id,
                    start_date,
                    start_date,
                    end_date,
                    end_date,
                    activity_id,
                    activity_id,
                    task_id,
                    task_id,
                    category_id,
                    category_id,
                    1 if include_undone else 0,
                ),
            ).fetchall()
            return [TimeEntry.model_validate_json(r["payload_json"]) for r in rows]

    def get_daily_rollup(
        self, user_id: str, local_date: str, category_id: str
    ) -> DailyRollup | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT payload_json FROM daily_rollups
                WHERE user_id = ? AND local_date = ? AND category_id = ?
                """,
                (user_id, local_date, category_id),
            ).fetchone()
            return (
                DailyRollup.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_daily_rollups(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: str | None = None,
    ) -> list[DailyRollup]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM daily_rollups
                WHERE user_id = ?
                  AND entry_count > 0
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                  AND (? IS NULL OR category_id = ?)
                ORDER BY local_date ASC, category_id ASC
                """,
                (user_id, start_date, start_date, end_date, end_date, category_id, category_id),
            ).fetchall()
            return [DailyRollup.model_validate_json(r["payload_json"]) for r in rows]

    # ── 7. WeeklyReview & Append-Only ScoreEvent ──────────────────────────────

    def upsert_weekly_review(
        self, user_id: str, review: WeeklyReview
    ) -> WeeklyReview:
        verify_owner(user_id, review.user_id)
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO weekly_reviews (user_id, review_id, week_start_date, created_at, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, review_id) DO UPDATE SET
                    week_start_date = excluded.week_start_date,
                    created_at = excluded.created_at,
                    payload_json = excluded.payload_json
                """,
                (
                    user_id,
                    review.review_id,
                    review.week_start_date,
                    review.created_at,
                    review.model_dump_json(),
                ),
            )
        return review

    def get_weekly_review_by_week(
        self, user_id: str, week_start_date: str
    ) -> WeeklyReview | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT payload_json
                FROM weekly_reviews
                WHERE user_id = ? AND week_start_date = ?
                ORDER BY created_at DESC, review_id DESC
                LIMIT 1
                """,
                (user_id, week_start_date),
            ).fetchone()
            return (
                WeeklyReview.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_weekly_reviews(self, user_id: str) -> list[WeeklyReview]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM weekly_reviews
                WHERE user_id = ?
                ORDER BY week_start_date DESC, created_at DESC, review_id DESC
                """,
                (user_id,),
            ).fetchall()
            return [WeeklyReview.model_validate_json(r["payload_json"]) for r in rows]

    def _insert_score_event_locked(self, user_id: str, event: ScoreEvent) -> None:
        existing = self._conn.execute(
            "SELECT 1 FROM score_events WHERE user_id = ? AND event_id = ?",
            (user_id, event.event_id),
        ).fetchone()
        if existing is not None:
            raise ValueError(f"Duplicate ScoreEvent event_id '{event.event_id}'.")
        self._conn.execute(
            """
            INSERT INTO score_events (
                user_id, event_id, local_date, points, reason,
                source_entry_id, source_task_id, created_at, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                event.event_id,
                event.local_date,
                int(event.points),
                event.reason,
                event.source_entry_id,
                event.source_task_id,
                event.created_at,
                event.model_dump_json(),
            ),
        )

    def append_score_event(self, user_id: str, event: ScoreEvent) -> ScoreEvent:
        verify_owner(user_id, event.user_id)
        with self._lock, self._conn:
            self._insert_score_event_locked(user_id, event)
        return event

    def list_score_events(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        source_entry_id: str | None = None,
        source_task_id: str | None = None,
    ) -> list[ScoreEvent]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM score_events
                WHERE user_id = ?
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                  AND (? IS NULL OR source_entry_id = ?)
                  AND (? IS NULL OR source_task_id = ?)
                ORDER BY created_at ASC, event_id ASC
                """,
                (
                    user_id,
                    start_date,
                    start_date,
                    end_date,
                    end_date,
                    source_entry_id,
                    source_entry_id,
                    source_task_id,
                    source_task_id,
                ),
            ).fetchall()
            return [ScoreEvent.model_validate_json(r["payload_json"]) for r in rows]

    def sum_score_points(
        self, user_id: str, local_date: str | None = None
    ) -> int:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT COALESCE(SUM(points), 0) AS total_pts
                FROM score_events
                WHERE user_id = ?
                  AND (? IS NULL OR local_date = ?)
                """,
                (user_id, local_date, local_date),
            ).fetchone()
            return int(row["total_pts"]) if row is not None else 0

    # ── 8. Goals, Metrics & Measurements ──────────────────────────────────────

    def _upsert_goal_locked(self, user_id: str, goal: Goal) -> None:
        self._conn.execute(
            """
            INSERT INTO goals (user_id, goal_id, status, target_date, identity_statement, payload_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, goal_id) DO UPDATE SET
                status = excluded.status,
                target_date = excluded.target_date,
                identity_statement = excluded.identity_statement,
                payload_json = excluded.payload_json
            """,
            (
                user_id,
                goal.goal_id,
                goal.status,
                goal.target_date,
                goal.identity_statement,
                goal.model_dump_json(),
            ),
        )

    def upsert_goal(self, user_id: str, goal: Goal) -> Goal:
        verify_owner(user_id, goal.user_id)
        with self._lock, self._conn:
            self._upsert_goal_locked(user_id, goal)
        return goal

    def get_goal(self, user_id: str, goal_id: str) -> Goal | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM goals WHERE user_id = ? AND goal_id = ?",
                (user_id, goal_id),
            ).fetchone()
            return (
                Goal.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_goals(
        self,
        user_id: str,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[Goal]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM goals
                WHERE user_id = ?
                  AND (
                      (? IS NOT NULL AND status = ?)
                      OR (? IS NULL AND (? = 1 OR status != 'archived'))
                  )
                ORDER BY COALESCE(NULLIF(target_date, ''), '9999-99-99') ASC, goal_id ASC
                """,
                (
                    user_id,
                    status,
                    status,
                    status,
                    1 if include_archived else 0,
                ),
            ).fetchall()
            return [Goal.model_validate_json(r["payload_json"]) for r in rows]

    def _upsert_metric_locked(self, user_id: str, metric: Metric) -> None:
        self._conn.execute(
            """
            INSERT INTO metrics (user_id, metric_id, goal_id, payload_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, metric_id) DO UPDATE SET
                goal_id = excluded.goal_id,
                payload_json = excluded.payload_json
            """,
            (user_id, metric.metric_id, metric.goal_id, metric.model_dump_json()),
        )

    def upsert_metric(self, user_id: str, metric: Metric) -> Metric:
        verify_owner(user_id, metric.user_id)
        with self._lock, self._conn:
            self._upsert_metric_locked(user_id, metric)
        return metric

    def get_metric(self, user_id: str, metric_id: str) -> Metric | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM metrics WHERE user_id = ? AND metric_id = ?",
                (user_id, metric_id),
            ).fetchone()
            return (
                Metric.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_metrics(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Metric]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM metrics
                WHERE user_id = ?
                  AND (? IS NULL OR goal_id = ?)
                ORDER BY goal_id ASC, metric_id ASC
                """,
                (user_id, goal_id, goal_id),
            ).fetchall()
            return [Metric.model_validate_json(r["payload_json"]) for r in rows]

    def _insert_measurement_locked(
        self, user_id: str, measurement: Measurement
    ) -> None:
        existing = self._conn.execute(
            "SELECT 1 FROM measurements WHERE user_id = ? AND measurement_id = ?",
            (user_id, measurement.measurement_id),
        ).fetchone()
        if existing is not None:
            raise ValueError(
                f"Duplicate Measurement measurement_id '{measurement.measurement_id}'."
            )
        self._conn.execute(
            """
            INSERT INTO measurements (
                user_id, measurement_id, metric_id, goal_id, local_date, created_at, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                measurement.measurement_id,
                measurement.metric_id,
                measurement.goal_id,
                measurement.local_date,
                measurement.created_at,
                measurement.model_dump_json(),
            ),
        )

    def add_measurement(
        self, user_id: str, measurement: Measurement
    ) -> Measurement:
        verify_owner(user_id, measurement.user_id)
        with self._lock, self._conn:
            self._insert_measurement_locked(user_id, measurement)
        return measurement

    def list_measurements(
        self,
        user_id: str,
        metric_id: str | None = None,
        goal_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[Measurement]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM measurements
                WHERE user_id = ?
                  AND (? IS NULL OR metric_id = ?)
                  AND (? IS NULL OR goal_id = ?)
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                ORDER BY local_date ASC, created_at ASC, measurement_id ASC
                """,
                (
                    user_id,
                    metric_id,
                    metric_id,
                    goal_id,
                    goal_id,
                    start_date,
                    start_date,
                    end_date,
                    end_date,
                ),
            ).fetchall()
            return [Measurement.model_validate_json(r["payload_json"]) for r in rows]

    # ── 9. Household TaskRequests & PushSubscriptions ─────────────────────────

    def upsert_task_request(self, task_request: TaskRequest) -> TaskRequest:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO task_requests (
                    request_id, household_id, sender_user_id, recipient_user_id, status, created_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                    household_id = excluded.household_id,
                    sender_user_id = excluded.sender_user_id,
                    recipient_user_id = excluded.recipient_user_id,
                    status = excluded.status,
                    created_at = excluded.created_at,
                    payload_json = excluded.payload_json
                """,
                (
                    task_request.request_id,
                    task_request.household_id,
                    task_request.sender_user_id,
                    task_request.recipient_user_id,
                    task_request.status,
                    task_request.created_at,
                    task_request.model_dump_json(),
                ),
            )
        return task_request

    def get_task_request(self, request_id: str) -> TaskRequest | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM task_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            return (
                TaskRequest.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_task_requests_for_recipient(
        self, recipient_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM task_requests
                WHERE recipient_user_id = ?
                  AND (? IS NULL OR status = ?)
                ORDER BY created_at ASC, request_id ASC
                """,
                (recipient_user_id, status, status),
            ).fetchall()
            return [TaskRequest.model_validate_json(r["payload_json"]) for r in rows]

    def list_task_requests_for_sender(
        self, sender_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM task_requests
                WHERE sender_user_id = ?
                  AND (? IS NULL OR status = ?)
                ORDER BY created_at ASC, request_id ASC
                """,
                (sender_user_id, status, status),
            ).fetchall()
            return [TaskRequest.model_validate_json(r["payload_json"]) for r in rows]

    def record_household_cheer(
        self, cheer: HouseholdCheer
    ) -> tuple[HouseholdCheer, bool]:
        det_id = deterministic_household_cheer_id(
            cheer.household_id,
            cheer.sender_user_id,
            cheer.recipient_user_id,
            cheer.local_date,
        )
        clean_cheer = cheer.model_copy(update={"cheer_id": det_id})
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT OR IGNORE INTO household_cheers (
                    cheer_id, household_id, sender_user_id, recipient_user_id,
                    cheer_code, local_date, created_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_cheer.cheer_id,
                    clean_cheer.household_id,
                    clean_cheer.sender_user_id,
                    clean_cheer.recipient_user_id,
                    clean_cheer.cheer_code,
                    clean_cheer.local_date,
                    float(clean_cheer.created_at),
                    clean_cheer.model_dump_json(),
                ),
            )
            if cur.rowcount == 1:
                return clean_cheer, True
            row = self._conn.execute(
                """
                SELECT payload_json
                FROM household_cheers
                WHERE household_id = ?
                  AND sender_user_id = ?
                  AND recipient_user_id = ?
                  AND local_date = ?
                """,
                (
                    clean_cheer.household_id,
                    clean_cheer.sender_user_id,
                    clean_cheer.recipient_user_id,
                    clean_cheer.local_date,
                ),
            ).fetchone()
            if row is not None:
                return HouseholdCheer.model_validate_json(row["payload_json"]), False
            return clean_cheer, False

    def list_household_cheers(
        self,
        household_id: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM household_cheers
                WHERE household_id = ?
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                ORDER BY created_at DESC, cheer_id ASC
                """,
                (household_id, start_date, start_date, end_date, end_date),
            ).fetchall()
            return [HouseholdCheer.model_validate_json(r["payload_json"]) for r in rows]

    def list_household_cheers_for_sender(
        self, sender_user_id: str
    ) -> list[HouseholdCheer]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM household_cheers
                WHERE sender_user_id = ?
                ORDER BY created_at ASC, cheer_id ASC
                """,
                (sender_user_id,),
            ).fetchall()
            return [HouseholdCheer.model_validate_json(r["payload_json"]) for r in rows]

    def list_household_cheers_for_recipient(
        self,
        recipient_user_id: str,
        *,
        household_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM household_cheers
                WHERE recipient_user_id = ?
                  AND (? IS NULL OR household_id = ?)
                  AND (? IS NULL OR local_date >= ?)
                  AND (? IS NULL OR local_date <= ?)
                ORDER BY created_at ASC, cheer_id ASC
                """,
                (
                    recipient_user_id,
                    household_id,
                    household_id,
                    start_date,
                    start_date,
                    end_date,
                    end_date,
                ),
            ).fetchall()
            return [HouseholdCheer.model_validate_json(r["payload_json"]) for r in rows]

    def upsert_push_subscription(
        self, user_id: str, subscription: PushSubscription
    ) -> PushSubscription:
        verify_owner(user_id, subscription.user_id)
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM push_subscriptions WHERE user_id = ? AND endpoint = ? AND subscription_id != ?",
                (user_id, subscription.endpoint, subscription.subscription_id),
            )
            self._conn.execute(
                """
                INSERT INTO push_subscriptions (
                    user_id, subscription_id, endpoint, created_at, payload_json
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, subscription_id) DO UPDATE SET
                    endpoint = excluded.endpoint,
                    created_at = excluded.created_at,
                    payload_json = excluded.payload_json
                """,
                (
                    user_id,
                    subscription.subscription_id,
                    subscription.endpoint,
                    subscription.created_at,
                    subscription.model_dump_json(),
                ),
            )
        return subscription

    def list_push_subscriptions(self, user_id: str) -> list[PushSubscription]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM push_subscriptions
                WHERE user_id = ?
                ORDER BY created_at ASC, subscription_id ASC
                """,
                (user_id,),
            ).fetchall()
            return [
                PushSubscription.model_validate_json(r["payload_json"])
                for r in rows
            ]

    def delete_push_subscription(
        self, user_id: str, subscription_id: str
    ) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM push_subscriptions WHERE user_id = ? AND subscription_id = ?",
                (user_id, subscription_id),
            )
            return cur.rowcount > 0

    # ── 9b. HabitMonthRollups, Checkpoints, Atomic Plan Commits & AI Quota ────

    def upsert_habit_month_rollup(
        self, rollup: HabitMonthRollup
    ) -> HabitMonthRollup:
        with self._lock, self._conn:
            if not rollup.days:
                self._conn.execute(
                    """
                    DELETE FROM habit_month_rollups
                    WHERE user_id = ? AND activity_id = ? AND year_month = ?
                    """,
                    (rollup.user_id, rollup.activity_id, rollup.year_month),
                )
            else:
                self._conn.execute(
                    """
                    INSERT INTO habit_month_rollups (user_id, activity_id, year_month, payload_json)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(user_id, activity_id, year_month) DO UPDATE SET
                        payload_json = excluded.payload_json
                    """,
                    (
                        rollup.user_id,
                        rollup.activity_id,
                        rollup.year_month,
                        rollup.model_dump_json(),
                    ),
                )
        return rollup

    def get_habit_month_rollup(
        self, user_id: str, activity_id: str, year_month: str
    ) -> HabitMonthRollup | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT payload_json FROM habit_month_rollups
                WHERE user_id = ? AND activity_id = ? AND year_month = ?
                """,
                (user_id, activity_id, year_month),
            ).fetchone()
            return (
                HabitMonthRollup.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def list_habit_month_rollups(
        self,
        user_id: str,
        start_ym: str | None = None,
        end_ym: str | None = None,
        activity_id: str | None = None,
    ) -> list[HabitMonthRollup]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM habit_month_rollups
                WHERE user_id = ?
                  AND (? IS NULL OR year_month >= ?)
                  AND (? IS NULL OR year_month <= ?)
                  AND (? IS NULL OR activity_id = ?)
                ORDER BY year_month ASC, activity_id ASC
                """,
                (
                    user_id,
                    start_ym,
                    start_ym,
                    end_ym,
                    end_ym,
                    activity_id,
                    activity_id,
                ),
            ).fetchall()
            items = [
                HabitMonthRollup.model_validate_json(r["payload_json"]) for r in rows
            ]
            return [r for r in items if r.days]

    def list_checkpoints(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Checkpoint]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload_json
                FROM checkpoints
                WHERE user_id = ?
                  AND (? IS NULL OR goal_id = ?)
                """,
                (user_id, goal_id, goal_id),
            ).fetchall()
            items = [Checkpoint.model_validate_json(r["payload_json"]) for r in rows]
            items.sort(
                key=lambda c: (c.local_date, c.created_at, c.checkpoint_id),
                reverse=True,
            )
            return items

    def get_checkpoint(
        self, user_id: str, checkpoint_id: str
    ) -> Checkpoint | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM checkpoints WHERE user_id = ? AND checkpoint_id = ?",
                (user_id, checkpoint_id),
            ).fetchone()
            return (
                Checkpoint.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def get_checkpoint_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> Checkpoint | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM checkpoints WHERE user_id = ? AND idempotency_key = ?",
                (user_id, idempotency_key),
            ).fetchone()
            return (
                Checkpoint.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )

    def commit_objective_plan(
        self,
        user_id: str,
        goal: Goal,
        metrics: Sequence[Metric],
        activities: Sequence[Activity],
        tasks: Sequence[Task],
    ) -> tuple[Goal, list[Metric], list[Activity], list[Task]]:
        clean_goal, metrics_list, activities_list, tasks_list = (
            validate_objective_plan_batch(user_id, goal, metrics, activities, tasks)
        )
        with self._lock, self._conn:
            self._upsert_goal_locked(user_id, clean_goal)
            for met in metrics_list:
                self._upsert_metric_locked(user_id, met)
            for act in activities_list:
                self._upsert_activity_locked(user_id, act)
            for tsk in tasks_list:
                self._upsert_task_locked(user_id, tsk)
        return clean_goal, metrics_list, activities_list, tasks_list

    def commit_checkpoint(
        self,
        user_id: str,
        checkpoint: Checkpoint,
        *,
        updated_goal: Goal | None = None,
        updated_metrics: Sequence[Metric] = (),
        new_measurements: Sequence[Measurement] = (),
        updated_activities: Sequence[Activity] = (),
        new_tasks: Sequence[Task] = (),
        score_event: ScoreEvent | None = None,
    ) -> tuple[Checkpoint, bool]:
        (
            clean_goal,
            dedup_metrics,
            measurements_list,
            dedup_activities,
            tasks_list,
            clean_score,
        ) = validate_checkpoint_batch(
            user_id,
            checkpoint,
            updated_goal=updated_goal,
            updated_metrics=updated_metrics,
            new_measurements=new_measurements,
            updated_activities=updated_activities,
            new_tasks=new_tasks,
            score_event=score_event,
        )
        with self._lock, self._conn:
            existing_idem = self._conn.execute(
                "SELECT payload_json FROM checkpoints WHERE user_id = ? AND idempotency_key = ?",
                (user_id, checkpoint.idempotency_key),
            ).fetchone()
            if existing_idem is not None:
                return Checkpoint.model_validate_json(existing_idem["payload_json"]), True

            existing_id = self._conn.execute(
                "SELECT 1 FROM checkpoints WHERE user_id = ? AND checkpoint_id = ?",
                (user_id, checkpoint.checkpoint_id),
            ).fetchone()
            if existing_id is not None:
                raise ValueError(
                    f"Duplicate Checkpoint checkpoint_id '{checkpoint.checkpoint_id}'."
                )

            self._conn.execute(
                """
                INSERT INTO checkpoints (
                    user_id, checkpoint_id, goal_id, local_date, idempotency_key, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    checkpoint.checkpoint_id,
                    checkpoint.goal_id,
                    checkpoint.local_date,
                    checkpoint.idempotency_key,
                    checkpoint.model_dump_json(),
                ),
            )
            if clean_goal is not None:
                self._upsert_goal_locked(user_id, clean_goal)
            for met in dedup_metrics:
                self._upsert_metric_locked(user_id, met)
            for ms in measurements_list:
                self._insert_measurement_locked(user_id, ms)
            for act in dedup_activities:
                self._upsert_activity_locked(user_id, act)
            for tsk in tasks_list:
                self._upsert_task_locked(user_id, tsk)
            if clean_score is not None:
                self._insert_score_event_locked(user_id, clean_score)
            return checkpoint, False

    def increment_ai_draft_usage(
        self,
        user_id: str,
        local_date: str,
        limit: int,
        updated_at: str,
    ) -> tuple[AiDraftUsage, bool]:
        validate_safe_id(user_id, field_name="user_id")
        parse_iso_date(local_date)
        if limit < 0:
            raise ValueError("AI draft usage limit must be >= 0.")
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT payload_json FROM ai_draft_usage WHERE user_id = ? AND local_date = ?",
                (user_id, local_date),
            ).fetchone()
            existing = (
                AiDraftUsage.model_validate_json(row["payload_json"])
                if row is not None
                else None
            )
            current = existing.request_count if existing is not None else 0
            if current >= limit:
                result = existing or AiDraftUsage(
                    user_id=user_id,
                    local_date=local_date,
                    request_count=0,
                    updated_at=updated_at,
                )
                return result, False
            updated = AiDraftUsage(
                user_id=user_id,
                local_date=local_date,
                request_count=current + 1,
                updated_at=updated_at,
            )
            self._conn.execute(
                """
                INSERT INTO ai_draft_usage (user_id, local_date, request_count, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, local_date) DO UPDATE SET
                    request_count = excluded.request_count,
                    payload_json = excluded.payload_json
                """,
                (
                    user_id,
                    local_date,
                    int(updated.request_count),
                    updated.model_dump_json(),
                ),
            )
            return updated, True

    # ── 10. Lifecycle Operations (Defaults, Export, Account Deletion) ─────────

    def initialize_user_defaults(self, user_id: str) -> list[Category]:
        with self._lock, self._conn:
            existing_cats = self.list_categories(user_id, include_archived=True)
            if existing_cats:
                return existing_cats
            for cat in build_default_categories(user_id):
                self.upsert_category(user_id, cat)
            return self.list_categories(user_id, include_archived=True)

    def delete_user_account(self, user_id: str) -> None:
        with self._lock, self._conn:
            h_rows = self._conn.execute(
                "SELECT household_id FROM memberships WHERE user_id = ?",
                (user_id,),
            ).fetchall()
            household_ids = [r["household_id"] for r in h_rows]

            self._conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM categories WHERE user_id = ?", (user_id,))
            has_legacy_tb = self._conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'time_budgets'"
            ).fetchone()
            if has_legacy_tb is not None:
                self._conn.execute("DELETE FROM time_budgets WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM activities WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM tasks WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM time_entries WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM daily_rollups WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM habit_month_rollups WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM weekly_reviews WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM score_events WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM goals WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM metrics WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM measurements WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM checkpoints WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM ai_draft_usage WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM push_subscriptions WHERE user_id = ?", (user_id,))
            self._conn.execute("DELETE FROM memberships WHERE user_id = ?", (user_id,))
            self._conn.execute(
                "DELETE FROM task_requests WHERE recipient_user_id = ? OR sender_user_id = ?",
                (user_id, user_id),
            )
            self._conn.execute(
                "DELETE FROM household_cheers WHERE recipient_user_id = ? OR sender_user_id = ?",
                (user_id, user_id),
            )
            self._conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))

            for hid in household_ids:
                cnt_row = self._conn.execute(
                    "SELECT COUNT(*) AS cnt FROM memberships WHERE household_id = ?",
                    (hid,),
                ).fetchone()
                if cnt_row is not None and int(cnt_row["cnt"]) == 0:
                    self._conn.execute("DELETE FROM invitations WHERE household_id = ?", (hid,))
                    self._conn.execute("DELETE FROM household_cheers WHERE household_id = ?", (hid,))
                    self._conn.execute("DELETE FROM households WHERE household_id = ?", (hid,))
