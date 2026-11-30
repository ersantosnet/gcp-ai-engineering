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
"""Goal CRUD, atomic Objective Plans, phase extensions, directional Metrics, and idempotent Checkpoints."""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from pydantic import ValidationError

from stride.clock import Clock, parse_iso_date
from stride.config import AppConfig
from stride.models import (
    Activity,
    Checkpoint,
    CheckpointAdjustmentInput,
    CheckpointCadenceType,
    CheckpointCreateRequest,
    CheckpointCreateResponse,
    CheckpointMetricSnapshot,
    CheckpointPreviewResponse,
    DueCheckpointItem,
    DueMeasurementPrompt,
    EnrichedGoalView,
    EnrichedMetricView,
    FrequencyRule,
    Goal,
    GoalDraftPlan,
    GoalLinkedActivityView,
    GoalMomentumSignal,
    GoalMomentumStateLiteral,
    GoalPhase,
    GoalsListResponse,
    GoalStatusType,
    GoalUpsertRequest,
    HabitMonthRollup,
    Measurement,
    MeasurementCreateRequest,
    MeasurementCreateResponse,
    Metric,
    MetricCreateRequest,
    MetricUpdateRequest,
    ObjectivePlanCommitResponse,
    PhaseHabitOverride,
    RawMetricCadenceLiteral,
    Task,
    TimeEntry,
    User,
    resolve_default_metric_bounds,
    validate_safe_id,
)
from stride.services.consistency_service import (
    compute_activity_consistency,
    compute_activity_streak,
    count_activity_identity_votes,
    half_up_round_pct,
    is_activity_due_on_date,
    next_monotonic_id,
    resolve_effective_habit_spec,
    round_half_up,
)
from stride.services.diagnostics_service import (
    MetricPaceResolution,
    compute_objective_execution_audit,
    compute_objective_verdict,
    resolve_metric_value_and_pace,
)
from stride.services.schedule_service import (
    append_effective_frequency_rule,
    compute_weekly_capacity_summary,
)
from stride.services.scoring_service import award_checkpoint_completion_points
from stride.storage.base import StrideRepository

CADENCE_MIN_DAYS: dict[RawMetricCadenceLiteral, int] = {
    "daily": 1,
    "weekly": 7,
    "every_two_weeks": 14,
    "monthly": 30,
}
MAX_LINKED_ACTIVITIES_PER_GOAL: int = 100
VALID_GOAL_STATUSES: frozenset[str] = frozenset({"active", "paused", "achieved", "archived"})
VALID_CHECKPOINT_CADENCES: frozenset[str] = frozenset(
    {"weekly", "every_two_weeks", "monthly", "custom_days"}
)


class GoalsValidationError(ValueError):
    """Domain validation failure mapped to HTTP 422."""


class ResourceNotFoundError(LookupError):
    """Missing or cross-tenant entity lookup failure mapped to HTTP 404."""


def compute_metric_progress_pct(metric: Metric, latest_value: float | None) -> int:
    """Computes nearest-integer progress percentage (half-up) clamped to [0, 100]."""
    if latest_value is None:
        return 0
    if isinstance(latest_value, bool) or not math.isfinite(latest_value):
        raise GoalsValidationError("Measurement value must be a finite number.")
    try:
        baseline_dec = Decimal(str(metric.baseline))
        target_dec = Decimal(str(metric.target))
        value_dec = Decimal(str(latest_value))
    except InvalidOperation as exc:
        raise GoalsValidationError("Invalid numeric values for metric progress calculation.") from exc

    if metric.direction == "increase":
        denom = target_dec - baseline_dec
        numer = value_dec - baseline_dec
    else:
        denom = baseline_dec - target_dec
        numer = baseline_dec - value_dec

    if denom <= 0 or numer <= 0:
        return 0
    if numer >= denom:
        return 100

    pct_ratio = Fraction(100, 1) * Fraction(numer) / Fraction(denom)
    rounded = int((2 * pct_ratio.numerator + pct_ratio.denominator) // (2 * pct_ratio.denominator))
    return min(100, max(0, rounded))


def resolve_latest_measurement(
    measurements: Sequence[Measurement],
) -> Measurement | None:
    """Returns the latest Measurement ordered by `(local_date, created_at, measurement_id, index)`."""
    if not measurements:
        return None
    best_idx = 0
    best = measurements[0]
    for idx, item in enumerate(measurements[1:], start=1):
        if (item.local_date, item.created_at, item.measurement_id, idx) >= (
            best.local_date,
            best.created_at,
            best.measurement_id,
            best_idx,
        ):
            best = item
            best_idx = idx
    return best


def is_metric_due(
    metric: Metric,
    last_measured_date: str | None,
    today_local: str,
    *,
    goal_status: GoalStatusType = "active",
) -> bool:
    """Evaluates whether a metric check-in is due on `today_local` under the 4 cadence thresholds."""
    if goal_status != "active":
        return False
    today_dt = parse_iso_date(today_local)
    if last_measured_date is None:
        return True
    last_dt = parse_iso_date(last_measured_date)
    min_days = CADENCE_MIN_DAYS.get(metric.cadence, 7)
    return (today_dt - last_dt).days >= min_days


def _lookup_owned_goal(
    repo: StrideRepository,
    user_id: str,
    raw_goal_id: str,
) -> Goal:
    try:
        safe_goal_id = validate_safe_id(raw_goal_id, field_name="goal_id")
    except ValueError as exc:
        raise ResourceNotFoundError("Goal not found.") from exc
    goal = repo.get_goal(user_id, safe_goal_id)
    if goal is None:
        raise ResourceNotFoundError("Goal not found.")
    return goal


def _lookup_owned_metric(
    repo: StrideRepository,
    user_id: str,
    raw_metric_id: str,
) -> Metric:
    try:
        safe_metric_id = validate_safe_id(raw_metric_id, field_name="metric_id")
    except ValueError as exc:
        raise ResourceNotFoundError("Metric not found.") from exc
    metric = repo.get_metric(user_id, safe_metric_id)
    if metric is None:
        raise ResourceNotFoundError("Metric not found.")
    return metric


def _validate_and_resolve_linked_activity_ids(
    repo: StrideRepository,
    user_id: str,
    raw_activity_ids: Sequence[str],
) -> list[str]:
    """Validates safe ID syntax (422) and tenant-owned Activity existence (404), deduplicating in order."""
    if len(raw_activity_ids) > MAX_LINKED_ACTIVITIES_PER_GOAL:
        raise GoalsValidationError(
            f"A goal cannot link more than {MAX_LINKED_ACTIVITIES_PER_GOAL} activities."
        )
    cleaned: list[str] = []
    for raw_aid in raw_activity_ids:
        try:
            aid = validate_safe_id(raw_aid, field_name="linked_activity_id")
        except ValueError as exc:
            raise GoalsValidationError(str(exc)) from exc
        if aid not in cleaned:
            if repo.get_activity(user_id, aid) is None:
                raise ResourceNotFoundError(f"Linked activity '{aid}' not found.")
            cleaned.append(aid)
    return cleaned


def _coerce_date(value: date | str) -> date:
    return value if isinstance(value, date) else parse_iso_date(value)


def _snap_on_or_after_weekday(target: date, weekday: int) -> date:
    delta = (weekday - target.weekday()) % 7
    return target + timedelta(days=delta)


def compute_next_checkpoint_date(
    base_date: date | str,
    cadence: CheckpointCadenceType,
    *,
    interval_days: int = 7,
    checkpoint_weekday: int = 6,
) -> str:
    """Computes the deterministic next checkpoint `YYYY-MM-DD` date (`F23`, `A-11`).

    Deterministic snapping rules:
    - `weekly`: snaps to the next `checkpoint_weekday` (`0=Mon..6=Sun`, default Sunday `6`)
      on or after `base_date + 4 days` (so Sunday->Sunday is always `+7` days and creating a
      plan on Saturday never fires the very next morning).
    - `every_two_weeks`: snaps to the next `checkpoint_weekday` on or after `base_date + 11 days`
      (centered on 14 days; Sunday->Sunday is always `+14` days).
    - `monthly`: exact same day of the following calendar month, clamped to the month's final day
      (`Jan 31 -> Feb 28` in non-leap years, `Feb 29` in leap years).
    - `custom_days`: exact `base_date + timedelta(days=interval_days)`.
    """
    if cadence not in VALID_CHECKPOINT_CADENCES:
        raise GoalsValidationError(f"Unsupported checkpoint cadence: {cadence!r}")
    if isinstance(checkpoint_weekday, bool) or not (0 <= int(checkpoint_weekday) <= 6):
        raise GoalsValidationError("checkpoint_weekday must be an integer between 0 and 6.")
    if isinstance(interval_days, bool) or not (1 <= int(interval_days) <= 90):
        raise GoalsValidationError("interval_days must be an integer between 1 and 90.")

    try:
        base_dt = _coerce_date(base_date)
    except ValueError as exc:
        raise GoalsValidationError(str(exc)) from exc

    wd = int(checkpoint_weekday)
    if cadence == "weekly":
        return _snap_on_or_after_weekday(base_dt + timedelta(days=4), wd).isoformat()
    if cadence == "every_two_weeks":
        return _snap_on_or_after_weekday(base_dt + timedelta(days=11), wd).isoformat()
    if cadence == "monthly":
        next_year = base_dt.year + (1 if base_dt.month == 12 else 0)
        next_month = 1 if base_dt.month == 12 else base_dt.month + 1
        max_day = calendar.monthrange(next_year, next_month)[1]
        return date(next_year, next_month, min(base_dt.day, max_day)).isoformat()
    # custom_days
    return (base_dt + timedelta(days=int(interval_days))).isoformat()


def _resolve_checkpoint_window_start(
    goal: Goal,
    linked_activities: Sequence[Activity],
    today_local: str,
) -> str:
    """Determines the inclusive checkpoint audit window start date clamped to `<= today_local`."""
    today_dt = parse_iso_date(today_local)
    if goal.last_checkpoint_date is not None:
        last_dt = parse_iso_date(goal.last_checkpoint_date)
        candidate_dt = last_dt + timedelta(days=1) if last_dt < today_dt else today_dt
        return min(candidate_dt, today_dt).isoformat()

    if goal.start_date is not None:
        start_dt = parse_iso_date(goal.start_date)
        return min(start_dt, today_dt).isoformat()

    if goal.phases:
        ordered = sorted(goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id))
        return min(parse_iso_date(ordered[0].start_date), today_dt).isoformat()

    if linked_activities:
        earliest_act = min(a.created_local_date for a in linked_activities)
        return min(parse_iso_date(earliest_act), today_dt).isoformat()

    if goal.created_at and len(goal.created_at) >= 10:
        try:
            created_dt = parse_iso_date(goal.created_at[:10])
            return min(created_dt, today_dt).isoformat()
        except ValueError:
            pass
    return today_local


