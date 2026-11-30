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
"""Objective execution audit, 5-kind metric pace with piecewise phases, OLS ETA, and gap-free 2x2 diagnostics."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from stride.clock import parse_iso_date
from stride.config import AppConfig
from stride.models import (
    Activity,
    CheckpointAdjustmentActionType,
    DiagnosticVerdictType,
    DueCheckpointItem,
    Goal,
    GoalPhase,
    HabitMonthRollup,
    HabitStateType,
    MeasureKindType,
    Measurement,
    Metric,
    ObjectiveDiagnostic,
    ScheduleModeType,
    Task,
    TimeEntry,
    TodayExecutionReality,
    ToneType,
    User,
    WeekdayMissHotspot,
)
from stride.services.consistency_service import (
    compute_activity_period_stats,
    compute_activity_today_urgency,
    evaluate_miss_twice_state,
    half_up_round_pct,
    normalize_activity_day_summaries,
    resolve_effective_habit_spec,
    round_half_up,
)

WEEKDAY_LABELS: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class HabitAuditBreakdown:
    """Per-habit execution breakdown inside an `ObjectiveExecutionAudit`."""

    activity_id: str
    title: str
    schedule_mode: ScheduleModeType
    planned_actions: int
    completed_actions: int
    minimum_rescued_actions: int
    missed_actions: int
    left_actions: int
    weighted_completed: float
    adherence_pct: float
    habit_state: HabitStateType
    active_phase_title: str = ""


@dataclass(frozen=True)
class ObjectiveExecutionAudit:
    """Aggregated execution reality across an objective's linked habits, milestone tasks, and phases."""

    goal_id: str
    window_start_date: str
    window_end_date: str
    planned_actions: int
    completed_actions: int
    minimum_rescued_actions: int
    missed_actions: int
    left_actions: int
    weighted_completed: float
    adherence_pct: float
    habit_breakdowns: list[HabitAuditBreakdown]
    overdue_tasks: list[Task]
    active_phase: GoalPhase | None
    phase_transition_warning: bool
    weekday_miss_hotspots: list[WeekdayMissHotspot]
    active_days: int


@dataclass(frozen=True)
class MetricPaceResolution:
    """Resolved value, piecewise expected trajectory, pace delta, required rate, and OLS ETA for one metric."""

    metric_id: str
    metric_name: str
    measure_kind: MeasureKindType
    unit: str
    current_value: float | None
    expected_value_today: float | None
    actual_progress_pct: float
    expected_progress_pct: float | None
    pace_delta_pct: float | None
    required_weekly_rate: float | None
    projected_completion_date: str | None
    slope_per_week: float | None
    is_moving_toward_target: bool
    expected_curve: list[tuple[str, float]]


def _coerce_date(value: date | str) -> date:
    return value if isinstance(value, date) else parse_iso_date(value)


def _resolve_goal_start_iso(
    goal: Goal,
    linked_activities: Sequence[Activity] = (),
) -> str:
    """Determines the earliest meaningful start date for an objective."""
    candidates: list[str] = []
    if goal.start_date is not None:
        candidates.append(goal.start_date)
    if goal.phases:
        ordered_phases = sorted(
            goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id)
        )
        candidates.append(ordered_phases[0].start_date)
    for act in linked_activities:
        candidates.append(act.created_local_date)
    if not candidates and goal.created_at and len(goal.created_at) >= 10:
        candidates.append(goal.created_at[:10])
    if not candidates:
        return "1970-01-01"
    return min(candidates)


