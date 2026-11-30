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
"""Two-tap quick-logging, idempotency, 2-day backdating gate, undo, tasks, and timestamp-based timers."""

from __future__ import annotations

import math
from collections import defaultdict

from fastapi import HTTPException

from stride.clock import Clock, format_utc_iso, parse_iso_date, parse_utc_timestamp
from stride.models import (
    Activity,
    Category,
    HardTimerRequest,
    HardTimerResponse,
    IdentityVoteFeedback,
    LogEntryRequest,
    LogEntryResponse,
    PostponementRecord,
    StackedActivityPrompt,
    Task,
    TaskCompleteRequest,
    TaskCompleteResponse,
    TaskCreateRequest,
    TaskPostponeRequest,
    TaskResponse,
    TimeEntry,
    TimeEntryOutcomeType,
    ToneType,
    UndoEntryResponse,
    User,
    validate_safe_id,
    validate_safe_text,
)
from stride.services import scoring_service
from stride.services.consistency_service import (
    count_activity_identity_votes,
    evaluate_activity_day,
    is_activity_due_on_date,
    is_positive_effort_vote_day,
    next_monotonic_id,
)
from stride.storage.base import StrideRepository

HARD_TIMER_REQUIRED_SECONDS: float = 600.0
_DEDUP_SOURCE_PREFIX: str = "dedup:"


def format_praise_message(
    *,
    label: str,
    minutes: int,
    outcome: str,
    points_awarded: int,
    total_points: int,
    tone: ToneType,
) -> str:
    """Formats tone-aware encouragement while preserving identical left-to-right numeric tokens across all 3 tones."""
    if outcome == "slip":
        if tone == "supportive":
            return (
                f"Logged slip on {label} (+{points_awarded} pts, {total_points} pts total). "
                "Honest tracking starts your next streak."
            )
        if tone == "direct":
            return f"{label}: slip logged (+{points_awarded} pts, {total_points} pts total). Streak reset."
        return f"Slip recorded on {label} (+{points_awarded} pts, {total_points} pts total). Streak reset."

    if minutes > 0:
        if tone == "supportive":
            return (
                f"Nice work on {label}: +{minutes} min logged "
                f"(+{points_awarded} pts, {total_points} pts total)."
            )
        if tone == "direct":
            return f"{label}: +{minutes} min, +{points_awarded} pts ({total_points} pts total)."
        return f"Logged on {label}: +{minutes} min (+{points_awarded} pts, {total_points} pts total)."

    if tone == "supportive":
        return (
            f"Checked in {label} (+{points_awarded} pts, {total_points} pts total) — "
            "way to keep the chain alive."
        )
    if tone == "direct":
        return f"{label} recorded: +{points_awarded} pts ({total_points} pts total)."
    return f"Completed {label} (+{points_awarded} pts, {total_points} pts total)."


def _require_owned_category(
    repo: StrideRepository,
    user_id: str,
    category_id: str | None,
) -> Category | None:
    if category_id is None:
        return None
    category = repo.get_category(user_id, category_id)
    if category is None:
        raise HTTPException(
            status_code=422,
            detail="Unknown or unauthorized category_id.",
        )
    return category


def _resolve_entry_label(
    repo: StrideRepository,
    user_id: str,
    entry: TimeEntry,
) -> str:
    if entry.activity_id is not None:
        act = repo.get_activity(user_id, entry.activity_id)
        if act is not None:
            return act.title
    if entry.task_id is not None:
        task = repo.get_task(user_id, entry.task_id)
        if task is not None:
            return task.title
    if entry.category_id is not None:
        cat = repo.get_category(user_id, entry.category_id)
        if cat is not None:
            return cat.name
    return "Activity"