def _apply_phase_extension(
    goal: Goal,
    phase_id: str,
    extra_days: int,
    today_local: str,
    *,
    shift_target_date: bool = False,
) -> Goal:
    """Pure phase-extension engine shifting active `end_date` and all future phases while freezing history."""
    if isinstance(extra_days, bool) or not isinstance(extra_days, int) or not (1 <= extra_days <= 90):
        raise GoalsValidationError("extra_days must be an integer between 1 and 90.")

    try:
        safe_phase_id = validate_safe_id(phase_id, field_name="phase_id")
    except ValueError as exc:
        raise ResourceNotFoundError(f"Phase '{phase_id}' not found.") from exc

    ordered_phases = sorted(
        goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id)
    )
    target_idx: int | None = None
    for idx, phase in enumerate(ordered_phases):
        if phase.phase_id == safe_phase_id:
            target_idx = idx
            break
    if target_idx is None:
        raise ResourceNotFoundError(
            f"Phase '{safe_phase_id}' not found on goal '{goal.goal_id}'."
        )

    target_phase = ordered_phases[target_idx]
    if target_phase.end_date < today_local:
        raise GoalsValidationError(
            f"Cannot extend completed historical phase '{target_phase.title}' "
            f"(ended {target_phase.end_date} before {today_local})."
        )

    delta = timedelta(days=extra_days)
    updated_phases: list[GoalPhase] = []
    for idx, phase in enumerate(ordered_phases):
        if idx < target_idx:
            # Completed/earlier historical phases stay strictly byte-identical.
            updated_phases.append(phase)
        elif idx == target_idx:
            new_end = (parse_iso_date(phase.end_date) + delta).isoformat()
            updated_phases.append(phase.model_copy(update={"end_date": new_end}))
        else:
            new_start = (parse_iso_date(phase.start_date) + delta).isoformat()
            new_end = (parse_iso_date(phase.end_date) + delta).isoformat()
            updated_phases.append(
                phase.model_copy(update={"start_date": new_start, "end_date": new_end})
            )

    new_target_date = goal.target_date
    if shift_target_date and goal.target_date is not None:
        new_target_date = (parse_iso_date(goal.target_date) + delta).isoformat()

    try:
        return Goal.model_validate(
            goal.model_copy(
                update={
                    "phases": updated_phases,
                    "target_date": new_target_date,
                }
            ).model_dump()
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc


def _collect_goal_linked_activities(
    goal: Goal,
    activities_by_id: dict[str, Activity],
) -> list[Activity]:
    """Collects unique activities linked to `goal` via `activity.goal_id` or `goal.linked_activity_ids`."""
    seen: set[str] = set()
    ordered: list[Activity] = []
    for aid in goal.linked_activity_ids:
        act = activities_by_id.get(aid)
        if act is not None and aid not in seen:
            seen.add(aid)
            ordered.append(act)
    for act in activities_by_id.values():
        if act.goal_id == goal.goal_id and act.activity_id not in seen:
            seen.add(act.activity_id)
            ordered.append(act)
    return ordered


def _build_checkpoint_metric_snapshots(
    metrics: Sequence[Metric],
    metric_paces: Sequence[MetricPaceResolution],
) -> list[CheckpointMetricSnapshot]:
    pace_by_id = {p.metric_id: p for p in metric_paces}
    snapshots: list[CheckpointMetricSnapshot] = []
    for met in metrics:
        pace = pace_by_id.get(met.metric_id)
        if pace is None:
            continue
        recorded_val = (
            float(pace.current_value)
            if pace.current_value is not None
            else float(met.baseline)
        )
        snapshots.append(
            CheckpointMetricSnapshot(
                metric_id=met.metric_id,
                metric_name=met.name,
                measure_kind=met.measure_kind,
                unit=met.unit,
                recorded_value=recorded_val,
                expected_value=pace.expected_value_today,
                actual_progress_pct=pace.actual_progress_pct,
                expected_progress_pct=pace.expected_progress_pct,
                pace_delta_pct=pace.pace_delta_pct,
                projected_completion_date=pace.projected_completion_date,
            )
        )
    return snapshots


def upsert_goal(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: GoalUpsertRequest,
) -> Goal:
    """Creates or updates a tenant-owned Goal with validated effort/avoid links and preserve-on-None v2 fields."""
    existing: Goal | None = None
    if payload.goal_id is not None:
        existing = _lookup_owned_goal(repo, user.user_id, payload.goal_id)

    fields_set = payload.model_fields_set
    if existing is not None and "linked_activity_ids" not in fields_set:
        linked_ids = list(existing.linked_activity_ids)
    else:
        linked_ids = _validate_and_resolve_linked_activity_ids(
            repo,
            user.user_id,
            payload.linked_activity_ids,
        )

    # Optional category_id ownership validation (`404` on foreign/missing)
    if payload.category_id is None:
        resolved_cat_id: str | None = existing.category_id if existing is not None else None
    elif payload.category_id == "":
        resolved_cat_id = None
    else:
        cat = repo.get_category(user.user_id, payload.category_id)
        if cat is None:
            raise ResourceNotFoundError(f"Category '{payload.category_id}' not found.")
        resolved_cat_id = cat.category_id

    if payload.color is None:
        resolved_color: str | None = existing.color if existing is not None else None
    elif payload.color == "":
        resolved_color = None
    else:
        resolved_color = payload.color

    resolved_why = (
        existing.why
        if existing is not None and "why" not in fields_set
        else payload.why
    )
    resolved_target_date = (
        existing.target_date
        if existing is not None and "target_date" not in fields_set
        else payload.target_date
    )
    resolved_identity = (
        (existing.identity_statement if existing is not None else "")
        if payload.identity_statement is None
        else payload.identity_statement
    )
    resolved_start = (
        payload.start_date
        if payload.start_date is not None
        else (existing.start_date if existing is not None else None)
    )
    resolved_visibility = (
        payload.visibility
        if payload.visibility is not None
        else (existing.visibility if existing is not None else "private")
    )
    resolved_share_ms = (
        payload.share_measurements_with_household
        if payload.share_measurements_with_household is not None
        else (existing.share_measurements_with_household if existing is not None else False)
    )
    resolved_phases = (
        list(payload.phases)
        if payload.phases is not None
        else (list(existing.phases) if existing is not None else [])
    )
    resolved_cadence = (
        payload.checkpoint_cadence
        if payload.checkpoint_cadence is not None
        else (existing.checkpoint_cadence if existing is not None else "weekly")
    )
    resolved_interval = (
        int(payload.checkpoint_interval_days)
        if payload.checkpoint_interval_days is not None
        else (int(existing.checkpoint_interval_days) if existing is not None else 7)
    )
    resolved_weekday = (
        int(payload.checkpoint_weekday)
        if payload.checkpoint_weekday is not None
        else (int(existing.checkpoint_weekday) if existing is not None else 6)
    )
    resolved_lag = (
        int(payload.expected_lag_days)
        if payload.expected_lag_days is not None
        else (int(existing.expected_lag_days) if existing is not None else 14)
    )

    today_local = clock.today_local(user.timezone)
    resolved_next_cp = existing.next_checkpoint_date if existing is not None else None
    if (
        payload.checkpoint_cadence is not None
        or payload.checkpoint_interval_days is not None
        or payload.checkpoint_weekday is not None
    ):
        base_cp = (
            existing.last_checkpoint_date
            if existing is not None and existing.last_checkpoint_date is not None
            else (resolved_start or today_local)
        )
        resolved_next_cp = compute_next_checkpoint_date(
            base_cp,
            resolved_cadence,
            interval_days=resolved_interval,
            checkpoint_weekday=resolved_weekday,
        )

    now_iso = clock.now_utc_iso()
    try:
        goal = Goal(
            goal_id=existing.goal_id if existing is not None else next_monotonic_id("goal"),
            user_id=user.user_id,
            title=payload.title,
            why=resolved_why,
            identity_statement=resolved_identity,
            start_date=resolved_start,
            target_date=resolved_target_date,
            category_id=resolved_cat_id,
            color=resolved_color,
            blueprint_id=existing.blueprint_id if existing is not None else None,
            visibility=resolved_visibility,
            share_measurements_with_household=resolved_share_ms,
            phases=resolved_phases,
            checkpoint_cadence=resolved_cadence,
            checkpoint_interval_days=resolved_interval,
            checkpoint_weekday=resolved_weekday,
            next_checkpoint_date=resolved_next_cp,
            last_checkpoint_date=existing.last_checkpoint_date if existing is not None else None,
            expected_lag_days=resolved_lag,
            linked_activity_ids=linked_ids,
            status=payload.status,
            created_at=existing.created_at if existing is not None else now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    return repo.upsert_goal(user.user_id, goal)


def create_objective_plan(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    plan: GoalDraftPlan,
) -> ObjectivePlanCommitResponse:
    """Atomically validates and persists a full Objective + Phases + Metrics + Habits + Tasks bundle (`F22`)."""
    if not isinstance(plan, GoalDraftPlan):
        try:
            plan = GoalDraftPlan.model_validate(plan)
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # 1. Validate optional category ownership on goal, habits, and tasks BEFORE any writes
    if plan.category_id is not None:
        goal_cat = repo.get_category(user.user_id, plan.category_id)
        if goal_cat is None:
            raise ResourceNotFoundError(f"Category '{plan.category_id}' not found.")
        if goal_cat.archived:
            raise GoalsValidationError("Cannot create an objective in an archived category.")

    for dh in plan.habits:
        if dh.category_id is not None:
            h_cat = repo.get_category(user.user_id, dh.category_id)
            if h_cat is None:
                raise ResourceNotFoundError(f"Category '{dh.category_id}' not found.")
            if h_cat.archived:
                raise GoalsValidationError("Cannot create a habit in an archived category.")

    for dt in plan.tasks:
        if dt.category_id is not None:
            t_cat = repo.get_category(user.user_id, dt.category_id)
            if t_cat is None:
                raise ResourceNotFoundError(f"Category '{dt.category_id}' not found.")
            if t_cat.archived:
                raise GoalsValidationError("Cannot create a task in an archived category.")

    today_local = clock.today_local(user.timezone)
    now_iso = clock.now_utc_iso()
    start_date = plan.start_date or today_local
    start_dt = parse_iso_date(start_date)

    if plan.target_date is not None and parse_iso_date(plan.target_date) < start_dt:
        raise GoalsValidationError("Objective target_date must be >= start_date.")

    goal_id = next_monotonic_id("goal")

    # 2. Pre-generate Activity IDs & build title/ID lookup map
    habit_ids: list[str] = []
    habit_id_by_key: dict[str, str] = {}
    for dh in plan.habits:
        act_id = next_monotonic_id("act")
        habit_ids.append(act_id)
        if dh.activity_id is not None:
            habit_id_by_key[dh.activity_id] = act_id
            habit_id_by_key[dh.activity_id.strip().lower()] = act_id
        habit_id_by_key[dh.title] = act_id
        habit_id_by_key[dh.title.strip().lower()] = act_id

    # 3. Pre-generate Metric IDs & build name/ID lookup map
    metric_ids: list[str] = []
    metric_id_by_key: dict[str, str] = {}
    for dm in plan.metrics:
        met_id = next_monotonic_id("met")
        metric_ids.append(met_id)
        if dm.metric_id is not None:
            metric_id_by_key[dm.metric_id] = met_id
            metric_id_by_key[dm.metric_id.strip().lower()] = met_id
        metric_id_by_key[dm.name] = met_id
        metric_id_by_key[dm.name.strip().lower()] = met_id

    # 4. Build validated Metric objects (resolving cumulative source_activity_titles)
    metrics: list[Metric] = []
    for dm, met_id in zip(plan.metrics, metric_ids, strict=True):
        resolved_source_ids: list[str] = []
        for raw_src in dm.source_activity_titles:
            matched_aid = habit_id_by_key.get(raw_src) or habit_id_by_key.get(
                raw_src.strip().lower()
            )
            if matched_aid is None:
                existing_act = repo.get_activity(user.user_id, raw_src)
                if existing_act is not None:
                    matched_aid = existing_act.activity_id
            if matched_aid is None:
                raise GoalsValidationError(
                    f"Metric '{dm.name}' references unknown source activity '{raw_src}'."
                )
            if matched_aid not in resolved_source_ids:
                resolved_source_ids.append(matched_aid)

        r_min, r_max = resolve_default_metric_bounds(
            float(dm.baseline),
            float(dm.target),
            float(dm.min_valid) if dm.min_valid is not None else None,
            float(dm.max_valid) if dm.max_valid is not None else None,
        )
        try:
            metrics.append(
                Metric(
                    metric_id=met_id,
                    goal_id=goal_id,
                    user_id=user.user_id,
                    name=dm.name,
                    unit=dm.unit,
                    measure_kind=dm.measure_kind,
                    direction=dm.direction,
                    baseline=dm.baseline,
                    target=dm.target,
                    min_valid=r_min,
                    max_valid=r_max,
                    cadence=dm.cadence,
                    ordinal_labels=list(dm.ordinal_labels),
                    source_activity_ids=resolved_source_ids,
                    cumulative_source_field=dm.cumulative_source_field,
                    created_at=now_iso,
                )
            )
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # 5. Build validated GoalPhase objects (resolving metric_targets & habit_overrides)
    phases: list[GoalPhase] = []
    phase_id_by_key: dict[str, str] = {}
    phase_title_by_id: dict[str, str] = {}
    cursor_dt = start_dt

    for idx, dp in enumerate(plan.phases):
        if dp.start_date is not None and dp.end_date is not None:
            p_start = dp.start_date
            p_end = dp.end_date
            cursor_dt = parse_iso_date(p_end) + timedelta(days=1)
        elif dp.duration_weeks is not None:
            p_start_dt = parse_iso_date(dp.start_date) if dp.start_date is not None else cursor_dt
            p_end_dt = p_start_dt + timedelta(days=int(dp.duration_weeks) * 7 - 1)
            p_start = p_start_dt.isoformat()
            p_end = p_end_dt.isoformat()
            cursor_dt = p_end_dt + timedelta(days=1)
        else:
            raise GoalsValidationError(
                f"Phase '{dp.title}' must specify both start_date and end_date, or duration_weeks."
            )

        ph_id = next_monotonic_id("ph")
        if dp.phase_id is not None:
            phase_id_by_key[dp.phase_id] = ph_id
            phase_id_by_key[dp.phase_id.strip().lower()] = ph_id
        phase_id_by_key[dp.title] = ph_id
        phase_id_by_key[dp.title.strip().lower()] = ph_id
        phase_title_by_id[ph_id] = dp.title

        resolved_metric_targets: dict[str, float] = {}
        for mt in dp.metric_targets:
            matched_mid = metric_id_by_key.get(mt.metric_name) or metric_id_by_key.get(
                mt.metric_name.strip().lower()
            )
            if matched_mid is None:
                raise GoalsValidationError(
                    f"Phase '{dp.title}' references unknown metric '{mt.metric_name}'."
                )
            resolved_metric_targets[matched_mid] = float(mt.target_value)

        resolved_overrides: list[PhaseHabitOverride] = []
        for ov in dp.habit_overrides:
            matched_aid: str | None = None
            if ov.activity_id is not None:
                matched_aid = habit_id_by_key.get(ov.activity_id) or habit_id_by_key.get(
                    ov.activity_id.strip().lower()
                )
            if matched_aid is None and ov.habit_title:
                matched_aid = habit_id_by_key.get(ov.habit_title) or habit_id_by_key.get(
                    ov.habit_title.strip().lower()
                )
            if matched_aid is None:
                ref_label = ov.habit_title or ov.activity_id or "<empty>"
                raise GoalsValidationError(
                    f"Phase '{dp.title}' references unknown habit '{ref_label}'."
                )
            try:
                resolved_overrides.append(
                    PhaseHabitOverride(
                        activity_id=matched_aid,
                        daily_target=ov.daily_target,
                        schedule_mode=ov.schedule_mode,
                        frequency_target=ov.frequency_target,
                        schedule_days=list(ov.schedule_days) if ov.schedule_days is not None else None,
                    )
                )
            except (ValidationError, ValueError) as exc:
                raise GoalsValidationError(str(exc)) from exc

        try:
            phases.append(
                GoalPhase(
                    phase_id=ph_id,
                    title=dp.title,
                    start_date=p_start,
                    end_date=p_end,
                    sort_order=int(dp.sort_order) if dp.sort_order else idx,
                    metric_targets=resolved_metric_targets,
                    habit_overrides=resolved_overrides,
                )
            )
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # Identify any initial phase covering start_date so initial FrequencyRule matches Phase 1 spec
    covering_start_overrides: dict[str, PhaseHabitOverride] = {}
    for phase in phases:
        if phase.start_date <= start_date <= phase.end_date:
            for ph_ov in phase.habit_overrides:
                covering_start_overrides[ph_ov.activity_id] = ph_ov
            break

    # 6. Build validated Activity objects with initial effective-dated FrequencyRule
    activities: list[Activity] = []
    for dh, act_id in zip(plan.habits, habit_ids, strict=True):
        if dh.quick_increments is not None:
            q_inc = [int(x) for x in dh.quick_increments]
        elif dh.kind == "duration":
            q_inc = [15, 30, 60]
        elif dh.kind == "count":
            q_inc = [1]
        else:
            q_inc = []

        init_target = 1 if dh.kind in ("yes_no", "avoid") else int(dh.daily_target)
        init_mode = dh.schedule_mode
        init_freq = dh.frequency_target
        init_days = list(dh.schedule_days)

        start_ov = covering_start_overrides.get(act_id)
        if start_ov is not None:
            if start_ov.daily_target is not None and dh.kind not in ("yes_no", "avoid"):
                init_target = int(start_ov.daily_target)
            if start_ov.schedule_mode is not None:
                init_mode = start_ov.schedule_mode
                if init_mode == "fixed_days":
                    init_freq = int(start_ov.frequency_target) if start_ov.frequency_target is not None else None
                    if start_ov.schedule_days is not None:
                        init_days = list(start_ov.schedule_days)
                else:
                    if start_ov.frequency_target is not None:
                        init_freq = int(start_ov.frequency_target)
                    init_days = list(start_ov.schedule_days) if start_ov.schedule_days is not None else []
            else:
                if start_ov.frequency_target is not None:
                    init_freq = int(start_ov.frequency_target)
                if start_ov.schedule_days is not None:
                    init_days = list(start_ov.schedule_days)

        try:
            init_rule = FrequencyRule(
                effective_date=start_date,
                schedule_mode=init_mode,
                frequency_target=init_freq,
                schedule_days=init_days,
                daily_target=init_target,
            )
            activities.append(
                Activity(
                    activity_id=act_id,
                    user_id=user.user_id,
                    category_id=dh.category_id if dh.category_id is not None else plan.category_id,
                    goal_id=goal_id,
                    title=dh.title,
                    kind=dh.kind,
                    daily_target=1 if dh.kind in ("yes_no", "avoid") else int(dh.daily_target),
                    target_unit=dh.target_unit,
                    schedule_mode=dh.schedule_mode,
                    frequency_target=dh.frequency_target,
                    schedule_days=list(dh.schedule_days),
                    cycle_anchor_date=(
                        start_date if (dh.schedule_mode == "every_n_days" or init_mode == "every_n_days") else None
                    ),
                    frequency_history=[init_rule],
                    quick_increments=q_inc,
                    minimum_version=dh.minimum_version,
                    if_then_plans=list(dh.if_then_plans),
                    planned_week_days=[],
                    habit_state="building",
                    recovery_until_date=None,
                    cue_time=dh.cue_time,
                    cue_location=dh.cue_location,
                    stack_after_text=dh.stack_after_text,
                    friction_plan=dh.friction_plan,
                    created_local_date=start_date,
                    archived=False,
                    created_at=now_iso,
                )
            )
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # 7. Build validated milestone Task objects (resolving phase_id & phase_label)
    tasks: list[Task] = []
    for dt in plan.tasks:
        resolved_pid: str | None = None
        resolved_plabel = dt.phase_label
        if dt.phase_id is not None:
            resolved_pid = phase_id_by_key.get(dt.phase_id) or phase_id_by_key.get(
                dt.phase_id.strip().lower()
            )
            if resolved_pid is None:
                raise GoalsValidationError(
                    f"Task '{dt.title}' references unknown phase_id '{dt.phase_id}'."
                )
            if not resolved_plabel:
                resolved_plabel = phase_title_by_id.get(resolved_pid, "")
        elif dt.phase_label:
            matched_pid = phase_id_by_key.get(dt.phase_label) or phase_id_by_key.get(
                dt.phase_label.strip().lower()
            )
            if matched_pid is not None:
                resolved_pid = matched_pid
                resolved_plabel = phase_title_by_id.get(matched_pid, dt.phase_label)

        resolved_due = dt.due_date
        if resolved_due is None and dt.due_offset_days is not None:
            resolved_due = (start_dt + timedelta(days=int(dt.due_offset_days))).isoformat()
        resolved_planned = dt.planned_date or resolved_due

        try:
            tasks.append(
                Task(
                    task_id=next_monotonic_id("tsk"),
                    user_id=user.user_id,
                    category_id=dt.category_id if dt.category_id is not None else plan.category_id,
                    goal_id=goal_id,
                    phase_id=resolved_pid,
                    phase_label=resolved_plabel,
                    title=dt.title,
                    notes=dt.notes,
                    due_date=resolved_due,
                    planned_date=resolved_planned,
                    estimated_minutes=dt.estimated_minutes,
                    status="todo",
                    is_hard_task=dt.is_hard_task,
                    created_at=now_iso,
                )
            )
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # 8. Build validated Goal with non-overlapping phases and next_checkpoint_date
    next_cp_date = compute_next_checkpoint_date(
        start_date,
        plan.checkpoint_cadence,
        interval_days=int(plan.checkpoint_interval_days),
        checkpoint_weekday=int(plan.checkpoint_weekday),
    )
    try:
        goal = Goal(
            goal_id=goal_id,
            user_id=user.user_id,
            title=plan.title,
            why=plan.why,
            identity_statement=plan.identity_statement,
            start_date=start_date,
            target_date=plan.target_date,
            category_id=plan.category_id,
            color=plan.color,
            blueprint_id=plan.blueprint_id,
            visibility=plan.visibility,
            share_measurements_with_household=plan.share_measurements_with_household,
            phases=phases,
            checkpoint_cadence=plan.checkpoint_cadence,
            checkpoint_interval_days=plan.checkpoint_interval_days,
            checkpoint_weekday=plan.checkpoint_weekday,
            next_checkpoint_date=next_cp_date,
            last_checkpoint_date=None,
            expected_lag_days=plan.expected_lag_days,
            linked_activity_ids=[a.activity_id for a in activities],
            status="active",
            created_at=now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    # 9. Commit entire bundle atomically (zero writes on any failure!)
    try:
        saved_goal, saved_metrics, saved_activities, saved_tasks = repo.commit_objective_plan(
            user.user_id,
            goal,
            metrics,
            activities,
            tasks,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    today_dt = parse_iso_date(today_local)
    week_monday = today_dt - timedelta(days=today_dt.weekday())
    weekly_capacity = compute_weekly_capacity_summary(repo, user, week_monday)

    return ObjectivePlanCommitResponse(
        goal=saved_goal,
        metrics=saved_metrics,
        activities=saved_activities,
        tasks=saved_tasks,
        weekly_capacity=weekly_capacity,
    )


def create_metric(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    payload: MetricCreateRequest,
) -> Metric:
    """Attaches a directional Metric with validated bounds, kind, and cadence to an owned Goal."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    for aid in payload.source_activity_ids:
        if repo.get_activity(user.user_id, aid) is None:
            raise ResourceNotFoundError(f"Source activity '{aid}' not found.")
    try:
        metric = Metric(
            metric_id=next_monotonic_id("met"),
            goal_id=goal.goal_id,
            user_id=user.user_id,
            name=payload.name,
            unit=payload.unit,
            measure_kind=payload.measure_kind,
            direction=payload.direction,
            baseline=payload.baseline,
            target=payload.target,
            min_valid=float(payload.min_valid) if payload.min_valid is not None else 0.0,
            max_valid=float(payload.max_valid) if payload.max_valid is not None else 100_000.0,
            cadence=payload.cadence,
            ordinal_labels=list(payload.ordinal_labels),
            source_activity_ids=list(payload.source_activity_ids),
            cumulative_source_field=payload.cumulative_source_field,
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    return repo.upsert_metric(user.user_id, metric)


def update_metric(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    metric_id: str,
    payload: MetricUpdateRequest,
) -> Metric:
    """Updates an owned Metric's target, unit, bounds, cadence, or measure config (`F22`, `A-11`)."""
    del clock
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    existing = _lookup_owned_metric(repo, user.user_id, metric_id)
    if existing.goal_id != goal.goal_id:
        raise ResourceNotFoundError("Metric not found on this goal.")

    if not isinstance(payload, MetricUpdateRequest):
        try:
            payload = MetricUpdateRequest.model_validate(payload)
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    if payload.source_activity_ids is not None:
        for aid in payload.source_activity_ids:
            if repo.get_activity(user.user_id, aid) is None:
                raise ResourceNotFoundError(f"Source activity '{aid}' not found.")

    try:
        updated = Metric(
            metric_id=existing.metric_id,
            goal_id=existing.goal_id,
            user_id=user.user_id,
            name=payload.name if payload.name is not None else existing.name,
            unit=payload.unit if payload.unit is not None else existing.unit,
            measure_kind=(
                payload.measure_kind
                if payload.measure_kind is not None
                else existing.measure_kind
            ),
            direction=(
                payload.direction if payload.direction is not None else existing.direction
            ),
            baseline=(
                payload.baseline if payload.baseline is not None else existing.baseline
            ),
            target=payload.target if payload.target is not None else existing.target,
            min_valid=(
                float(payload.min_valid)
                if payload.min_valid is not None
                else float(existing.min_valid)
            ),
            max_valid=(
                float(payload.max_valid)
                if payload.max_valid is not None
                else float(existing.max_valid)
            ),
            cadence=payload.cadence if payload.cadence is not None else existing.cadence,
            ordinal_labels=(
                list(payload.ordinal_labels)
                if payload.ordinal_labels is not None
                else list(existing.ordinal_labels)
            ),
            source_activity_ids=(
                list(payload.source_activity_ids)
                if payload.source_activity_ids is not None
                else list(existing.source_activity_ids)
            ),
            cumulative_source_field=(
                payload.cumulative_source_field
                if payload.cumulative_source_field is not None
                else existing.cumulative_source_field
            ),
            created_at=existing.created_at,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    return repo.upsert_metric(user.user_id, updated)


def archive_or_pause_goal(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    new_status: GoalStatusType,
) -> Goal:
    """Transitions a Goal between `active`, `paused`, `achieved`, and `archived` (`F22`, `A-04`, `A-08`).

    - Pausing (`paused`) marks linked active habits `habit_state='paused'` (`0` denominator penalty).
    - Resuming from `paused` to `active` restores linked paused habits to `building` and re-anchors
      `cycle_anchor_date = today_local` on any `every_n_days` habits (`A-04`).
    """
    if new_status not in VALID_GOAL_STATUSES:
        raise GoalsValidationError(f"Unsupported goal status: {new_status!r}")
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    today_local = clock.today_local(user.timezone)

    all_acts = {
        a.activity_id: a
        for a in repo.list_activities(user.user_id, include_archived=False)
    }
    linked_acts = _collect_goal_linked_activities(goal, all_acts)

    if new_status == "paused":
        for act in linked_acts:
            if act.habit_state != "paused":
                repo.upsert_activity(
                    user.user_id,
                    act.model_copy(update={"habit_state": "paused"}),
                )
    elif goal.status == "paused" and new_status == "active":
        for act in linked_acts:
            if act.habit_state == "paused":
                updates: dict[str, Any] = {"habit_state": "building"}
                if act.schedule_mode == "every_n_days":
                    updates["cycle_anchor_date"] = today_local
                repo.upsert_activity(user.user_id, act.model_copy(update=updates))

    goal_updates: dict[str, Any] = {"status": new_status}
    if (
        goal.status == "paused"
        and new_status == "active"
        and (goal.next_checkpoint_date is None or goal.next_checkpoint_date < today_local)
    ):
        goal_updates["next_checkpoint_date"] = compute_next_checkpoint_date(
            today_local,
            goal.checkpoint_cadence,
            interval_days=int(goal.checkpoint_interval_days),
            checkpoint_weekday=int(goal.checkpoint_weekday),
        )

    updated_goal = goal.model_copy(update=goal_updates)
    return repo.upsert_goal(user.user_id, updated_goal)


def extend_goal_phase(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    phase_id: str,
    extra_days: int,
    *,
    shift_target_date: bool = False,
) -> Goal:
    """Extends an active/upcoming `GoalPhase` by `extra_days` (`1..90`), shifting future phases cleanly (`F22`, `A-23`)."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    today_local = clock.today_local(user.timezone)
    updated_goal = _apply_phase_extension(
        goal,
        phase_id,
        extra_days,
        today_local,
        shift_target_date=shift_target_date,
    )
    return repo.upsert_goal(user.user_id, updated_goal)


def prepare_checkpoint_preview(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    *,
    config: AppConfig | None = None,
) -> CheckpointPreviewResponse:
    """Builds the read-only 4-step Checkpoint review preview for an owned Goal (`F23`)."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    today_local = clock.today_local(user.timezone)

    all_acts = {
        a.activity_id: a
        for a in repo.list_activities(user.user_id, include_archived=False)
    }
    linked_acts = _collect_goal_linked_activities(goal, all_acts)
    linked_tasks = repo.list_tasks(user.user_id, goal_id=goal.goal_id)
    metrics = repo.list_metrics(user.user_id, goal_id=goal.goal_id)
    measurements = repo.list_measurements(user.user_id, goal_id=goal.goal_id)
    prior_checkpoints = repo.list_checkpoints(user.user_id, goal_id=goal.goal_id)
    rollups = repo.list_habit_month_rollups(user.user_id)

    window_start = _resolve_checkpoint_window_start(goal, linked_acts, today_local)
    window_end = today_local
    cutoff_pct = config.diag_adherence_cutoff_pct if config is not None else 70

    audit = compute_objective_execution_audit(
        goal,
        linked_acts,
        rollups,
        linked_tasks,
        window_start,
        window_end,
        as_of_date=today_local,
        adherence_cutoff_pct=cutoff_pct,
    )
    metric_paces = [
        resolve_metric_value_and_pace(
            goal,
            met,
            measurements,
            today_local,
            month_rollups_or_entries=rollups,
        )
        for met in metrics
    ]
    diagnostic = compute_objective_verdict(
        goal,
        audit,
        metric_paces,
        checkpoints_count=len(prior_checkpoints),
        tone=user.tone,
        config=config,
        drift_alert_threshold_pct=int(user.drift_alert_threshold_pct),
    )
    snapshots = _build_checkpoint_metric_snapshots(metrics, metric_paces)

    return CheckpointPreviewResponse(
        goal_id=goal.goal_id,
        goal_title=goal.title,
        window_start_date=window_start,
        window_end_date=window_end,
        planned_actions=audit.planned_actions,
        completed_actions=audit.completed_actions,
        minimum_rescued_actions=audit.minimum_rescued_actions,
        missed_actions=audit.missed_actions,
        adherence_pct=audit.adherence_pct,
        metric_snapshots=snapshots,
        diagnostic=diagnostic,
        weekday_miss_hotspots=audit.weekday_miss_hotspots,
        active_phase=audit.active_phase,
        phase_transition_warning=audit.phase_transition_warning,
        suggested_adjustments=list(diagnostic.recommended_actions),
    )


def list_due_checkpoints(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    local_date: str | None = None,
) -> list[DueCheckpointItem]:
    """Returns due checkpoints for active objectives where `next_checkpoint_date <= today_local` (`F23`)."""
    today_iso = local_date if local_date is not None else clock.today_local(user.timezone)
    today_dt = parse_iso_date(today_iso)

    active_goals = repo.list_goals(user.user_id, status="active")
    due_items: list[DueCheckpointItem] = []
    for goal in active_goals:
        if goal.next_checkpoint_date is None or goal.next_checkpoint_date > today_iso:
            continue
        active_phase_title = ""
        for phase in goal.phases:
            if phase.start_date <= today_iso <= phase.end_date:
                active_phase_title = phase.title
                break
        days_over = max(0, (today_dt - parse_iso_date(goal.next_checkpoint_date)).days)
        due_items.append(
            DueCheckpointItem(
                goal_id=goal.goal_id,
                goal_title=goal.title,
                next_checkpoint_date=goal.next_checkpoint_date,
                days_overdue=days_over,
                is_due=True,
                active_phase_title=active_phase_title,
            )
        )
    due_items.sort(key=lambda item: (item.next_checkpoint_date, item.goal_id))
    return due_items


def _compute_shrunk_target(activity: Activity, current_target: int) -> int:
    if activity.kind == "duration":
        shrunk = max(5, int(round_half_up((current_target * 0.75) / 5.0) * 5))
        if shrunk >= current_target > 5:
            shrunk = max(5, current_target - 5)
        return shrunk
    shrunk = max(1, round_half_up(current_target * 0.75))
    if shrunk >= current_target > 1:
        shrunk = current_target - 1
    return shrunk


def submit_checkpoint(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    req: CheckpointCreateRequest,
    *,
    config: AppConfig | None = None,
) -> CheckpointCreateResponse:
    """Idempotently commits a guided Checkpoint, measurements, all 9 adjustments, and `+15` points (`F23`, `A-13`, `A-18`)."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)

    # 1. Fast-path idempotency replay check (zero mutations, zero double points!)
    existing_cp = repo.get_checkpoint_by_idempotency_key(user.user_id, req.idempotency_key)
    if existing_cp is not None:
        if existing_cp.goal_id != goal.goal_id:
            raise GoalsValidationError(
                "Idempotency key was already used for a different objective."
            )
        return CheckpointCreateResponse(
            checkpoint=existing_cp,
            deduplicated=True,
            points_awarded=0,
            total_points=repo.sum_score_points(user.user_id),
            next_checkpoint_date=goal.next_checkpoint_date,
            diagnostic=None,
        )

    # 2. Validate checkpoint local_date (cannot be in future)
    user_today = clock.today_local_date(user.timezone)
    today_local = req.local_date if req.local_date is not None else user_today.isoformat()
    try:
        cp_date = parse_iso_date(today_local)
    except ValueError as exc:
        raise GoalsValidationError(str(exc)) from exc
    if cp_date > user_today:
        raise GoalsValidationError("Checkpoint local_date cannot be in the future.")
    now_iso = clock.now_utc_iso()

    # 3. Load current objective state
    metrics = repo.list_metrics(user.user_id, goal_id=goal.goal_id)
    metrics_by_id = {m.metric_id: m for m in metrics}
    existing_measurements = repo.list_measurements(user.user_id, goal_id=goal.goal_id)
    all_user_acts = repo.list_activities(user.user_id, include_archived=True)
    all_acts_by_id = {a.activity_id: a for a in all_user_acts}
    active_acts_by_id = {a.activity_id: a for a in all_user_acts if not a.archived}
    goal_activities = _collect_goal_linked_activities(goal, active_acts_by_id)
    goal_act_map = {a.activity_id: a for a in goal_activities}
    goal_tasks = repo.list_tasks(user.user_id, goal_id=goal.goal_id)
    prior_checkpoints = repo.list_checkpoints(user.user_id, goal_id=goal.goal_id)
    rollups = repo.list_habit_month_rollups(user.user_id)

    # 4. Validate submitted metric measurements and build new Measurement records
    new_measurements: list[Measurement] = []
    for m_in in req.measurements:
        metric = metrics_by_id.get(m_in.metric_id)
        if metric is None:
            owned_other = repo.get_metric(user.user_id, m_in.metric_id)
            if owned_other is None:
                raise ResourceNotFoundError(f"Metric '{m_in.metric_id}' not found.")
            raise GoalsValidationError(
                f"Metric '{m_in.metric_id}' does not belong to goal '{goal.goal_id}'."
            )
        if isinstance(m_in.value, bool):
            raise GoalsValidationError("Measurement value must be numeric, not boolean.")
        val = float(m_in.value)
        if not math.isfinite(val):
            raise GoalsValidationError("Measurement value must be a finite number.")
        if val < float(metric.min_valid) or val > float(metric.max_valid):
            raise GoalsValidationError(
                f"Measurement value {val} lies outside valid range "
                f"[{metric.min_valid}, {metric.max_valid}] for metric '{metric.name}'."
            )
        try:
            new_measurements.append(
                Measurement(
                    measurement_id=next_monotonic_id("msr"),
                    metric_id=metric.metric_id,
                    goal_id=goal.goal_id,
                    user_id=user.user_id,
                    value=val,
                    local_date=today_local,
                    note=m_in.note,
                    created_at=now_iso,
                )
            )
        except (ValidationError, ValueError) as exc:
            raise GoalsValidationError(str(exc)) from exc

    # 5. Re-run execution audit & diagnostics with the new measurements included
    combined_measurements = [*existing_measurements, *new_measurements]
    window_start = _resolve_checkpoint_window_start(goal, goal_activities, today_local)
    window_end = today_local
    cutoff_pct = config.diag_adherence_cutoff_pct if config is not None else 70

    audit = compute_objective_execution_audit(
        goal,
        goal_activities,
        rollups,
        goal_tasks,
        window_start,
        window_end,
        as_of_date=today_local,
        adherence_cutoff_pct=cutoff_pct,
    )
    metric_paces = [
        resolve_metric_value_and_pace(
            goal,
            met,
            combined_measurements,
            today_local,
            month_rollups_or_entries=rollups,
        )
        for met in metrics
    ]
    diagnostic = compute_objective_verdict(
        goal,
        audit,
        metric_paces,
        checkpoints_count=len(prior_checkpoints) + 1,
        tone=user.tone,
        config=config,
        drift_alert_threshold_pct=int(user.drift_alert_threshold_pct),
    )
    metric_snapshots = _build_checkpoint_metric_snapshots(metrics, metric_paces)

    # 6. Apply all 9 1-tap adjustment actions cleanly (deduplicating activity mutations per activity_id)
    working_goal = goal
    mutated_activities: dict[str, Activity] = {}
    new_tasks: list[Task] = []
    adjustments_applied: list[str] = []

    def _resolve_targets(adj: CheckpointAdjustmentInput) -> list[Activity]:
        if adj.activity_id is not None:
            if adj.activity_id in goal_act_map:
                return [mutated_activities.get(adj.activity_id, goal_act_map[adj.activity_id])]
            existing_other = all_acts_by_id.get(adj.activity_id)
            if existing_other is None:
                raise ResourceNotFoundError(f"Activity '{adj.activity_id}' not found.")
            raise GoalsValidationError(
                f"Activity '{adj.activity_id}' is not an active habit on goal '{goal.goal_id}'."
            )
        return [mutated_activities.get(a.activity_id, a) for a in goal_activities]

    for adj in req.adjustments:
        action = adj.action
        if action == "keep_plan":
            adjustments_applied.append("keep_plan")

        elif action == "shrink_targets":
            targets = _resolve_targets(adj)
            if adj.activity_id is not None:
                if targets[0].kind not in ("duration", "count"):
                    raise GoalsValidationError(
                        f"Cannot shrink target on '{targets[0].kind}' activity '{targets[0].title}'."
                    )
                resizable = targets
            else:
                resizable = [a for a in targets if a.kind in ("duration", "count")]
            if not resizable:
                raise GoalsValidationError("No resizable duration or count habits available to shrink.")
            for act in resizable:
                eff = resolve_effective_habit_spec(act, working_goal.phases, today_local)
                new_target = (
                    int(adj.daily_target)
                    if adj.daily_target is not None
                    else _compute_shrunk_target(act, eff.daily_target)
                )
                try:
                    updated_hist = append_effective_frequency_rule(
                        act,
                        effective_date=today_local,
                        schedule_mode=eff.schedule_mode,
                        frequency_target=eff.frequency_target,
                        schedule_days=eff.schedule_days,
                        daily_target=new_target,
                    )
                    updated_act = Activity.model_validate(
                        act.model_copy(
                            update={
                                "daily_target": new_target,
                                "frequency_history": updated_hist,
                            }
                        ).model_dump()
                    )
                except (ValidationError, ValueError) as exc:
                    raise GoalsValidationError(str(exc)) from exc
                mutated_activities[act.activity_id] = updated_act
                adjustments_applied.append(
                    f"shrink_targets:{act.activity_id}:{eff.daily_target}->{new_target}"[:160]
                )

        elif action == "adjust_frequency":
            targets = _resolve_targets(adj)
            if not targets:
                raise GoalsValidationError("No active habits available to adjust frequency.")
            for act in targets:
                eff = resolve_effective_habit_spec(act, working_goal.phases, today_local)
                new_mode = adj.schedule_mode if adj.schedule_mode is not None else eff.schedule_mode
                if adj.frequency_target is not None:
                    new_freq: int | None = int(adj.frequency_target)
                elif new_mode == "fixed_days" and eff.schedule_mode != "fixed_days":
                    new_freq = None
                else:
                    new_freq = eff.frequency_target
                new_days = (
                    list(adj.schedule_days)
                    if adj.schedule_days is not None
                    else list(eff.schedule_days)
                )
                new_target = (
                    1
                    if act.kind in ("yes_no", "avoid")
                    else (int(adj.daily_target) if adj.daily_target is not None else eff.daily_target)
                )
                try:
                    updated_hist = append_effective_frequency_rule(
                        act,
                        effective_date=today_local,
                        schedule_mode=new_mode,
                        frequency_target=new_freq,
                        schedule_days=new_days,
                        daily_target=new_target,
                    )
                    act_updates: dict[str, Any] = {
                        "schedule_mode": new_mode,
                        "frequency_target": new_freq,
                        "schedule_days": new_days,
                        "daily_target": new_target,
                        "frequency_history": updated_hist,
                    }
                    if new_mode == "every_n_days":
                        act_updates["cycle_anchor_date"] = today_local
                    updated_act = Activity.model_validate(
                        act.model_copy(update=act_updates).model_dump()
                    )
                except (ValidationError, ValueError) as exc:
                    raise GoalsValidationError(str(exc)) from exc
                mutated_activities[act.activity_id] = updated_act
                adjustments_applied.append(
                    f"adjust_frequency:{act.activity_id}:{new_mode}"[:160]
                )

        elif action == "enter_7d_recovery":
            targets = _resolve_targets(adj)
            if adj.activity_id is None:
                targets = [a for a in targets if a.habit_state != "paused"]
            if not targets:
                raise GoalsValidationError("No active habits available for 7-day recovery.")
            recovery_until = (cp_date + timedelta(days=6)).isoformat()
            for act in targets:
                mutated_activities[act.activity_id] = act.model_copy(
                    update={"recovery_until_date": recovery_until}
                )
            adjustments_applied.append(f"enter_7d_recovery:until={recovery_until}"[:160])

        elif action == "extend_phase":
            target_phase_id = adj.phase_id
            if target_phase_id is None:
                if audit.active_phase is not None:
                    target_phase_id = audit.active_phase.phase_id
                else:
                    next_open = next(
                        (p for p in working_goal.phases if p.end_date >= today_local),
                        None,
                    )
                    if next_open is None:
                        raise GoalsValidationError(
                            "No active or upcoming phase available to extend."
                        )
                    target_phase_id = next_open.phase_id
            extra = int(adj.extra_days) if adj.extra_days is not None else 7
            working_goal = _apply_phase_extension(
                working_goal,
                target_phase_id,
                extra,
                today_local,
                shift_target_date=adj.shift_target_date,
            )
            adjustments_applied.append(f"extend_phase:{target_phase_id}:+{extra}d"[:160])

        elif action == "add_if_then":
            if adj.if_then_plan is None:
                raise GoalsValidationError("add_if_then adjustment requires if_then_plan.")
            targets = _resolve_targets(adj)
            if not targets:
                raise GoalsValidationError("No active habit available to attach if_then_plan.")
            target_act = targets[0]
            if len(target_act.if_then_plans) >= 3:
                raise GoalsValidationError("An activity may have at most 3 if_then_plans.")
            updated_act = target_act.model_copy(
                update={"if_then_plans": [*target_act.if_then_plans, adj.if_then_plan]}
            )
            mutated_activities[target_act.activity_id] = updated_act
            adjustments_applied.append(f"add_if_then:{target_act.activity_id}"[:160])

        elif action == "add_corrective_task":
            if not adj.task_title:
                raise GoalsValidationError(
                    "add_corrective_task adjustment requires a non-empty task_title."
                )
            due_iso = adj.task_due_date or (cp_date + timedelta(days=3)).isoformat()
            planned_iso = adj.task_due_date or today_local
            active_pid = audit.active_phase.phase_id if audit.active_phase is not None else None
            active_plabel = audit.active_phase.title if audit.active_phase is not None else ""
            try:
                task = Task(
                    task_id=next_monotonic_id("tsk"),
                    user_id=user.user_id,
                    category_id=working_goal.category_id,
                    goal_id=working_goal.goal_id,
                    phase_id=active_pid,
                    phase_label=active_plabel,
                    title=adj.task_title,
                    due_date=due_iso,
                    planned_date=planned_iso,
                    estimated_minutes=int(adj.task_estimated_minutes),
                    status="todo",
                    created_at=now_iso,
                )
            except (ValidationError, ValueError) as exc:
                raise GoalsValidationError(str(exc)) from exc
            new_tasks.append(task)
            adjustments_applied.append(f"add_corrective_task:{task.task_id}"[:160])

        elif action == "extend_target_date":
            if adj.new_target_date is not None:
                new_td = adj.new_target_date
                if parse_iso_date(new_td) < cp_date:
                    raise GoalsValidationError(
                        "new_target_date cannot be earlier than the checkpoint date."
                    )
                if working_goal.start_date is not None and new_td < working_goal.start_date:
                    raise GoalsValidationError(
                        "new_target_date cannot be earlier than goal start_date."
                    )
            elif working_goal.target_date is not None:
                shift_days = int(adj.extra_days) if adj.extra_days is not None else 14
                new_td = (parse_iso_date(working_goal.target_date) + timedelta(days=shift_days)).isoformat()
            else:
                raise GoalsValidationError(
                    "extend_target_date requires new_target_date when goal has no target_date."
                )
            working_goal = working_goal.model_copy(update={"target_date": new_td})
            adjustments_applied.append(f"extend_target_date:{new_td}"[:160])

        elif action == "graduate_maintenance":
            targets = _resolve_targets(adj)
            if not targets:
                raise GoalsValidationError("No active habits available to graduate to maintenance.")
            for act in targets:
                mutated_activities[act.activity_id] = act.model_copy(
                    update={"habit_state": "maintenance"}
                )
                adjustments_applied.append(f"graduate_maintenance:{act.activity_id}"[:160])

    # 7. Advance goal checkpoint schedule, award +15 points, and commit atomically
    next_cp_date = compute_next_checkpoint_date(
        today_local,
        working_goal.checkpoint_cadence,
        interval_days=int(working_goal.checkpoint_interval_days),
        checkpoint_weekday=int(working_goal.checkpoint_weekday),
    )
    try:
        final_goal = Goal.model_validate(
            working_goal.model_copy(
                update={
                    "last_checkpoint_date": today_local,
                    "next_checkpoint_date": next_cp_date,
                }
            ).model_dump()
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    checkpoint_id = next_monotonic_id("chk")
    score_event = award_checkpoint_completion_points(
        user.user_id,
        checkpoint_id,
        today_local,
        now_iso,
    )
    try:
        checkpoint = Checkpoint(
            checkpoint_id=checkpoint_id,
            goal_id=goal.goal_id,
            user_id=user.user_id,
            local_date=today_local,
            window_start_date=window_start,
            window_end_date=window_end,
            idempotency_key=req.idempotency_key,
            planned_actions=audit.planned_actions,
            completed_actions=audit.completed_actions,
            minimum_rescued_actions=audit.minimum_rescued_actions,
            missed_actions=audit.missed_actions,
            adherence_pct=audit.adherence_pct,
            verdict=diagnostic.verdict,
            metric_snapshots=metric_snapshots,
            reflection_note=req.reflection_note,
            obstacle_note=req.obstacle_note,
            adjustments_applied=adjustments_applied,
            active_phase_id=(
                audit.active_phase.phase_id if audit.active_phase is not None else None
            ),
            points_awarded=int(score_event.points),
            created_at=now_iso,
        )
        stored_cp, deduplicated = repo.commit_checkpoint(
            user.user_id,
            checkpoint,
            updated_goal=final_goal,
            new_measurements=new_measurements,
            updated_activities=list(mutated_activities.values()),
            new_tasks=new_tasks,
            score_event=score_event,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    total_points = repo.sum_score_points(user.user_id)
    if deduplicated:
        return CheckpointCreateResponse(
            checkpoint=stored_cp,
            deduplicated=True,
            points_awarded=0,
            total_points=total_points,
            next_checkpoint_date=goal.next_checkpoint_date,
            diagnostic=None,
        )

    return CheckpointCreateResponse(
        checkpoint=stored_cp,
        deduplicated=False,
        points_awarded=int(score_event.points),
        total_points=total_points,
        next_checkpoint_date=next_cp_date,
        diagnostic=diagnostic,
    )


def record_measurement(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    metric_id: str,
    payload: MeasurementCreateRequest,
) -> MeasurementCreateResponse:
    """Validates bounds and local_date, persists a Measurement, and returns updated progress_pct."""
    metric = _lookup_owned_metric(repo, user.user_id, metric_id)
    if repo.get_goal(user.user_id, metric.goal_id) is None:
        raise ResourceNotFoundError("Parent goal not found.")

    if isinstance(payload.value, bool):
        raise GoalsValidationError("Measurement value must be numeric, not boolean.")
    val = float(payload.value)
    if not math.isfinite(val):
        raise GoalsValidationError("Measurement value must be a finite number.")
    if val < float(metric.min_valid) or val > float(metric.max_valid):
        raise GoalsValidationError(
            f"Measurement value {val} lies outside valid range [{metric.min_valid}, {metric.max_valid}]."
        )

    user_today = clock.today_local_date(user.timezone)
    resolved_date_str = (
        payload.local_date if payload.local_date is not None else user_today.isoformat()
    )
    try:
        meas_date = parse_iso_date(resolved_date_str)
    except ValueError as exc:
        raise GoalsValidationError(str(exc)) from exc

    if meas_date > user_today:
        raise GoalsValidationError("Measurement local_date cannot be in the future.")

    try:
        measurement = Measurement(
            measurement_id=next_monotonic_id("msr"),
            metric_id=metric.metric_id,
            goal_id=metric.goal_id,
            user_id=user.user_id,
            value=val,
            local_date=meas_date.isoformat(),
            note=payload.note,
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    stored = repo.add_measurement(user.user_id, measurement)
    all_measurements = repo.list_measurements(user.user_id, metric_id=metric.metric_id)
    latest = resolve_latest_measurement(all_measurements) or stored
    progress_pct = compute_metric_progress_pct(metric, latest.value)
    return MeasurementCreateResponse(
        measurement=stored,
        progress_pct=progress_pct,
    )


def _build_enriched_metric_view(
    metric: Metric,
    measurements: list[Measurement],
    today_local: str,
    goal_status: GoalStatusType,
    *,
    pace: MetricPaceResolution | None = None,
) -> EnrichedMetricView:
    latest = resolve_latest_measurement(measurements)
    if (
        metric.measure_kind == "cumulative"
        and metric.source_activity_ids
        and pace is not None
    ):
        latest_value = pace.current_value
        progress_pct = round_half_up(pace.actual_progress_pct)
    else:
        latest_value = float(latest.value) if latest is not None else None
        progress_pct = compute_metric_progress_pct(metric, latest_value)
    last_date = latest.local_date if latest is not None else None
    return EnrichedMetricView(
        metric=metric,
        progress_pct=progress_pct,
        is_due=is_metric_due(metric, last_date, today_local, goal_status=goal_status),
        latest_value=latest_value,
        measurements=measurements,
        expected_value_today=pace.expected_value_today if pace is not None else None,
        expected_progress_pct=pace.expected_progress_pct if pace is not None else None,
        pace_delta_pct=pace.pace_delta_pct if pace is not None else None,
        required_weekly_rate=pace.required_weekly_rate if pace is not None else None,
        projected_completion_date=pace.projected_completion_date if pace is not None else None,
        expected_curve=list(pace.expected_curve) if pace is not None else [],
    )


def _build_linked_activity_view(
    activity: Activity,
    active_entries: Sequence[TimeEntry],
    today_local: str,
    streak_freezes_available: int,
) -> GoalLinkedActivityView:
    c7 = compute_activity_consistency(activity, active_entries, today_local, window_days=7)
    c30 = compute_activity_consistency(activity, active_entries, today_local, window_days=30)
    streak = compute_activity_streak(
        activity,
        active_entries,
        today_local,
        streak_freezes_available=streak_freezes_available,
    )
    return GoalLinkedActivityView(
        activity_id=activity.activity_id,
        title=activity.title,
        kind=activity.kind,
        consistency_7d_pct=int(c7["pct"]),
        consistency_30d_pct=int(c30["pct"]),
        current_streak=int(streak["current_streak"]),
    )


def _compute_goal_votes_and_momentum(
    goal: Goal,
    metric_views: Sequence[EnrichedMetricView],
    activities_by_id: dict[str, Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> tuple[int, int, GoalMomentumSignal]:
    """Computes `(identity_votes_30d, identity_votes_total, momentum_signal)` for `goal`."""
    today_dt = parse_iso_date(today_local)
    window_start_iso = (today_dt - timedelta(days=13)).isoformat()

    active_linked_acts = [
        act for act in _collect_goal_linked_activities(goal, activities_by_id) if not act.archived
    ]
    votes_30d, votes_total = count_activity_identity_votes(
        active_linked_acts,
        active_entries,
        today_local,
    )

    due_days_14d = sum(
        1
        for offset in range(14)
        if any(
            is_activity_due_on_date(act, today_dt - timedelta(days=offset))
            for act in active_linked_acts
        )
    )
    c14_list = [
        compute_activity_consistency(act, active_entries, today_local, window_days=14)
        for act in active_linked_acts
    ]
    due_c14 = [c for c in c14_list if int(c["days_due"]) > 0]
    avg_effort_pct = (
        half_up_round_pct(
            sum(int(c["pct"]) for c in due_c14),
            len(due_c14) * 100,
        )
        if due_c14
        else 0
    )

    avg_metric_progress_pct: float | None = None
    is_flat_14d = False
    if metric_views:
        avg_metric_progress_pct = round(
            sum(float(mv.progress_pct) for mv in metric_views) / len(metric_views),
            1,
        )
        deltas: list[float] = []
        any_anchor = False
        for mv in metric_views:
            prior_ms = [ms for ms in mv.measurements if ms.local_date <= window_start_iso]
            if prior_ms:
                anchor_ms = resolve_latest_measurement(prior_ms)
                anchor_pct = compute_metric_progress_pct(
                    mv.metric,
                    anchor_ms.value if anchor_ms is not None else None,
                )
                deltas.append(float(mv.progress_pct) - float(anchor_pct))
                any_anchor = True
            elif len(mv.measurements) >= 2:
                anchor_pct = compute_metric_progress_pct(
                    mv.metric,
                    mv.measurements[0].value,
                )
                deltas.append(float(mv.progress_pct) - float(anchor_pct))
                any_anchor = True
            else:
                deltas.append(float(mv.progress_pct))
        is_flat_14d = any_anchor and (sum(deltas) / len(deltas) <= 0.0)

    state: GoalMomentumStateLiteral
    if goal.status == "achieved" or (
        len(metric_views) > 0
        and all(
            mv.progress_pct is not None and mv.progress_pct >= 100.0
            for mv in metric_views
        )
    ):
        state = "achieved"
        label = "Goal achieved"
        summary = "Target reached — keep your system steady to lock in the result."
    elif not active_linked_acts or due_days_14d < 5:
        state = "getting_started"
        label = "Getting started"
        summary = "Log a few more scheduled days to unlock your 14-day momentum signal."
    elif (
        due_days_14d >= 5
        and avg_effort_pct >= 75
        and (
            avg_metric_progress_pct is None
            or avg_metric_progress_pct < 25.0
            or (avg_metric_progress_pct < 50.0 and is_flat_14d)
        )
    ):
        state = "plateau_stay_course"
        label = "Stay the course"
        summary = (
            f"{avg_effort_pct}% 14d effort — results often lag behind consistent habits."
        )
    elif due_days_14d >= 5 and (
        (avg_effort_pct >= 70 and (avg_metric_progress_pct or 0.0) >= 25.0)
        or ((avg_metric_progress_pct or 0.0) >= 50.0 and avg_effort_pct >= 60)
    ):
        state = "compounding"
        label = "Compounding"
        summary = (
            f"{avg_effort_pct}% 14d effort is translating into measurable progress."
        )
    else:
        state = "effort_gap"
        label = "Needs steady reps"
        summary = (
            f"{avg_effort_pct}% 14d effort — shrink to a 2-minute starter to rebuild daily momentum."
        )

    signal = GoalMomentumSignal(
        state=state,
        label=label,
        summary=summary,
        due_days_14d=due_days_14d,
        avg_effort_consistency_14d_pct=avg_effort_pct,
        avg_metric_progress_pct=avg_metric_progress_pct,
    )
    return votes_30d, votes_total, signal


def _assemble_enriched_goal_view(
    *,
    goal: Goal,
    user: User,
    goal_metrics: Sequence[Metric],
    measurements_by_metric: dict[str, list[Measurement]],
    activities_by_id: dict[str, Activity],
    active_entries: Sequence[TimeEntry],
    month_rollups: Sequence[HabitMonthRollup],
    goal_tasks: Sequence[Task],
    goal_checkpoints: Sequence[Checkpoint],
    today_local: str,
    linked_cache: dict[str, GoalLinkedActivityView],
    config: AppConfig | None = None,
) -> EnrichedGoalView:
    goal_linked_acts = _collect_goal_linked_activities(goal, activities_by_id)
    active_goal_acts = [a for a in goal_linked_acts if not a.archived]
    rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry] = (
        month_rollups if month_rollups else active_entries
    )

    metric_paces: list[MetricPaceResolution] = []
    metric_views: list[EnrichedMetricView] = []
    expected_curves: dict[str, list[tuple[str, float]]] = {}
    for met in goal_metrics:
        met_ms = measurements_by_metric.get(met.metric_id, [])
        pace = resolve_metric_value_and_pace(
            goal,
            met,
            met_ms,
            today_local,
            month_rollups_or_entries=rollups_or_entries,
        )
        metric_paces.append(pace)
        expected_curves[met.metric_id] = list(pace.expected_curve)
        metric_views.append(
            _build_enriched_metric_view(
                met,
                met_ms,
                today_local,
                goal.status,
                pace=pace,
            )
        )

    linked_views: list[GoalLinkedActivityView] = []
    for act in goal_linked_acts:
        aid = act.activity_id
        cached = linked_cache.get(aid)
        if cached is None:
            cached = _build_linked_activity_view(
                act,
                active_entries,
                today_local,
                int(user.streak_freezes_available),
            )
            linked_cache[aid] = cached
        linked_views.append(cached)

    votes_30d, votes_total, momentum_signal = _compute_goal_votes_and_momentum(
        goal,
        metric_views,
        activities_by_id,
        active_entries,
        today_local,
    )

    window_start = _resolve_checkpoint_window_start(goal, active_goal_acts, today_local)
    cutoff_pct = config.diag_adherence_cutoff_pct if config is not None else 70
    audit = compute_objective_execution_audit(
        goal,
        active_goal_acts,
        rollups_or_entries,
        goal_tasks,
        window_start,
        today_local,
        as_of_date=today_local,
        adherence_cutoff_pct=cutoff_pct,
    )
    diagnostic = compute_objective_verdict(
        goal,
        audit,
        metric_paces,
        checkpoints_count=len(goal_checkpoints),
        tone=user.tone,
        config=config,
        drift_alert_threshold_pct=int(user.drift_alert_threshold_pct),
    )

    return EnrichedGoalView(
        goal=goal,
        metrics=metric_views,
        linked_activities=linked_views,
        identity_votes_30d=votes_30d,
        identity_votes_total=votes_total,
        momentum_signal=momentum_signal,
        diagnostic=diagnostic,
        expected_curve=expected_curves,
        checkpoints_count=len(goal_checkpoints),
        active_phase=audit.active_phase,
        linked_tasks=list(goal_tasks),
    )


def list_enriched_goals(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    include_archived: bool = False,
    config: AppConfig | None = None,
) -> GoalsListResponse:
    """Assembles enriched Goal cards with metrics, piecewise expected pace, linked habits, and 2x2 diagnostics."""
    goals = repo.list_goals(user.user_id, include_archived=include_archived)
    if not goals:
        return GoalsListResponse(goals=[])

    today_local = clock.today_local(user.timezone)
    metrics_by_goal: dict[str, list[Metric]] = defaultdict(list)
    for metric in repo.list_metrics(user.user_id):
        metrics_by_goal[metric.goal_id].append(metric)

    measurements_by_metric: dict[str, list[Measurement]] = defaultdict(list)
    for ms in repo.list_measurements(user.user_id):
        measurements_by_metric[ms.metric_id].append(ms)

    activities_by_id = {
        a.activity_id: a
        for a in repo.list_activities(user.user_id, include_archived=True)
    }
    has_any_linked = any(
        g.linked_activity_ids for g in goals
    ) or any(a.goal_id is not None for a in activities_by_id.values())
    active_entries: list[TimeEntry] = (
        repo.list_time_entries(user.user_id, end_date=today_local, include_undone=False)
        if has_any_linked
        else []
    )
    month_rollups = repo.list_habit_month_rollups(user.user_id) if has_any_linked else []

    tasks_by_goal: dict[str, list[Task]] = defaultdict(list)
    for task in repo.list_tasks(user.user_id):
        if task.goal_id is not None and task.status != "archived":
            tasks_by_goal[task.goal_id].append(task)

    checkpoints_by_goal: dict[str, list[Checkpoint]] = defaultdict(list)
    for cp in repo.list_checkpoints(user.user_id):
        checkpoints_by_goal[cp.goal_id].append(cp)

    linked_cache: dict[str, GoalLinkedActivityView] = {}
    enriched_goals = [
        _assemble_enriched_goal_view(
            goal=goal,
            user=user,
            goal_metrics=metrics_by_goal.get(goal.goal_id, ()),
            measurements_by_metric=measurements_by_metric,
            activities_by_id=activities_by_id,
            active_entries=active_entries,
            month_rollups=month_rollups,
            goal_tasks=tasks_by_goal.get(goal.goal_id, ()),
            goal_checkpoints=checkpoints_by_goal.get(goal.goal_id, ()),
            today_local=today_local,
            linked_cache=linked_cache,
            config=config,
        )
        for goal in goals
    ]
    return GoalsListResponse(goals=enriched_goals)


def get_enriched_goal(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    *,
    config: AppConfig | None = None,
) -> EnrichedGoalView:
    """Returns a single enriched Goal with v2 diagnostics and piecewise pace (`404` if missing or foreign)."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    today_local = clock.today_local(user.timezone)

    metrics = repo.list_metrics(user.user_id, goal_id=goal.goal_id)
    measurements_by_metric: dict[str, list[Measurement]] = defaultdict(list)
    for ms in repo.list_measurements(user.user_id, goal_id=goal.goal_id):
        measurements_by_metric[ms.metric_id].append(ms)

    activities_by_id = {
        a.activity_id: a
        for a in repo.list_activities(user.user_id, include_archived=True)
    }
    goal_linked = _collect_goal_linked_activities(goal, activities_by_id)
    active_entries: list[TimeEntry] = (
        repo.list_time_entries(user.user_id, end_date=today_local, include_undone=False)
        if goal_linked
        else []
    )
    month_rollups = repo.list_habit_month_rollups(user.user_id) if goal_linked else []
    goal_tasks = [
        t
        for t in repo.list_tasks(user.user_id, goal_id=goal.goal_id)
        if t.status != "archived"
    ]
    goal_checkpoints = repo.list_checkpoints(user.user_id, goal_id=goal.goal_id)

    return _assemble_enriched_goal_view(
        goal=goal,
        user=user,
        goal_metrics=metrics,
        measurements_by_metric=measurements_by_metric,
        activities_by_id=activities_by_id,
        active_entries=active_entries,
        month_rollups=month_rollups,
        goal_tasks=goal_tasks,
        goal_checkpoints=goal_checkpoints,
        today_local=today_local,
        linked_cache={},
        config=config,
    )


def list_due_measurements(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    local_date: str | None = None,
) -> list[DueMeasurementPrompt]:
    """Returns due metric check-in prompts for active goals on `local_date` (hook for `stride/api/today.py`)."""
    resolved_date = local_date if local_date is not None else clock.today_local(user.timezone)
    parse_iso_date(resolved_date)

    active_goals = {
        g.goal_id: g for g in repo.list_goals(user.user_id, status="active")
    }
    if not active_goals:
        return []

    measurements_by_metric: dict[str, list[Measurement]] = defaultdict(list)
    for ms in repo.list_measurements(user.user_id):
        measurements_by_metric[ms.metric_id].append(ms)

    prompts: list[DueMeasurementPrompt] = []
    for metric in repo.list_metrics(user.user_id):
        goal = active_goals.get(metric.goal_id)
        if goal is None:
            continue
        latest = resolve_latest_measurement(measurements_by_metric.get(metric.metric_id, ()))
        last_date = latest.local_date if latest is not None else None
        if is_metric_due(metric, last_date, resolved_date, goal_status=goal.status):
            prompts.append(
                DueMeasurementPrompt(
                    metric_id=metric.metric_id,
                    goal_id=goal.goal_id,
                    goal_title=goal.title,
                    metric_name=metric.name,
                    unit=metric.unit,
                    cadence=metric.cadence,
                    last_measured_date=last_date,
                )
            )
    return prompts


def build_shared_measurements_summary(
    repo: StrideRepository,
    user_id: str,
) -> list[dict[str, Any]]:
    """Builds opt-in measurement summaries for household members with `share_measurements=True`."""
    goals_by_id = {
        g.goal_id: g for g in repo.list_goals(user_id, include_archived=False)
    }
    if not goals_by_id:
        return []

    measurements_by_metric: dict[str, list[Measurement]] = defaultdict(list)
    for ms in repo.list_measurements(user_id):
        measurements_by_metric[ms.metric_id].append(ms)

    summaries: list[dict[str, Any]] = []
    for metric in repo.list_metrics(user_id):
        goal = goals_by_id.get(metric.goal_id)
        if goal is None:
            continue
        latest = resolve_latest_measurement(measurements_by_metric.get(metric.metric_id, ()))
        latest_val = float(latest.value) if latest is not None else None
        summaries.append(
            {
                "goal_id": goal.goal_id,
                "goal_title": goal.title,
                "metric_id": metric.metric_id,
                "metric_name": metric.name,
                "unit": metric.unit,
                "direction": metric.direction,
                "baseline": float(metric.baseline),
                "target": float(metric.target),
                "latest_value": latest_val,
                "progress_pct": compute_metric_progress_pct(metric, latest_val),
                "last_measured_date": latest.local_date if latest is not None else None,
            }
        )
    return summaries