def compute_objective_execution_audit(
    goal: Goal,
    activities: Sequence[Activity],
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    tasks: Sequence[Task],
    start_date: date | str,
    end_date: date | str,
    *,
    as_of_date: date | str | None = None,
    adherence_cutoff_pct: int = 70,
) -> ObjectiveExecutionAudit:
    """Audits linked habits, milestone tasks, phases, transition warnings, and weekday miss hotspots."""
    start_dt = _coerce_date(start_date)
    end_dt = _coerce_date(end_date)
    as_of_dt = _coerce_date(as_of_date) if as_of_date is not None else None
    eval_dt = as_of_dt if as_of_dt is not None else end_dt
    start_iso = start_dt.isoformat()
    end_iso = end_dt.isoformat()
    eval_iso = eval_dt.isoformat()

    linked_id_set = set(goal.linked_activity_ids)
    linked_activities = [
        a
        for a in activities
        if not a.archived and (a.goal_id == goal.goal_id or a.activity_id in linked_id_set)
    ]

    planned_actions = 0
    completed_actions = 0
    minimum_rescued_actions = 0
    missed_actions = 0
    left_actions = 0
    weighted_completed = 0.0
    weekday_planned: dict[int, int] = defaultdict(int)
    weekday_misses: dict[int, int] = defaultdict(int)
    habit_breakdowns: list[HabitAuditBreakdown] = []

    for act in linked_activities:
        stats = compute_activity_period_stats(
            act,
            month_rollups_or_entries,
            start_dt,
            end_dt,
            goal_phases=goal.phases,
            as_of_date=as_of_dt,
        )
        spec = resolve_effective_habit_spec(act, goal.phases, eval_dt)
        planned_actions += stats.planned_actions
        completed_actions += stats.completed_actions
        minimum_rescued_actions += stats.minimum_rescued_actions
        missed_actions += stats.missed_actions
        left_actions += stats.left_actions
        weighted_completed += stats.weighted_completed

        for wd, cnt in stats.per_weekday_planned.items():
            weekday_planned[wd] += cnt
        for wd, cnt in stats.per_weekday_misses.items():
            weekday_misses[wd] += cnt

        habit_breakdowns.append(
            HabitAuditBreakdown(
                activity_id=act.activity_id,
                title=act.title,
                schedule_mode=spec.schedule_mode,
                planned_actions=stats.planned_actions,
                completed_actions=stats.completed_actions,
                minimum_rescued_actions=stats.minimum_rescued_actions,
                missed_actions=stats.missed_actions,
                left_actions=stats.left_actions,
                weighted_completed=stats.weighted_completed,
                adherence_pct=stats.adherence_pct,
                habit_state=act.habit_state,
                active_phase_title=spec.active_phase_title,
            )
        )

    linked_tasks = [
        t for t in tasks if t.goal_id == goal.goal_id and t.status != "archived"
    ]
    overdue_tasks: list[Task] = []
    for task in linked_tasks:
        eff_date = task.planned_date or task.due_date
        if task.status == "done":
            comp_date = task.completed_local_date
            if comp_date is not None and start_iso <= comp_date <= end_iso:
                planned_actions += 1
                completed_actions += 1
                weighted_completed += 1.0
                if eff_date is not None:
                    weekday_planned[parse_iso_date(eff_date).weekday()] += 1
        elif task.status == "todo" and eff_date is not None:
            wd = parse_iso_date(eff_date).weekday()
            if eff_date < eval_iso:
                overdue_tasks.append(task)
                planned_actions += 1
                missed_actions += 1
                weekday_planned[wd] += 1
                weekday_misses[wd] += 1
            elif start_iso <= eff_date <= end_iso:
                planned_actions += 1
                weekday_planned[wd] += 1
                if as_of_dt is not None and eff_date >= eval_iso:
                    left_actions += 1
                else:
                    missed_actions += 1
                    weekday_misses[wd] += 1

    overdue_tasks.sort(key=lambda t: (t.due_date or t.planned_date or "", t.task_id))

    elapsed_denom = completed_actions + minimum_rescued_actions + missed_actions
    adherence_pct = (
        round(min(100.0, max(0.0, 100.0 * weighted_completed / elapsed_denom)), 1)
        if elapsed_denom > 0
        else 0.0
    )

    ordered_phases = sorted(
        goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id)
    )
    active_phase: GoalPhase | None = None
    active_phase_idx: int | None = None
    for idx, phase in enumerate(ordered_phases):
        if phase.start_date <= eval_iso <= phase.end_date:
            active_phase = phase
            active_phase_idx = idx
            break

    phase_transition_warning = False
    if (
        len(ordered_phases) >= 2
        and elapsed_denom > 0
        and adherence_pct < float(adherence_cutoff_pct)
        and active_phase is not None
        and active_phase_idx is not None
    ):
        days_into_phase = (eval_dt - parse_iso_date(active_phase.start_date)).days
        if active_phase_idx > 0 and 0 <= days_into_phase <= 7:
            phase_transition_warning = True
        elif active_phase_idx + 1 < len(ordered_phases):
            next_phase = ordered_phases[active_phase_idx + 1]
            days_until_next = (parse_iso_date(next_phase.start_date) - eval_dt).days
            if 0 < days_until_next <= 3:
                phase_transition_warning = True

    hotspots: list[WeekdayMissHotspot] = []
    for wd in range(7):
        misses = weekday_misses.get(wd, 0)
        if misses <= 0:
            continue
        planned_wd = max(weekday_planned.get(wd, 0), misses)
        rate = min(100, half_up_round_pct(misses, planned_wd))
        hotspots.append(
            WeekdayMissHotspot(
                weekday=wd,
                weekday_label=WEEKDAY_LABELS[wd],
                planned=planned_wd,
                missed=misses,
                miss_rate_pct=rate,
            )
        )
    hotspots.sort(key=lambda h: (-h.miss_rate_pct, -h.missed, h.weekday))

    earliest_start_iso = _resolve_goal_start_iso(goal, linked_activities)
    earliest_start_dt = parse_iso_date(earliest_start_iso)
    active_days = max(0, (eval_dt - earliest_start_dt).days + 1) if earliest_start_dt <= eval_dt else 0

    return ObjectiveExecutionAudit(
        goal_id=goal.goal_id,
        window_start_date=start_iso,
        window_end_date=end_iso,
        planned_actions=planned_actions,
        completed_actions=completed_actions,
        minimum_rescued_actions=minimum_rescued_actions,
        missed_actions=missed_actions,
        left_actions=left_actions,
        weighted_completed=round(weighted_completed, 4),
        adherence_pct=adherence_pct,
        habit_breakdowns=habit_breakdowns,
        overdue_tasks=overdue_tasks,
        active_phase=active_phase,
        phase_transition_warning=phase_transition_warning,
        weekday_miss_hotspots=hotspots,
        active_days=active_days,
    )


