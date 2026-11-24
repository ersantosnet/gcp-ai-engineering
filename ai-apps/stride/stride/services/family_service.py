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
"""Household management, email invitations, TaskRequest decisions, and strict privacy-filtered sharing."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pydantic import ValidationError

from stride.clock import Clock, parse_iso_date
from stride.models import (
    CHEER_CODE_LABELS,
    FamilyResponse,
    Household,
    HouseholdCheer,
    HouseholdCheerView,
    HouseholdCreateRequest,
    HouseholdCreateResponse,
    HouseholdInvitation,
    HouseholdInviteRequest,
    HouseholdInviteResponse,
    Membership,
    SendCheerRequest,
    SendCheerResponse,
    SenderRequestStatusType,
    SentRequestStatusView,
    SharingSettings,
    Task,
    TaskRequest,
    TaskRequestCreateRequest,
    TaskRequestDecideRequest,
    TaskRequestDecideResponse,
    TaskRequestResponse,
    User,
    validate_safe_id,
)
from stride.services import budget_service, scoring_service
from stride.services.consistency_service import (
    compute_activity_streak,
    compute_discipline_score,
    half_up_round_pct,
    next_monotonic_id,
)
from stride.storage.base import StrideRepository, deterministic_household_cheer_id


class FamilyValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


class FamilyPermissionError(PermissionError):
    """Household or recipient authorization failure mapped to HTTP 403."""


class FamilyNotFoundError(LookupError):
    """Missing resource lookup failure mapped to HTTP 404."""


class FamilyConflictError(RuntimeError):
    """Duplicate household or repeat decision conflict mapped to HTTP 409."""


def get_active_household_and_membership(
    repo: StrideRepository,
    user_id: str,
) -> tuple[Household, Membership] | tuple[None, None]:
    """Resolves the user's active `(Household, Membership)` pair, or `(None, None)` if unattached."""
    for membership in repo.list_user_memberships(user_id):
        household = repo.get_household(membership.household_id)
        if household is not None:
            return household, membership
    return None, None


def serialize_public_invitation(inv: HouseholdInvitation) -> dict[str, Any]:
    """Serializes an invitation with masked email only (never raw email)."""
    public = inv.to_public_dict()
    public["email_masked"] = inv.invited_email_masked
    return public


def resolve_sender_request_status(
    repo: StrideRepository,
    clock: Clock,
    req: TaskRequest,
    *,
    fallback_tz: str,
) -> SenderRequestStatusType:
    """Computes sender-facing status (`pending`, `scheduled`, `done`, `overdue`) honoring recipient sharing."""
    recipient = repo.get_user(req.recipient_user_id)
    if recipient is not None and not recipient.sharing.share_sent_task_status:
        return "pending"
    if req.status in ("pending", "counter_proposed"):
        return "pending"

    recipient_tz = recipient.timezone if recipient is not None else fallback_tz
    recipient_today = clock.today_local(recipient_tz)
    spawned = (
        repo.get_task(req.recipient_user_id, req.spawned_task_id)
        if req.spawned_task_id
        else None
    )
    if spawned is not None and spawned.status == "done":
        return "done"

    deadline = (
        (spawned.due_date or spawned.planned_date or req.suggested_date)
        if spawned is not None
        else (req.counter_proposed_date or req.suggested_date)
    )
    return "overdue" if deadline < recipient_today else "scheduled"


def compute_my_on_time_rate_pct(
    repo: StrideRepository,
    clock: Clock,
    user: User,
) -> int | None:
    """Computes nearest-int on-time completion `%` over completed or past-due accepted `TaskRequest`s."""
    user_today = clock.today_local(user.timezone)
    accepted_reqs = repo.list_task_requests_for_recipient(user.user_id, status="accepted")
    on_time_count = 0
    evaluated_count = 0

    for req in accepted_reqs:
        spawned = (
            repo.get_task(user.user_id, req.spawned_task_id)
            if req.spawned_task_id
            else None
        )
        deadline = (
            spawned.due_date
            if spawned is not None and spawned.due_date
            else (req.counter_proposed_date or req.suggested_date)
        )
        if spawned is not None and spawned.status == "done":
            completed_date = spawned.completed_local_date or user_today
            evaluated_count += 1
            if completed_date <= deadline:
                on_time_count += 1
        elif deadline < user_today:
            evaluated_count += 1

    if evaluated_count == 0:
        return None
    return half_up_round_pct(on_time_count, evaluated_count)