def _compute_post_log_atomic_feedback(
    repo: StrideRepository,
    *,
    user_id: str,
    activity: Activity | None,
    entry: TimeEntry,
    today_local: str,
) -> tuple[IdentityVoteFeedback | None, StackedActivityPrompt | None]:
    """Resolves `identity_vote` and `next_stacked_activity` for a logged `TimeEntry` without altering `praise_message`."""
    if (
        activity is None
        or activity.archived
        or entry.undone_at is not None
        or entry.outcome == "slip"
    ):
        return None, None

    active_entries = repo.list_time_entries(
        user_id,
        end_date=today_local,
        include_undone=False,
    )
    active_activities = repo.list_activities(user_id, include_archived=False)

    day_entries = [
        e
        for e in active_entries
        if e.activity_id == activity.activity_id and e.local_date == entry.local_date
    ]
    identity_vote: IdentityVoteFeedback | None = None
    if (
        activity.created_local_date <= entry.local_date <= today_local
        and is_positive_effort_vote_day(
            activity,
            day_entries,
            local_date=entry.local_date,
        )
    ):
        active_goals = repo.list_goals(user_id, status="active")
        linked_goals = [
            g
            for g in active_goals
            if activity.activity_id in g.linked_activity_ids
            or activity.goal_id == g.goal_id
        ]
        goal_with_stmt = next(
            (g for g in linked_goals if g.identity_statement),
            None,
        )
        if goal_with_stmt is not None:
            goal_acts = [
                a
                for a in active_activities
                if a.goal_id == goal_with_stmt.goal_id
                or a.activity_id in goal_with_stmt.linked_activity_ids
            ] or [activity]
            v30, vtot = count_activity_identity_votes(
                goal_acts,
                active_entries,
                today_local,
            )
            identity_vote = IdentityVoteFeedback(
                goal_id=goal_with_stmt.goal_id,
                goal_title=goal_with_stmt.title,
                identity_statement=goal_with_stmt.identity_statement,
                votes_30d=v30,
                votes_total=vtot,
            )
        elif linked_goals and activity.identity_label:
            primary_goal = linked_goals[0]
            goal_acts = [
                a
                for a in active_activities
                if a.goal_id == primary_goal.goal_id
                or a.activity_id in primary_goal.linked_activity_ids
            ] or [activity]
            v30, vtot = count_activity_identity_votes(
                goal_acts,
                active_entries,
                today_local,
            )
            identity_vote = IdentityVoteFeedback(
                goal_id=primary_goal.goal_id,
                goal_title=primary_goal.title,
                identity_statement=activity.identity_label,
                votes_30d=v30,
                votes_total=vtot,
            )
        elif activity.identity_label:
            v30, vtot = count_activity_identity_votes(
                [activity],
                active_entries,
                today_local,
            )
            identity_vote = IdentityVoteFeedback(
                goal_id=None,
                goal_title="",
                identity_statement=activity.identity_label,
                votes_30d=v30,
                votes_total=vtot,
            )

    next_stacked: StackedActivityPrompt | None = None
    if entry.local_date == today_local:
        today_dt = parse_iso_date(today_local)
        today_entries_by_act: dict[str, list[TimeEntry]] = defaultdict(list)
        for e in active_entries:
            if e.local_date == today_local and e.activity_id is not None:
                today_entries_by_act[e.activity_id].append(e)

        followers = [
            c
            for c in active_activities
            if c.activity_id != activity.activity_id
            and c.stack_after_activity_id == activity.activity_id
            and is_activity_due_on_date(c, today_dt)
        ]
        followers.sort(
            key=lambda c: (
                0 if c.cue_time else 1,
                c.cue_time or "",
                c.created_local_date,
                c.activity_id,
            )
        )
        for cand in followers:
            ev = evaluate_activity_day(
                cand,
                today_entries_by_act.get(cand.activity_id, ()),
                local_date=today_local,
            )
            if not (ev.is_met or ev.has_minimum or ev.has_slip):
                suggested_mins: int | None = None
                if cand.kind == "duration":
                    suggested_mins = (
                        int(cand.quick_increments[0])
                        if cand.quick_increments
                        else min(15, int(cand.daily_target))
                    )
                next_stacked = StackedActivityPrompt(
                    activity_id=cand.activity_id,
                    title=cand.title,
                    category_id=cand.category_id,
                    kind=cand.kind,
                    suggested_minutes=suggested_mins,
                    minimum_version=cand.minimum_version,
                )
                break

    return identity_vote, next_stacked


def _bind_deduplicated_idempotency_alias(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    canonical_entry: TimeEntry,
    category_id: str | None,
    activity: Activity | None,
    task: Task | None,
    outcome: TimeEntryOutcomeType,
    local_date: str,
    idempotency_key: str,
    started_at_iso: str | None,
    label: str,
) -> LogEntryResponse:
    """Binds `idempotency_key` to `canonical_entry` via a pre-voided 0-min row without mutating `DailyRollup`."""
    now_iso = clock.now_utc_iso()
    alias_source = (
        f"{_DEDUP_SOURCE_PREFIX}{canonical_entry.entry_id}"
        if len(canonical_entry.entry_id) <= 58
        else "dedup_alias"
    )
    alias_marker = TimeEntry(
        entry_id=next_monotonic_id("ent"),
        user_id=user.user_id,
        activity_id=activity.activity_id if activity is not None else None,
        task_id=task.task_id if task is not None else None,
        category_id=category_id,
        minutes=0,
        count_value=0,
        outcome=outcome,
        local_date=local_date,
        logged_late=canonical_entry.logged_late,
        source=alias_source,
        idempotency_key=idempotency_key,
        started_at=started_at_iso,
        created_at=now_iso,
        undone_at=now_iso,
    )
    repo.record_time_entry(user.user_id, alias_marker)
    total_pts = repo.sum_score_points(user.user_id)
    identity_vote, next_stacked = _compute_post_log_atomic_feedback(
        repo,
        user_id=user.user_id,
        activity=activity,
        entry=canonical_entry,
        today_local=clock.today_local(user.timezone),
    )
    return LogEntryResponse(
        entry=canonical_entry,
        deduplicated=True,
        logged_late=canonical_entry.logged_late,
        points_awarded=0,
        total_points=total_pts,
        new_records=[],
        praise_message=format_praise_message(
            label=label,
            minutes=canonical_entry.minutes,
            outcome=canonical_entry.outcome,
            points_awarded=0,
            total_points=total_pts,
            tone=user.tone,
        ),
        identity_vote=identity_vote,
        next_stacked_activity=next_stacked,
    )