def build_piecewise_expected_curve(
    goal: Goal,
    metric: Metric,
) -> list[tuple[str, float]]:
    """Builds ordered `(iso_date, expected_value)` piecewise waypoints across `Goal.phases` (incl. taper dips).

    Returns `[]` when `goal.target_date is None`.
    """
    if goal.target_date is None:
        return []

    target_iso = goal.target_date
    if goal.start_date is not None:
        start_iso = goal.start_date
    elif goal.phases:
        ordered = sorted(goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id))
        start_iso = ordered[0].start_date
    elif goal.created_at and len(goal.created_at) >= 10:
        start_iso = goal.created_at[:10]
    else:
        start_iso = target_iso

    start_iso = min(start_iso, target_iso)

    waypoints: list[tuple[str, float]] = [(start_iso, float(metric.baseline))]
    ordered_phases = sorted(
        goal.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id)
    )
    has_target_date_phase_override = False
    for phase in ordered_phases:
        if metric.metric_id not in phase.metric_targets:
            continue
        p_end = phase.end_date
        p_val = float(phase.metric_targets[metric.metric_id])
        if start_iso < p_end < target_iso:
            waypoints.append((p_end, p_val))
        elif p_end == target_iso:
            waypoints.append((p_end, p_val))
            has_target_date_phase_override = True

    if not has_target_date_phase_override:
        if waypoints[-1][0] == target_iso:
            waypoints[-1] = (target_iso, float(metric.target))
        else:
            waypoints.append((target_iso, float(metric.target)))

    # Ensure strictly ascending dates (keeping latest value if duplicate date exists)
    deduped: list[tuple[str, float]] = []
    for d_iso, val in sorted(waypoints, key=lambda item: item[0]):
        if deduped and deduped[-1][0] == d_iso:
            deduped[-1] = (d_iso, val)
        else:
            deduped.append((d_iso, val))
    return deduped


def _interpolate_piecewise_curve(
    curve: Sequence[tuple[str, float]],
    target_dt: date,
) -> float | None:
    """Linearly interpolates `target_dt` along an ordered `(iso_date, value)` curve with endpoint clamping."""
    if not curve:
        return None
    target_iso = target_dt.isoformat()
    if target_iso <= curve[0][0]:
        return float(curve[0][1])
    if target_iso >= curve[-1][0]:
        return float(curve[-1][1])
    for idx in range(len(curve) - 1):
        d_a_iso, v_a = curve[idx]
        d_b_iso, v_b = curve[idx + 1]
        if d_a_iso <= target_iso <= d_b_iso:
            d_a = parse_iso_date(d_a_iso)
            d_b = parse_iso_date(d_b_iso)
            span = (d_b - d_a).days
            if span <= 0:
                return float(v_b)
            frac = (target_dt - d_a).days / float(span)
            return float(v_a) + (float(v_b) - float(v_a)) * frac
    return float(curve[-1][1])


def _compute_progress_pct_raw(metric: Metric, value: float) -> float:
    """Computes unclamped directional percentage progress from `baseline` toward `target`."""
    if metric.direction == "increase":
        denom = float(metric.target) - float(metric.baseline)
        numer = float(value) - float(metric.baseline)
    else:
        denom = float(metric.baseline) - float(metric.target)
        numer = float(metric.baseline) - float(value)
    if denom <= 0.0:
        return 0.0
    return 100.0 * numer / denom


def _resolve_cumulative_series(
    goal: Goal,
    metric: Metric,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    today_iso: str,
) -> tuple[float, list[tuple[date, float]]]:
    """Auto-sums cumulative metric totals and daily series from `HabitMonthRollup` or `TimeEntry` rows."""
    source_ids = set(metric.source_activity_ids)
    if not source_ids:
        return float(metric.baseline), []

    min_date_iso = goal.start_date
    daily_deltas: dict[str, float] = defaultdict(float)

    # First consume HabitMonthRollup records; fall back to grouping raw TimeEntry records if provided.
    rollup_seen_act_days: set[tuple[str, str]] = set()
    raw_by_act_day: dict[tuple[str, str], list[TimeEntry]] = defaultdict(list)

    for item in month_rollups_or_entries:
        if isinstance(item, HabitMonthRollup):
            if item.activity_id not in source_ids:
                continue
            for d_iso, summary in item.days.items():
                if d_iso > today_iso:
                    continue
                if min_date_iso is not None and d_iso < min_date_iso:
                    continue
                rollup_seen_act_days.add((item.activity_id, d_iso))
                if metric.cumulative_source_field == "minutes":
                    delta = float(summary.logged_minutes)
                elif metric.cumulative_source_field == "hours":
                    delta = float(summary.logged_minutes) / 60.0
                elif metric.cumulative_source_field == "count":
                    delta = float(summary.logged_count)
                else:  # "sessions"
                    active_session = (
                        summary.is_met
                        or summary.has_minimum
                        or summary.has_done
                        or summary.has_kept
                    ) and not summary.has_slip
                    delta = 1.0 if active_session else 0.0
                if delta > 0.0:
                    daily_deltas[d_iso] += delta
        elif isinstance(item, TimeEntry):
            if (
                item.undone_at is not None
                or item.activity_id not in source_ids
                or item.local_date > today_iso
            ):
                continue
            if min_date_iso is not None and item.local_date < min_date_iso:
                continue
            raw_by_act_day[(item.activity_id, item.local_date)].append(item)

    for (aid, d_iso), entries in raw_by_act_day.items():
        if (aid, d_iso) in rollup_seen_act_days:
            continue
        if metric.cumulative_source_field == "minutes":
            delta = float(sum(int(e.minutes) for e in entries))
        elif metric.cumulative_source_field == "hours":
            delta = float(sum(int(e.minutes) for e in entries)) / 60.0
        elif metric.cumulative_source_field == "count":
            delta = float(
                sum(
                    int(e.count_value) if e.count_value > 0 else (1 if e.outcome == "done" else 0)
                    for e in entries
                )
            )
        else:  # "sessions"
            has_slip = any(e.outcome == "slip" for e in entries)
            has_positive = any(
                e.outcome in ("done", "logged", "minimum", "kept")
                or e.minutes > 0
                or e.count_value > 0
                for e in entries
            )
            delta = 1.0 if (has_positive and not has_slip) else 0.0
        if delta > 0.0:
            daily_deltas[d_iso] += delta

    running = float(metric.baseline)
    points: list[tuple[date, float]] = []
    for d_iso in sorted(daily_deltas):
        running += daily_deltas[d_iso]
        points.append((parse_iso_date(d_iso), round(running, 6)))
    return round(running, 6), points