def can_member_receive_cheer(sharing: SharingSettings) -> bool:
    """Returns True when the member shares at least one summary surface (`points`, `streaks`, or `plan_vs_actual`)."""
    return bool(
        sharing.share_points or sharing.share_streaks or sharing.share_plan_vs_actual
    )


def to_household_cheer_view(cheer: HouseholdCheer) -> HouseholdCheerView:
    """Projects a persisted `HouseholdCheer` into an API `HouseholdCheerView`."""
    return HouseholdCheerView(
        cheer_id=cheer.cheer_id,
        household_id=cheer.household_id,
        sender_user_id=cheer.sender_user_id,
        sender_display_name=cheer.sender_display_name,
        recipient_user_id=cheer.recipient_user_id,
        recipient_display_name=cheer.recipient_display_name,
        cheer_code=cheer.cheer_code,
        label=CHEER_CODE_LABELS[cheer.cheer_code],
        local_date=cheer.local_date,
        created_at=cheer.created_at,
    )


def build_privacy_filtered_member_card(
    repo: StrideRepository,
    clock: Clock,
    *,
    viewer: User,
    member: User,
    membership: Membership,
    cheered_recipient_ids_today: set[str] | None = None,
) -> dict[str, Any]:
    """Builds a household member card strictly omitting every disabled `SharingSettings` field."""
    is_self = member.user_id == viewer.user_id
    card: dict[str, Any] = {
        "user_id": member.user_id,
        "name": member.name,
        "role": membership.role,
        "is_self": is_self,
    }
    sharing = member.sharing
    if not is_self and can_member_receive_cheer(sharing):
        if cheered_recipient_ids_today is None:
            viewer_today = clock.today_local(viewer.timezone)
            today_cheers = repo.list_household_cheers(
                membership.household_id,
                start_date=viewer_today,
                end_date=viewer_today,
            )
            cheered_today = any(
                c.sender_user_id == viewer.user_id
                and c.recipient_user_id == member.user_id
                for c in today_cheers
            )
        else:
            cheered_today = member.user_id in cheered_recipient_ids_today
        card["can_cheer"] = True
        card["cheered_today"] = cheered_today

    member_today_date = clock.today_local_date(member.timezone)
    member_today = member_today_date.isoformat()

    needs_activities = sharing.share_streaks or sharing.share_discipline_score
    active_activities = (
        repo.list_activities(member.user_id, include_archived=False)
        if needs_activities
        else []
    )
    active_entries = (
        repo.list_time_entries(
            member.user_id,
            end_date=member_today,
            include_undone=False,
        )
        if (needs_activities or sharing.share_time_entries)
        else []
    )

    # 1. Default ON: Points & Level
    if sharing.share_points:
        total_points = repo.sum_score_points(member.user_id)
        level, _next = scoring_service.compute_level(total_points)
        card["points"] = total_points
        card["total_points"] = total_points
        card["level"] = level

    # 2. Default ON: Streaks
    if sharing.share_streaks:
        member_streaks = [
            compute_activity_streak(
                act,
                active_entries,
                member_today,
                streak_freezes_available=int(member.streak_freezes_available),
            )
            for act in active_activities
        ]
        card["streak_days"] = max(
            (int(s["current_streak"]) for s in member_streaks),
            default=0,
        )
        card["streaks"] = [
            {
                "activity_id": s["activity_id"],
                "title": s["title"],
                "current_streak": int(s["current_streak"]),
                "longest_streak": int(s["longest_streak"]),
            }
            for s in member_streaks
        ]

    # 3. Default ON: Plan-vs-Actual Summary
    if sharing.share_plan_vs_actual:
        budget = budget_service.ensure_user_budget(repo, member.user_id)
        week_monday = budget_service.resolve_week_monday(member_today_date, None)
        pva = budget_service.compute_plan_vs_actual(
            repo,
            member,
            budget,
            period="today",
            today_date=member_today_date,
            week_monday=week_monday,
        )
        card["plan_vs_actual_summary"] = {
            "period": "today",
            "logged_minutes": pva.total_logged_minutes,
            "planned_minutes": pva.total_budget_minutes,
            "budget_minutes": pva.total_budget_minutes,
            "unlogged_minutes": pva.unlogged_minutes,
            "total_logged_minutes": pva.total_logged_minutes,
            "total_budget_minutes": pva.total_budget_minutes,
        }

    # 4. Default ON: Sent-Task Status Aggregate (counts only, zero private titles)
    if sharing.share_sent_task_status:
        counts: dict[str, int] = {
            "pending": 0,
            "scheduled": 0,
            "done": 0,
            "overdue": 0,
        }
        for req in repo.list_task_requests_for_recipient(member.user_id):
            if req.household_id != membership.household_id or req.status == "declined":
                continue
            status_key = resolve_sender_request_status(
                repo,
                clock,
                req,
                fallback_tz=member.timezone,
            )
            counts[status_key] += 1
        card["sent_task_status"] = counts

    # 5. Opt-In ONLY (default False): Measurements — strictly omitted unless True
    if sharing.share_measurements:
        visible_goal_ids = {
            g.goal_id
            for g in repo.list_goals(member.user_id, include_archived=False)
        }
        card["measurements"] = [
            ms.model_dump()
            for ms in repo.list_measurements(member.user_id)
            if ms.goal_id in visible_goal_ids
        ]

    # 6. Opt-In ONLY (default False): Task Titles — strictly omitted unless True
    if sharing.share_task_titles:
        card["task_titles"] = [
            t.title for t in repo.list_tasks(member.user_id) if t.status != "archived"
        ]

    # 7. Opt-In ONLY (default False): Raw Time Entries — strictly omitted unless True
    if sharing.share_time_entries:
        all_active_entries = repo.list_time_entries(member.user_id, include_undone=False)
        card["time_entries"] = [e.model_dump() for e in all_active_entries]

    # 8. Opt-In ONLY (default False): Discipline Score — strictly omitted unless True
    if sharing.share_discipline_score:
        disc_score, _formula = compute_discipline_score(
            active_activities,
            active_entries,
            member_today,
        )
        card["discipline_score"] = disc_score

    # 9. Opt-In ONLY (default False): Postpone Reasons — strictly omitted unless True
    if sharing.share_postpone_reasons:
        full_bd = scoring_service.compute_postpone_reason_breakdown(repo, member.user_id)
        nonzero = sorted(
            (item.model_dump() for item in full_bd if item.count > 0),
            key=lambda item: (-int(item["count"]), -int(item["percent"])),
        )
        card["postpone_reasons"] = nonzero

    return card