def _unwrap_dedup_alias(
    repo: StrideRepository,
    user_id: str,
    entry: TimeEntry,
) -> TimeEntry:
    """Resolves a `_DEDUP_SOURCE_PREFIX` or `dedup_alias` marker back to its canonical `TimeEntry`."""
    if entry.source.startswith(_DEDUP_SOURCE_PREFIX):
        canonical_eid = entry.source.removeprefix(_DEDUP_SOURCE_PREFIX)
        canonical = repo.get_time_entry(user_id, canonical_eid)
        if canonical is not None:
            return canonical
    elif entry.source == "dedup_alias":
        candidates = [
            cand
            for cand in repo.list_time_entries(
                user_id,
                start_date=entry.local_date,
                end_date=entry.local_date,
                activity_id=entry.activity_id,
                task_id=entry.task_id,
                include_undone=True,
            )
            if cand.source != "dedup_alias" and not cand.source.startswith(_DEDUP_SOURCE_PREFIX)
        ]
        if candidates:
            return candidates[-1]
    return entry


def _assert_log_idempotency_binding(
    repo: StrideRepository,
    user_id: str,
    raw_existing: TimeEntry,
    req: LogEntryRequest,
) -> TimeEntry:
    """Verifies a replayed `/api/log` `idempotency_key` matches the bound entity and payload or raises `422`."""
    is_alias = (
        raw_existing.source.startswith(_DEDUP_SOURCE_PREFIX)
        or raw_existing.source == "dedup_alias"
    )
    canonical = _unwrap_dedup_alias(repo, user_id, raw_existing)
    req_aid = req.activity_id.strip() if req.activity_id is not None else None
    req_tid = req.task_id.strip() if req.task_id is not None else None
    resolved_req_cat: str | None = req.category_id
    if resolved_req_cat is None:
        if req_aid is not None:
            req_act = repo.get_activity(user_id, req_aid)
            if req_act is not None:
                resolved_req_cat = req_act.category_id
        elif req_tid is not None:
            req_tsk = repo.get_task(user_id, req_tid)
            if req_tsk is not None:
                resolved_req_cat = req_tsk.category_id
    if (
        canonical.source == "task_complete"
        or raw_existing.category_id != resolved_req_cat
        or raw_existing.activity_id != req_aid
        or raw_existing.task_id != req_tid
        or raw_existing.outcome != req.outcome
        or (req.local_date is not None and raw_existing.local_date != req.local_date)
        or (
            not is_alias
            and req.minutes is not None
            and int(req.minutes) != int(raw_existing.minutes)
        )
        or (
            not is_alias
            and req.count_value is not None
            and int(req.count_value) != int(raw_existing.count_value)
        )
    ):
        raise HTTPException(
            status_code=422,
            detail="idempotency_key is already bound to a different entry.",
        )
    return canonical