def _compute_ols_projection(
    metric: Metric,
    series_points: Sequence[tuple[date, float]],
    *,
    actual_progress_pct: float,
) -> tuple[str | None, float | None]:
    """Computes OLS `(projected_completion_date, slope_per_week)` with zero `NaN`/`Inf` or date overflow."""
    if len(series_points) < 2:
        return None, None

    x0 = series_points[0][0]
    xs = [float((pt_dt - x0).days) for pt_dt, _val in series_points]
    ys = [float(val) for _pt_dt, val in series_points]
    n = float(len(xs))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    var_x = sum((xi - mean_x) ** 2 for xi in xs)
    if not math.isfinite(var_x) or var_x <= 1e-12:
        return None, None

    cov_xy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(xs, ys, strict=True))
    slope = cov_xy / var_x
    if not math.isfinite(slope):
        return None, None
    slope_per_week = round(slope * 7.0, 4)

    if actual_progress_pct >= 100.0:
        return None, slope_per_week

    if metric.direction == "increase" and slope <= 1e-9:
        return None, slope_per_week
    if metric.direction == "decrease" and slope >= -1e-9:
        return None, slope_per_week

    intercept = mean_y - slope * mean_x
    x_target = (float(metric.target) - intercept) / slope
    if not math.isfinite(x_target):
        return None, slope_per_week

    days_offset = math.ceil(x_target)
    max_days = (date.max - x0).days
    min_days = -(x0 - date.min).days
    if days_offset > max_days or days_offset < min_days:
        return None, slope_per_week

    projected_dt = x0 + timedelta(days=days_offset)
    return projected_dt.isoformat(), slope_per_week


def resolve_metric_value_and_pace(
    goal: Goal,
    metric: Metric,
    measurements: Sequence[Measurement],
    today_date: date | str,
    *,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry] = (),
) -> MetricPaceResolution:
    """Resolves value, piecewise phase Expected Pace, required weekly rate, and OLS ETA across all 5 measure kinds."""
    today_dt = _coerce_date(today_date)
    today_iso = today_dt.isoformat()

    metric_ms = sorted(
        (m for m in measurements if m.metric_id == metric.metric_id and m.local_date <= today_iso),
        key=lambda m: (m.local_date, m.created_at, m.measurement_id),
    )

    if metric.measure_kind == "cumulative":
        if metric.source_activity_ids:
            current_value, series_points = _resolve_cumulative_series(
                goal,
                metric,
                month_rollups_or_entries,
                today_iso,
            )
        elif metric_ms:
            current_value = float(metric_ms[-1].value)
            by_day: dict[str, float] = {m.local_date: float(m.value) for m in metric_ms}
            series_points = [(parse_iso_date(d), by_day[d]) for d in sorted(by_day)]
        else:
            current_value = float(metric.baseline)
            series_points = []
    else:
        if metric_ms:
            current_value = float(metric_ms[-1].value)
            by_day = {m.local_date: float(m.value) for m in metric_ms}
            series_points = [(parse_iso_date(d), by_day[d]) for d in sorted(by_day)]
        else:
            current_value = None
            series_points = []

    if current_value is None:
        actual_progress_pct = 0.0
    else:
        raw_actual = _compute_progress_pct_raw(metric, current_value)
        actual_progress_pct = round(min(100.0, max(0.0, raw_actual)), 1)

    curve = build_piecewise_expected_curve(goal, metric)
    expected_value_today = _interpolate_piecewise_curve(curve, today_dt)
    if expected_value_today is not None:
        expected_value_today = round(expected_value_today, 4)
        raw_expected = _compute_progress_pct_raw(metric, expected_value_today)
        expected_progress_pct: float | None = round(min(100.0, max(0.0, raw_expected)), 1)
        pace_delta_pct: float | None = round(actual_progress_pct - expected_progress_pct, 1)
    else:
        expected_progress_pct = None
        pace_delta_pct = None

    required_weekly_rate: float | None = None
    if goal.target_date is not None:
        target_dt = parse_iso_date(goal.target_date)
        days_remaining = (target_dt - today_dt).days
        if days_remaining > 0:
            anchor_val = current_value if current_value is not None else float(metric.baseline)
            remaining_delta = (
                float(metric.target) - anchor_val
                if metric.direction == "increase"
                else anchor_val - float(metric.target)
            )
            if remaining_delta <= 0.0:
                required_weekly_rate = 0.0
            else:
                required_weekly_rate = round(remaining_delta / (days_remaining / 7.0), 2)

    projected_completion_date, slope_per_week = _compute_ols_projection(
        metric,
        series_points,
        actual_progress_pct=actual_progress_pct,
    )

    if actual_progress_pct >= 100.0:
        is_moving_toward_target = True
    elif len(series_points) >= 2 and slope_per_week is not None:
        if metric.direction == "increase":
            is_moving_toward_target = slope_per_week > 1e-6
        else:
            is_moving_toward_target = slope_per_week < -1e-6
    elif current_value is not None:
        is_moving_toward_target = actual_progress_pct > 0.0
    else:
        is_moving_toward_target = False

    return MetricPaceResolution(
        metric_id=metric.metric_id,
        metric_name=metric.name,
        measure_kind=metric.measure_kind,
        unit=metric.unit,
        current_value=current_value,
        expected_value_today=expected_value_today,
        actual_progress_pct=actual_progress_pct,
        expected_progress_pct=expected_progress_pct,
        pace_delta_pct=pace_delta_pct,
        required_weekly_rate=required_weekly_rate,
        projected_completion_date=projected_completion_date,
        slope_per_week=slope_per_week,
        is_moving_toward_target=is_moving_toward_target,
        expected_curve=curve,
    )