def get_family_view(
    repo: StrideRepository,
    clock: Clock,
    user: User,
) -> FamilyResponse:
    """Builds the privacy-scoped `GET /api/family` dashboard payload for `user`."""
    household, membership = get_active_household_and_membership(repo, user.user_id)
    if household is None or membership is None:
        return FamilyResponse(
            household=None,
            role=None,
            invitations=[],
            members=[],
            inbox_requests=[],
            sent_requests=[],
            my_on_time_rate_pct=None,
            recent_cheers=[],
        )

    invitations = (
        [
            serialize_public_invitation(inv)
            for inv in repo.list_household_invitations(household.household_id)
        ]
        if membership.role == "admin"
        else []
    )

    viewer_today_dt = clock.today_local_date(user.timezone)
    viewer_today_iso = viewer_today_dt.isoformat()
    start_7d_iso = (viewer_today_dt - timedelta(days=6)).isoformat()
    household_cheers_7d = repo.list_household_cheers(
        household.household_id,
        start_date=start_7d_iso,
        end_date=viewer_today_iso,
    )
    cheered_recipient_ids_today = {
        c.recipient_user_id
        for c in household_cheers_7d
        if c.sender_user_id == user.user_id and c.local_date == viewer_today_iso
    }

    members: list[dict[str, Any]] = []
    cheer_eligible_member_ids: set[str] = set()
    for m in repo.list_household_memberships(household.household_id):
        member_user = repo.get_user(m.user_id)
        if member_user is None:
            continue
        if can_member_receive_cheer(member_user.sharing):
            cheer_eligible_member_ids.add(member_user.user_id)
        members.append(
            build_privacy_filtered_member_card(
                repo,
                clock,
                viewer=user,
                member=member_user,
                membership=m,
                cheered_recipient_ids_today=cheered_recipient_ids_today,
            )
        )

    recent_cheers = [
        to_household_cheer_view(c)
        for c in household_cheers_7d
        if c.recipient_user_id in cheer_eligible_member_ids
    ][:5]

    inbox_requests = [
        req
        for req in repo.list_task_requests_for_recipient(user.user_id)
        if req.household_id == household.household_id
        and req.status in ("pending", "counter_proposed")
    ]

    sent_views: list[SentRequestStatusView] = []
    for req in repo.list_task_requests_for_sender(user.user_id):
        if req.household_id != household.household_id or req.status == "declined":
            continue
        sent_views.append(
            SentRequestStatusView(
                request_id=req.request_id,
                recipient_user_id=req.recipient_user_id,
                title=req.title,
                estimated_minutes=int(req.estimated_minutes),
                suggested_date=req.suggested_date,
                counter_proposed_date=req.counter_proposed_date,
                sender_status=resolve_sender_request_status(
                    repo,
                    clock,
                    req,
                    fallback_tz=user.timezone,
                ),
            )
        )

    return FamilyResponse(
        household=household,
        role=membership.role,
        invitations=invitations,
        members=members,
        inbox_requests=inbox_requests,
        sent_requests=sent_views,
        my_on_time_rate_pct=compute_my_on_time_rate_pct(repo, clock, user),
        recent_cheers=recent_cheers,
    )


