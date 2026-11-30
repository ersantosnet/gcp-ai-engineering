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
from collections.abc import Sequence
from typing import Any

from stride.models import (
    DEFAULT_CATEGORY_SPECS,
    MAX_CHECKPOINT_WRITES,
    MAX_OBJECTIVE_PLAN_WRITES,
    USER_PLAN_MAX_HABITS,
    USER_PLAN_MAX_METRICS,
    USER_PLAN_MAX_PHASES,
    USER_PLAN_MAX_TASKS,
    Activity,
    AiDraftUsage,
    Category,
    Checkpoint,
    DailyRollup,
    Goal,
    GoalPhase,
    HabitDaySummary,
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


def resolve_effective_daily_target(
    activity: Activity,
    local_date: str,
    goal_phases: Sequence[GoalPhase] = (),
) -> int:
    """Resolves the active `daily_target` for `activity` on `local_date`.

    Applies effective-dated `FrequencyRule` history (`effective_date <= local_date`)
    composed with any matching `GoalPhase` `PhaseHabitOverride` (`start_date <= local_date <= end_date`),
    where a manual `FrequencyRule` created on or after the phase's `start_date` overrides
    the phase default while a later phase starting after `rule.effective_date` takes over.
    """
    if activity.kind in ("yes_no", "avoid"):
        return 1

    latest_rule = None
    for rule in activity.frequency_history:
        if rule.effective_date <= local_date:
            latest_rule = rule

    covering_phase = None
    phase_override_target: int | None = None
    for phase in goal_phases:
        if phase.start_date <= local_date <= phase.end_date:
            for ov in phase.habit_overrides:
                if ov.activity_id == activity.activity_id and ov.daily_target is not None:
                    covering_phase = phase
                    phase_override_target = int(ov.daily_target)
                    break
            if covering_phase is not None:
                break

    if latest_rule is not None and covering_phase is not None and phase_override_target is not None:
        if latest_rule.effective_date >= covering_phase.start_date:
            return int(latest_rule.daily_target)
        return phase_override_target
    if latest_rule is not None:
        return int(latest_rule.daily_target)
    if phase_override_target is not None:
        return phase_override_target
    return int(activity.daily_target)


def compute_habit_day_summary(
    local_date: str,
    active_entries: Sequence[TimeEntry],
    activity: Activity | None,
    *,
    goal_phases: Sequence[GoalPhase] = (),
) -> HabitDaySummary | None:
    """Recomputes exact `HabitDaySummary` from all active non-undone entries on `local_date`.

    Returns `None` when zero active entries remain for that `(activity_id, local_date)`.
    """
    active = [
        e
        for e in active_entries
        if e.undone_at is None
        and e.local_date == local_date
        and (activity is None or e.activity_id == activity.activity_id)
    ]
    if not active:
        return None

    logged_minutes = sum(int(e.minutes) for e in active)
    logged_count = sum(
        (
            int(e.count_value)
            if e.count_value > 0
            else (1 if e.outcome == "done" else 0)
        )
        for e in active
    )
    has_done = any(e.outcome == "done" for e in active)
    has_minimum = any(e.outcome == "minimum" for e in active)
    has_kept = any(e.outcome == "kept" for e in active)
    has_slip = any(e.outcome == "slip" for e in active)

    if activity is not None:
        effective_target = resolve_effective_daily_target(
            activity,
            local_date,
            goal_phases=goal_phases,
        )
        if activity.kind == "duration":
            is_met = logged_minutes >= effective_target
        elif activity.kind == "count":
            is_met = logged_count >= effective_target
        elif activity.kind == "yes_no":
            is_met = any(
                e.outcome in ("done", "logged")
                or (e.outcome != "minimum" and (e.count_value >= 1 or e.minutes >= 1))
                for e in active
            )
        else:  # "avoid"
            is_met = has_kept and not has_slip
    else:
        is_met = (
            has_done
            or (has_kept and not has_slip)
            or (
                not has_minimum
                and not has_slip
                and (logged_minutes > 0 or logged_count > 0)
            )
        )

    return HabitDaySummary(
        local_date=local_date,
        logged_minutes=logged_minutes,
        logged_count=logged_count,
        has_done=has_done,
        has_minimum=has_minimum,
        has_kept=has_kept,
        has_slip=has_slip,
        is_met=is_met,
        entry_count=len(active),
    )


def validate_objective_plan_batch(
    user_id: str,
    goal: Goal,
    metrics: Sequence[Metric],
    activities: Sequence[Activity],
    tasks: Sequence[Task],
) -> tuple[Goal, list[Metric], list[Activity], list[Task]]:
    """Pre-validates ownership, nested DoS caps, goal linkage, and unique IDs before atomic write."""
    verify_owner(user_id, goal.user_id)
    if len(goal.phases) > USER_PLAN_MAX_PHASES:
        raise ValueError(f"Objective plan cannot exceed {USER_PLAN_MAX_PHASES} phases.")
    metrics_list = list(metrics)
    activities_list = list(activities)
    tasks_list = list(tasks)

    if len(metrics_list) > USER_PLAN_MAX_METRICS:
        raise ValueError(f"Objective plan cannot exceed {USER_PLAN_MAX_METRICS} metrics.")
    if len(activities_list) > USER_PLAN_MAX_HABITS:
        raise ValueError(f"Objective plan cannot exceed {USER_PLAN_MAX_HABITS} habits.")
    if len(tasks_list) > USER_PLAN_MAX_TASKS:
        raise ValueError(f"Objective plan cannot exceed {USER_PLAN_MAX_TASKS} tasks.")

    total_writes = 1 + len(metrics_list) + len(activities_list) + len(tasks_list)
    if total_writes > MAX_OBJECTIVE_PLAN_WRITES:
        raise ValueError(
            f"Objective plan exceeds atomic batch cap of {MAX_OBJECTIVE_PLAN_WRITES} writes."
        )

    seen_metrics: set[str] = set()
    for met in metrics_list:
        verify_owner(user_id, met.user_id)
        if met.goal_id != goal.goal_id:
            raise ValueError(
                f"Metric '{met.metric_id}' goal_id '{met.goal_id}' does not match '{goal.goal_id}'."
            )
        if met.metric_id in seen_metrics:
            raise ValueError(f"Duplicate metric_id '{met.metric_id}' in objective plan batch.")
        seen_metrics.add(met.metric_id)

    seen_activities: set[str] = set()
    for act in activities_list:
        verify_owner(user_id, act.user_id)
        if act.goal_id is not None and act.goal_id != goal.goal_id:
            raise ValueError(
                f"Activity '{act.activity_id}' goal_id '{act.goal_id}' does not match '{goal.goal_id}'."
            )
        if act.activity_id in seen_activities:
            raise ValueError(
                f"Duplicate activity_id '{act.activity_id}' in objective plan batch."
            )
        seen_activities.add(act.activity_id)

    seen_tasks: set[str] = set()
    for tsk in tasks_list:
        verify_owner(user_id, tsk.user_id)
        if tsk.goal_id is not None and tsk.goal_id != goal.goal_id:
            raise ValueError(
                f"Task '{tsk.task_id}' goal_id '{tsk.goal_id}' does not match '{goal.goal_id}'."
            )
        if tsk.task_id in seen_tasks:
            raise ValueError(f"Duplicate task_id '{tsk.task_id}' in objective plan batch.")
        seen_tasks.add(tsk.task_id)

    return goal, metrics_list, activities_list, tasks_list


def validate_checkpoint_batch(
    user_id: str,
    checkpoint: Checkpoint,
    *,
    updated_goal: Goal | None = None,
    updated_metrics: Sequence[Metric] = (),
    new_measurements: Sequence[Measurement] = (),
    updated_activities: Sequence[Activity] = (),
    new_tasks: Sequence[Task] = (),
    score_event: ScoreEvent | None = None,
) -> tuple[
    Goal | None,
    list[Metric],
    list[Measurement],
    list[Activity],
    list[Task],
    ScoreEvent | None,
]:
    """Pre-validates ownership, deduplicates mutable paths, and enforces `<= 25` batch cap."""
    verify_owner(user_id, checkpoint.user_id)
    if updated_goal is not None:
        verify_owner(user_id, updated_goal.user_id)
        if updated_goal.goal_id != checkpoint.goal_id:
            raise ValueError(
                f"updated_goal '{updated_goal.goal_id}' does not match checkpoint goal_id '{checkpoint.goal_id}'."
            )

    dedup_metrics_map: dict[str, Metric] = {}
    for met in updated_metrics:
        verify_owner(user_id, met.user_id)
        dedup_metrics_map[met.metric_id] = met
    dedup_metrics = list(dedup_metrics_map.values())

    measurements_list: list[Measurement] = []
    seen_measurements: set[str] = set()
    for ms in new_measurements:
        verify_owner(user_id, ms.user_id)
        if ms.measurement_id in seen_measurements:
            raise ValueError(
                f"Duplicate measurement_id '{ms.measurement_id}' in checkpoint batch."
            )
        seen_measurements.add(ms.measurement_id)
        measurements_list.append(ms)

    dedup_activities_map: dict[str, Activity] = {}
    for act in updated_activities:
        verify_owner(user_id, act.user_id)
        dedup_activities_map[act.activity_id] = act
    dedup_activities = list(dedup_activities_map.values())

    tasks_list: list[Task] = []
    seen_tasks: set[str] = set()
    for tsk in new_tasks:
        verify_owner(user_id, tsk.user_id)
        if tsk.task_id in seen_tasks:
            raise ValueError(f"Duplicate task_id '{tsk.task_id}' in checkpoint batch.")
        seen_tasks.add(tsk.task_id)
        tasks_list.append(tsk)

    if score_event is not None:
        verify_owner(user_id, score_event.user_id)

    total_writes = (
        1
        + (1 if updated_goal is not None else 0)
        + len(dedup_metrics)
        + len(measurements_list)
        + len(dedup_activities)
        + len(tasks_list)
        + (1 if score_event is not None else 0)
    )
    if total_writes > MAX_CHECKPOINT_WRITES:
        raise ValueError(
            f"Checkpoint commit exceeds atomic batch cap of {MAX_CHECKPOINT_WRITES} writes (got {total_writes})."
        )

    return (
        updated_goal,
        dedup_metrics,
        measurements_list,
        dedup_activities,
        tasks_list,
        score_event,
    )


def build_default_categories(user_id: str) -> list[Category]:
    """Constructs the 4 default Life Area categories for first login."""
    categories: list[Category] = []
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
    return categories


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

    # ── 4. Categories ─────────────────────────────────────────────────────────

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
        goal_id: str | None = None,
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
        category_id: str | None = None,
        goal_id: str | None = None,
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

    # ── 9b. HabitMonthRollups, Checkpoints, Atomic Plan Commits & AI Quota ────

    @abstractmethod
    def upsert_habit_month_rollup(
        self, rollup: HabitMonthRollup
    ) -> HabitMonthRollup:
        """Persists a `HabitMonthRollup` (or deletes it if `rollup.days` is empty)."""
        raise NotImplementedError

    @abstractmethod
    def get_habit_month_rollup(
        self, user_id: str, activity_id: str, year_month: str
    ) -> HabitMonthRollup | None:
        raise NotImplementedError

    @abstractmethod
    def list_habit_month_rollups(
        self,
        user_id: str,
        start_ym: str | None = None,
        end_ym: str | None = None,
        activity_id: str | None = None,
    ) -> list[HabitMonthRollup]:
        """Returns non-empty monthly habit rollups ordered by `(year_month, activity_id)` ASC."""
        raise NotImplementedError

    @abstractmethod
    def list_checkpoints(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Checkpoint]:
        """Returns checkpoints ordered by `(local_date, created_at, checkpoint_id)` DESC."""
        raise NotImplementedError

    @abstractmethod
    def get_checkpoint(
        self, user_id: str, checkpoint_id: str
    ) -> Checkpoint | None:
        raise NotImplementedError

    @abstractmethod
    def get_checkpoint_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> Checkpoint | None:
        raise NotImplementedError

    @abstractmethod
    def commit_objective_plan(
        self,
        user_id: str,
        goal: Goal,
        metrics: Sequence[Metric],
        activities: Sequence[Activity],
        tasks: Sequence[Task],
    ) -> tuple[Goal, list[Metric], list[Activity], list[Task]]:
        """Atomically writes a Goal + Metrics + Activities + Tasks bundle (`<= 33` writes)."""
        raise NotImplementedError

    @abstractmethod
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
        """Atomically persists a Checkpoint and all side effects, deduplicated by `idempotency_key`.

        Returns `(stored_checkpoint, deduplicated)` where `deduplicated=True` on replay
        (zero writes applied) and `deduplicated=False` on initial atomic commit.
        """
        raise NotImplementedError

    @abstractmethod
    def increment_ai_draft_usage(
        self,
        user_id: str,
        local_date: str,
        limit: int,
        updated_at: str,
    ) -> tuple[AiDraftUsage, bool]:
        """Atomically checks and increments per-user daily AI draft usage.

        Returns `(usage, allowed)` where `allowed=False` if `current >= limit` (no increment).
        """
        raise NotImplementedError

    # ── 10. Lifecycle Operations (Defaults, Export, Account Deletion) ─────────

    @abstractmethod
    def initialize_user_defaults(self, user_id: str) -> list[Category]:
        """Idempotently seeds the 4 default Life Area categories."""
        raise NotImplementedError

    def export_user_data(self, user_id: str) -> dict[str, Any] | None:
        """Exports the complete tenant JSON bundle with masked email (`None` if user missing)."""
        user = self.get_user(user_id)
        if user is None:
            return None
        public_user = user.to_public()
        return {
            "user": public_user.model_dump(),
            "categories": [
                c.model_dump()
                for c in self.list_categories(user_id, include_archived=True)
            ],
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
            "habit_month_rollups": [
                r.model_dump() for r in self.list_habit_month_rollups(user_id)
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
            "checkpoints": [
                chk.model_dump() for chk in self.list_checkpoints(user_id)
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