def _format_verdict_copy(
    *,
    verdict: DiagnosticVerdictType,
    tone: ToneType,
    adherence_pct: float,
    done: int,
    min_rescued: int,
    missed: int,
    planned: int,
    active_days: int,
    expected_lag_days: int,
    checkpoints_count: int,
    avg_actual_progress_pct: float | None,
    avg_pace_delta_pct: float | None,
) -> tuple[str, str]:
    """Formats tone-adapted `(headline, summary)` with identical left-to-right numeric tokens across all 3 tones."""
    adh_int = round_half_up(adherence_pct)
    prog_str = (
        f"{round_half_up(avg_actual_progress_pct)}%"
        if avg_actual_progress_pct is not None
        else "no measure yet"
    )
    pace_int = round_half_up(avg_pace_delta_pct) if avg_pace_delta_pct is not None else 0
    pace_str = f"{pace_int:+d}%"

    if verdict == "achieved":
        if tone == "supportive":
            return (
                "Objective achieved — great consistency",
                f"You completed {done} of {planned} planned actions ({adh_int}% adherence) and reached your target. Shift key habits into maintenance.",
            )
        if tone == "direct":
            return (
                "Target reached",
                f"{done}/{planned} actions ({adh_int}% adherence). Target achieved; switch habits to maintenance.",
            )
        return (
            "Objective achieved",
            f"Completed {done} of {planned} planned actions ({adh_int}% adherence) and hit target. Move core habits to maintenance.",
        )

    if verdict == "getting_started":
        if tone == "supportive":
            return (
                "Building early momentum",
                f"You logged {done} of {planned} planned actions across {active_days} active days. Complete a few more reps to unlock full diagnosis.",
            )
        if tone == "direct":
            return (
                "Early baseline",
                f"{done}/{planned} actions over {active_days} active days. Insufficient sample for diagnosis.",
            )
        return (
            "Getting started",
            f"Logged {done} of {planned} planned actions over {active_days} active days. Gather more reps before evaluating pace.",
        )

    if verdict == "working_on_track":
        if tone == "supportive":
            return (
                "Your plan is working on track",
                f"Strong rhythm at {adh_int}% adherence ({done} of {planned} full actions) with {prog_str} progress. Keep your current system steady.",
            )
        if tone == "direct":
            return (
                "On track",
                f"{adh_int}% adherence ({done}/{planned} full actions); progress {prog_str}. Maintain current cadence.",
            )
        return (
            "Working and on track",
            f"Execution is {adh_int}% ({done} of {planned} full actions) and progress is at {prog_str}. Stay on the current plan.",
        )

    if verdict == "working_behind_pace":
        if tone == "supportive":
            return (
                "Consistent effort, slightly slower pace",
                f"You are showing up at {adh_int}% adherence and moving forward ({prog_str}, {pace_str} vs pace). Nudge volume slightly or adjust your target date.",
            )
        if tone == "direct":
            return (
                "Behind target pace",
                f"{adh_int}% adherence; moving ({prog_str}, {pace_str} vs pace). Increase weekly volume or extend target date.",
            )
        return (
            "Working, behind pace",
            f"Execution is solid at {adh_int}% with positive movement ({prog_str}, {pace_str} vs pace). Increase volume slightly or shift the deadline.",
        )

    if verdict == "plateau_early":
        if tone == "supportive":
            return (
                "Steady habits, results still building",
                f"You kept {adh_int}% adherence across {active_days} active days (expected lag is {expected_lag_days} days). Stay steady while early results catch up.",
            )
        if tone == "direct":
            return (
                "Lag window active",
                f"{adh_int}% adherence over {active_days} days (lag threshold {expected_lag_days} days). Hold plan until lag window closes.",
            )
        return (
            "Early plateau — stay steady",
            f"Execution is {adh_int}% over {active_days} active days within the {expected_lag_days}-day lag window. Keep the plan steady until more check-ins accumulate.",
        )

    if verdict == "plan_adjustment_needed":
        if tone == "supportive":
            return (
                "Strong discipline — time to refine the plan",
                f"Your effort is consistent at {adh_int}% across {checkpoints_count} check-ins and {active_days} days, yet outcomes stayed flat. Adjust the strategy rather than pushing harder.",
            )
        if tone == "direct":
            return (
                "Adjust plan strategy",
                f"{adh_int}% adherence across {checkpoints_count} check-ins ({active_days} days) with flat results. Change the plan strategy.",
            )
        return (
            "Plan adjustment needed",
            f"Adherence is {adh_int}% across {checkpoints_count} check-ins ({active_days} days) with flat outcomes. Revise your habits, volume, or approach.",
        )

    if verdict == "ahead_despite_gaps":
        if tone == "supportive":
            return (
                "Results moving despite missed sessions",
                f"Adherence dipped to {adh_int}% ({missed} missed actions), yet outcomes stayed on pace at {prog_str}. Simplify your plan to protect your core habits.",
            )
        if tone == "direct":
            return (
                "Results ahead of adherence",
                f"{adh_int}% adherence ({missed} missed), progress {prog_str}. Simplify plan and lock core habits.",
            )
        return (
            "Ahead despite execution gaps",
            f"Adherence is {adh_int}% ({missed} missed actions), while progress holds at {prog_str}. Trim non-essential habits to make the plan sustainable.",
        )

    # "execution_gap"
    if tone == "supportive":
        return (
            "Execution gap — shrink to restart",
            f"Adherence is {adh_int}% ({done} done, {min_rescued} minimum rescues, {missed} missed). Use a brief recovery reset or lighter target to rebuild rhythm.",
        )
    if tone == "direct":
        return (
            "Missed planned actions",
            f"{adh_int}% adherence ({done} done, {min_rescued} minimum rescues, {missed} missed). Cut scope, lower target, or activate recovery.",
        )
    return (
        "Execution gap",
        f"Adherence is {adh_int}% ({done} done, {min_rescued} minimum rescues, {missed} missed). Shrink targets, reduce frequency, or enter recovery mode.",
    )


