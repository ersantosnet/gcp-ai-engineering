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
"""Abstract tenant-scoped repository contract for Stride (`stride/storage/base.py`)."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from typing import Any

from stride.models import (
    DEFAULT_CATEGORY_SPECS,
    DEFAULT_TRACKED_HOURS_PER_DAY,
    Activity,
    Category,
    CategoryAllocation,
    DailyRollup,
    Goal,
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
    TimeBudget,
    TimeEntry,
    User,
    WeeklyReview,
)


def verify_owner(expected_user_id: str, actual_user_id: str) -> None:
    """Enforces strict tenant ownership on repository mutations."""
    if expected_user_id != actual_user_id:
        raise PermissionError(
            "Cross-tenant ownership violation: authenticated user_id does not match record owner."
        )


def normalize_email_key(email: str) -> str:
    """Normalizes an email address for case-insensitive indexing and invite matching."""
    return email.strip().lower()


def sha256_key(raw: str) -> str:
    """Produces a 64-char hex SHA-256 digest safe for Firestore document IDs."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def deterministic_household_cheer_id(
    household_id: str,
    sender_user_id: str,
    recipient_user_id: str,
    local_date: str,
) -> str:
    """Produces a deterministic 28-char `chr_<sha256[:24]>` document/row ID for 1/day/pair cheers."""
    digest = sha256_key(
        f"{household_id}:{sender_user_id}:{recipient_user_id}:{local_date}"
    )[:24]
    return f"chr_{digest}"


def deterministic_default_category_id(user_id: str, slug: str) -> str:
    """Generates a deterministic per-user category_id distinct across different tenants."""
    digest = hashlib.sha256(f"{user_id}:{slug}".encode()).hexdigest()[:10]
    return f"cat_{digest}"


def build_default_categories_and_budget(
    user_id: str,
) -> tuple[list[Category], TimeBudget]:
    """Constructs the 4 default categories and 40/30/20/10 TimeBudget for first login."""
    categories: list[Category] = []
    allocations: list[CategoryAllocation] = []
    for spec in DEFAULT_CATEGORY_SPECS:
        cat_id = deterministic_default_category_id(user_id, str(spec["slug"]))
        categories.append(
            Category(
                category_id=cat_id,
                user_id=user_id,
                name=str(spec["name"]),
                color=str(spec["color"]),
                icon=str(spec["icon"]),
                sort_order=int(spec["sort_order"]),
                archived=False,
            )
        )
        allocations.append(
            CategoryAllocation(category_id=cat_id, percent=float(spec["percent"]))
        )
    budget = TimeBudget(
        user_id=user_id,
        tracked_hours_per_day=DEFAULT_TRACKED_HOURS_PER_DAY,
        allocations=allocations,
    )
    return categories, budget