def log_time_entry(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    req: LogEntryRequest,
) -> LogEntryResponse:
    """Validates and appends a `TimeEntry` with `(user_id, idempotency_key)` and daily `avoid` `Kept` deduplication."""
    if (
        req.source == "task_complete"
        or req.source == "dedup_alias"
        or req.source.startswith(_DEDUP_SOURCE_PREFIX)
    ):
        raise HTTPException(
            status_code=422,
            detail="Reserved internal entry source.",
        )
    if req.activity_id is not None and req.task_id is not None:
        raise HTTPException(
            status_code=422,
            detail="Cannot specify both activity_id and task_id in a single log entry.",
        )

    # 1. Fast-path `(user_id, idempotency_key)` replay with cross-entity collision guard
    raw_existing = repo.get_time_entry_by_idempotency_key(user.user_id, req.idempotency_key)
    if raw_existing is not None:
        existing = _assert_log_idempotency_binding(repo, user.user_id, raw_existing, req)
        total_pts = repo.sum_score_points(user.user_id)
        label = _resolve_entry_label(repo, user.user_id, existing)
        replayed_act = (
            repo.get_activity(user.user_id, existing.activity_id)
            if existing.activity_id is not None
            else None
        )
        identity_vote, next_stacked = _compute_post_log_atomic_feedback(
            repo,
            user_id=user.user_id,
            activity=replayed_act,
            entry=existing,
            today_local=clock.today_local(user.timezone),
        )
        return LogEntryResponse(
            entry=existing,
            deduplicated=True,
            logged_late=existing.logged_late,
            points_awarded=0,
            total_points=total_pts,
            new_records=[],
            praise_message=format_praise_message(
                label=label,
                minutes=existing.minutes,
                outcome=existing.outcome,
                points_awarded=0,
                total_points=total_pts,
                tone=user.tone,
            ),
            identity_vote=identity_vote,
            next_stacked_activity=next_stacked,
        )

    # 2. Optional Category (422 when provided & unowned) & Activity / Task anti-IDOR ownership checks (404)
    category = _require_owned_category(repo, user.user_id, req.category_id)

    activity: Activity | None = None
    if req.activity_id is not None:
        try:
            aid = validate_safe_id(req.activity_id, field_name="activity_id")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        activity = repo.get_activity(user.user_id, aid)
        if activity is None:
            raise HTTPException(status_code=404, detail="Activity not found.")

    task: Task | None = None
    if req.task_id is not None:
        try:
            tid = validate_safe_id(req.task_id, field_name="task_id")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        task = repo.get_task(user.user_id, tid)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")

    if category is None and activity is None and task is None:
        raise HTTPException(
            status_code=422,
            detail="Provide category_id, activity_id, or task_id.",
        )

    resolved_category_id: str | None = (
        category.category_id
        if category is not None
        else (
            activity.category_id
            if activity is not None
            else (task.category_id if task is not None else None)
        )
    )

    # 3. User-timezone local date & 2-day late backdating gate
    user_today = clock.today_local_date(user.timezone)
    entry_date_str = req.local_date or user_today.isoformat()
    try:
        entry_date = parse_iso_date(entry_date_str)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    delta_days = (user_today - entry_date).days
    if delta_days < 0:
        raise HTTPException(
            status_code=422,
            detail="Cannot log entries for a future local date.",
        )
    if delta_days >= 3:
        raise HTTPException(
            status_code=422,
            detail="Entries cannot be backdated more than 2 days.",
        )
    logged_late = delta_days > 0
    eligible_for_points = delta_days <= 1

    # 4. Optional timestamp-based activity timer (`started_at`)
    started_at_iso: str | None = None
    timer_derived_minutes: int | None = None
    if req.started_at is not None:
        try:
            started_dt = parse_utc_timestamp(req.started_at)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid started_at timestamp.") from exc
        elapsed_sec = (clock.now_utc() - started_dt).total_seconds()
        if elapsed_sec < 0.0:
            raise HTTPException(
                status_code=422,
                detail="started_at cannot be in the future.",
            )
        started_at_iso = format_utc_iso(started_dt)
        clamped_elapsed = max(0.0, elapsed_sec)
        timer_derived_minutes = min(
            1440,
            max(1, math.floor(clamped_elapsed / 60.0 + 0.5)),
        )

    # 5. Outcome / kind validation + daily single-entry `Kept` deduplication vs `Log slip`
    if req.outcome in ("kept", "slip") and (activity is None or activity.kind != "avoid"):
        raise HTTPException(
            status_code=422,
            detail=f"Outcome {req.outcome!r} is valid only for 'avoid' activities.",
        )

    if activity is not None and activity.kind == "avoid":
        if req.outcome not in ("kept", "slip"):
            raise HTTPException(
                status_code=422,
                detail="Avoid activities require outcome 'kept' or 'slip'.",
            )
        if req.minutes is not None and req.minutes > 0:
            raise HTTPException(
                status_code=422,
                detail="Avoid activities cannot log positive duration minutes.",
            )
        if req.outcome == "kept":
            existing_day_entries = repo.list_time_entries(
                user.user_id,
                start_date=entry_date_str,
                end_date=entry_date_str,
                activity_id=activity.activity_id,
                include_undone=False,
            )
            existing_kept = next(
                (e for e in existing_day_entries if e.outcome == "kept"),
                None,
            )
            if existing_kept is not None:
                return _bind_deduplicated_idempotency_alias(
                    repo,
                    clock,
                    user,
                    canonical_entry=existing_kept,
                    category_id=resolved_category_id,
                    activity=activity,
                    task=task,
                    outcome="kept",
                    local_date=entry_date_str,
                    idempotency_key=req.idempotency_key,
                    started_at_iso=started_at_iso,
                    label=activity.title,
                )
            resolved_minutes = 0
            resolved_count = 1
        else:  # "slip"
            resolved_minutes = 0
            resolved_count = 0
    elif activity is not None and activity.kind == "duration":
        if req.outcome == "minimum":
            resolved_minutes = req.minutes if req.minutes is not None else 2
            if resolved_minutes <= 0:
                raise HTTPException(
                    status_code=422,
                    detail="Minimum version requires positive minutes.",
                )
            resolved_count = req.count_value or 0
        elif req.outcome == "done":
            if req.minutes is not None:
                if req.minutes <= 0:
                    raise HTTPException(
                        status_code=422,
                        detail="Duration log requires minutes > 0.",
                    )
                resolved_minutes = req.minutes
            elif timer_derived_minutes is not None:
                resolved_minutes = timer_derived_minutes
            else:
                existing_day = repo.list_time_entries(
                    user.user_id,
                    start_date=entry_date_str,
                    end_date=entry_date_str,
                    activity_id=activity.activity_id,
                    include_undone=False,
                )
                already_logged = sum(int(e.minutes) for e in existing_day)
                remaining_minutes = int(activity.daily_target) - already_logged
                if remaining_minutes <= 0 and existing_day:
                    return _bind_deduplicated_idempotency_alias(
                        repo,
                        clock,
                        user,
                        canonical_entry=existing_day[-1],
                        category_id=resolved_category_id,
                        activity=activity,
                        task=task,
                        outcome="done",
                        local_date=entry_date_str,
                        idempotency_key=req.idempotency_key,
                        started_at_iso=started_at_iso,
                        label=activity.title,
                    )
                resolved_minutes = max(1, remaining_minutes)
            resolved_count = req.count_value or 0
        else:  # "logged"
            raw_min = req.minutes if req.minutes is not None else timer_derived_minutes
            if raw_min is None or raw_min <= 0:
                raise HTTPException(
                    status_code=422,
                    detail="Duration log requires minutes > 0.",
                )
            resolved_minutes = raw_min
            resolved_count = req.count_value or 0
    elif activity is not None and activity.kind == "count":
        if req.outcome == "minimum":
            resolved_minutes = req.minutes if req.minutes is not None else 0
            resolved_count = req.count_value if req.count_value is not None else 0
        else:
            resolved_count = (
                req.count_value
                if req.count_value is not None
                else (int(activity.daily_target) if req.outcome == "done" else 1)
            )
            if resolved_count <= 0:
                raise HTTPException(
                    status_code=422,
                    detail="Count activity log requires count_value > 0.",
                )
            resolved_minutes = req.minutes or 0
    elif activity is not None and activity.kind == "yes_no":
        if req.outcome == "minimum":
            resolved_minutes = req.minutes if req.minutes is not None else 0
            resolved_count = req.count_value if req.count_value is not None else 0
        else:
            resolved_count = req.count_value if req.count_value is not None else 1
            resolved_minutes = req.minutes or 0
    else:
        raw_min = req.minutes if req.minutes is not None else timer_derived_minutes
        if raw_min is None or raw_min <= 0:
            raise HTTPException(
                status_code=422,
                detail="Category time entry requires minutes > 0.",
            )
        resolved_minutes = raw_min
        resolved_count = req.count_value or 0

    # 6. Persist atomically (`record_time_entry`), reconcile `ScoreEvent`s, and detect new PRs in one read pass
    today_local_str = user_today.isoformat()
    now_iso = clock.now_utc_iso()
    entry = TimeEntry(
        entry_id=next_monotonic_id("ent", suffix="p1" if eligible_for_points else "z0"),
        user_id=user.user_id,
        activity_id=activity.activity_id if activity is not None else None,
        task_id=task.task_id if task is not None else None,
        category_id=resolved_category_id,
        minutes=resolved_minutes,
        count_value=resolved_count,
        outcome=req.outcome,
        local_date=entry_date_str,
        logged_late=logged_late,
        source=req.source,
        idempotency_key=req.idempotency_key,
        started_at=started_at_iso,
        created_at=now_iso,
    )
    stored_entry, created = repo.record_time_entry(user.user_id, entry)
    label = (
        activity.title
        if activity is not None
        else (
            task.title
            if task is not None
            else (category.name if category is not None else "Activity")
        )
    )
    if not created:
        canonical_stored = _assert_log_idempotency_binding(repo, user.user_id, stored_entry, req)
        total_pts = repo.sum_score_points(user.user_id)
        identity_vote, next_stacked = _compute_post_log_atomic_feedback(
            repo,
            user_id=user.user_id,
            activity=activity,
            entry=canonical_stored,
            today_local=today_local_str,
        )
        return LogEntryResponse(
            entry=canonical_stored,
            deduplicated=True,
            logged_late=canonical_stored.logged_late,
            points_awarded=0,
            total_points=total_pts,
            new_records=[],
            praise_message=format_praise_message(
                label=label,
                minutes=canonical_stored.minutes,
                outcome=canonical_stored.outcome,
                points_awarded=0,
                total_points=total_pts,
                tone=user.tone,
            ),
            identity_vote=identity_vote,
            next_stacked_activity=next_stacked,
        )

    prior_day_event_ids = {
        ev.event_id
        for ev in repo.list_score_events(
            user.user_id,
            start_date=stored_entry.local_date,
            end_date=stored_entry.local_date,
        )
    }
    points_awarded = scoring_service.award_points_for_entry(
        repo,
        user,
        stored_entry,
        activity,
        eligible_for_points=eligible_for_points,
        now_iso=now_iso,
    )
    total_pts = repo.sum_score_points(user.user_id)
    new_records = scoring_service.compute_new_records_after_mutation(
        repo,
        clock,
        user,
        stored_entry=stored_entry,
        prior_day_event_ids=prior_day_event_ids,
        today_local=today_local_str,
    )
    identity_vote, next_stacked = _compute_post_log_atomic_feedback(
        repo,
        user_id=user.user_id,
        activity=activity,
        entry=stored_entry,
        today_local=today_local_str,
    )
    return LogEntryResponse(
        entry=stored_entry,
        deduplicated=False,
        logged_late=logged_late,
        points_awarded=points_awarded,
        total_points=total_pts,
        new_records=new_records,
        praise_message=format_praise_message(
            label=label,
            minutes=stored_entry.minutes,
            outcome=stored_entry.outcome,
            points_awarded=points_awarded,
            total_points=total_pts,
            tone=user.tone,
        ),
        identity_vote=identity_vote,
        next_stacked_activity=next_stacked,
    )


