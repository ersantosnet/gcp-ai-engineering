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
"""Tenant-subcollection Cloud Firestore implementation of `StrideRepository`."""

from __future__ import annotations

import threading
from collections.abc import Sequence
from typing import Any

from stride.clock import parse_iso_date
from stride.models import (
    ID_RE,
    ISO_DATE_RE,
    YEAR_MONTH_RE,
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
    sha256_key,
    validate_checkpoint_batch,
    validate_objective_plan_batch,
    verify_owner,
)

try:
    from google.cloud.firestore_v1.base_query import FieldFilter as _FieldFilter
except ImportError:  # pragma: no cover
    _FieldFilter = None

_USER_SUBCOLLECTIONS: tuple[str, ...] = (
    "categories",
    "meta",
    "activities",
    "tasks",
    "time_entries",
    "idempotency_keys",
    "daily_rollups",
    "habit_month_rollups",
    "weekly_reviews",
    "score_events",
    "goals",
    "metrics",
    "measurements",
    "checkpoints",
    "checkpoint_idempotency_keys",
    "ai_draft_usage",
    "push_subscriptions",
    "memberships",
)


def _where_eq(col: Any, field_name: str, value: Any) -> Any:
    if _FieldFilter is not None:
        return col.where(filter=_FieldFilter(field_name, "==", value))
    return col.where(field_name, "==", value)


def _is_safe_doc_id(val: Any) -> bool:
    """Returns True iff `val` is an exact, unpadded, Firestore-safe document ID."""
    if not isinstance(val, str):
        return False
    if (
        not val
        or val in (".", "..")
        or ".." in val
        or (val.startswith("__") and val.endswith("__") and len(val) >= 4)
    ):
        return False
    return ID_RE.fullmatch(val) is not None


def _is_exact_iso_date(val: Any) -> bool:
    """Returns True iff `val` is an exact, unpadded `YYYY-MM-DD` calendar date."""
    if not isinstance(val, str) or ISO_DATE_RE.fullmatch(val) is None:
        return False
    try:
        parse_iso_date(val)
        return True
    except ValueError:
        return False


def _is_exact_year_month(val: Any) -> bool:
    """Returns True iff `val` is an exact, unpadded `YYYY-MM` year-month string."""
    return isinstance(val, str) and YEAR_MONTH_RE.fullmatch(val) is not None