def compute_objective_verdict(
    goal: Goal,
    audit: ObjectiveExecutionAudit,
    metric_paces: Sequence[MetricPaceResolution],
    *,
    checkpoints_count: int = 0,
    tone: ToneType = "balanced",
    config: AppConfig | None = None,
    drift_alert_threshold_pct: int = 60,
    active_days_override: int | None = None,
) -> ObjectiveDiagnostic:
    """Evaluates the gap-free 8-state 2x2 execution-vs-outcome diagnostic tree (`E09`, `Q3`)."""
    cutoff = float(config.diag_adherence_cutoff_pct if config is not None else 70)
    tolerance = float(config.diag_on_pace_tolerance_pct if config is not None else -10)
    active_days = active_days_override if active_days_override is not None else audit.active_days

    has_metrics = len(metric_paces) > 0
    all_metrics_achieved = has_metrics and all(
        mp.actual_progress_pct >= 100.0 for mp in metric_paces
    )
    avg_actual_progress_pct = (
        round(sum(mp.actual_progress_pct for mp in metric_paces) / len(metric_paces), 1)
        if has_metrics
        else None
    )
    expected_vals = [
        mp.expected_progress_pct for mp in metric_paces if mp.expected_progress_pct is not None
    ]
    avg_expected_progress_pct = (
        round(sum(expected_vals) / len(expected_vals), 1) if expected_vals else None
    )
    pace_deltas = [mp.pace_delta_pct for mp in metric_paces if mp.pace_delta_pct is not None]
    avg_pace_delta_pct = (
        round(sum(pace_deltas) / len(pace_deltas), 1) if pace_deltas else None
    )
    projected_dates = [
        mp.projected_completion_date
        for mp in metric_paces
        if mp.projected_completion_date is not None
    ]
    projected_completion_date = max(projected_dates) if projected_dates else None
    outcome_moving = any(mp.is_moving_toward_target for mp in metric_paces)

    recommended_actions: list[CheckpointAdjustmentActionType]
    if goal.status == "achieved" or all_metrics_achieved:
        verdict: DiagnosticVerdictType = "achieved"
        recommended_actions = ["graduate_maintenance"]
    elif audit.planned_actions < 3 or active_days < 5:
        verdict = "getting_started"
        recommended_actions = ["keep_plan"]
    elif audit.adherence_pct >= cutoff:
        if outcome_moving:
            if avg_pace_delta_pct is None or avg_pace_delta_pct >= tolerance:
                verdict = "working_on_track"
                recommended_actions = ["keep_plan"]
            else:
                verdict = "working_behind_pace"
                recommended_actions = ["adjust_frequency", "extend_target_date"]
        elif active_days < int(goal.expected_lag_days) or checkpoints_count < 2:
            verdict = "plateau_early"
            recommended_actions = ["keep_plan"]
        else:
            verdict = "plan_adjustment_needed"
            recommended_actions = ["adjust_frequency", "add_corrective_task", "extend_target_date"]
    elif avg_pace_delta_pct is not None and avg_pace_delta_pct >= tolerance:
        verdict = "ahead_despite_gaps"
        recommended_actions = ["shrink_targets", "adjust_frequency"]
    else:
        verdict = "execution_gap"
        recommended_actions = []
        if audit.phase_transition_warning:
            recommended_actions.append("extend_phase")
        recommended_actions.extend(
            ["enter_7d_recovery", "shrink_targets", "adjust_frequency", "add_if_then"]
        )

    headline, summary = _format_verdict_copy(
        verdict=verdict,
        tone=tone,
        adherence_pct=audit.adherence_pct,
        done=audit.completed_actions,
        min_rescued=audit.minimum_rescued_actions,
        missed=audit.missed_actions,
        planned=audit.planned_actions,
        active_days=active_days,
        expected_lag_days=int(goal.expected_lag_days),
        checkpoints_count=checkpoints_count,
        avg_actual_progress_pct=avg_actual_progress_pct,
        avg_pace_delta_pct=avg_pace_delta_pct,
    )

    elapsed_actions = (
        audit.completed_actions + audit.minimum_rescued_actions + audit.missed_actions
    )
    drift_alert = bool(
        audit.planned_actions > 0
        and elapsed_actions > 0
        and verdict not in ("achieved", "getting_started")
        and audit.adherence_pct < float(drift_alert_threshold_pct)
    )

    return ObjectiveDiagnostic(
        verdict=verdict,
        label=headline,
        headline=headline,
        summary=summary,
        recommended_action=recommended_actions[0] if recommended_actions else None,
        recommended_actions=recommended_actions,
        adherence_pct=audit.adherence_pct,
        planned_actions=audit.planned_actions,
        completed_actions=audit.completed_actions,
        minimum_rescued_actions=audit.minimum_rescued_actions,
        missed_actions=audit.missed_actions,
        left_actions=audit.left_actions,
        avg_actual_progress_pct=avg_actual_progress_pct,
        avg_expected_progress_pct=avg_expected_progress_pct,
        avg_pace_delta_pct=avg_pace_delta_pct,
        projected_completion_date=projected_completion_date,
        active_phase_id=audit.active_phase.phase_id if audit.active_phase is not None else None,
        active_phase_title=audit.active_phase.title if audit.active_phase is not None else "",
        phase_transition_warning=audit.phase_transition_warning,
        drift_alert=drift_alert,
    )