def undo_time_entry(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    entry_id: str,
) -> UndoEntryResponse:
    """Soft-voids a user-owned `TimeEntry`, decrements `DailyRollup`, and appends compensating `ScoreEvent`s."""
    try:
        safe_eid = validate_safe_id(entry_id, field_name="entry_id")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Time entry not found.") from exc

    now_iso = clock.now_utc_iso()
    result = repo.mark_time_entry_undone(user.user_id, safe_eid, now_iso)
    if result is None:
        raise HTTPException(status_code=404, detail="Time entry not found.")

    undone_entry, newly_undone = result
    if not newly_undone:
        return UndoEntryResponse(
            undone_entry_id=safe_eid,
            points_reversed=0,
            total_points=repo.sum_score_points(user.user_id),
        )

    if undone_entry.task_id is not None:
        remaining_task_entries = repo.list_time_entries(
            user.user_id,
            task_id=undone_entry.task_id,
            include_undone=False,
        )
        if not any(e.source == "task_complete" for e in remaining_task_entries):
            linked_task = repo.get_task(user.user_id, undone_entry.task_id)
            if linked_task is not None and linked_task.status == "done":
                repo.upsert_task(
                    user.user_id,
                    linked_task.model_copy(
                        update={
                            "status": "todo",
                            "completed_at": None,
                            "completed_local_date": None,
                        }
                    ),
                )

    points_reversed = scoring_service.reverse_points_for_undone_entry(
        repo,
        user,
        undone_entry,
        now_iso=now_iso,
    )
    total_pts = repo.sum_score_points(user.user_id)
    return UndoEntryResponse(
        undone_entry_id=safe_eid,
        points_reversed=points_reversed,
        total_points=total_pts,
    )


