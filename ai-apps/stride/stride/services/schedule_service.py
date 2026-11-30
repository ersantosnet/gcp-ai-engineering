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
"""Weekly capacity normalization, v2 planned-activity upserts, Check-ins hub aggregation, and Sunday weekly review."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta

from pydantic import ValidationError

from stride.clock import Clock, parse_iso_date, parse_utc_timestamp, validate_timezone
from stride.config import AppConfig
from stride.models import (
    ALL_POSTPONE_REASON_CODES,
    Activity,
    ActivityUpsertRequest,
    CheckinsResponse,
    DueCheckpointItem,
    FrequencyRule,
    Goal,
    GoalDraftHabit,
    GoalDraftTask,
    GoalPhase,
    GoldilocksSuggestion,
    HabitDaySummary,
    HabitMonthRollup,
    ObjectiveExecutionRow,
    RawCheckinsPeriodLiteral,
    RawPostponeReasonLiteral,
    ReviewDigestSummary,
    ScheduleModeType,
    Task,
    User,
    WeekdayMissHotspot,
    WeeklyCapacitySummary,
    WeeklyReview,
    WeeklyReviewRequest,
    WeeklyReviewV2Response,
    new_id,
    validate_safe_id,
)
from stride.services.consistency_service import (
    EffectiveHabitSpec,
    compute_activity_period_stats,
    evaluate_miss_twice_state,
    half_up_round_pct,
    normalize_activity_day_summaries,
    resolve_effective_habit_spec,
    round_half_up,
)
from stride.services.diagnostics_service import (
    compute_objective_execution_audit,
    compute_objective_verdict,
    resolve_metric_value_and_pace,
)
from stride.storage.base import StrideRepository

CHECK_ACTIVITY_WEIGHT_MINUTES: int = 15
WEEKDAY_LABELS: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
FLEXIBLE_SCHEDULE_MODES: frozenset[ScheduleModeType] = frozenset(
    {"times_per_week", "every_n_days", "times_per_month"}
)


class ScheduleValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


class ResourceNotFoundError(LookupError):
    """Missing or cross-tenant entity lookup error mapped to HTTP 404."""


def _coerce_date(value: date | str) -> date:
    return value if isinstance(value, date) else parse_iso_date(value)


def _round_to_5(value: float) -> int:
    return int(round_half_up(value / 5.0) * 5)


def _resolve_optional_text_upsert(
    incoming: str | None,
    existing_val: str | None,
) -> str:
    if incoming is None:
        return existing_val if existing_val is not None else ""
    return incoming


def resolve_week_monday(today_date: date, week_start: str | None) -> date:
    """Resolves the ISO Monday (`weekday == 0`) for `week_start` (or `today_date` when omitted)."""
    if week_start is not None and week_start.strip():
        try:
            parsed = parse_iso_date(week_start)
        except ValueError as exc:
            raise ScheduleValidationError(str(exc)) from exc
        return parsed - timedelta(days=parsed.weekday())
    return today_date - timedelta(days=today_date.weekday())


def resolve_checkins_period_bounds(
    period: RawCheckinsPeriodLiteral,
    today_date: date,
    week_monday: date,
) -> tuple[date, date]:
    """Resolves inclusive `[start_date, end_date]` for all 4 Check-ins windows."""
    if period == "this_week":
        return week_monday, week_monday + timedelta(days=6)
    if period == "last_7_days":
        return today_date - timedelta(days=6), today_date
    if period == "last_14_days":
        return today_date - timedelta(days=13), today_date
    if period == "last_30_days":
        return today_date - timedelta(days=29), today_date
    raise ScheduleValidationError(f"Unsupported check-ins period: {period!r}")


def _phases_for_activity(
    activity: Activity,
    goals_by_id: Mapping[str, Goal],
) -> Sequence[GoalPhase]:
    if activity.goal_id is not None and activity.goal_id in goals_by_id:
        return goals_by_id[activity.goal_id].phases
    for goal in goals_by_id.values():
        if activity.activity_id in goal.linked_activity_ids:
            return goal.phases
    return ()


def _normalize_mode_weekly_minutes(
    *,
    schedule_mode: ScheduleModeType,
    frequency_target: int | None,
    schedule_days: Sequence[int],
    session_minutes: int,
) -> int:
    if session_minutes <= 0:
        return 0
    if schedule_mode == "fixed_days":
        return len(schedule_days) * session_minutes
    if schedule_mode == "times_per_week":
        sessions = int(frequency_target) if frequency_target is not None else len(schedule_days)
        return max(0, sessions) * session_minutes
    if schedule_mode == "every_n_days":
        interval = max(1, int(frequency_target) if frequency_target is not None else 2)
        return round((7.0 / interval) * session_minutes)
    if schedule_mode == "times_per_month":
        monthly_sessions = max(1, int(frequency_target) if frequency_target is not None else 4)
        return round((monthly_sessions * 12.0 / 52.0) * session_minutes)
    raise ScheduleValidationError(f"Unsupported schedule_mode: {schedule_mode!r}")


def weekly_commitment_minutes(
    activity: Activity | GoalDraftHabit,
    goal_phases: Sequence[GoalPhase] = (),
    week_monday: date | str | None = None,
) -> int:
    """Computes normalized weekly commitment minutes across all 4 recurrence modes (`A-32`).

    - Archived or `paused` activities contribute `0` minutes.
    - Duration habits (`kind == 'duration'` or `target_unit == 'minutes'`) use `spec.daily_target`;
      check-style habits (`count`, `yes_no`, `avoid`) use `15` minutes (`CHECK_ACTIVITY_WEIGHT_MINUTES`).
    """
    if isinstance(activity, Activity):
        if activity.archived or activity.habit_state == "paused":
            return 0
        if week_monday is not None:
            spec = resolve_effective_habit_spec(activity, goal_phases, week_monday)
        else:
            spec = EffectiveHabitSpec(
                daily_target=1 if activity.kind in ("yes_no", "avoid") else int(activity.daily_target),
                schedule_mode=activity.schedule_mode,
                frequency_target=activity.frequency_target,
                schedule_days=tuple(int(d) for d in activity.schedule_days),
            )
        is_time_based = (
            activity.kind == "duration"
            or activity.target_unit.strip().lower() == "minutes"
        )
        session_minutes = (
            int(spec.daily_target) if is_time_based else CHECK_ACTIVITY_WEIGHT_MINUTES
        )
        return _normalize_mode_weekly_minutes(
            schedule_mode=spec.schedule_mode,
            frequency_target=spec.frequency_target,
            schedule_days=spec.schedule_days,
            session_minutes=session_minutes,
        )

    is_time_based = (
        activity.kind == "duration"
        or activity.target_unit.strip().lower() == "minutes"
    )
    session_minutes = (
        int(activity.daily_target) if is_time_based else CHECK_ACTIVITY_WEIGHT_MINUTES
    )
    return _normalize_mode_weekly_minutes(
        schedule_mode=activity.schedule_mode,
        frequency_target=activity.frequency_target,
        schedule_days=activity.schedule_days,
        session_minutes=session_minutes,
    )


def compute_weekly_capacity_summary(
    repo: StrideRepository,
    user: User,
    week_monday: date | str,
    *,
    extra_habits: Sequence[Activity | GoalDraftHabit] = (),
    extra_tasks: Sequence[Task | GoalDraftTask] = (),
    goals_by_id: Mapping[str, Goal] | None = None,
) -> WeeklyCapacitySummary:
    """Computes total weekly habit + current-week task commitment vs optional `weekly_capacity_hours`."""
    mon_dt = _coerce_date(week_monday)
    mon_dt = mon_dt - timedelta(days=mon_dt.weekday())
    sun_dt = mon_dt + timedelta(days=6)
    monday_iso = mon_dt.isoformat()
    sunday_iso = sun_dt.isoformat()

    resolved_goals = (
        goals_by_id
        if goals_by_id is not None
        else {g.goal_id: g for g in repo.list_goals(user.user_id, include_archived=True)}
    )
    active_activities = repo.list_activities(user.user_id, include_archived=False)
    existing_ids = {a.activity_id for a in active_activities}

    habit_minutes = 0
    for act in active_activities:
        phases = _phases_for_activity(act, resolved_goals)
        habit_minutes += weekly_commitment_minutes(act, phases, mon_dt)

    for extra in extra_habits:
        if isinstance(extra, Activity):
            if extra.activity_id in existing_ids:
                continue
            phases = _phases_for_activity(extra, resolved_goals)
            habit_minutes += weekly_commitment_minutes(extra, phases, mon_dt)
        else:
            habit_minutes += weekly_commitment_minutes(extra)

    todo_tasks = repo.list_tasks(user.user_id, status="todo")
    existing_task_ids = {t.task_id for t in todo_tasks}
    task_minutes = 0

    for task in todo_tasks:
        eff_date = task.planned_date or task.due_date
        if eff_date is not None and monday_iso <= eff_date <= sunday_iso:
            task_minutes += int(task.estimated_minutes)

    for extra_task in extra_tasks:
        if isinstance(extra_task, Task):
            if extra_task.task_id in existing_task_ids or extra_task.status != "todo":
                continue
            eff_date = extra_task.planned_date or extra_task.due_date
        else:
            eff_date = extra_task.planned_date or extra_task.due_date
        if eff_date is not None and monday_iso <= eff_date <= sunday_iso:
            task_minutes += int(extra_task.estimated_minutes)

    total_committed_minutes = habit_minutes + task_minutes
    total_committed_hours = round(total_committed_minutes / 60.0, 2)

    weekly_capacity_hours = (
        float(user.weekly_capacity_hours) if user.weekly_capacity_hours is not None else None
    )
    if weekly_capacity_hours is not None:
        weekly_capacity_minutes: int | None = round_half_up(weekly_capacity_hours * 60.0)
        over_by_minutes = max(0, total_committed_minutes - weekly_capacity_minutes)
        over_capacity = total_committed_minutes > weekly_capacity_minutes
        if over_capacity:
            over_hours = round(over_by_minutes / 60.0, 1)
            warning_message = (
                f"Weekly commitment is {total_committed_hours:.1f} h/wk vs. your "
                f"{weekly_capacity_hours:.1f} h/wk capacity (+{over_hours:.1f} h). "
                "Consider trimming a target or keeping as-is."
            )
        else:
            warning_message = ""
    else:
        weekly_capacity_minutes = None
        over_by_minutes = 0
        over_capacity = False
        warning_message = ""

    return WeeklyCapacitySummary(
        week_start_date=monday_iso,
        habit_minutes=habit_minutes,
        task_minutes=task_minutes,
        total_committed_minutes=total_committed_minutes,
        total_committed_hours=total_committed_hours,
        weekly_capacity_hours=weekly_capacity_hours,
        weekly_capacity_minutes=weekly_capacity_minutes,
        over_capacity=over_capacity,
        over_by_minutes=over_by_minutes,
        warning_message=warning_message,
    )


def append_effective_frequency_rule(
    existing: Activity,
    *,
    effective_date: str,
    schedule_mode: ScheduleModeType,
    frequency_target: int | None,
    schedule_days: Sequence[int],
    daily_target: int,
) -> list[FrequencyRule]:
    """Appends (or replaces same-day) `FrequencyRule` while keeping all earlier rules strictly immutable.

    When an existing activity has no historical baseline rule prior to `effective_date` and
    `existing.created_local_date < effective_date`, seeds the baseline rule at `created_local_date`
    first so earlier weeks are never retroactively altered.
    """
    prior_rules = [
        rule for rule in existing.frequency_history if rule.effective_date < effective_date
    ]
    future_rules = [
        rule for rule in existing.frequency_history if rule.effective_date > effective_date
    ]
    if not prior_rules and existing.created_local_date < effective_date:
        prior_rules.append(
            FrequencyRule(
                effective_date=existing.created_local_date,
                schedule_mode=existing.schedule_mode,
                frequency_target=existing.frequency_target,
                schedule_days=list(existing.schedule_days),
                daily_target=1 if existing.kind in ("yes_no", "avoid") else int(existing.daily_target),
            )
        )
    new_rule = FrequencyRule(
        effective_date=effective_date,
        schedule_mode=schedule_mode,
        frequency_target=frequency_target,
        schedule_days=list(schedule_days),
        daily_target=1 if existing.kind in ("yes_no", "avoid") else int(daily_target),
    )
    combined = [*prior_rules, new_rule, *future_rules]
    combined.sort(key=lambda r: r.effective_date)
    return combined


def upsert_planned_activity(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    req: ActivityUpsertRequest,
) -> Activity:
    """Creates or updates a v2 `Activity` with optional `category_id`/`goal_id`, 4 modes, and immutable `frequency_history`."""
    existing: Activity | None = None
    if req.activity_id is not None:
        existing = repo.get_activity(user.user_id, req.activity_id)
        if existing is None:
            raise ResourceNotFoundError("Activity not found.")

    # Optional category_id ownership check (`404` if non-None & not owned; `422` if archived on create)
    if req.category_id is None:
        resolved_cat_id: str | None = existing.category_id if existing is not None else None
    elif req.category_id == "":
        resolved_cat_id = None
    else:
        cat = repo.get_category(user.user_id, req.category_id)
        if cat is None:
            raise ResourceNotFoundError(f"Category '{req.category_id}' not found.")
        if existing is None and cat.archived:
            raise ScheduleValidationError("Cannot create an activity in an archived category.")
        resolved_cat_id = cat.category_id

    # Optional goal_id ownership check (`404` if non-None & not owned)
    target_goal: Goal | None = None
    if req.goal_id is None:
        resolved_goal_id: str | None = existing.goal_id if existing is not None else None
        if resolved_goal_id is not None:
            target_goal = repo.get_goal(user.user_id, resolved_goal_id)
    elif req.goal_id == "":
        resolved_goal_id = None
    else:
        target_goal = repo.get_goal(user.user_id, req.goal_id)
        if target_goal is None:
            raise ResourceNotFoundError(f"Goal '{req.goal_id}' not found.")
        resolved_goal_id = target_goal.goal_id

    target_id = existing.activity_id if existing is not None else new_id("act")

    # Preserve-on-None vs ""-clear for cue_time, stack_after_activity_id, recovery_until_date
    if req.cue_time is None:
        resolved_cue_time = existing.cue_time if existing is not None else None
    elif req.cue_time == "":
        resolved_cue_time = None
    else:
        resolved_cue_time = req.cue_time

    if req.recovery_until_date is None:
        resolved_recovery = existing.recovery_until_date if existing is not None else None
    elif req.recovery_until_date == "":
        resolved_recovery = None
    else:
        resolved_recovery = req.recovery_until_date

    if req.stack_after_activity_id is None:
        resolved_stack_id = (
            existing.stack_after_activity_id if existing is not None else None
        )
    elif req.stack_after_activity_id == "":
        resolved_stack_id = None
    else:
        resolved_stack_id = req.stack_after_activity_id

    if (
        req.stack_after_activity_id is not None
        and req.stack_after_activity_id != ""
    ):
        assert resolved_stack_id is not None
        if resolved_stack_id == target_id:
            raise ScheduleValidationError("An activity cannot stack after itself.")
        anchor = repo.get_activity(user.user_id, resolved_stack_id)
        if anchor is None:
            raise ResourceNotFoundError(
                f"Stack anchor activity '{resolved_stack_id}' not found."
            )
        if anchor.archived:
            raise ScheduleValidationError("Cannot stack after an archived activity.")

    if resolved_stack_id is not None:
        if resolved_stack_id == target_id:
            raise ScheduleValidationError("An activity cannot stack after itself.")
        all_acts = {
            a.activity_id: a
            for a in repo.list_activities(user.user_id, include_archived=True)
        }
        visited: set[str] = {target_id}
        cur_id: str | None = resolved_stack_id
        while cur_id is not None:
            if cur_id in visited:
                raise ScheduleValidationError("Habit stack cannot form a cycle.")
            visited.add(cur_id)
            cur_act = all_acts.get(cur_id)
            cur_id = cur_act.stack_after_activity_id if cur_act is not None else None

    today_local = clock.today_local(user.timezone)
    now_iso = clock.now_utc_iso()
    fields_set = req.model_fields_set

    resolved_target = 1 if req.kind in ("yes_no", "avoid") else int(req.daily_target)
    if existing is None:
        resolved_mode: ScheduleModeType = req.schedule_mode or "fixed_days"
        resolved_freq: int | None = req.frequency_target
        resolved_days = list(req.schedule_days)
        resolved_habit_state = req.habit_state or "building"
        resolved_anchor = (
            req.cycle_anchor_date
            if req.cycle_anchor_date is not None
            else (today_local if resolved_mode == "every_n_days" else None)
        )
        try:
            initial_rule = FrequencyRule(
                effective_date=today_local,
                schedule_mode=resolved_mode,
                frequency_target=resolved_freq,
                schedule_days=resolved_days,
                daily_target=resolved_target,
            )
        except (ValidationError, ValueError) as exc:
            raise ScheduleValidationError(str(exc)) from exc
        resolved_history = [initial_rule]
    else:
        resolved_mode = (
            req.schedule_mode if req.schedule_mode is not None else existing.schedule_mode
        )
        if "frequency_target" in fields_set:
            resolved_freq = req.frequency_target
        elif resolved_mode != existing.schedule_mode and resolved_mode == "fixed_days":
            resolved_freq = None
        else:
            resolved_freq = existing.frequency_target

        if "schedule_days" in fields_set:
            resolved_days = list(req.schedule_days)
        else:
            resolved_days = list(existing.schedule_days)

        resolved_habit_state = (
            req.habit_state if req.habit_state is not None else existing.habit_state
        )

        # Re-anchor cycle_anchor_date on every_n_days interval edit or resume from paused (A-04)
        resumed_from_paused = (
            existing.habit_state == "paused" and resolved_habit_state != "paused"
        )
        interval_changed = (
            resolved_mode == "every_n_days"
            and (
                existing.schedule_mode != "every_n_days"
                or resolved_freq != existing.frequency_target
            )
        )
        if req.cycle_anchor_date is not None:
            resolved_anchor = req.cycle_anchor_date
        elif resolved_mode == "every_n_days" and (resumed_from_paused or interval_changed):
            resolved_anchor = today_local
        else:
            resolved_anchor = existing.cycle_anchor_date

        # Compare against current effective spec on today_local to decide whether to append a new FrequencyRule
        existing_phases = target_goal.phases if target_goal is not None else ()
        current_spec = resolve_effective_habit_spec(existing, existing_phases, today_local)
        spec_changed = (
            resolved_mode != current_spec.schedule_mode
            or resolved_freq != current_spec.frequency_target
            or tuple(resolved_days) != current_spec.schedule_days
            or resolved_target != current_spec.daily_target
        )
        if spec_changed:
            try:
                resolved_history = append_effective_frequency_rule(
                    existing,
                    effective_date=today_local,
                    schedule_mode=resolved_mode,
                    frequency_target=resolved_freq,
                    schedule_days=resolved_days,
                    daily_target=resolved_target,
                )
            except (ValidationError, ValueError) as exc:
                raise ScheduleValidationError(str(exc)) from exc
        else:
            resolved_history = list(existing.frequency_history)

    resolved_if_then = (
        list(req.if_then_plans)
        if req.if_then_plans is not None
        else (list(existing.if_then_plans) if existing is not None else [])
    )
    resolved_planned_days = (
        list(req.planned_week_days)
        if req.planned_week_days is not None
        else (list(existing.planned_week_days) if existing is not None else [])
    )
    resolved_quick_increments = (
        [int(x) for x in req.quick_increments]
        if "quick_increments" in fields_set and req.quick_increments is not None
        else (
            list(existing.quick_increments)
            if existing is not None and existing.kind == req.kind
            else [int(x) for x in (req.quick_increments or [])]
        )
    )

    try:
        activity = Activity(
            activity_id=target_id,
            user_id=user.user_id,
            category_id=resolved_cat_id,
            goal_id=resolved_goal_id,
            title=req.title,
            kind=req.kind,
            daily_target=resolved_target,
            target_unit=_resolve_optional_text_upsert(
                req.target_unit,
                existing.target_unit if existing is not None else None,
            ),
            schedule_mode=resolved_mode,
            frequency_target=resolved_freq,
            schedule_days=resolved_days,
            cycle_anchor_date=resolved_anchor,
            frequency_history=resolved_history,
            quick_increments=resolved_quick_increments,
            minimum_version=_resolve_optional_text_upsert(
                req.minimum_version,
                existing.minimum_version if existing is not None else None,
            ),
            if_then_plans=resolved_if_then,
            planned_week_days=resolved_planned_days,
            habit_state=resolved_habit_state,
            recovery_until_date=resolved_recovery,
            identity_label=_resolve_optional_text_upsert(
                req.identity_label,
                existing.identity_label if existing is not None else None,
            ),
            cue_time=resolved_cue_time,
            cue_location=_resolve_optional_text_upsert(
                req.cue_location,
                existing.cue_location if existing is not None else None,
            ),
            stack_after_activity_id=resolved_stack_id,
            stack_after_text=_resolve_optional_text_upsert(
                req.stack_after_text,
                existing.stack_after_text if existing is not None else None,
            ),
            reward_bundle=_resolve_optional_text_upsert(
                req.reward_bundle,
                existing.reward_bundle if existing is not None else None,
            ),
            friction_plan=_resolve_optional_text_upsert(
                req.friction_plan,
                existing.friction_plan if existing is not None else None,
            ),
            created_local_date=(
                existing.created_local_date if existing is not None else today_local
            ),
            archived=req.archived,
            created_at=existing.created_at if existing is not None else now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise ScheduleValidationError(str(exc)) from exc

    saved = repo.upsert_activity(user.user_id, activity)

    # Keep Goal.linked_activity_ids synchronized cleanly when goal_id is set or changed
    if target_goal is not None and saved.activity_id not in target_goal.linked_activity_ids:
        updated_goal = target_goal.model_copy(
            update={"linked_activity_ids": [*target_goal.linked_activity_ids, saved.activity_id]}
        )
        repo.upsert_goal(user.user_id, updated_goal)
    if (
        existing is not None
        and existing.goal_id is not None
        and existing.goal_id != resolved_goal_id
    ):
        old_goal = repo.get_goal(user.user_id, existing.goal_id)
        if old_goal is not None and saved.activity_id in old_goal.linked_activity_ids:
            cleaned_ids = [aid for aid in old_goal.linked_activity_ids if aid != saved.activity_id]
            repo.upsert_goal(
                user.user_id,
                old_goal.model_copy(update={"linked_activity_ids": cleaned_ids}),
            )

    return saved


def _is_summary_positive_vote(activity: Activity, summary: HabitDaySummary | None) -> bool:
    if summary is None:
        return False
    if activity.kind == "avoid":
        return bool(summary.has_kept and not summary.has_slip)
    return bool(
        summary.is_met
        or summary.has_minimum
        or summary.logged_minutes > 0
        or summary.logged_count > 0
    )


def compute_review_digest_v2(
    user: User,
    activities: Sequence[Activity],
    month_rollups: Sequence[HabitMonthRollup],
    tasks: Sequence[Task],
    today_date: date,
    *,
    goals_by_id: Mapping[str, Goal] | None = None,
) -> ReviewDigestSummary:
    """Computes the 4-tile trailing 7-day review digest from `HabitMonthRollup`s without daily time budgets."""
    today_iso = today_date.isoformat()
    start_7d = today_date - timedelta(days=6)
    start_7d_iso = start_7d.isoformat()
    resolved_goals = goals_by_id or {}

    active_acts = [a for a in activities if not a.archived and a.habit_state != "paused"]
    summaries_by_act: dict[str, dict[str, HabitDaySummary]] = {}
    phases_by_act: dict[str, Sequence[GoalPhase]] = {}
    for act in active_acts:
        phases = _phases_for_activity(act, resolved_goals)
        phases_by_act[act.activity_id] = phases
        summaries_by_act[act.activity_id] = normalize_activity_day_summaries(
            act,
            month_rollups,
            goal_phases=phases,
        )

    on_pace_days_7d = 0
    chains_rescued_7d = 0
    identity_votes_7d = 0

    for offset in range(7):
        day_dt = start_7d + timedelta(days=offset)
        day_iso = day_dt.isoformat()

        due_fixed_acts: list[Activity] = []
        any_positive_effort = False
        any_slip = False

        for act in active_acts:
            if day_iso < act.created_local_date:
                continue
            phases = phases_by_act[act.activity_id]
            day_map = summaries_by_act[act.activity_id]
            summary = day_map.get(day_iso)
            spec = resolve_effective_habit_spec(act, phases, day_dt)

            if spec.schedule_mode == "fixed_days" and day_dt.weekday() in spec.schedule_days:
                due_fixed_acts.append(act)

            if summary is not None:
                if summary.has_slip and act.kind == "avoid":
                    any_slip = True
                if (summary.is_met or summary.has_minimum) and not (
                    act.kind == "avoid" and summary.has_slip
                ):
                    any_positive_effort = True

            if evaluate_miss_twice_state(act, day_map, day_dt, goal_phases=phases)[2]:
                chains_rescued_7d += 1
            if _is_summary_positive_vote(act, summary):
                identity_votes_7d += 1

        if due_fixed_acts:
            all_due_ok = all(
                (
                    (s := summaries_by_act[a.activity_id].get(day_iso)) is not None
                    and (s.is_met or s.has_minimum)
                    and not (a.kind == "avoid" and s.has_slip)
                )
                for a in due_fixed_acts
            )
            if all_due_ok and not any_slip:
                on_pace_days_7d += 1
        elif any_positive_effort and not any_slip:
            on_pace_days_7d += 1

    user_tz = validate_timezone(user.timezone)
    reason_counts: dict[RawPostponeReasonLiteral, int] = defaultdict(int)
    for task in tasks:
        for post in task.postponements:
            p_date_iso: str | None = None
            if post.postponed_at:
                try:
                    p_date_iso = (
                        parse_utc_timestamp(post.postponed_at)
                        .astimezone(user_tz)
                        .strftime("%Y-%m-%d")
                    )
                except ValueError:
                    p_date_iso = post.from_date
            else:
                p_date_iso = post.from_date
            if p_date_iso is not None and start_7d_iso <= p_date_iso <= today_iso:
                reason_counts[post.reason_code] += 1

    top_reason: RawPostponeReasonLiteral | None = None
    if reason_counts:
        top_reason = min(
            reason_counts.keys(),
            key=lambda code: (
                -reason_counts[code],
                ALL_POSTPONE_REASON_CODES.index(code),
            ),
        )

    return ReviewDigestSummary(
        on_pace_days_7d=on_pace_days_7d,
        chains_rescued_7d=chains_rescued_7d,
        identity_votes_7d=identity_votes_7d,
        top_postpone_reason=top_reason,
    )


def compute_goldilocks_suggestions_v2(
    user: User,
    goals: Sequence[Goal],
    activities: Sequence[Activity],
    tasks: Sequence[Task],
    month_rollups: Sequence[HabitMonthRollup],
    today_date: date,
    *,
    config: AppConfig | None = None,
) -> list[GoldilocksSuggestion]:
    """Computes up to 3 cold-start- & no-op-guarded Goldilocks suggestions including `extend_phase` and `enter_recovery`."""
    today_iso = today_date.isoformat()
    start_14d = today_date - timedelta(days=13)
    cutoff_pct = float(config.diag_adherence_cutoff_pct if config is not None else 70)
    drift_threshold = float(user.drift_alert_threshold_pct)

    active_goals = [g for g in goals if g.status == "active"]
    goals_by_id = {g.goal_id: g for g in goals}
    active_acts = [a for a in activities if not a.archived and a.habit_state != "paused"]

    primary_matches: list[GoldilocksSuggestion] = []
    standalone_recovery_matches: list[GoldilocksSuggestion] = []
    secondary_matches: list[GoldilocksSuggestion] = []
    suggested_recovery_goal_ids: set[str] = set()

    # 1. Objective-level `extend_phase` (entering/in phase below adherence cutoff) and `enter_recovery` (drifting)
    for goal in sorted(active_goals, key=lambda g: (g.title.lower(), g.goal_id)):
        goal_tasks = [t for t in tasks if t.goal_id == goal.goal_id]
        audit_14d = compute_objective_execution_audit(
            goal,
            active_acts,
            month_rollups,
            goal_tasks,
            start_14d,
            today_date,
            as_of_date=today_date,
            adherence_cutoff_pct=int(cutoff_pct),
        )
        elapsed_14d = (
            audit_14d.completed_actions
            + audit_14d.minimum_rescued_actions
            + audit_14d.missed_actions
        )
        linked_id_set = set(goal.linked_activity_ids)
        goal_acts = [
            a for a in active_acts if a.goal_id == goal.goal_id or a.activity_id in linked_id_set
        ]
        lead_act = goal_acts[0] if goal_acts else None

        if (
            audit_14d.active_phase is not None
            and audit_14d.adherence_pct < cutoff_pct
            and (
                (audit_14d.phase_transition_warning and elapsed_14d >= 3)
                or (len(goal.phases) >= 2 and elapsed_14d >= 5)
            )
        ):
            adh_int = round_half_up(audit_14d.adherence_pct)
            lead_id = lead_act.activity_id if lead_act is not None else goal.goal_id
            lead_kind = lead_act.kind if lead_act is not None else "yes_no"
            lead_target = int(lead_act.daily_target) if lead_act is not None else 1
            primary_matches.append(
                GoldilocksSuggestion(
                    activity_id=lead_id,
                    title=f"{goal.title}: {audit_14d.active_phase.title}",
                    kind=lead_kind,
                    rule="extend_phase",
                    days_due_14d=elapsed_14d,
                    consistency_14d_pct=adh_int,
                    current_target=lead_target,
                    suggested_target=lead_target,
                    suggested_minimum_version="",
                    summary=(
                        f"{adh_int}% adherence in phase '{audit_14d.active_phase.title}' — "
                        "extend this phase by 7 days before increasing load."
                    ),
                    goal_id=goal.goal_id,
                    phase_id=audit_14d.active_phase.phase_id,
                )
            )

        # Objective-level `enter_recovery` when drifting below drift_alert_threshold_pct
        already_in_recovery = bool(goal_acts) and all(
            a.recovery_until_date is not None and today_iso <= a.recovery_until_date
            for a in goal_acts
        )
        if (
            lead_act is not None
            and elapsed_14d >= 5
            and audit_14d.adherence_pct < drift_threshold
            and not already_in_recovery
        ):
            adh_int = round_half_up(audit_14d.adherence_pct)
            suggested_recovery_goal_ids.add(goal.goal_id)
            primary_matches.append(
                GoldilocksSuggestion(
                    activity_id=lead_act.activity_id,
                    title=goal.title,
                    kind=lead_act.kind,
                    rule="enter_recovery",
                    days_due_14d=elapsed_14d,
                    consistency_14d_pct=adh_int,
                    current_target=int(lead_act.daily_target),
                    suggested_target=int(lead_act.daily_target),
                    suggested_minimum_version="",
                    summary=(
                        f"{adh_int}% adherence over {elapsed_14d} planned actions — "
                        "start a 7-day Recovery Reset where 2-minute starters count 100%."
                    ),
                    goal_id=goal.goal_id,
                )
            )

    # 2. Per-habit rules (`scale_down`, `add_minimum`, `level_up`, and standalone `enter_recovery`)
    for act in sorted(active_acts, key=lambda a: (a.title.lower(), a.activity_id)):
        phases = _phases_for_activity(act, goals_by_id)
        stats_14d = compute_activity_period_stats(
            act,
            month_rollups,
            start_14d,
            today_date,
            goal_phases=phases,
            as_of_date=today_date,
        )
        elapsed_14d = (
            stats_14d.completed_actions
            + stats_14d.minimum_rescued_actions
            + stats_14d.missed_actions
        )
        adherence_14d_int = round_half_up(stats_14d.adherence_pct)
        spec_today = resolve_effective_habit_spec(act, phases, today_date)
        current_target = int(spec_today.daily_target)
        act_suggestions: list[GoldilocksSuggestion] = []

        # a. scale_down
        floor = 10 if act.kind == "duration" else 2
        if (
            act.kind in ("duration", "count")
            and elapsed_14d >= 7
            and adherence_14d_int < 50
            and current_target > floor
        ):
            suggested_down = (
                max(10, _round_to_5(0.75 * current_target))
                if act.kind == "duration"
                else max(1, round_half_up(0.75 * current_target))
            )
            if suggested_down != current_target:
                unit_suffix = " min" if act.kind == "duration" else ""
                act_suggestions.append(
                    GoldilocksSuggestion(
                        activity_id=act.activity_id,
                        title=act.title,
                        kind=act.kind,
                        rule="scale_down",
                        days_due_14d=elapsed_14d,
                        consistency_14d_pct=adherence_14d_int,
                        current_target=current_target,
                        suggested_target=suggested_down,
                        suggested_minimum_version="",
                        summary=(
                            f"{adherence_14d_int}% over {elapsed_14d} planned sessions — "
                            f"scale down from {current_target}{unit_suffix} to {suggested_down}{unit_suffix}."
                        ),
                        goal_id=act.goal_id,
                    )
                )

        # b. add_minimum
        if (
            act.kind in ("duration", "count", "yes_no")
            and elapsed_14d >= 5
            and adherence_14d_int < 65
            and act.minimum_version == ""
        ):
            starter = f"2-min starter: {act.title}"[:80].rstrip()
            act_suggestions.append(
                GoldilocksSuggestion(
                    activity_id=act.activity_id,
                    title=act.title,
                    kind=act.kind,
                    rule="add_minimum",
                    days_due_14d=elapsed_14d,
                    consistency_14d_pct=adherence_14d_int,
                    current_target=current_target,
                    suggested_target=current_target,
                    suggested_minimum_version=starter,
                    summary=(
                        f"{adherence_14d_int}% over {elapsed_14d} planned sessions — "
                        "add a 2-minute starter so busy days keep your streak alive."
                    ),
                    goal_id=act.goal_id,
                )
            )

        # c. level_up
        cap = 180 if act.kind == "duration" else 500
        if (
            act.kind in ("duration", "count")
            and elapsed_14d >= 10
            and adherence_14d_int >= 90
            and current_target < cap
        ):
            recent_five_clean = False
            if spec_today.schedule_mode == "fixed_days":
                day_map = normalize_activity_day_summaries(
                    act, month_rollups, goal_phases=phases
                )
                created_dt = parse_iso_date(act.created_local_date)
                if today_date >= created_dt:
                    all_due: list[date] = []
                    cursor = created_dt
                    while cursor <= today_date:
                        day_spec = resolve_effective_habit_spec(act, phases, cursor)
                        if (
                            day_spec.schedule_mode == "fixed_days"
                            and cursor.weekday() in day_spec.schedule_days
                        ):
                            all_due.append(cursor)
                        cursor += timedelta(days=1)
                    if all_due and all_due[-1] == today_date and today_iso not in day_map:
                        eval_due = all_due[:-1]
                    else:
                        eval_due = all_due
                    recent_five_clean = len(eval_due) >= 5 and all(
                        (s := day_map.get(d.isoformat())) is not None and s.is_met
                        for d in eval_due[-5:]
                    )
            else:
                recent_five_clean = (
                    stats_14d.missed_actions == 0 and stats_14d.completed_actions >= 5
                )

            if recent_five_clean:
                if act.kind == "duration":
                    step = max(5, min(15, _round_to_5(0.10 * current_target)))
                    suggested_up = min(180, current_target + step)
                else:
                    step = max(1, min(5, round_half_up(0.10 * current_target)))
                    suggested_up = min(500, current_target + step)
                if suggested_up != current_target:
                    unit_suffix = " min" if act.kind == "duration" else ""
                    act_suggestions.append(
                        GoldilocksSuggestion(
                            activity_id=act.activity_id,
                            title=act.title,
                            kind=act.kind,
                            rule="level_up",
                            days_due_14d=elapsed_14d,
                            consistency_14d_pct=adherence_14d_int,
                            current_target=current_target,
                            suggested_target=suggested_up,
                            suggested_minimum_version="",
                            summary=(
                                f"{adherence_14d_int}% over {elapsed_14d} planned sessions — "
                                f"level up from {current_target}{unit_suffix} to {suggested_up}{unit_suffix}."
                            ),
                            goal_id=act.goal_id,
                        )
                    )

        # d. Standalone habit `enter_recovery` when drifting below threshold (and not already covered by goal)
        in_recovery = act.recovery_until_date is not None and today_iso <= act.recovery_until_date
        if (
            not in_recovery
            and elapsed_14d >= 5
            and stats_14d.adherence_pct < drift_threshold
            and (act.goal_id is None or act.goal_id not in suggested_recovery_goal_ids)
        ):
            standalone_recovery_matches.append(
                GoldilocksSuggestion(
                    activity_id=act.activity_id,
                    title=act.title,
                    kind=act.kind,
                    rule="enter_recovery",
                    days_due_14d=elapsed_14d,
                    consistency_14d_pct=adherence_14d_int,
                    current_target=current_target,
                    suggested_target=current_target,
                    suggested_minimum_version="",
                    summary=(
                        f"{adherence_14d_int}% over {elapsed_14d} planned sessions — "
                        "activate a 7-day Recovery Reset to rebuild consistency."
                    ),
                    goal_id=act.goal_id,
                )
            )

        if act_suggestions:
            primary_matches.append(act_suggestions[0])
            secondary_matches.extend(act_suggestions[1:])

    selected: list[GoldilocksSuggestion] = []
    seen_keys: set[tuple[str, str]] = set()
    for item in (*primary_matches, *standalone_recovery_matches, *secondary_matches):
        key = (item.activity_id, item.rule)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        selected.append(item)
        if len(selected) >= 3:
            break
    return selected


def build_checkins_response(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    period: RawCheckinsPeriodLiteral = "this_week",
    week_start: str | None = None,
    config: AppConfig | None = None,
) -> CheckinsResponse:
    """Builds the dedicated `GET /api/checkins` hub payload across all active objectives and habits."""
    today_date = clock.today_local_date(user.timezone)
    today_iso = today_date.isoformat()
    week_monday = resolve_week_monday(today_date, week_start)
    start_date, end_date = resolve_checkins_period_bounds(period, today_date, week_monday)

    all_goals = repo.list_goals(user.user_id, include_archived=False)
    active_goals = [g for g in all_goals if g.status == "active"]
    goals_by_id = {g.goal_id: g for g in all_goals}

    activities = repo.list_activities(user.user_id, include_archived=False)
    tasks = repo.list_tasks(user.user_id)
    metrics_by_goal: dict[str, list] = defaultdict(list)
    for met in repo.list_metrics(user.user_id):
        metrics_by_goal[met.goal_id].append(met)

    measurements_by_goal: dict[str, list] = defaultdict(list)
    for ms in repo.list_measurements(user.user_id):
        measurements_by_goal[ms.goal_id].append(ms)

    all_checkpoints = repo.list_checkpoints(user.user_id)
    checkpoints_by_goal: dict[str, list] = defaultdict(list)
    for cp in all_checkpoints:
        checkpoints_by_goal[cp.goal_id].append(cp)

    rollups = repo.list_habit_month_rollups(user.user_id)
    cutoff_pct = config.diag_adherence_cutoff_pct if config is not None else 70

    # 1. Due & upcoming checkpoint queues
    due_checkpoints: list[DueCheckpointItem] = []
    upcoming_checkpoints: list[DueCheckpointItem] = []
    for goal in active_goals:
        if goal.next_checkpoint_date is None:
            continue
        active_phase_title = ""
        for phase in goal.phases:
            if phase.start_date <= today_iso <= phase.end_date:
                active_phase_title = phase.title
                break
        if goal.next_checkpoint_date <= today_iso:
            days_over = max(
                0, (today_date - parse_iso_date(goal.next_checkpoint_date)).days
            )
            due_checkpoints.append(
                DueCheckpointItem(
                    goal_id=goal.goal_id,
                    goal_title=goal.title,
                    next_checkpoint_date=goal.next_checkpoint_date,
                    days_overdue=days_over,
                    is_due=True,
                    active_phase_title=active_phase_title,
                )
            )
        else:
            upcoming_checkpoints.append(
                DueCheckpointItem(
                    goal_id=goal.goal_id,
                    goal_title=goal.title,
                    next_checkpoint_date=goal.next_checkpoint_date,
                    days_overdue=0,
                    is_due=False,
                    active_phase_title=active_phase_title,
                )
            )
    due_checkpoints.sort(key=lambda item: (item.next_checkpoint_date, item.goal_id))
    upcoming_checkpoints.sort(key=lambda item: (item.next_checkpoint_date, item.goal_id))

    # 2. Cross-objective execution rows & aggregated weekday miss hotspots
    objective_execution: list[ObjectiveExecutionRow] = []
    global_wd_planned: dict[int, int] = defaultdict(int)
    global_wd_misses: dict[int, int] = defaultdict(int)
    counted_activity_ids: set[str] = set()

    for goal in active_goals:
        goal_tasks = [t for t in tasks if t.goal_id == goal.goal_id]
        audit = compute_objective_execution_audit(
            goal,
            activities,
            rollups,
            goal_tasks,
            start_date,
            end_date,
            as_of_date=today_date,
            adherence_cutoff_pct=cutoff_pct,
        )
        metric_paces = [
            resolve_metric_value_and_pace(
                goal,
                met,
                measurements_by_goal.get(goal.goal_id, ()),
                today_date,
                month_rollups_or_entries=rollups,
            )
            for met in metrics_by_goal.get(goal.goal_id, ())
        ]
        diagnostic = compute_objective_verdict(
            goal,
            audit,
            metric_paces,
            checkpoints_count=len(checkpoints_by_goal.get(goal.goal_id, ())),
            tone=user.tone,
            config=config,
            drift_alert_threshold_pct=int(user.drift_alert_threshold_pct),
        )
        objective_execution.append(
            ObjectiveExecutionRow(
                goal_id=goal.goal_id,
                goal_title=goal.title,
                planned_actions=audit.planned_actions,
                completed_actions=audit.completed_actions,
                minimum_rescued_actions=audit.minimum_rescued_actions,
                missed_actions=audit.missed_actions,
                left_actions=audit.left_actions,
                adherence_pct=audit.adherence_pct,
                verdict=diagnostic.verdict,
            )
        )

        # Aggregate weekday planned & misses across each unique habit + overdue/missed task
        linked_ids = set(goal.linked_activity_ids)
        for act in activities:
            if act.activity_id in counted_activity_ids:
                continue
            if act.goal_id == goal.goal_id or act.activity_id in linked_ids:
                counted_activity_ids.add(act.activity_id)
                act_stats = compute_activity_period_stats(
                    act,
                    rollups,
                    start_date,
                    end_date,
                    goal_phases=goal.phases,
                    as_of_date=today_date,
                )
                for wd, cnt in act_stats.per_weekday_planned.items():
                    global_wd_planned[wd] += cnt
                for wd, cnt in act_stats.per_weekday_misses.items():
                    global_wd_misses[wd] += cnt

        for tsk in audit.overdue_tasks:
            eff_date = tsk.planned_date or tsk.due_date
            if eff_date is not None:
                wd = parse_iso_date(eff_date).weekday()
                global_wd_planned[wd] += 1
                global_wd_misses[wd] += 1

    # Include unlinked active habits in cross-objective weekday hotspots too
    for act in activities:
        if act.activity_id in counted_activity_ids:
            continue
        act_stats = compute_activity_period_stats(
            act,
            rollups,
            start_date,
            end_date,
            goal_phases=(),
            as_of_date=today_date,
        )
        for wd, cnt in act_stats.per_weekday_planned.items():
            global_wd_planned[wd] += cnt
        for wd, cnt in act_stats.per_weekday_misses.items():
            global_wd_misses[wd] += cnt

    weekday_hotspots: list[WeekdayMissHotspot] = []
    for wd in range(7):
        misses = global_wd_misses.get(wd, 0)
        if misses <= 0:
            continue
        planned_wd = max(global_wd_planned.get(wd, 0), misses)
        rate = min(100, half_up_round_pct(misses, planned_wd))
        weekday_hotspots.append(
            WeekdayMissHotspot(
                weekday=wd,
                weekday_label=WEEKDAY_LABELS[wd],
                planned=planned_wd,
                missed=misses,
                miss_rate_pct=rate,
            )
        )
    weekday_hotspots.sort(key=lambda h: (-h.miss_rate_pct, -h.missed, h.weekday))

    # 3. 7d review digest, upgraded Goldilocks, flexible habits, capacity, review, history
    review_digest = compute_review_digest_v2(
        user,
        activities,
        rollups,
        tasks,
        today_date,
        goals_by_id=goals_by_id,
    )
    goldilocks = compute_goldilocks_suggestions_v2(
        user,
        all_goals,
        activities,
        tasks,
        rollups,
        today_date,
        config=config,
    )
    flexible_habits = [
        act
        for act in activities
        if act.habit_state != "paused" and act.schedule_mode in FLEXIBLE_SCHEDULE_MODES
    ]
    weekly_capacity = compute_weekly_capacity_summary(
        repo,
        user,
        week_monday,
        goals_by_id=goals_by_id,
    )
    reviews = repo.list_weekly_reviews(user.user_id)
    latest_review = reviews[0] if reviews else None
    if week_start is not None and week_start.strip():
        week_rev = repo.get_weekly_review_by_week(user.user_id, week_monday.isoformat())
        if week_rev is not None:
            latest_review = week_rev

    return CheckinsResponse(
        period=period,
        week_start_date=week_monday.isoformat(),
        due_checkpoints=due_checkpoints,
        upcoming_checkpoints=upcoming_checkpoints,
        objective_execution=objective_execution,
        weekday_miss_hotspots=weekday_hotspots,
        review_digest=review_digest,
        goldilocks_suggestions=goldilocks,
        flexible_habits=flexible_habits,
        latest_weekly_review=latest_review,
        recent_checkpoints=all_checkpoints[:20],
        weekly_capacity=weekly_capacity,
    )


def submit_weekly_review_v2(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    req: WeeklyReviewRequest,
) -> WeeklyReviewV2Response:
    """Persists a v2 Sunday `WeeklyReview` (no allocations required) and optional flexible `planned_week_days`."""
    now_iso = clock.now_utc_iso()
    activities_to_update: list[Activity] = []

    # Pre-validate ALL planned_week_days_by_activity entries before mutating any state
    if req.planned_week_days_by_activity is not None:
        for raw_aid, raw_days in req.planned_week_days_by_activity.items():
            try:
                safe_aid = validate_safe_id(raw_aid, field_name="activity_id")
            except ValueError as exc:
                raise ScheduleValidationError(str(exc)) from exc
            act = repo.get_activity(user.user_id, safe_aid)
            if act is None:
                raise ResourceNotFoundError(f"Activity '{safe_aid}' not found.")
            if act.archived:
                raise ScheduleValidationError(
                    f"Cannot update planned_week_days for archived activity '{safe_aid}'."
                )
            clean_days: list[int] = []
            for day_val in raw_days:
                if isinstance(day_val, bool) or not (0 <= int(day_val) <= 6):
                    raise ScheduleValidationError(
                        f"Weekday {day_val!r} out of range 0..6 for activity '{safe_aid}'."
                    )
                clean_days.append(int(day_val))
            sorted_days = sorted(set(clean_days))
            activities_to_update.append(
                act.model_copy(update={"planned_week_days": sorted_days})
            )

    existing = repo.get_weekly_review_by_week(user.user_id, req.week_start_date)
    try:
        review = WeeklyReview(
            review_id=existing.review_id if existing is not None else new_id("rev"),
            user_id=user.user_id,
            week_start_date=req.week_start_date,
            wins_note=req.wins_note,
            misses_note=req.misses_note,
            adjustment_note=req.adjustment_note,
            created_at=now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise ScheduleValidationError(str(exc)) from exc

    saved_review = repo.upsert_weekly_review(user.user_id, review)
    updated_activities: list[Activity] = []
    for act_upd in activities_to_update:
        updated_activities.append(repo.upsert_activity(user.user_id, act_upd))

    weekly_capacity = compute_weekly_capacity_summary(
        repo,
        user,
        parse_iso_date(req.week_start_date),
    )
    return WeeklyReviewV2Response(
        weekly_review=saved_review,
        updated_activities=updated_activities,
        weekly_capacity=weekly_capacity,
    )