class StrideRepository(ABC):
    """Abstract tenant-scoped persistence contract implemented by SQLite and Firestore."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Returns `'sqlite'` or `'firestore'` for health checks and diagnostics."""
        raise NotImplementedError

    def close(self) -> None:
        """Releases underlying connection resources if applicable."""

    # ── 1. Users ──────────────────────────────────────────────────────────────

    @abstractmethod
    def count_users(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def upsert_user(self, user: User) -> User:
        """Creates or updates a user; raises ValueError if email or google_sub belongs to another user."""
        raise NotImplementedError

    @abstractmethod
    def get_user(self, user_id: str) -> User | None:
        raise NotImplementedError

    @abstractmethod
    def get_user_by_email(self, email: str) -> User | None:
        raise NotImplementedError

    @abstractmethod
    def get_user_by_google_sub(self, google_sub: str) -> User | None:
        raise NotImplementedError

    @abstractmethod
    def list_users(self) -> list[User]:
        """Returns all users ordered by `user_id ASC`."""
        raise NotImplementedError

    # ── 2. Persisted SHA-256 Sessions & OAuth Pending States ──────────────────

    @abstractmethod
    def upsert_session(self, session: SessionRecord) -> SessionRecord:
        raise NotImplementedError

    @abstractmethod
    def get_session(self, session_hash: str) -> SessionRecord | None:
        raise NotImplementedError

    @abstractmethod
    def touch_session(
        self, session_hash: str, expires_at: float
    ) -> SessionRecord | None:
        """Refreshes rolling 30-day `expires_at` on an existing session, returning None if absent."""
        raise NotImplementedError

    @abstractmethod
    def delete_session(self, session_hash: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_user_sessions(self, user_id: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def save_oauth_state(self, pending: OAuthPendingState) -> OAuthPendingState:
        raise NotImplementedError

    @abstractmethod
    def get_oauth_state(self, state: str) -> OAuthPendingState | None:
        raise NotImplementedError

    @abstractmethod
    def consume_oauth_state(self, state: str) -> OAuthPendingState | None:
        """Atomically retrieves and deletes a single-use OAuth `state` record."""
        raise NotImplementedError

    # ── 3. Households, Memberships & Invitations ──────────────────────────────

    @abstractmethod
    def upsert_household(self, household: Household) -> Household:
        raise NotImplementedError

    @abstractmethod
    def get_household(self, household_id: str) -> Household | None:
        raise NotImplementedError

    @abstractmethod
    def upsert_membership(self, membership: Membership) -> Membership:
        raise NotImplementedError

    @abstractmethod
    def get_membership(self, household_id: str, user_id: str) -> Membership | None:
        raise NotImplementedError

    @abstractmethod
    def list_household_memberships(self, household_id: str) -> list[Membership]:
        """Returns memberships ordered by `(joined_at, user_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def list_user_memberships(self, user_id: str) -> list[Membership]:
        """Returns memberships ordered by `(joined_at, household_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def delete_membership(self, household_id: str, user_id: str) -> bool:
        raise NotImplementedError

    def share_household(self, user_a_id: str, user_b_id: str) -> str | None:
        """Returns shared `household_id` if both users belong to the same household, else None."""
        a_hids = {m.household_id for m in self.list_user_memberships(user_a_id)}
        for m in self.list_user_memberships(user_b_id):
            if m.household_id in a_hids:
                return m.household_id
        return None

    @abstractmethod
    def upsert_invitation(
        self, invitation: HouseholdInvitation
    ) -> HouseholdInvitation:
        raise NotImplementedError

    @abstractmethod
    def get_invitation(self, invite_id: str) -> HouseholdInvitation | None:
        raise NotImplementedError

    @abstractmethod
    def list_household_invitations(
        self, household_id: str, status: str | None = None
    ) -> list[HouseholdInvitation]:
        """Returns invitations ordered by `(created_at, invite_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def list_invitations_by_email(
        self, email: str, status: str | None = "pending"
    ) -> list[HouseholdInvitation]:
        """Returns normalized-email invitations ordered by `(created_at, invite_id)` ASC."""
        raise NotImplementedError

    def list_pending_invitations_by_email(
        self, email: str
    ) -> list[HouseholdInvitation]:
        """Returns pending invitations matching normalized `email`."""
        return self.list_invitations_by_email(email, status="pending")

    # ── 4. Categories & TimeBudget ────────────────────────────────────────────

    @abstractmethod
    def upsert_category(self, user_id: str, category: Category) -> Category:
        raise NotImplementedError

    @abstractmethod
    def get_category(self, user_id: str, category_id: str) -> Category | None:
        raise NotImplementedError

    @abstractmethod
    def list_categories(
        self, user_id: str, include_archived: bool = False
    ) -> list[Category]:
        """Returns categories ordered by `(sort_order, category_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def upsert_time_budget(self, user_id: str, budget: TimeBudget) -> TimeBudget:
        raise NotImplementedError

    @abstractmethod
    def get_time_budget(self, user_id: str) -> TimeBudget | None:
        raise NotImplementedError

    # ── 5. Activities, Tasks & Postponements ──────────────────────────────────

    @abstractmethod
    def upsert_activity(self, user_id: str, activity: Activity) -> Activity:
        raise NotImplementedError

    @abstractmethod
    def get_activity(self, user_id: str, activity_id: str) -> Activity | None:
        raise NotImplementedError

    @abstractmethod
    def list_activities(
        self,
        user_id: str,
        include_archived: bool = False,
        category_id: str | None = None,
    ) -> list[Activity]:
        """Returns activities ordered by `(created_local_date, activity_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def upsert_task(self, user_id: str, task: Task) -> Task:
        """Persists a Task including its embedded `postponements: list[PostponementRecord]`."""
        raise NotImplementedError

    @abstractmethod
    def get_task(self, user_id: str, task_id: str) -> Task | None:
        raise NotImplementedError

    @abstractmethod
    def list_tasks(
        self,
        user_id: str,
        status: str | None = None,
        planned_date: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[Task]:
        """Returns tasks ordered by `(planned_date or '9999-99-99', due_date or '9999-99-99', task_id)` ASC."""
        raise NotImplementedError

    # ── 6. Append-Only TimeEntry, Soft Undo & Transactional DailyRollup ───────

    @abstractmethod
    def record_time_entry(
        self, user_id: str, entry: TimeEntry
    ) -> tuple[TimeEntry, bool]:
        """Atomically records an append-only TimeEntry and increments DailyRollup.

        Returns `(stored_entry, created)` where `created=True` on first insert and
        `created=False` (`deduplicated=True`) when `(user_id, entry.idempotency_key)` already exists.
        """
        raise NotImplementedError

    @abstractmethod
    def get_time_entry(self, user_id: str, entry_id: str) -> TimeEntry | None:
        raise NotImplementedError

    @abstractmethod
    def get_time_entry_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> TimeEntry | None:
        raise NotImplementedError

    @abstractmethod
    def mark_time_entry_undone(
        self, user_id: str, entry_id: str, undone_at: str
    ) -> tuple[TimeEntry, bool] | None:
        """Soft-voids a TimeEntry (`undone_at`) and decrements DailyRollup atomically.

        Returns:
        - `None` if `entry_id` does not exist for `user_id` (cross-tenant -> HTTP 404).
        - `(updated_entry, True)` when transitioning from active to undone.
        - `(existing_entry, False)` if already undone (idempotent repeat undo).
        """
        raise NotImplementedError

    @abstractmethod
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
        """Returns entries ordered by `(local_date, created_at, entry_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def get_daily_rollup(
        self, user_id: str, local_date: str, category_id: str
    ) -> DailyRollup | None:
        raise NotImplementedError

    @abstractmethod
    def list_daily_rollups(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: str | None = None,
    ) -> list[DailyRollup]:
        """Returns non-empty rollups ordered by `(local_date, category_id)` ASC."""
        raise NotImplementedError

    # ── 7. WeeklyReview & Append-Only ScoreEvent ──────────────────────────────

    @abstractmethod
    def upsert_weekly_review(
        self, user_id: str, review: WeeklyReview
    ) -> WeeklyReview:
        raise NotImplementedError

    @abstractmethod
    def get_weekly_review_by_week(
        self, user_id: str, week_start_date: str
    ) -> WeeklyReview | None:
        raise NotImplementedError

    @abstractmethod
    def list_weekly_reviews(self, user_id: str) -> list[WeeklyReview]:
        """Returns weekly reviews ordered by `(week_start_date, created_at, review_id)` DESC."""
        raise NotImplementedError

    @abstractmethod
    def append_score_event(self, user_id: str, event: ScoreEvent) -> ScoreEvent:
        """Inserts an immutable ScoreEvent; raises ValueError on duplicate `event_id`."""
        raise NotImplementedError

    @abstractmethod
    def list_score_events(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        source_entry_id: str | None = None,
        source_task_id: str | None = None,
    ) -> list[ScoreEvent]:
        """Returns score events ordered by `(created_at, event_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def sum_score_points(
        self, user_id: str, local_date: str | None = None
    ) -> int:
        """Computes exact net integer points from append-only ScoreEvent rows."""
        raise NotImplementedError

    # ── 8. Goals, Metrics & Measurements ──────────────────────────────────────

    @abstractmethod
    def upsert_goal(self, user_id: str, goal: Goal) -> Goal:
        raise NotImplementedError

    @abstractmethod
    def get_goal(self, user_id: str, goal_id: str) -> Goal | None:
        raise NotImplementedError

    @abstractmethod
    def list_goals(
        self,
        user_id: str,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[Goal]:
        """Returns goals ordered by `(target_date or '9999-99-99', goal_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def upsert_metric(self, user_id: str, metric: Metric) -> Metric:
        raise NotImplementedError

    @abstractmethod
    def get_metric(self, user_id: str, metric_id: str) -> Metric | None:
        raise NotImplementedError

    @abstractmethod
    def list_metrics(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Metric]:
        """Returns metrics ordered by `(goal_id, metric_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def add_measurement(
        self, user_id: str, measurement: Measurement
    ) -> Measurement:
        raise NotImplementedError

    @abstractmethod
    def list_measurements(
        self,
        user_id: str,
        metric_id: str | None = None,
        goal_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[Measurement]:
        """Returns measurements ordered by `(local_date, created_at, measurement_id)` ASC."""
        raise NotImplementedError

    # ── 9. Household TaskRequests & PushSubscriptions ─────────────────────────

    @abstractmethod
    def upsert_task_request(self, task_request: TaskRequest) -> TaskRequest:
        raise NotImplementedError

    @abstractmethod
    def get_task_request(self, request_id: str) -> TaskRequest | None:
        """Fetches by `request_id` so service layer distinguishes 404 (missing) vs 403 (not recipient)."""
        raise NotImplementedError

    @abstractmethod
    def list_task_requests_for_recipient(
        self, recipient_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        """Returns recipient inbox items ordered by `(created_at, request_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def list_task_requests_for_sender(
        self, sender_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        """Returns sender outbound requests ordered by `(created_at, request_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def record_household_cheer(
        self, cheer: HouseholdCheer
    ) -> tuple[HouseholdCheer, bool]:
        """Atomically records a 1/day/pair HouseholdCheer, returning `(stored_cheer, created)`."""
        raise NotImplementedError

    @abstractmethod
    def list_household_cheers(
        self,
        household_id: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        """Returns cheers in `household_id` ordered by `(-created_at, cheer_id)`."""
        raise NotImplementedError

    @abstractmethod
    def list_household_cheers_for_sender(
        self, sender_user_id: str
    ) -> list[HouseholdCheer]:
        """Returns outbound cheers ordered by `(created_at, cheer_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def list_household_cheers_for_recipient(
        self,
        recipient_user_id: str,
        *,
        household_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        """Returns inbound cheers ordered by `(created_at, cheer_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def upsert_push_subscription(
        self, user_id: str, subscription: PushSubscription
    ) -> PushSubscription:
        """Upserts a Web Push subscription, deduplicating on `(user_id, endpoint)`."""
        raise NotImplementedError

    @abstractmethod
    def list_push_subscriptions(self, user_id: str) -> list[PushSubscription]:
        """Returns subscriptions ordered by `(created_at, subscription_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def delete_push_subscription(
        self, user_id: str, subscription_id: str
    ) -> bool:
        raise NotImplementedError

    # ── 10. Lifecycle Operations (Defaults, Export, Account Deletion) ─────────

    @abstractmethod
    def initialize_user_defaults(
        self, user_id: str
    ) -> tuple[list[Category], TimeBudget]:
        """Idempotently seeds the 4 default categories and 40/30/20/10 TimeBudget."""
        raise NotImplementedError

    def export_user_data(self, user_id: str) -> dict[str, Any] | None:
        """Exports the complete tenant JSON bundle with masked email (`None` if user missing)."""
        user = self.get_user(user_id)
        if user is None:
            return None
        public_user = user.to_public()
        budget = self.get_time_budget(user_id)
        return {
            "user": public_user.model_dump(),
            "categories": [
                c.model_dump()
                for c in self.list_categories(user_id, include_archived=True)
            ],
            "budget": budget.model_dump() if budget is not None else None,
            "activities": [
                a.model_dump()
                for a in self.list_activities(user_id, include_archived=True)
            ],
            "tasks": [t.model_dump() for t in self.list_tasks(user_id)],
            "time_entries": [
                e.model_dump()
                for e in self.list_time_entries(user_id, include_undone=True)
            ],
            "daily_rollups": [
                r.model_dump() for r in self.list_daily_rollups(user_id)
            ],
            "weekly_reviews": [
                w.model_dump() for w in self.list_weekly_reviews(user_id)
            ],
            "score_events": [
                s.model_dump() for s in self.list_score_events(user_id)
            ],
            "goals": [
                g.model_dump()
                for g in self.list_goals(user_id, include_archived=True)
            ],
            "metrics": [m.model_dump() for m in self.list_metrics(user_id)],
            "measurements": [
                ms.model_dump() for ms in self.list_measurements(user_id)
            ],
            "task_requests_received": [
                r.model_dump()
                for r in self.list_task_requests_for_recipient(user_id)
            ],
            "task_requests_sent": [
                r.model_dump()
                for r in self.list_task_requests_for_sender(user_id)
            ],
            "sent_household_cheers": [
                c.model_dump() for c in self.list_household_cheers_for_sender(user_id)
            ],
            "received_household_cheers": [
                c.model_dump() for c in self.list_household_cheers_for_recipient(user_id)
            ],
        }

    @abstractmethod
    def delete_user_account(self, user_id: str) -> None:
        """Cascading purge of all tenant records, lookup indexes, memberships, requests, and sessions."""
        raise NotImplementedError