def create_task(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    req: TaskCreateRequest,
) -> TaskResponse:
    """Creates a `Task` validating optional `category_id` (`422`), `goal_id` (`404`), and `phase_id` (`422`)."""
    category = _require_owned_category(repo, user.user_id, req.category_id)
    goal = None
    if req.goal_id is not None:
        goal = repo.get_goal(user.user_id, req.goal_id)
        if goal is None:
            raise HTTPException(status_code=404, detail="Goal not found.")

    resolved_phase_label = req.phase_label
    if req.phase_id is not None:
        if goal is None:
            raise HTTPException(status_code=422, detail="phase_id requires goal_id.")
        matched_phase = next(
            (p for p in goal.phases if p.phase_id == req.phase_id),
            None,
        )
        if matched_phase is None:
            raise HTTPException(
                status_code=422,
                detail="Unknown phase_id for the specified goal.",
            )
        if not resolved_phase_label:
            resolved_phase_label = matched_phase.title

    user_today_str = clock.today_local(user.timezone)
    planned_date = req.planned_date or req.due_date or user_today_str
    due_date = req.due_date or planned_date

    if req.is_hard_task:
        for existing_task in repo.list_tasks(user.user_id):
            if existing_task.status == "archived" or not existing_task.is_hard_task:
                continue
            eff_date = existing_task.planned_date or existing_task.due_date
            if (existing_task.status == "todo" and eff_date == planned_date) or (
                existing_task.status == "done"
                and existing_task.completed_local_date == planned_date
            ):
                raise HTTPException(
                    status_code=422,
                    detail=f"Only one daily hard task is allowed for {planned_date}.",
                )

    task = Task(
        user_id=user.user_id,
        category_id=category.category_id if category is not None else None,
        goal_id=goal.goal_id if goal is not None else None,
        phase_id=req.phase_id,
        phase_label=resolved_phase_label,
        title=req.title,
        notes=req.notes,
        due_date=due_date,
        planned_date=planned_date,
        estimated_minutes=req.estimated_minutes,
        is_hard_task=req.is_hard_task,
        created_at=clock.now_utc_iso(),
    )
    stored = repo.upsert_task(user.user_id, task)
    return TaskResponse(task=stored)