def create_household(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: HouseholdCreateRequest,
) -> HouseholdCreateResponse:
    """Creates a new `Household` and enrolls `user` as its `admin` (`409` if already in one)."""
    existing_hh, _existing_m = get_active_household_and_membership(repo, user.user_id)
    if existing_hh is not None:
        raise FamilyConflictError("User already belongs to a household.")

    now_iso = clock.now_utc_iso()
    try:
        household = Household(
            household_id=next_monotonic_id("hh"),
            name=payload.name,
            created_by_user_id=user.user_id,
            created_at=now_iso,
        )
        membership = Membership(
            household_id=household.household_id,
            user_id=user.user_id,
            role="admin",
            joined_at=now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise FamilyValidationError(str(exc)) from exc

    saved_hh = repo.upsert_household(household)
    saved_membership = repo.upsert_membership(membership)
    return HouseholdCreateResponse(household=saved_hh, membership=saved_membership)


def invite_household_member(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: HouseholdInviteRequest,
) -> HouseholdInviteResponse:
    """Creates or updates a normalized-email `HouseholdInvitation` (`403` unless household `admin`)."""
    household, membership = get_active_household_and_membership(repo, user.user_id)
    if household is None or membership is None or membership.role != "admin":
        raise FamilyPermissionError("Only a household admin can invite members.")

    for m in repo.list_household_memberships(household.household_id):
        member_user = repo.get_user(m.user_id)
        if member_user is not None and member_user.email == payload.email:
            raise FamilyConflictError("User is already a member of this household.")

    for existing_inv in repo.list_household_invitations(
        household.household_id,
        status="pending",
    ):
        if existing_inv.invited_email_normalized == payload.email:
            updated_inv = existing_inv.model_copy(
                update={
                    "role": payload.role,
                    "invited_by_user_id": user.user_id,
                }
            )
            saved_existing = repo.upsert_invitation(updated_inv)
            return HouseholdInviteResponse(
                invitation=serialize_public_invitation(saved_existing)
            )

    try:
        invitation = HouseholdInvitation(
            invite_id=next_monotonic_id("inv"),
            household_id=household.household_id,
            invited_email_normalized=payload.email,
            role=payload.role,
            invited_by_user_id=user.user_id,
            status="pending",
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise FamilyValidationError(str(exc)) from exc

    saved_inv = repo.upsert_invitation(invitation)
    return HouseholdInviteResponse(invitation=serialize_public_invitation(saved_inv))


def send_task_request(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: TaskRequestCreateRequest,
) -> TaskRequestResponse:
    """Sends a `TaskRequest` to a same-household recipient (`403` for non-members, `422` for self-send)."""
    household, _membership = get_active_household_and_membership(repo, user.user_id)
    if household is None:
        raise FamilyPermissionError("Join or create a household before sending requests.")

    if payload.recipient_user_id == user.user_id:
        raise FamilyValidationError("Cannot send a task request to yourself.")

    recipient = repo.get_user(payload.recipient_user_id)
    shared_hid = (
        repo.share_household(user.user_id, payload.recipient_user_id)
        if recipient is not None
        else None
    )
    if recipient is None or shared_hid is None:
        raise FamilyPermissionError("Sender and recipient must share a household.")

    suggested_cat: str | None = None
    if payload.suggested_category_id is not None and payload.suggested_category_id.strip():
        try:
            suggested_cat = validate_safe_id(
                payload.suggested_category_id,
                field_name="suggested_category_id",
            )
        except ValueError as exc:
            raise FamilyValidationError(str(exc)) from exc

    try:
        task_req = TaskRequest(
            request_id=next_monotonic_id("req"),
            household_id=shared_hid,
            sender_user_id=user.user_id,
            sender_name=user.name,
            recipient_user_id=payload.recipient_user_id,
            title=payload.title,
            notes=payload.notes,
            estimated_minutes=payload.estimated_minutes,
            suggested_category_id=suggested_cat,
            suggested_date=payload.suggested_date,
            status="pending",
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise FamilyValidationError(str(exc)) from exc

    saved = repo.upsert_task_request(task_req)
    return TaskRequestResponse(task_request=saved)


def decide_task_request(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    request_id: str,
    payload: TaskRequestDecideRequest,
) -> TaskRequestDecideResponse:
    """Processes recipient-only `accept`, `decline`, or `counter_propose` decision on a `TaskRequest`."""
    try:
        safe_req_id = validate_safe_id(request_id, field_name="request_id")
    except ValueError as exc:
        raise FamilyNotFoundError("Task request not found.") from exc

    task_req = repo.get_task_request(safe_req_id)
    if task_req is None:
        raise FamilyNotFoundError("Task request not found.")

    if task_req.recipient_user_id != user.user_id:
        raise FamilyPermissionError("Only the recipient can decide on this task request.")

    if task_req.status in ("accepted", "declined"):
        raise FamilyConflictError(f"Task request has already been {task_req.status}.")

    now_iso = clock.now_utc_iso()

    if payload.decision == "accept":
        cat_id = payload.category_id
        cat = repo.get_category(user.user_id, cat_id) if cat_id else None
        if cat is None or cat.archived:
            raise FamilyValidationError(
                "Valid active recipient category_id is required to accept."
            )

        target_date = (
            payload.planned_date
            or task_req.counter_proposed_date
            or task_req.suggested_date
            or clock.today_local(user.timezone)
        )
        try:
            spawned = Task(
                task_id=next_monotonic_id("tsk"),
                user_id=user.user_id,
                category_id=cat.category_id,
                title=task_req.title,
                notes=task_req.notes,
                due_date=target_date,
                planned_date=target_date,
                estimated_minutes=task_req.estimated_minutes,
                sender_user_id=task_req.sender_user_id,
                sender_name=task_req.sender_name,
                source_request_id=task_req.request_id,
                status="todo",
                created_at=now_iso,
            )
        except (ValidationError, ValueError) as exc:
            raise FamilyValidationError(str(exc)) from exc

        saved_task = repo.upsert_task(user.user_id, spawned)
        updated_req = task_req.model_copy(
            update={
                "status": "accepted",
                "spawned_task_id": saved_task.task_id,
                "decided_at": now_iso,
            }
        )
        saved_req = repo.upsert_task_request(updated_req)
        return TaskRequestDecideResponse(
            task_request=saved_req,
            spawned_task=saved_task,
        )

    if payload.decision == "decline":
        if payload.decline_reason is None:
            raise FamilyValidationError(
                "decline_reason is required when declining a TaskRequest."
            )
        updated_req = task_req.model_copy(
            update={
                "status": "declined",
                "decline_reason": payload.decline_reason,
                "decided_at": now_iso,
            }
        )
        saved_req = repo.upsert_task_request(updated_req)
        return TaskRequestDecideResponse(task_request=saved_req, spawned_task=None)

    if not payload.counter_proposed_date:
        raise FamilyValidationError(
            "counter_proposed_date is required when counter-proposing."
        )
    updated_req = task_req.model_copy(
        update={
            "status": "counter_proposed",
            "counter_proposed_date": payload.counter_proposed_date,
            "decided_at": now_iso,
        }
    )
    saved_req = repo.upsert_task_request(updated_req)
    return TaskRequestDecideResponse(task_request=saved_req, spawned_task=None)


def send_household_cheer(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: SendCheerRequest,
) -> SendCheerResponse:
    """Records a 1/day/pair idempotent `HouseholdCheer` (`422` self-cheer, `403` non-shared or locked-down)."""
    if payload.recipient_user_id == user.user_id:
        raise FamilyValidationError("Cannot send a cheer to yourself.")

    household, _membership = get_active_household_and_membership(repo, user.user_id)
    if household is None:
        raise FamilyPermissionError("Join or create a household before sending cheers.")

    recipient = repo.get_user(payload.recipient_user_id)
    rec_membership = (
        repo.get_membership(household.household_id, payload.recipient_user_id)
        if recipient is not None
        else None
    )
    if recipient is None or rec_membership is None:
        raise FamilyPermissionError("Recipient is not in your household.")

    if not can_member_receive_cheer(recipient.sharing):
        raise FamilyPermissionError("Recipient has disabled summary sharing.")

    local_date = clock.today_local(user.timezone)
    det_id = deterministic_household_cheer_id(
        household.household_id,
        user.user_id,
        recipient.user_id,
        local_date,
    )
    try:
        cheer_entity = HouseholdCheer(
            cheer_id=det_id,
            household_id=household.household_id,
            sender_user_id=user.user_id,
            sender_display_name=user.name,
            recipient_user_id=recipient.user_id,
            recipient_display_name=recipient.name,
            cheer_code=payload.cheer_code,
            local_date=local_date,
            created_at=clock.timestamp(),
        )
    except (ValidationError, ValueError) as exc:
        raise FamilyValidationError(str(exc)) from exc

    stored_cheer, created = repo.record_household_cheer(cheer_entity)
    return SendCheerResponse(
        cheer=to_household_cheer_view(stored_cheer),
        deduplicated=not created,
    )


def list_recent_cheers_for_today(
    repo: StrideRepository,
    user: User,
    local_date: str,
) -> list[HouseholdCheerView]:
    """Returns `<= 3` household cheers received by `user` in `[today_dt - 6d .. today_dt]` when sharing permits."""
    if not can_member_receive_cheer(user.sharing):
        return []
    household, _membership = get_active_household_and_membership(repo, user.user_id)
    if household is None:
        return []
    today_dt = parse_iso_date(local_date)
    start_7d_iso = (today_dt - timedelta(days=6)).isoformat()
    received = repo.list_household_cheers_for_recipient(
        user.user_id,
        household_id=household.household_id,
        start_date=start_7d_iso,
        end_date=local_date,
    )
    received.sort(key=lambda c: (-float(c.created_at), c.cheer_id))
    return [to_household_cheer_view(c) for c in received[:3]]