class FirestoreRepository(StrideRepository):
    """Composite-index-free Cloud Firestore repository matching `SQLiteRepository` 1:1."""

    def __init__(
        self,
        firestore_client: Any = None,
        collection_prefix: str = "stride_prod",
        project: str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        cleaned_prefix = (collection_prefix or "stride").strip().rstrip("_") or "stride"
        self._prefix = cleaned_prefix
        if firestore_client is not None:
            self._db = firestore_client
        else:
            from google.cloud import firestore  # lazy import for offline unit safety

            self._db = firestore.Client(project=project or None)

    @property
    def backend_name(self) -> str:
        return "firestore"

    def _col(self, suffix: str) -> Any:
        return self._db.collection(f"{self._prefix}_{suffix}")

    def _user_doc(self, user_id: str) -> Any:
        return self._col("users").document(user_id)

    def _user_subcol(self, user_id: str, subcollection: str) -> Any:
        return self._user_doc(user_id).collection(subcollection)

    def _delete_refs_in_batches(self, refs: list[Any]) -> None:
        unique_refs = list({ref.path: ref for ref in refs}.values())
        for i in range(0, len(unique_refs), 400):
            batch = self._db.batch()
            for ref in unique_refs[i : i + 400]:
                batch.delete(ref)
            batch.commit()

    # ── 1. Users ──────────────────────────────────────────────────────────────

    def count_users(self) -> int:
        with self._lock:
            return len(list(self._col("users").stream()))

    def upsert_user(self, user: User) -> User:
        email_norm = normalize_email_key(user.email)
        sub = (user.google_sub or "").strip() or None
        clean_user = user.model_copy(update={"email": email_norm, "google_sub": sub})
        email_hash = sha256_key(email_norm)

        with self._lock:
            email_idx_ref = self._col("users_by_email").document(email_hash)
            email_idx_snap = email_idx_ref.get()
            if email_idx_snap.exists:
                idx_data = email_idx_snap.to_dict() or {}
                if idx_data.get("user_id") != clean_user.user_id:
                    raise ValueError("Email already bound to another user.")

            sub_idx_ref = None
            if sub is not None:
                sub_idx_ref = self._col("users_by_sub").document(sha256_key(sub))
                sub_idx_snap = sub_idx_ref.get()
                if sub_idx_snap.exists:
                    idx_data = sub_idx_snap.to_dict() or {}
                    if idx_data.get("user_id") != clean_user.user_id:
                        raise ValueError("Google subject already bound to another user.")

            user_ref = self._user_doc(clean_user.user_id)
            existing_snap = user_ref.get()
            batch = self._db.batch()

            if existing_snap.exists:
                old_data = existing_snap.to_dict() or {}
                old_email = normalize_email_key(str(old_data.get("email", "")))
                if old_email and old_email != email_norm:
                    batch.delete(self._col("users_by_email").document(sha256_key(old_email)))
                old_sub = (str(old_data.get("google_sub") or "")).strip() or None
                if old_sub and old_sub != sub:
                    batch.delete(self._col("users_by_sub").document(sha256_key(old_sub)))

            batch.set(user_ref, clean_user.model_dump())
            batch.set(
                email_idx_ref,
                {"user_id": clean_user.user_id, "email_normalized": email_norm},
            )
            if sub_idx_ref is not None:
                batch.set(
                    sub_idx_ref,
                    {"user_id": clean_user.user_id, "google_sub": sub},
                )
            batch.commit()
        return clean_user

    def get_user(self, user_id: str) -> User | None:
        if not _is_safe_doc_id(user_id):
            return None
        with self._lock:
            snap = self._user_doc(user_id).get()
            if not snap.exists:
                return None
            return User.model_validate(snap.to_dict())

    def get_user_by_email(self, email: str) -> User | None:
        if not isinstance(email, str) or not email.strip():
            return None
        email_norm = normalize_email_key(email)
        with self._lock:
            idx_snap = self._col("users_by_email").document(sha256_key(email_norm)).get()
            if not idx_snap.exists:
                return None
            uid = (idx_snap.to_dict() or {}).get("user_id")
            return self.get_user(str(uid)) if uid else None

    def get_user_by_google_sub(self, google_sub: str) -> User | None:
        if not isinstance(google_sub, str):
            return None
        sub = google_sub.strip()
        if not sub:
            return None
        with self._lock:
            idx_snap = self._col("users_by_sub").document(sha256_key(sub)).get()
            if not idx_snap.exists:
                return None
            uid = (idx_snap.to_dict() or {}).get("user_id")
            return self.get_user(str(uid)) if uid else None

    def list_users(self) -> list[User]:
        with self._lock:
            users = [
                User.model_validate(s.to_dict())
                for s in self._col("users").stream()
                if s.exists
            ]
            users.sort(key=lambda u: u.user_id)
            return users

    # ── 2. Persisted SHA-256 Sessions & OAuth Pending States ──────────────────

    def upsert_session(self, session: SessionRecord) -> SessionRecord:
        with self._lock:
            self._col("sessions").document(session.session_hash).set(session.model_dump())
        return session

    def get_session(self, session_hash: str) -> SessionRecord | None:
        if not _is_safe_doc_id(session_hash):
            return None
        with self._lock:
            snap = self._col("sessions").document(session_hash).get()
            if not snap.exists:
                return None
            return SessionRecord.model_validate(snap.to_dict())

    def touch_session(
        self, session_hash: str, expires_at: float
    ) -> SessionRecord | None:
        if not _is_safe_doc_id(session_hash):
            return None
        with self._lock:
            ref = self._col("sessions").document(session_hash)
            snap = ref.get()
            if not snap.exists:
                return None
            current = SessionRecord.model_validate(snap.to_dict())
            updated = current.model_copy(update={"expires_at": float(expires_at)})
            ref.set(updated.model_dump())
            return updated

    def delete_session(self, session_hash: str) -> bool:
        if not _is_safe_doc_id(session_hash):
            return False
        with self._lock:
            ref = self._col("sessions").document(session_hash)
            snap = ref.get()
            if not snap.exists:
                return False
            ref.delete()
            return True

    def delete_user_sessions(self, user_id: str) -> int:
        if not _is_safe_doc_id(user_id):
            return 0
        with self._lock:
            snaps = list(_where_eq(self._col("sessions"), "user_id", user_id).stream())
            if not snaps:
                return 0
            self._delete_refs_in_batches([s.reference for s in snaps])
            return len(snaps)

    def save_oauth_state(self, pending: OAuthPendingState) -> OAuthPendingState:
        with self._lock:
            self._col("oauth_states").document(sha256_key(pending.state)).set(
                pending.model_dump()
            )
        return pending

    def get_oauth_state(self, state: str) -> OAuthPendingState | None:
        if not isinstance(state, str) or not state:
            return None
        with self._lock:
            snap = self._col("oauth_states").document(sha256_key(state)).get()
            if not snap.exists:
                return None
            parsed = OAuthPendingState.model_validate(snap.to_dict())
            return parsed if parsed.state == state else None

    def consume_oauth_state(self, state: str) -> OAuthPendingState | None:
        if not isinstance(state, str) or not state:
            return None
        with self._lock:
            ref = self._col("oauth_states").document(sha256_key(state))
            snap = ref.get()
            if not snap.exists:
                return None
            parsed = OAuthPendingState.model_validate(snap.to_dict())
            if parsed.state != state:
                return None
            ref.delete()
            return parsed

    # ── 3. Households, Memberships & Invitations ──────────────────────────────

    def upsert_household(self, household: Household) -> Household:
        with self._lock:
            self._col("households").document(household.household_id).set(
                household.model_dump()
            )
        return household

    def get_household(self, household_id: str) -> Household | None:
        if not _is_safe_doc_id(household_id):
            return None
        with self._lock:
            snap = self._col("households").document(household_id).get()
            if not snap.exists:
                return None
            return Household.model_validate(snap.to_dict())

    def upsert_membership(self, membership: Membership) -> Membership:
        with self._lock:
            batch = self._db.batch()
            payload = membership.model_dump()
            h_ref = (
                self._col("households")
                .document(membership.household_id)
                .collection("members")
                .document(membership.user_id)
            )
            u_ref = self._user_subcol(membership.user_id, "memberships").document(
                membership.household_id
            )
            batch.set(h_ref, payload)
            batch.set(u_ref, payload)
            batch.commit()
        return membership

    def get_membership(self, household_id: str, user_id: str) -> Membership | None:
        if not (_is_safe_doc_id(household_id) and _is_safe_doc_id(user_id)):
            return None
        with self._lock:
            snap = (
                self._col("households")
                .document(household_id)
                .collection("members")
                .document(user_id)
                .get()
            )
            if not snap.exists:
                return None
            return Membership.model_validate(snap.to_dict())

    def list_household_memberships(self, household_id: str) -> list[Membership]:
        if not _is_safe_doc_id(household_id):
            return []
        with self._lock:
            snaps = list(
                self._col("households")
                .document(household_id)
                .collection("members")
                .stream()
            )
            items = [Membership.model_validate(s.to_dict()) for s in snaps if s.exists]
            items.sort(key=lambda m: (m.joined_at, m.user_id))
            return items

    def list_user_memberships(self, user_id: str) -> list[Membership]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "memberships").stream())
            items = [Membership.model_validate(s.to_dict()) for s in snaps if s.exists]
            items.sort(key=lambda m: (m.joined_at, m.household_id))
            return items

    def delete_membership(self, household_id: str, user_id: str) -> bool:
        if not (_is_safe_doc_id(household_id) and _is_safe_doc_id(user_id)):
            return False
        with self._lock:
            h_ref = (
                self._col("households")
                .document(household_id)
                .collection("members")
                .document(user_id)
            )
            u_ref = self._user_subcol(user_id, "memberships").document(household_id)
            snap = h_ref.get()
            if not snap.exists:
                return False
            batch = self._db.batch()
            batch.delete(h_ref)
            batch.delete(u_ref)
            batch.commit()
            return True

    def upsert_invitation(
        self, invitation: HouseholdInvitation
    ) -> HouseholdInvitation:
        email_norm = normalize_email_key(invitation.invited_email_normalized)
        clean_inv = invitation.model_copy(update={"invited_email_normalized": email_norm})
        with self._lock:
            self._col("invitations").document(clean_inv.invite_id).set(
                clean_inv.model_dump()
            )
        return clean_inv

    def get_invitation(self, invite_id: str) -> HouseholdInvitation | None:
        if not _is_safe_doc_id(invite_id):
            return None
        with self._lock:
            snap = self._col("invitations").document(invite_id).get()
            if not snap.exists:
                return None
            return HouseholdInvitation.model_validate(snap.to_dict())

    def list_household_invitations(
        self, household_id: str, status: str | None = None
    ) -> list[HouseholdInvitation]:
        if not _is_safe_doc_id(household_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(self._col("invitations"), "household_id", household_id).stream()
            )
            items = [
                HouseholdInvitation.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if status is not None:
                items = [inv for inv in items if inv.status == status]
            items.sort(key=lambda inv: (inv.created_at, inv.invite_id))
            return items

    def list_invitations_by_email(
        self, email: str, status: str | None = "pending"
    ) -> list[HouseholdInvitation]:
        if not isinstance(email, str) or not email.strip():
            return []
        email_norm = normalize_email_key(email)
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("invitations"),
                    "invited_email_normalized",
                    email_norm,
                ).stream()
            )
            items = [
                HouseholdInvitation.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if status is not None:
                items = [inv for inv in items if inv.status == status]
            items.sort(key=lambda inv: (inv.created_at, inv.invite_id))
            return items

    # ── 4. Categories ─────────────────────────────────────────────────────────

    def upsert_category(self, user_id: str, category: Category) -> Category:
        verify_owner(user_id, category.user_id)
        with self._lock:
            self._user_subcol(user_id, "categories").document(category.category_id).set(
                category.model_dump()
            )
        return category

    def get_category(self, user_id: str, category_id: str) -> Category | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(category_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "categories").document(category_id).get()
            if not snap.exists:
                return None
            return Category.model_validate(snap.to_dict())

    def list_categories(
        self, user_id: str, include_archived: bool = False
    ) -> list[Category]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "categories").stream())
            items = [Category.model_validate(s.to_dict()) for s in snaps if s.exists]
            if not include_archived:
                items = [c for c in items if not c.archived]
            items.sort(key=lambda c: (c.sort_order, c.category_id))
            return items

    # ── 5. Activities, Tasks & Postponements ──────────────────────────────────

    def upsert_activity(self, user_id: str, activity: Activity) -> Activity:
        verify_owner(user_id, activity.user_id)
        with self._lock:
            self._user_subcol(user_id, "activities").document(activity.activity_id).set(
                activity.model_dump()
            )
        return activity

    def get_activity(self, user_id: str, activity_id: str) -> Activity | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(activity_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "activities").document(activity_id).get()
            if not snap.exists:
                return None
            return Activity.model_validate(snap.to_dict())

    def list_activities(
        self,
        user_id: str,
        include_archived: bool = False,
        category_id: str | None = None,
        goal_id: str | None = None,
    ) -> list[Activity]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "activities").stream())
            items = [Activity.model_validate(s.to_dict()) for s in snaps if s.exists]
            if not include_archived:
                items = [a for a in items if not a.archived]
            if category_id is not None:
                items = [a for a in items if a.category_id == category_id]
            if goal_id is not None:
                items = [a for a in items if a.goal_id == goal_id]
            items.sort(key=lambda a: (a.created_local_date, a.activity_id))
            return items

    def upsert_task(self, user_id: str, task: Task) -> Task:
        verify_owner(user_id, task.user_id)
        with self._lock:
            self._user_subcol(user_id, "tasks").document(task.task_id).set(
                task.model_dump()
            )
        return task

    def get_task(self, user_id: str, task_id: str) -> Task | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(task_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "tasks").document(task_id).get()
            if not snap.exists:
                return None
            return Task.model_validate(snap.to_dict())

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
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "tasks").stream())
            items = [Task.model_validate(s.to_dict()) for s in snaps if s.exists]
            if status is not None:
                items = [t for t in items if t.status == status]
            if planned_date is not None:
                items = [t for t in items if t.planned_date == planned_date]
            if start_date is not None:
                items = [
                    t
                    for t in items
                    if t.planned_date is not None and t.planned_date >= start_date
                ]
            if end_date is not None:
                items = [
                    t
                    for t in items
                    if t.planned_date is not None and t.planned_date <= end_date
                ]
            if category_id is not None:
                items = [t for t in items if t.category_id == category_id]
            if goal_id is not None:
                items = [t for t in items if t.goal_id == goal_id]
            items.sort(
                key=lambda t: (
                    t.planned_date or "9999-99-99",
                    t.due_date or "9999-99-99",
                    t.task_id,
                )
            )
            return items

    # ── 6. Append-Only TimeEntry, Soft Undo & Transactional Rollups ───────────

    @staticmethod
    def _rollup_doc_id(local_date: str, category_id: str) -> str:
        return f"{local_date}__{category_id}"

    @staticmethod
    def _habit_month_rollup_doc_id(activity_id: str, year_month: str) -> str:
        return f"{activity_id}__{year_month}"

    def _stage_habit_month_rollup_in_batch(
        self,
        batch: Any,
        user_id: str,
        activity_id: str,
        local_date: str,
        updated_at: str,
        *,
        added_entry: TimeEntry | None = None,
        excluded_entry_id: str | None = None,
    ) -> None:
        """Stages an atomic `HabitMonthRollup` update/delete into an open Firestore `WriteBatch`."""
        activity = self.get_activity(user_id, activity_id)
        goal_phases = ()
        if activity is not None and activity.goal_id is not None:
            goal = self.get_goal(user_id, activity.goal_id)
            if goal is not None:
                goal_phases = tuple(goal.phases)

        active_entries = [
            e
            for e in self.list_time_entries(
                user_id,
                start_date=local_date,
                end_date=local_date,
                activity_id=activity_id,
                include_undone=False,
            )
            if excluded_entry_id is None or e.entry_id != excluded_entry_id
        ]
        if added_entry is not None and added_entry.undone_at is None:
            active_entries.append(added_entry)
            active_entries.sort(key=lambda e: (e.created_at, e.entry_id))

        summary = compute_habit_day_summary(
            local_date,
            active_entries,
            activity,
            goal_phases=goal_phases,
        )

        year_month = local_date[:7]
        doc_id = self._habit_month_rollup_doc_id(activity_id, year_month)
        hmr_ref = self._user_subcol(user_id, "habit_month_rollups").document(doc_id)
        hmr_snap = hmr_ref.get()
        days = (
            dict(HabitMonthRollup.model_validate(hmr_snap.to_dict()).days)
            if hmr_snap.exists
            else {}
        )

        if summary is None:
            days.pop(local_date, None)
            if not days:
                if hmr_snap.exists:
                    batch.delete(hmr_ref)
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
        batch.set(hmr_ref, rollup.model_dump())

    def record_time_entry(
        self, user_id: str, entry: TimeEntry
    ) -> tuple[TimeEntry, bool]:
        verify_owner(user_id, entry.user_id)
        idem_hash = sha256_key(entry.idempotency_key)
        with self._lock:
            idem_ref = self._user_subcol(user_id, "idempotency_keys").document(idem_hash)
            idem_snap = idem_ref.get()
            if idem_snap.exists:
                existing_eid = (idem_snap.to_dict() or {}).get("entry_id")
                if existing_eid:
                    existing_entry = self.get_time_entry(user_id, str(existing_eid))
                    if existing_entry is not None:
                        return existing_entry, False

            entry_ref = self._user_subcol(user_id, "time_entries").document(entry.entry_id)
            if entry_ref.get().exists:
                raise ValueError(f"Duplicate TimeEntry entry_id '{entry.entry_id}'.")

            batch = self._db.batch()
            batch.set(entry_ref, entry.model_dump())
            batch.set(
                idem_ref,
                {"entry_id": entry.entry_id, "idempotency_key": entry.idempotency_key},
            )

            if entry.undone_at is None:
                if entry.category_id is not None:
                    rollup_id = self._rollup_doc_id(entry.local_date, entry.category_id)
                    rollup_ref = self._user_subcol(user_id, "daily_rollups").document(rollup_id)
                    rollup_snap = rollup_ref.get()
                    if rollup_snap.exists:
                        prev = DailyRollup.model_validate(rollup_snap.to_dict())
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
                    batch.set(rollup_ref, rollup.model_dump())
                if entry.activity_id is not None:
                    self._stage_habit_month_rollup_in_batch(
                        batch,
                        user_id,
                        entry.activity_id,
                        entry.local_date,
                        entry.created_at,
                        added_entry=entry,
                    )

            batch.commit()
            return entry, True

    def get_time_entry(self, user_id: str, entry_id: str) -> TimeEntry | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(entry_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "time_entries").document(entry_id).get()
            if not snap.exists:
                return None
            return TimeEntry.model_validate(snap.to_dict())

    def get_time_entry_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> TimeEntry | None:
        if not _is_safe_doc_id(user_id) or not isinstance(idempotency_key, str):
            return None
        with self._lock:
            idem_snap = (
                self._user_subcol(user_id, "idempotency_keys")
                .document(sha256_key(idempotency_key))
                .get()
            )
            if not idem_snap.exists:
                return None
            eid = (idem_snap.to_dict() or {}).get("entry_id")
            return self.get_time_entry(user_id, str(eid)) if eid else None

    def mark_time_entry_undone(
        self, user_id: str, entry_id: str, undone_at: str
    ) -> tuple[TimeEntry, bool] | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(entry_id)):
            return None
        with self._lock:
            entry_ref = self._user_subcol(user_id, "time_entries").document(entry_id)
            snap = entry_ref.get()
            if not snap.exists:
                return None
            existing = TimeEntry.model_validate(snap.to_dict())
            if existing.undone_at is not None:
                return existing, False

            updated = existing.model_copy(update={"undone_at": undone_at})
            batch = self._db.batch()
            batch.set(entry_ref, updated.model_dump())

            if existing.category_id is not None:
                rollup_id = self._rollup_doc_id(existing.local_date, existing.category_id)
                rollup_ref = self._user_subcol(user_id, "daily_rollups").document(rollup_id)
                rollup_snap = rollup_ref.get()
                if rollup_snap.exists:
                    prev = DailyRollup.model_validate(rollup_snap.to_dict())
                    new_count = prev.entry_count - 1
                    new_minutes = max(0, prev.logged_minutes - int(existing.minutes))
                    if new_count <= 0:
                        batch.delete(rollup_ref)
                    else:
                        rollup = DailyRollup(
                            user_id=user_id,
                            local_date=existing.local_date,
                            category_id=existing.category_id,
                            logged_minutes=new_minutes,
                            entry_count=new_count,
                            updated_at=undone_at,
                        )
                        batch.set(rollup_ref, rollup.model_dump())

            if existing.activity_id is not None:
                self._stage_habit_month_rollup_in_batch(
                    batch,
                    user_id,
                    existing.activity_id,
                    existing.local_date,
                    undone_at,
                    excluded_entry_id=entry_id,
                )

            batch.commit()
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
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "time_entries").stream())
            items = [TimeEntry.model_validate(s.to_dict()) for s in snaps if s.exists]
            if not include_undone:
                items = [e for e in items if e.undone_at is None]
            if start_date is not None:
                items = [e for e in items if e.local_date >= start_date]
            if end_date is not None:
                items = [e for e in items if e.local_date <= end_date]
            if activity_id is not None:
                items = [e for e in items if e.activity_id == activity_id]
            if task_id is not None:
                items = [e for e in items if e.task_id == task_id]
            if category_id is not None:
                items = [e for e in items if e.category_id == category_id]
            items.sort(key=lambda e: (e.local_date, e.created_at, e.entry_id))
            return items

    def get_daily_rollup(
        self, user_id: str, local_date: str, category_id: str
    ) -> DailyRollup | None:
        if not (
            _is_safe_doc_id(user_id)
            and _is_exact_iso_date(local_date)
            and _is_safe_doc_id(category_id)
        ):
            return None
        with self._lock:
            rollup_id = self._rollup_doc_id(local_date, category_id)
            snap = self._user_subcol(user_id, "daily_rollups").document(rollup_id).get()
            if not snap.exists:
                return None
            return DailyRollup.model_validate(snap.to_dict())

    def list_daily_rollups(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: str | None = None,
    ) -> list[DailyRollup]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "daily_rollups").stream())
            items = [
                DailyRollup.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            items = [r for r in items if r.entry_count > 0]
            if start_date is not None:
                items = [r for r in items if r.local_date >= start_date]
            if end_date is not None:
                items = [r for r in items if r.local_date <= end_date]
            if category_id is not None:
                items = [r for r in items if r.category_id == category_id]
            items.sort(key=lambda r: (r.local_date, r.category_id))
            return items

    # ── 7. WeeklyReview & Append-Only ScoreEvent ──────────────────────────────

    def upsert_weekly_review(
        self, user_id: str, review: WeeklyReview
    ) -> WeeklyReview:
        verify_owner(user_id, review.user_id)
        with self._lock:
            self._user_subcol(user_id, "weekly_reviews").document(review.review_id).set(
                review.model_dump()
            )
        return review

    def get_weekly_review_by_week(
        self, user_id: str, week_start_date: str
    ) -> WeeklyReview | None:
        if not _is_safe_doc_id(user_id):
            return None
        with self._lock:
            snaps = list(self._user_subcol(user_id, "weekly_reviews").stream())
            matches = [
                WeeklyReview.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            matches = [w for w in matches if w.week_start_date == week_start_date]
            if not matches:
                return None
            matches.sort(key=lambda w: (w.created_at, w.review_id), reverse=True)
            return matches[0]

    def list_weekly_reviews(self, user_id: str) -> list[WeeklyReview]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "weekly_reviews").stream())
            items = [
                WeeklyReview.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            items.sort(
                key=lambda w: (w.week_start_date, w.created_at, w.review_id),
                reverse=True,
            )
            return items

    def append_score_event(self, user_id: str, event: ScoreEvent) -> ScoreEvent:
        verify_owner(user_id, event.user_id)
        with self._lock:
            ref = self._user_subcol(user_id, "score_events").document(event.event_id)
            if ref.get().exists:
                raise ValueError(f"Duplicate ScoreEvent event_id '{event.event_id}'.")
            ref.set(event.model_dump())
        return event

    def list_score_events(
        self,
        user_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        source_entry_id: str | None = None,
        source_task_id: str | None = None,
    ) -> list[ScoreEvent]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "score_events").stream())
            items = [ScoreEvent.model_validate(s.to_dict()) for s in snaps if s.exists]
            if start_date is not None:
                items = [s for s in items if s.local_date >= start_date]
            if end_date is not None:
                items = [s for s in items if s.local_date <= end_date]
            if source_entry_id is not None:
                items = [s for s in items if s.source_entry_id == source_entry_id]
            if source_task_id is not None:
                items = [s for s in items if s.source_task_id == source_task_id]
            items.sort(key=lambda s: (s.created_at, s.event_id))
            return items

    def sum_score_points(
        self, user_id: str, local_date: str | None = None
    ) -> int:
        events = self.list_score_events(
            user_id,
            start_date=local_date,
            end_date=local_date,
        )
        return sum(int(ev.points) for ev in events)

    # ── 8. Goals, Metrics & Measurements ──────────────────────────────────────

    def upsert_goal(self, user_id: str, goal: Goal) -> Goal:
        verify_owner(user_id, goal.user_id)
        with self._lock:
            self._user_subcol(user_id, "goals").document(goal.goal_id).set(
                goal.model_dump()
            )
        return goal

    def get_goal(self, user_id: str, goal_id: str) -> Goal | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(goal_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "goals").document(goal_id).get()
            if not snap.exists:
                return None
            return Goal.model_validate(snap.to_dict())

    def list_goals(
        self,
        user_id: str,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[Goal]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "goals").stream())
            items = [Goal.model_validate(s.to_dict()) for s in snaps if s.exists]
            if status is not None:
                items = [g for g in items if g.status == status]
            elif not include_archived:
                items = [g for g in items if g.status != "archived"]
            items.sort(key=lambda g: (g.target_date or "9999-99-99", g.goal_id))
            return items

    def upsert_metric(self, user_id: str, metric: Metric) -> Metric:
        verify_owner(user_id, metric.user_id)
        with self._lock:
            self._user_subcol(user_id, "metrics").document(metric.metric_id).set(
                metric.model_dump()
            )
        return metric

    def get_metric(self, user_id: str, metric_id: str) -> Metric | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(metric_id)):
            return None
        with self._lock:
            snap = self._user_subcol(user_id, "metrics").document(metric_id).get()
            if not snap.exists:
                return None
            return Metric.model_validate(snap.to_dict())

    def list_metrics(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Metric]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "metrics").stream())
            items = [Metric.model_validate(s.to_dict()) for s in snaps if s.exists]
            if goal_id is not None:
                items = [m for m in items if m.goal_id == goal_id]
            items.sort(key=lambda m: (m.goal_id, m.metric_id))
            return items

    def add_measurement(
        self, user_id: str, measurement: Measurement
    ) -> Measurement:
        verify_owner(user_id, measurement.user_id)
        with self._lock:
            ref = self._user_subcol(user_id, "measurements").document(
                measurement.measurement_id
            )
            if ref.get().exists:
                raise ValueError(
                    f"Duplicate Measurement measurement_id '{measurement.measurement_id}'."
                )
            ref.set(measurement.model_dump())
        return measurement

    def list_measurements(
        self,
        user_id: str,
        metric_id: str | None = None,
        goal_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[Measurement]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "measurements").stream())
            items = [
                Measurement.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if metric_id is not None:
                items = [ms for ms in items if ms.metric_id == metric_id]
            if goal_id is not None:
                items = [ms for ms in items if ms.goal_id == goal_id]
            if start_date is not None:
                items = [ms for ms in items if ms.local_date >= start_date]
            if end_date is not None:
                items = [ms for ms in items if ms.local_date <= end_date]
            items.sort(key=lambda ms: (ms.local_date, ms.created_at, ms.measurement_id))
            return items

    # ── 9. Household TaskRequests & PushSubscriptions ─────────────────────────

    def upsert_task_request(self, task_request: TaskRequest) -> TaskRequest:
        with self._lock:
            self._col("task_requests").document(task_request.request_id).set(
                task_request.model_dump()
            )
        return task_request

    def get_task_request(self, request_id: str) -> TaskRequest | None:
        if not _is_safe_doc_id(request_id):
            return None
        with self._lock:
            snap = self._col("task_requests").document(request_id).get()
            if not snap.exists:
                return None
            return TaskRequest.model_validate(snap.to_dict())

    def list_task_requests_for_recipient(
        self, recipient_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        if not _is_safe_doc_id(recipient_user_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("task_requests"),
                    "recipient_user_id",
                    recipient_user_id,
                ).stream()
            )
            items = [
                TaskRequest.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if status is not None:
                items = [r for r in items if r.status == status]
            items.sort(key=lambda r: (r.created_at, r.request_id))
            return items

    def list_task_requests_for_sender(
        self, sender_user_id: str, status: str | None = None
    ) -> list[TaskRequest]:
        if not _is_safe_doc_id(sender_user_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("task_requests"),
                    "sender_user_id",
                    sender_user_id,
                ).stream()
            )
            items = [
                TaskRequest.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if status is not None:
                items = [r for r in items if r.status == status]
            items.sort(key=lambda r: (r.created_at, r.request_id))
            return items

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
        with self._lock:
            ref = self._col("household_cheers").document(det_id)
            snap = ref.get()
            if snap.exists:
                return HouseholdCheer.model_validate(snap.to_dict()), False
            ref.set(clean_cheer.model_dump())
            return clean_cheer, True

    def list_household_cheers(
        self,
        household_id: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        if not _is_safe_doc_id(household_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("household_cheers"),
                    "household_id",
                    household_id,
                ).stream()
            )
            items = [
                HouseholdCheer.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if start_date is not None:
                items = [c for c in items if c.local_date >= start_date]
            if end_date is not None:
                items = [c for c in items if c.local_date <= end_date]
            items.sort(key=lambda c: (-float(c.created_at), c.cheer_id))
            return items

    def list_household_cheers_for_sender(
        self, sender_user_id: str
    ) -> list[HouseholdCheer]:
        if not _is_safe_doc_id(sender_user_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("household_cheers"),
                    "sender_user_id",
                    sender_user_id,
                ).stream()
            )
            items = [
                HouseholdCheer.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            items.sort(key=lambda c: (float(c.created_at), c.cheer_id))
            return items

    def list_household_cheers_for_recipient(
        self,
        recipient_user_id: str,
        *,
        household_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[HouseholdCheer]:
        if not _is_safe_doc_id(recipient_user_id):
            return []
        if household_id is not None and not _is_safe_doc_id(household_id):
            return []
        with self._lock:
            snaps = list(
                _where_eq(
                    self._col("household_cheers"),
                    "recipient_user_id",
                    recipient_user_id,
                ).stream()
            )
            items = [
                HouseholdCheer.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            if household_id is not None:
                items = [c for c in items if c.household_id == household_id]
            if start_date is not None:
                items = [c for c in items if c.local_date >= start_date]
            if end_date is not None:
                items = [c for c in items if c.local_date <= end_date]
            items.sort(key=lambda c: (float(c.created_at), c.cheer_id))
            return items

    def upsert_push_subscription(
        self, user_id: str, subscription: PushSubscription
    ) -> PushSubscription:
        verify_owner(user_id, subscription.user_id)
        with self._lock:
            subcol = self._user_subcol(user_id, "push_subscriptions")
            existing_snaps = list(_where_eq(subcol, "endpoint", subscription.endpoint).stream())
            batch = self._db.batch()
            for s in existing_snaps:
                if s.id != subscription.subscription_id:
                    batch.delete(s.reference)
            batch.set(subcol.document(subscription.subscription_id), subscription.model_dump())
            batch.commit()
        return subscription

    def list_push_subscriptions(self, user_id: str) -> list[PushSubscription]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "push_subscriptions").stream())
            items = [
                PushSubscription.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            items.sort(key=lambda p: (p.created_at, p.subscription_id))
            return items

    def delete_push_subscription(
        self, user_id: str, subscription_id: str
    ) -> bool:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(subscription_id)):
            return False
        with self._lock:
            ref = self._user_subcol(user_id, "push_subscriptions").document(
                subscription_id
            )
            if not ref.get().exists:
                return False
            ref.delete()
            return True

    # ── 9b. HabitMonthRollups, Checkpoints, Atomic Plan Commits & AI Quota ────

    def upsert_habit_month_rollup(
        self, rollup: HabitMonthRollup
    ) -> HabitMonthRollup:
        doc_id = self._habit_month_rollup_doc_id(rollup.activity_id, rollup.year_month)
        with self._lock:
            ref = self._user_subcol(rollup.user_id, "habit_month_rollups").document(doc_id)
            if not rollup.days:
                if ref.get().exists:
                    ref.delete()
            else:
                ref.set(rollup.model_dump())
        return rollup

    def get_habit_month_rollup(
        self, user_id: str, activity_id: str, year_month: str
    ) -> HabitMonthRollup | None:
        if not (
            _is_safe_doc_id(user_id)
            and _is_safe_doc_id(activity_id)
            and _is_exact_year_month(year_month)
        ):
            return None
        with self._lock:
            doc_id = self._habit_month_rollup_doc_id(activity_id, year_month)
            snap = (
                self._user_subcol(user_id, "habit_month_rollups")
                .document(doc_id)
                .get()
            )
            if not snap.exists:
                return None
            return HabitMonthRollup.model_validate(snap.to_dict())

    def list_habit_month_rollups(
        self,
        user_id: str,
        start_ym: str | None = None,
        end_ym: str | None = None,
        activity_id: str | None = None,
    ) -> list[HabitMonthRollup]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "habit_month_rollups").stream())
            items = [
                HabitMonthRollup.model_validate(s.to_dict())
                for s in snaps
                if s.exists
            ]
            items = [r for r in items if r.days]
            if start_ym is not None:
                items = [r for r in items if r.year_month >= start_ym]
            if end_ym is not None:
                items = [r for r in items if r.year_month <= end_ym]
            if activity_id is not None:
                items = [r for r in items if r.activity_id == activity_id]
            items.sort(key=lambda r: (r.year_month, r.activity_id))
            return items

    def list_checkpoints(
        self, user_id: str, goal_id: str | None = None
    ) -> list[Checkpoint]:
        if not _is_safe_doc_id(user_id):
            return []
        with self._lock:
            snaps = list(self._user_subcol(user_id, "checkpoints").stream())
            items = [Checkpoint.model_validate(s.to_dict()) for s in snaps if s.exists]
            if goal_id is not None:
                items = [c for c in items if c.goal_id == goal_id]
            items.sort(
                key=lambda c: (c.local_date, c.created_at, c.checkpoint_id),
                reverse=True,
            )
            return items

    def get_checkpoint(
        self, user_id: str, checkpoint_id: str
    ) -> Checkpoint | None:
        if not (_is_safe_doc_id(user_id) and _is_safe_doc_id(checkpoint_id)):
            return None
        with self._lock:
            snap = (
                self._user_subcol(user_id, "checkpoints")
                .document(checkpoint_id)
                .get()
            )
            if not snap.exists:
                return None
            return Checkpoint.model_validate(snap.to_dict())

    def get_checkpoint_by_idempotency_key(
        self, user_id: str, idempotency_key: str
    ) -> Checkpoint | None:
        if (
            not _is_safe_doc_id(user_id)
            or not isinstance(idempotency_key, str)
            or not idempotency_key
        ):
            return None
        with self._lock:
            idem_snap = (
                self._user_subcol(user_id, "checkpoint_idempotency_keys")
                .document(sha256_key(idempotency_key))
                .get()
            )
            if not idem_snap.exists:
                return None
            cid = (idem_snap.to_dict() or {}).get("checkpoint_id")
            return self.get_checkpoint(user_id, str(cid)) if cid else None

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
        with self._lock:
            batch = self._db.batch()
            batch.set(
                self._user_subcol(user_id, "goals").document(clean_goal.goal_id),
                clean_goal.model_dump(),
            )
            for met in metrics_list:
                batch.set(
                    self._user_subcol(user_id, "metrics").document(met.metric_id),
                    met.model_dump(),
                )
            for act in activities_list:
                batch.set(
                    self._user_subcol(user_id, "activities").document(act.activity_id),
                    act.model_dump(),
                )
            for tsk in tasks_list:
                batch.set(
                    self._user_subcol(user_id, "tasks").document(tsk.task_id),
                    tsk.model_dump(),
                )
            batch.commit()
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
        idem_hash = sha256_key(checkpoint.idempotency_key)
        with self._lock:
            idem_ref = self._user_subcol(
                user_id, "checkpoint_idempotency_keys"
            ).document(idem_hash)
            idem_snap = idem_ref.get()
            if idem_snap.exists:
                existing_cid = (idem_snap.to_dict() or {}).get("checkpoint_id")
                if existing_cid:
                    existing_chk = self.get_checkpoint(user_id, str(existing_cid))
                    if existing_chk is not None:
                        return existing_chk, True

            chk_ref = self._user_subcol(user_id, "checkpoints").document(
                checkpoint.checkpoint_id
            )
            if chk_ref.get().exists:
                raise ValueError(
                    f"Duplicate Checkpoint checkpoint_id '{checkpoint.checkpoint_id}'."
                )

            for ms in measurements_list:
                if (
                    self._user_subcol(user_id, "measurements")
                    .document(ms.measurement_id)
                    .get()
                    .exists
                ):
                    raise ValueError(
                        f"Duplicate Measurement measurement_id '{ms.measurement_id}'."
                    )

            if (
                clean_score is not None
                and self._user_subcol(user_id, "score_events")
                .document(clean_score.event_id)
                .get()
                .exists
            ):
                raise ValueError(
                    f"Duplicate ScoreEvent event_id '{clean_score.event_id}'."
                )

            batch = self._db.batch()
            batch.set(chk_ref, checkpoint.model_dump())
            batch.set(
                idem_ref,
                {
                    "checkpoint_id": checkpoint.checkpoint_id,
                    "idempotency_key": checkpoint.idempotency_key,
                },
            )
            if clean_goal is not None:
                batch.set(
                    self._user_subcol(user_id, "goals").document(clean_goal.goal_id),
                    clean_goal.model_dump(),
                )
            for met in dedup_metrics:
                batch.set(
                    self._user_subcol(user_id, "metrics").document(met.metric_id),
                    met.model_dump(),
                )
            for ms in measurements_list:
                batch.set(
                    self._user_subcol(user_id, "measurements").document(
                        ms.measurement_id
                    ),
                    ms.model_dump(),
                )
            for act in dedup_activities:
                batch.set(
                    self._user_subcol(user_id, "activities").document(act.activity_id),
                    act.model_dump(),
                )
            for tsk in tasks_list:
                batch.set(
                    self._user_subcol(user_id, "tasks").document(tsk.task_id),
                    tsk.model_dump(),
                )
            if clean_score is not None:
                batch.set(
                    self._user_subcol(user_id, "score_events").document(
                        clean_score.event_id
                    ),
                    clean_score.model_dump(),
                )
            batch.commit()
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
        with self._lock:
            ref = self._user_subcol(user_id, "ai_draft_usage").document(local_date)
            snap = ref.get()
            existing = (
                AiDraftUsage.model_validate(snap.to_dict()) if snap.exists else None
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
            ref.set(updated.model_dump())
            return updated, True

    # ── 10. Lifecycle Operations (Defaults, Export, Account Deletion) ─────────

    def initialize_user_defaults(self, user_id: str) -> list[Category]:
        with self._lock:
            existing_cats = self.list_categories(user_id, include_archived=True)
            if existing_cats:
                return existing_cats
            for cat in build_default_categories(user_id):
                self.upsert_category(user_id, cat)
            return self.list_categories(user_id, include_archived=True)

    def delete_user_account(self, user_id: str) -> None:
        if not _is_safe_doc_id(user_id):
            return
        with self._lock:
            refs_to_delete: list[Any] = []

            user_snap = self._user_doc(user_id).get()
            if user_snap.exists:
                user_data = user_snap.to_dict() or {}
                email_norm = normalize_email_key(str(user_data.get("email", "")))
                if email_norm:
                    refs_to_delete.append(
                        self._col("users_by_email").document(sha256_key(email_norm))
                    )
                sub = (str(user_data.get("google_sub") or "")).strip() or None
                if sub:
                    refs_to_delete.append(
                        self._col("users_by_sub").document(sha256_key(sub))
                    )

            membership_snaps = list(self._user_subcol(user_id, "memberships").stream())
            household_ids = list(
                dict.fromkeys(
                    str((s.to_dict() or {}).get("household_id"))
                    for s in membership_snaps
                    if s.exists and (s.to_dict() or {}).get("household_id")
                )
            )

            for subcol_name in _USER_SUBCOLLECTIONS:
                for snap in self._user_subcol(user_id, subcol_name).stream():
                    refs_to_delete.append(snap.reference)

            for snap in _where_eq(self._col("sessions"), "user_id", user_id).stream():
                refs_to_delete.append(snap.reference)

            for snap in _where_eq(
                self._col("task_requests"), "recipient_user_id", user_id
            ).stream():
                refs_to_delete.append(snap.reference)
            for snap in _where_eq(
                self._col("task_requests"), "sender_user_id", user_id
            ).stream():
                refs_to_delete.append(snap.reference)

            for snap in _where_eq(
                self._col("household_cheers"), "recipient_user_id", user_id
            ).stream():
                refs_to_delete.append(snap.reference)
            for snap in _where_eq(
                self._col("household_cheers"), "sender_user_id", user_id
            ).stream():
                refs_to_delete.append(snap.reference)

            for hid in household_ids:
                if not _is_safe_doc_id(hid):
                    continue
                h_doc = self._col("households").document(hid)
                member_ref = h_doc.collection("members").document(user_id)
                member_ref.delete()
                remaining_members = [
                    m for m in h_doc.collection("members").stream() if m.exists
                ]
                if not remaining_members:
                    refs_to_delete.append(h_doc)
                    for inv_snap in _where_eq(
                        self._col("invitations"), "household_id", hid
                    ).stream():
                        refs_to_delete.append(inv_snap.reference)
                    for cheer_snap in _where_eq(
                        self._col("household_cheers"), "household_id", hid
                    ).stream():
                        refs_to_delete.append(cheer_snap.reference)

            refs_to_delete.append(self._user_doc(user_id))
            self._delete_refs_in_batches(refs_to_delete)