def complete_task(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    task_id: str,
    req: TaskCompleteRequest,
) -> TaskCompleteResponse:
    """Marks a user-owned `Task` complete, records its `TimeEntry`, and awards `10` (or `2x` hard-task) points."""
    try:
        safe_tid = validate_safe_id(task_id, field_name="task_id")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Task not found.") from exc

    task = repo.get_task(user.user_id, safe_tid)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    explicit_idem_key: str | None = None
    if req.idempotency_key is not None and req.idempotency_key != "":
        try:
            explicit_idem_key = validate_safe_text(
                req.idempotency_key,
                field_name="idempotency_key",
                max_length=128,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    existing_idem = (
        repo.get_time_entry_by_idempotency_key(user.user_id, explicit_idem_key)
        if explicit_idem_key is not None
        else None
    )
    if existing_idem is not None:
        existing_idem = _unwrap_dedup_alias(repo, user.user_id, existing_idem)
        if existing_idem.task_id != task.task_id or existing_idem.source != "task_complete":
            raise HTTPException(
                status_code=422,
                detail="idempotency_key is already bound to a different entry.",
            )

    if existing_idem is not None or task.status == "done":
        entry = existing_idem
        if entry is None:
            prior_entries = repo.list_time_entries(user.user_id, task_id=task.task_id)
            completion_entries = [e for e in prior_entries if e.source == "task_complete"]
            entry = (
                completion_entries[-1]
                if completion_entries
                else (prior_entries[-1] if prior_entries else None)
            )
            if entry is None:
                all_prior = repo.list_time_entries(
                    user.user_id,
                    task_id=task.task_id,
                    include_undone=True,
                )
                entry = all_prior[-1] if all_prior else None
        if entry is not None:
            if (
                existing_idem is None
                and explicit_idem_key is not None
                and explicit_idem_key != entry.idempotency_key
            ):
                aliased = _bind_deduplicated_idempotency_alias(
                    repo,
                    clock,
                    user,
                    canonical_entry=entry,
                    category_id=task.category_id,
                    activity=None,
                    task=task,
                    outcome="done",
                    local_date=entry.local_date,
                    idempotency_key=explicit_idem_key,
                    started_at_iso=None,
                    label=task.title,
                )
                return TaskCompleteResponse(
                    task=task,
                    entry=aliased.entry,
                    points_awarded=0,
                    total_points=aliased.total_points,
                    new_records=[],
                    praise_message=aliased.praise_message,
                )
            total_pts = repo.sum_score_points(user.user_id)
            return TaskCompleteResponse(
                task=task,
                entry=entry,
                points_awarded=0,
                total_points=total_pts,
                new_records=[],
                praise_message=format_praise_message(
                    label=task.title,
                    minutes=entry.minutes,
                    outcome="done",
                    points_awarded=0,
                    total_points=total_pts,
                    tone=user.tone,
                ),
            )

    if task.status == "archived":
        raise HTTPException(status_code=422, detail="Cannot complete an archived task.")

    idem_key = (
        explicit_idem_key
        if explicit_idem_key is not None
        else next_monotonic_id("tcomp")
    )

    user_today_str = clock.today_local(user.timezone)
    now_iso = clock.now_utc_iso()
    actual_minutes = (
        req.actual_minutes
        if req.actual_minutes is not None
        else int(task.estimated_minutes)
    )
    entry = TimeEntry(
        entry_id=next_monotonic_id("ent", suffix="p1"),
        user_id=user.user_id,
        activity_id=None,
        task_id=task.task_id,
        category_id=task.category_id,
        minutes=actual_minutes,
        count_value=0,
        outcome="done",
        local_date=user_today_str,
        logged_late=False,
        source="task_complete",
        idempotency_key=idem_key,
        created_at=now_iso,
    )
    stored_entry, created = repo.record_time_entry(user.user_id, entry)
    if not created:
        stored_entry = _unwrap_dedup_alias(repo, user.user_id, stored_entry)
        if stored_entry.task_id != task.task_id or stored_entry.source != "task_complete":
            raise HTTPException(
                status_code=422,
                detail="idempotency_key is already bound to a different entry.",
            )
        updated_task = repo.get_task(user.user_id, task.task_id) or task
    else:
        updated_task = task.model_copy(
            update={
                "status": "done",
                "completed_at": now_iso,
                "completed_local_date": user_today_str,
            }
        )
        repo.upsert_task(user.user_id, updated_task)
    prior_day_event_ids = (
        {
            ev.event_id
            for ev in repo.list_score_events(
                user.user_id,
                start_date=user_today_str,
                end_date=user_today_str,
            )
        }
        if created
        else set()
    )
    points_awarded = (
        scoring_service.award_task_completion_points(
            repo,
            user.user_id,
            updated_task,
            stored_entry,
            user_today_str,
            now_iso,
        )
        if created
        else 0
    )
    total_pts = repo.sum_score_points(user.user_id)
    new_records = (
        scoring_service.compute_new_records_after_mutation(
            repo,
            clock,
            user,
            stored_entry=stored_entry,
            prior_day_event_ids=prior_day_event_ids,
            today_local=user_today_str,
            previous_task=task,
        )
        if created
        else []
    )
    return TaskCompleteResponse(
        task=updated_task,
        entry=stored_entry,
        points_awarded=points_awarded,
        total_points=total_pts,
        new_records=new_records,
        praise_message=format_praise_message(
            label=updated_task.title,
            minutes=stored_entry.minutes,
            outcome="done",
            points_awarded=points_awarded,
            total_points=total_pts,
            tone=user.tone,
        ),
    )


def postpone_task(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    task_id: str,
    req: TaskPostponeRequest,
) -> TaskResponse:
    """Records a required `PostponeReasonCode`, increments `carry_over_count`, and shifts `planned_date`."""
    try:
        safe_tid = validate_safe_id(task_id, field_name="task_id")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Task not found.") from exc

    task = repo.get_task(user.user_id, safe_tid)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.status != "todo":
        raise HTTPException(
            status_code=422,
            detail="Only open 'todo' tasks can be postponed.",
        )

    now_iso = clock.now_utc_iso()
    from_date = task.planned_date or task.due_date
    record = PostponementRecord(
        postponed_at=now_iso,
        from_date=from_date,
        to_date=req.to_date,
        reason_code=req.reason_code,
    )

    if task.is_hard_task:
        all_user_tasks = repo.list_tasks(user.user_id)
        for other in all_user_tasks:
            if (
                other.task_id != task.task_id
                and other.status == "done"
                and other.is_hard_task
                and other.completed_local_date == req.to_date
            ):
                raise HTTPException(
                    status_code=422,
                    detail=f"Only one daily hard task is allowed for {req.to_date}.",
                )
        for other in all_user_tasks:
            other_eff = other.planned_date or other.due_date
            if (
                other.task_id != task.task_id
                and other.status == "todo"
                and other.is_hard_task
                and other_eff == req.to_date
            ):
                repo.upsert_task(
                    user.user_id,
                    other.model_copy(update={"is_hard_task": False}),
                )

    updated = task.model_copy(
        update={
            "planned_date": req.to_date,
            "carry_over_count": int(task.carry_over_count) + 1,
            "postponements": [*task.postponements, record],
        }
    )
    stored = repo.upsert_task(user.user_id, updated)
    return TaskResponse(task=stored)


def handle_hard_timer(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    task_id: str,
    req: HardTimerRequest,
) -> HardTimerResponse:
    """Starts or finishes the timestamp-based 10-minute (`>=600s`) hard-task start timer without background ticks."""
    try:
        safe_tid = validate_safe_id(task_id, field_name="task_id")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Task not found.") from exc

    task = repo.get_task(user.user_id, safe_tid)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if not task.is_hard_task:
        raise HTTPException(
            status_code=422,
            detail="10-minute start timer requires is_hard_task=True.",
        )

    now_dt = clock.now_utc()
    now_iso = format_utc_iso(now_dt)

    if req.action == "start":
        if req.started_at is not None:
            try:
                parsed_start = parse_utc_timestamp(req.started_at)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="Invalid started_at timestamp.") from exc
            if (parsed_start - now_dt).total_seconds() > 0.0:
                raise HTTPException(
                    status_code=422,
                    detail="started_at cannot be in the future.",
                )
            start_iso = format_utc_iso(parsed_start)
        else:
            start_iso = task.hard_timer_started_at or now_iso

        updated = task.model_copy(update={"hard_timer_started_at": start_iso})
        stored = repo.upsert_task(user.user_id, updated)
        elapsed = max(0.0, (now_dt - parse_utc_timestamp(start_iso)).total_seconds())
        return HardTimerResponse(
            task=stored,
            elapsed_seconds=elapsed,
            timer_completed=stored.hard_timer_completed_at is not None,
            points_awarded=0,
        )

    # req.action == "finish"
    raw_start = task.hard_timer_started_at or req.started_at
    if raw_start is None:
        raise HTTPException(
            status_code=422,
            detail="Hard-task timer has not been started.",
        )
    try:
        start_dt = parse_utc_timestamp(raw_start)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid started_at timestamp.") from exc
    if (start_dt - now_dt).total_seconds() > 0.0:
        raise HTTPException(
            status_code=422,
            detail="started_at cannot be in the future.",
        )

    elapsed = max(0.0, (now_dt - start_dt).total_seconds())
    if elapsed < HARD_TIMER_REQUIRED_SECONDS:
        return HardTimerResponse(
            task=task,
            elapsed_seconds=elapsed,
            timer_completed=False,
            points_awarded=0,
        )

    if task.hard_timer_completed_at is not None:
        return HardTimerResponse(
            task=task,
            elapsed_seconds=elapsed,
            timer_completed=True,
            points_awarded=0,
        )

    updated = task.model_copy(
        update={
            "hard_timer_started_at": format_utc_iso(start_dt),
            "hard_timer_completed_at": now_iso,
        }
    )
    stored = repo.upsert_task(user.user_id, updated)
    local_date = clock.today_local(user.timezone)
    points_awarded = scoring_service.award_hard_timer_bonus(
        repo,
        user.user_id,
        stored,
        local_date,
        now_iso,
    )
    return HardTimerResponse(
        task=stored,
        elapsed_seconds=elapsed,
        timer_completed=True,
        points_awarded=points_awarded,
    )