def compute_today_execution_reality(
    user: User,
    goals: Sequence[Goal],
    activities: Sequence[Activity],
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    tasks: Sequence[Task],
    today_date: date | str,
    *,
    due_checkpoints: Sequence[DueCheckpointItem] = (),
) -> TodayExecutionReality:
    """Computes Mon-Sun weekly `Done · 2-min · Missed · Left`, drift alert, recovery cue, and single Next Best Action."""
    today_dt = _coerce_date(today_date)
    today_iso = today_dt.isoformat()
    week_monday = today_dt - timedelta(days=today_dt.weekday())
    week_sunday = week_monday + timedelta(days=6)
    week_monday_iso = week_monday.isoformat()
    week_sunday_iso = week_sunday.isoformat()

    goals_by_id = {g.goal_id: g for g in goals}
    active_goals = [g for g in goals if g.status == "active"]
    active_activities = [a for a in activities if not a.archived]

    def _phases_for(act: Activity) -> Sequence[GoalPhase]:
        if act.goal_id is not None and act.goal_id in goals_by_id:
            return goals_by_id[act.goal_id].phases
        for g in active_goals:
            if act.activity_id in g.linked_activity_ids:
                return g.phases
        return ()

    done_actions = 0
    minimum_rescued_actions = 0
    missed_actions = 0
    remaining_actions = 0
    planned_actions = 0
    weighted_completed = 0.0
    recovery_active = False

    # Import helper inline from consistency_service module-level import
    urgencies_by_act: dict[str, Any] = {}
    day_summaries_by_act: dict[str, dict[str, Any]] = {}
    for act in active_activities:
        act_phases = _phases_for(act)
        if act.habit_state == "recovery" or (
            act.recovery_until_date is not None and today_iso <= act.recovery_until_date
        ):
            recovery_active = True
        stats = compute_activity_period_stats(
            act,
            month_rollups_or_entries,
            week_monday,
            week_sunday,
            goal_phases=act_phases,
            as_of_date=today_dt,
        )
        done_actions += stats.completed_actions
        minimum_rescued_actions += stats.minimum_rescued_actions
        missed_actions += stats.missed_actions
        remaining_actions += stats.left_actions
        planned_actions += stats.planned_actions
        weighted_completed += stats.weighted_completed

        urgencies_by_act[act.activity_id] = compute_activity_today_urgency(
            act,
            month_rollups_or_entries,
            today_dt,
            goal_phases=act_phases,
        )
        day_summaries_by_act[act.activity_id] = normalize_activity_day_summaries(
            act,
            month_rollups_or_entries,
            goal_phases=act_phases,
        )

    overdue_tasks: list[Task] = []
    for task in tasks:
        if task.status == "archived":
            continue
        eff_date = task.planned_date or task.due_date
        if task.status == "done":
            comp = task.completed_local_date
            if comp is not None and week_monday_iso <= comp <= week_sunday_iso:
                planned_actions += 1
                done_actions += 1
                weighted_completed += 1.0
        elif task.status == "todo" and eff_date is not None:
            if eff_date < today_iso:
                overdue_tasks.append(task)
                planned_actions += 1
                missed_actions += 1
            elif today_iso <= eff_date <= week_sunday_iso:
                planned_actions += 1
                remaining_actions += 1

    elapsed_denom = done_actions + minimum_rescued_actions + missed_actions
    adherence_pct = (
        round(min(100.0, max(0.0, 100.0 * weighted_completed / elapsed_denom)), 1)
        if elapsed_denom > 0
        else 0.0
    )
    threshold = int(user.drift_alert_threshold_pct)
    drift_alert_active = bool(
        planned_actions > 0 and elapsed_denom > 0 and adherence_pct < float(threshold)
    )
    recovery_recommended = bool(drift_alert_active and not recovery_active)

    # Single highest-leverage Next Best Action:
    # 1. Due checkpoint -> 2. Urgent flexible habit -> 3. At-risk habit -> 4. Overdue task -> 5. Due habit
    next_best_action: dict[str, Any] | None = None

    resolved_due_checkpoints = list(due_checkpoints)
    if not resolved_due_checkpoints:
        for g in sorted(
            (
                g
                for g in active_goals
                if g.next_checkpoint_date is not None and g.next_checkpoint_date <= today_iso
            ),
            key=lambda g: (g.next_checkpoint_date or "", g.goal_id),
        ):
            days_over = (today_dt - parse_iso_date(str(g.next_checkpoint_date))).days
            resolved_due_checkpoints.append(
                DueCheckpointItem(
                    goal_id=g.goal_id,
                    goal_title=g.title,
                    next_checkpoint_date=str(g.next_checkpoint_date),
                    days_overdue=max(0, days_over),
                    is_due=True,
                )
            )

    if resolved_due_checkpoints:
        first_cp = resolved_due_checkpoints[0]
        next_best_action = {
            "kind": "checkpoint",
            "target_id": first_cp.goal_id,
            "title": f"Check-in: {first_cp.goal_title}",
            "reason": "Checkpoint due",
        }
    else:
        urgent_act = next(
            (
                act
                for act in active_activities
                if act.habit_state != "paused"
                and urgencies_by_act[act.activity_id].urgency_state
                in ("urgent_must_do_today", "behind_window")
                and urgencies_by_act[act.activity_id].is_due_today
            ),
            None,
        )
        if urgent_act is not None:
            next_best_action = {
                "kind": "habit",
                "target_id": urgent_act.activity_id,
                "title": urgent_act.title,
                "reason": "Must do today to stay on target",
            }
        else:
            at_risk_act = None
            for act in active_activities:
                if act.habit_state == "paused":
                    continue
                _prev, at_risk, _rescued = evaluate_miss_twice_state(
                    act,
                    day_summaries_by_act[act.activity_id],
                    today_dt,
                    goal_phases=_phases_for(act),
                )
                if at_risk:
                    at_risk_act = act
                    break
            if at_risk_act is not None:
                next_best_action = {
                    "kind": "habit",
                    "target_id": at_risk_act.activity_id,
                    "title": at_risk_act.title,
                    "reason": "Missed last due day — rescue today",
                }
            elif overdue_tasks:
                overdue_tasks.sort(
                    key=lambda t: (
                        0 if t.goal_id is not None else 1,
                        t.due_date or t.planned_date or "",
                        t.task_id,
                    )
                )
                top_task = overdue_tasks[0]
                next_best_action = {
                    "kind": "task",
                    "target_id": top_task.task_id,
                    "title": top_task.title,
                    "reason": "Overdue milestone task" if top_task.goal_id else "Overdue task",
                }
            else:
                due_act = next(
                    (
                        act
                        for act in active_activities
                        if act.habit_state != "paused"
                        and urgencies_by_act[act.activity_id].urgency_state
                        in ("due_today", "flexible_open")
                        and urgencies_by_act[act.activity_id].is_due_today
                    ),
                    None,
                )
                if due_act is not None:
                    next_best_action = {
                        "kind": "habit",
                        "target_id": due_act.activity_id,
                        "title": due_act.title,
                        "reason": "Scheduled for today",
                    }

    return TodayExecutionReality(
        week_start_date=week_monday_iso,
        done_actions=done_actions,
        minimum_rescued_actions=minimum_rescued_actions,
        missed_actions=missed_actions,
        remaining_actions=remaining_actions,
        planned_actions=planned_actions,
        adherence_pct=adherence_pct,
        drift_alert=drift_alert_active,
        drift_alert_active=drift_alert_active,
        drift_threshold_pct=threshold,
        recovery_active=recovery_active,
        recovery_recommended=recovery_recommended,
        next_best_action=next_best_action,
    )
