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
"""Log-derived trailing 7d/30d consistency, slip-segmented streaks with freeze, and 0-100 discipline score."""

from __future__ import annotations

import calendar
import math
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from typing import Any, Literal

from stride.clock import parse_iso_date
from stride.models import (
    Activity,
    ActivityConsistency7d,
    ChainDayItem,
    ChainDayStatusLiteral,
    DisciplineFormulaDisplay,
    DisciplineFormulaTerm,
    Goal,
    GoalPhase,
    HabitDaySummary,
    HabitMonthRollup,
    PhaseHabitOverride,
    ScheduleModeType,
    TimeEntry,
    TimeEntryOutcomeType,
    TodayActivityCard,
    UrgencyStateType,
    User,
    WeekStripDay,
)
from stride.storage.base import StrideRepository

CHECK_ACTIVITY_WEIGHT_MINUTES: int = 15
DEFAULT_CATEGORY_COLOR: str = "#6C9E78"
WeekStripStatus = Literal["met", "missed", "not_due", "pending"]
StreakUnitLiteral = Literal["days", "weeks", "cycles"]

_ID_LOCK = threading.Lock()
_ID_SEQ: int = 0
_LAST_NS: int = 0


def next_monotonic_id(prefix: str, *, suffix: str = "") -> str:
    """Mints a thread-safe, lexicographically monotonic `SafeIdStr` (`<= 64` chars) preserving FIFO order."""
    global _ID_SEQ, _LAST_NS
    with _ID_LOCK:
        now_ns = time.time_ns()
        if now_ns < _LAST_NS:
            now_ns = _LAST_NS
        else:
            _LAST_NS = now_ns
        _ID_SEQ = (_ID_SEQ + 1) & 0xFFFFFFFF
        if _ID_SEQ == 0:
            now_ns += 1
            _LAST_NS = now_ns
            _ID_SEQ = 1
        seq = _ID_SEQ
    rand = uuid.uuid4().hex[:6]
    tail = f"_{suffix}" if suffix else ""
    return f"{prefix}_{now_ns:016x}_{seq:08x}_{rand}{tail}"


@dataclass(frozen=True)
class ActivityDayEvaluation:
    """Single-day evaluation of an activity from active (non-undone) `TimeEntry` rows."""

    local_date: str
    logged_minutes: int
    logged_count: int
    today_outcome: TimeEntryOutcomeType | None
    is_met: bool
    has_minimum: bool
    has_slip: bool


@dataclass(frozen=True)
class EffectiveHabitSpec:
    """Phase- and effective-dated rule resolution for an activity on a single calendar date."""

    daily_target: int
    schedule_mode: ScheduleModeType
    frequency_target: int | None
    schedule_days: tuple[int, ...]
    active_phase_id: str | None = None
    active_phase_title: str = ""


@dataclass(frozen=True)
class ActivityPeriodStats:
    """Phase- and rule-aware execution statistics for one habit over a date window."""

    activity_id: str
    title: str
    planned_actions: int
    completed_actions: int
    minimum_rescued_actions: int
    missed_actions: int
    left_actions: int
    weighted_completed: float
    adherence_pct: float
    per_weekday_planned: dict[int, int]
    per_weekday_misses: dict[int, int]


@dataclass(frozen=True)
class ActivityTodayUrgency:
    """Today window urgency status and unrecoverable miss counter across all 4 recurrence modes."""

    urgency_state: UrgencyStateType
    unrecoverable_misses: int
    days_left_in_window: int
    window_done: int
    window_target: int
    is_due_today: bool


def round_half_up(value: float) -> int:
    """Rounds a float to the nearest integer using mathematical half-up semantics."""
    return math.floor(value + 0.5)


def half_up_round_pct(numerator: int | Fraction, denominator: int | Fraction) -> int:
    """Computes `round_half_up(100 * numerator / denominator)` via exact rational arithmetic."""
    denom_frac = Fraction(denominator)
    if denom_frac <= 0:
        return 0
    ratio = Fraction(100, 1) * Fraction(numerator) / denom_frac
    return int((2 * ratio.numerator + ratio.denominator) // (2 * ratio.denominator))


def _coerce_date(value: date | str) -> date:
    return value if isinstance(value, date) else parse_iso_date(value)


def _apply_phase_override(
    activity: Activity,
    *,
    daily_target: int,
    schedule_mode: ScheduleModeType,
    frequency_target: int | None,
    schedule_days: tuple[int, ...],
    override: PhaseHabitOverride,
) -> tuple[int, ScheduleModeType, int | None, tuple[int, ...]]:
    """Overlays a `PhaseHabitOverride` onto a baseline habit spec."""
    res_target = (
        1
        if activity.kind in ("yes_no", "avoid")
        else (int(override.daily_target) if override.daily_target is not None else daily_target)
    )
    res_mode = override.schedule_mode if override.schedule_mode is not None else schedule_mode
    res_freq = frequency_target
    res_days = schedule_days

    if override.schedule_mode is not None:
        if override.schedule_mode == "fixed_days":
            res_freq = (
                int(override.frequency_target) if override.frequency_target is not None else None
            )
            if override.schedule_days is not None:
                res_days = tuple(int(d) for d in override.schedule_days)
        else:
            if override.frequency_target is not None:
                res_freq = int(override.frequency_target)
            res_days = (
                tuple(int(d) for d in override.schedule_days)
                if override.schedule_days is not None
                else ()
            )
    else:
        if override.frequency_target is not None:
            res_freq = int(override.frequency_target)
        if override.schedule_days is not None:
            res_days = tuple(int(d) for d in override.schedule_days)

    return res_target, res_mode, res_freq, res_days


def resolve_effective_habit_spec(
    activity: Activity,
    goal_phases: Sequence[GoalPhase],
    target_date: date | str,
) -> EffectiveHabitSpec:
    """Resolves effective habit spec on `target_date` from `Activity` + `frequency_history` + `Goal.phases`.

    Precedence (`E02`):
    - Find the covering `GoalPhase` (`phase.start_date <= target_date <= phase.end_date`)
      and the latest `FrequencyRule` (`rule.effective_date <= target_date`).
    - If a manual `FrequencyRule` has `rule.effective_date >= phase.start_date`, that manual
      rule overrides the covering phase's habit override from `rule.effective_date` onward.
    - Once a subsequent phase starts (`next_phase.start_date > rule.effective_date`), the new
      phase's override takes effect cleanly without retroactively mutating earlier dates.
    """
    target_iso = target_date.isoformat() if isinstance(target_date, date) else target_date

    daily_target = 1 if activity.kind in ("yes_no", "avoid") else int(activity.daily_target)
    schedule_mode: ScheduleModeType = activity.schedule_mode
    frequency_target: int | None = (
        int(activity.frequency_target) if activity.frequency_target is not None else None
    )
    schedule_days: tuple[int, ...] = tuple(int(d) for d in activity.schedule_days)

    latest_rule = None
    for rule in sorted(activity.frequency_history, key=lambda r: r.effective_date):
        if rule.effective_date <= target_iso:
            latest_rule = rule

    covering_phase: GoalPhase | None = None
    phase_override: PhaseHabitOverride | None = None
    for phase in sorted(goal_phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id)):
        if phase.start_date <= target_iso <= phase.end_date:
            covering_phase = phase
            for ov in phase.habit_overrides:
                if ov.activity_id == activity.activity_id:
                    phase_override = ov
                    break
            break

    if latest_rule is not None and covering_phase is not None and phase_override is not None:
        if latest_rule.effective_date >= covering_phase.start_date:
            daily_target = (
                1 if activity.kind in ("yes_no", "avoid") else int(latest_rule.daily_target)
            )
            schedule_mode = latest_rule.schedule_mode
            frequency_target = (
                int(latest_rule.frequency_target)
                if latest_rule.frequency_target is not None
                else None
            )
            schedule_days = tuple(int(d) for d in latest_rule.schedule_days)
        else:
            daily_target = (
                1 if activity.kind in ("yes_no", "avoid") else int(latest_rule.daily_target)
            )
            schedule_mode = latest_rule.schedule_mode
            frequency_target = (
                int(latest_rule.frequency_target)
                if latest_rule.frequency_target is not None
                else None
            )
            schedule_days = tuple(int(d) for d in latest_rule.schedule_days)
            daily_target, schedule_mode, frequency_target, schedule_days = _apply_phase_override(
                activity,
                daily_target=daily_target,
                schedule_mode=schedule_mode,
                frequency_target=frequency_target,
                schedule_days=schedule_days,
                override=phase_override,
            )
    elif latest_rule is not None:
        daily_target = 1 if activity.kind in ("yes_no", "avoid") else int(latest_rule.daily_target)
        schedule_mode = latest_rule.schedule_mode
        frequency_target = (
            int(latest_rule.frequency_target)
            if latest_rule.frequency_target is not None
            else None
        )
        schedule_days = tuple(int(d) for d in latest_rule.schedule_days)
    elif phase_override is not None:
        daily_target, schedule_mode, frequency_target, schedule_days = _apply_phase_override(
            activity,
            daily_target=daily_target,
            schedule_mode=schedule_mode,
            frequency_target=frequency_target,
            schedule_days=schedule_days,
            override=phase_override,
        )

    if activity.kind in ("yes_no", "avoid"):
        daily_target = 1
    if schedule_mode == "fixed_days" and not schedule_days:
        schedule_days = tuple(int(d) for d in activity.schedule_days) or (0, 1, 2, 3, 4, 5, 6)
    if schedule_mode != "fixed_days" and frequency_target is None:
        frequency_target = max(1, len(schedule_days))

    return EffectiveHabitSpec(
        daily_target=daily_target,
        schedule_mode=schedule_mode,
        frequency_target=frequency_target,
        schedule_days=schedule_days,
        active_phase_id=covering_phase.phase_id if covering_phase is not None else None,
        active_phase_title=covering_phase.title if covering_phase is not None else "",
    )


def _spec_weekly_quota_contribution(spec: EffectiveHabitSpec) -> float:
    """Returns the equivalent weekly session target for a resolved daily spec."""
    if spec.schedule_mode == "times_per_week":
        return float(max(1, int(spec.frequency_target or 1)))
    if spec.schedule_mode == "fixed_days":
        return float(max(1, len(spec.schedule_days)))
    if spec.schedule_mode == "every_n_days":
        return 7.0 / float(max(1, int(spec.frequency_target or 1)))
    return float(max(1, int(spec.frequency_target or 1))) * 7.0 / 30.0


def compute_prorated_weekly_target(
    activity: Activity,
    goal_phases: Sequence[GoalPhase],
    week_monday: date | str,
) -> int:
    """Computes prorated ISO-week target `max(1, round_half_up(sum(day_targets) / 7))` across mid-week transitions."""
    mon_dt = _coerce_date(week_monday)
    mon_dt = mon_dt - timedelta(days=mon_dt.weekday())
    total = 0.0
    for offset in range(7):
        spec = resolve_effective_habit_spec(activity, goal_phases, mon_dt + timedelta(days=offset))
        total += _spec_weekly_quota_contribution(spec)
    return min(7, max(1, round_half_up(total / 7.0)))


def _compute_prorated_monthly_target(
    activity: Activity,
    goal_phases: Sequence[GoalPhase],
    year: int,
    month: int,
) -> int:
    """Computes prorated calendar-month target across mid-month phase or rule transitions."""
    days_in_month = calendar.monthrange(year, month)[1]
    m_start = date(year, month, 1)
    total = 0.0
    for offset in range(days_in_month):
        spec = resolve_effective_habit_spec(activity, goal_phases, m_start + timedelta(days=offset))
        if spec.schedule_mode == "times_per_month":
            total += float(max(1, int(spec.frequency_target or 1)))
        elif spec.schedule_mode == "times_per_week":
            total += float(max(1, int(spec.frequency_target or 1))) * (days_in_month / 7.0)
        elif spec.schedule_mode == "every_n_days":
            total += days_in_month / float(max(1, int(spec.frequency_target or 1)))
        else:
            total += float(max(1, len(spec.schedule_days))) * (days_in_month / 7.0)
    return min(days_in_month, max(1, round_half_up(total / days_in_month)))


def _reevaluate_summary_for_spec(
    activity: Activity,
    summary: HabitDaySummary,
    spec: EffectiveHabitSpec,
) -> HabitDaySummary:
    """Re-evaluates `is_met` on a `HabitDaySummary` against that date's `EffectiveHabitSpec`."""
    has_slip = activity.kind == "avoid" and bool(summary.has_slip)
    if activity.kind == "duration":
        if summary.logged_minutes > 0:
            is_met = summary.logged_minutes >= spec.daily_target and not has_slip
        else:
            is_met = bool(summary.is_met) and not has_slip
    elif activity.kind == "count":
        if summary.logged_count > 0:
            is_met = summary.logged_count >= spec.daily_target and not has_slip
        else:
            is_met = bool(summary.is_met) and not has_slip
    elif activity.kind == "yes_no":
        is_met = bool(summary.is_met or summary.has_done) and not has_slip
    else:  # "avoid"
        is_met = bool(summary.has_kept and not has_slip)

    if is_met == summary.is_met and has_slip == summary.has_slip:
        return summary
    return summary.model_copy(update={"is_met": is_met, "has_slip": has_slip})


def normalize_activity_day_summaries(
    activity: Activity,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    *,
    goal_phases: Sequence[GoalPhase] = (),
) -> dict[str, HabitDaySummary]:
    """Normalizes either `HabitMonthRollup`s or `TimeEntry`s into per-date `HabitDaySummary` records."""
    summaries: dict[str, HabitDaySummary] = {}
    raw_entries_by_date: dict[str, list[TimeEntry]] = defaultdict(list)

    for item in month_rollups_or_entries:
        if isinstance(item, HabitMonthRollup):
            if item.activity_id != activity.activity_id:
                continue
            for day_iso, summary in item.days.items():
                spec = resolve_effective_habit_spec(activity, goal_phases, day_iso)
                summaries[day_iso] = _reevaluate_summary_for_spec(activity, summary, spec)
        elif (
            isinstance(item, TimeEntry)
            and item.undone_at is None
            and item.activity_id == activity.activity_id
        ):
            raw_entries_by_date[item.local_date].append(item)

    for day_iso, day_entries in raw_entries_by_date.items():
        spec = resolve_effective_habit_spec(activity, goal_phases, day_iso)
        logged_minutes = sum(int(e.minutes) for e in day_entries)
        logged_count = sum(
            (
                int(e.count_value)
                if e.count_value > 0
                else (1 if e.outcome == "done" else 0)
            )
            for e in day_entries
        )
        has_done = any(e.outcome == "done" for e in day_entries)
        has_minimum = any(e.outcome == "minimum" for e in day_entries)
        has_kept = any(e.outcome == "kept" for e in day_entries)
        has_slip = activity.kind == "avoid" and any(e.outcome == "slip" for e in day_entries)

        if activity.kind == "duration":
            is_met = logged_minutes >= spec.daily_target
        elif activity.kind == "count":
            is_met = logged_count >= spec.daily_target
        elif activity.kind == "yes_no":
            is_met = any(
                e.outcome in ("done", "logged")
                or (e.outcome != "minimum" and (e.count_value >= 1 or e.minutes >= 1))
                for e in day_entries
            )
        else:  # "avoid"
            is_met = has_kept and not has_slip

        summaries[day_iso] = HabitDaySummary(
            local_date=day_iso,
            logged_minutes=logged_minutes,
            logged_count=logged_count,
            has_done=has_done,
            has_minimum=has_minimum,
            has_kept=has_kept,
            has_slip=has_slip,
            is_met=is_met,
            entry_count=len(day_entries),
        )

    return summaries


def _classify_day_credit(
    activity: Activity,
    day_iso: str,
    summary: HabitDaySummary | None,
) -> tuple[Literal["full", "minimum", "slip", "none"], float]:
    """Classifies a calendar day's adherence status and Q2/A-30 credit weight."""
    if summary is None:
        return "none", 0.0
    if activity.kind == "avoid" and summary.has_slip:
        return "slip", 0.0
    if summary.is_met:
        return "full", 1.0
    if summary.has_minimum:
        in_recovery = (
            activity.recovery_until_date is not None
            and day_iso <= activity.recovery_until_date
        )
        return "minimum", (1.0 if in_recovery else 0.5)
    return "none", 0.0


def _locate_every_n_days_cycles(
    activity: Activity,
    goal_phases: Sequence[GoalPhase],
    start_dt: date,
    end_dt: date,
) -> list[tuple[date, date]]:
    """Generates contiguous non-overlapping `[c_start, c_end]` cycles overlapping `[start_dt, end_dt]`."""
    anchor_dt = parse_iso_date(activity.cycle_anchor_date or activity.created_local_date)
    init_spec = resolve_effective_habit_spec(activity, goal_phases, anchor_dt)
    init_n = max(1, int(init_spec.frequency_target or 2))

    cursor = anchor_dt
    if start_dt < anchor_dt:
        cycles_back = ((anchor_dt - start_dt).days + init_n - 1) // init_n
        cursor = anchor_dt - timedelta(days=cycles_back * init_n)

    cycles: list[tuple[date, date]] = []
    while cursor <= end_dt:
        c_spec = resolve_effective_habit_spec(activity, goal_phases, cursor)
        c_len = max(1, int(c_spec.frequency_target or 2))
        c_end = cursor + timedelta(days=c_len - 1)
        if c_end >= start_dt:
            cycles.append((cursor, c_end))
        cursor = c_end + timedelta(days=1)
    return cycles


def _score_flexible_window(
    activity: Activity,
    day_map: dict[str, HabitDaySummary],
    win_start: date,
    win_end: date,
    period_target: int,
    as_of_dt: date | None,
) -> tuple[int, int, int, int, float, list[int], list[int]]:
    """Scores one capped flexible period (`times_per_week` / `times_per_month`).

    Returns `(credited_full, credited_min, missed, left, weighted, planned_wds, missed_wds)`.
    """
    raw_full = 0
    raw_min_weights: list[float] = []
    day_statuses: dict[date, str] = {}
    span = (win_end - win_start).days + 1
    for offset in range(span):
        d = win_start + timedelta(days=offset)
        status, weight = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
        day_statuses[d] = status
        if status == "full":
            raw_full += 1
        elif status == "minimum":
            raw_min_weights.append(weight)

    credited_full = min(raw_full, period_target)
    remaining_slots = max(0, period_target - credited_full)
    credited_min_weights = sorted(raw_min_weights, reverse=True)[:remaining_slots]
    credited_min = len(credited_min_weights)
    credited_total = credited_full + credited_min
    weighted = float(credited_full) + sum(credited_min_weights)

    shortfall = max(0, period_target - credited_total)
    if as_of_dt is None or as_of_dt > win_end:
        missed = shortfall
        left = 0
    else:
        rem_start = max(as_of_dt, win_start)
        doable_days = 0
        rem_span = (win_end - rem_start).days + 1
        for offset in range(rem_span):
            d = rem_start + timedelta(days=offset)
            if day_statuses.get(d) == "none":
                doable_days += 1
        missed = max(0, shortfall - doable_days)
        left = shortfall - missed

    # Weekday attribution for planned/missed hotspot analysis
    planned_wds: list[int] = []
    missed_wds: list[int] = []
    if activity.planned_week_days:
        preferred = [
            win_start + timedelta(days=o)
            for o in range(span)
            if (win_start + timedelta(days=o)).weekday() in activity.planned_week_days
        ]
    else:
        preferred = [win_start + timedelta(days=o) for o in range(span)]

    for d in preferred[:period_target]:
        planned_wds.append(d.weekday())
    while len(planned_wds) < period_target:
        planned_wds.append(win_end.weekday())

    if missed > 0:
        elapsed_cap = win_end if as_of_dt is None else min(win_end, as_of_dt)
        unmet_candidates = [
            d
            for d in preferred
            if d <= elapsed_cap and day_statuses.get(d) in ("none", "slip")
        ]
        if len(unmet_candidates) < missed:
            extra = [
                win_start + timedelta(days=o)
                for o in range(span)
                if (win_start + timedelta(days=o)) <= elapsed_cap
                and day_statuses.get(win_start + timedelta(days=o)) in ("none", "slip")
                and (win_start + timedelta(days=o)) not in unmet_candidates
            ]
            unmet_candidates.extend(extra)
        # Prefer earliest unmet planned days (or window end if fewer elapsed days exist)
        for d in unmet_candidates[:missed]:
            missed_wds.append(d.weekday())
        while len(missed_wds) < missed:
            missed_wds.append(elapsed_cap.weekday())

    return credited_full, credited_min, missed, left, weighted, planned_wds, missed_wds


def compute_activity_period_stats(
    activity: Activity,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    start_date: date | str,
    end_date: date | str,
    goal_phases: Sequence[GoalPhase] = (),
    *,
    as_of_date: date | str | None = None,
) -> ActivityPeriodStats:
    """Computes phase- and rule-aware 4-mode adherence stats with anti-cramming caps and Q2/A-30 weights."""
    start_dt = _coerce_date(start_date)
    end_dt = _coerce_date(end_date)
    as_of_dt = _coerce_date(as_of_date) if as_of_date is not None else None
    created_dt = parse_iso_date(activity.created_local_date)

    if activity.archived or activity.habit_state == "paused" or start_dt > end_dt or end_dt < created_dt:
        return ActivityPeriodStats(
            activity_id=activity.activity_id,
            title=activity.title,
            planned_actions=0,
            completed_actions=0,
            minimum_rescued_actions=0,
            missed_actions=0,
            left_actions=0,
            weighted_completed=0.0,
            adherence_pct=0.0,
            per_weekday_planned={},
            per_weekday_misses={},
        )

    eff_start = max(start_dt, created_dt)
    day_map = normalize_activity_day_summaries(
        activity,
        month_rollups_or_entries,
        goal_phases=goal_phases,
    )

    # Partition `[eff_start, end_dt]` into contiguous runs sharing the same effective `schedule_mode`.
    runs: list[tuple[ScheduleModeType, date, date]] = []
    total_span = (end_dt - eff_start).days + 1
    for offset in range(total_span):
        d = eff_start + timedelta(days=offset)
        mode = resolve_effective_habit_spec(activity, goal_phases, d).schedule_mode
        if runs and runs[-1][0] == mode:
            runs[-1] = (mode, runs[-1][1], d)
        else:
            runs.append((mode, d, d))

    planned = 0
    completed = 0
    minimum_rescued = 0
    missed = 0
    left = 0
    weighted_completed = 0.0
    weekday_planned: dict[int, int] = defaultdict(int)
    weekday_misses: dict[int, int] = defaultdict(int)

    for mode, run_start, run_end in runs:
        if mode == "fixed_days":
            r_span = (run_end - run_start).days + 1
            for offset in range(r_span):
                d = run_start + timedelta(days=offset)
                spec = resolve_effective_habit_spec(activity, goal_phases, d)
                if d.weekday() not in spec.schedule_days:
                    continue
                planned += 1
                weekday_planned[d.weekday()] += 1
                status, weight = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
                if status == "full":
                    completed += 1
                    weighted_completed += 1.0
                elif status == "minimum":
                    minimum_rescued += 1
                    weighted_completed += weight
                elif status == "slip":
                    missed += 1
                    weekday_misses[d.weekday()] += 1
                elif as_of_dt is not None and d >= as_of_dt:
                    left += 1
                else:
                    missed += 1
                    weekday_misses[d.weekday()] += 1

        elif mode == "times_per_week":
            week_mon = run_start - timedelta(days=run_start.weekday())
            while week_mon <= run_end:
                week_sun = week_mon + timedelta(days=6)
                win_start = max(week_mon, run_start)
                win_end = min(week_sun, run_end)
                active_days = (win_end - win_start).days + 1
                raw_week_target = compute_prorated_weekly_target(activity, goal_phases, week_mon)
                if active_days == 7:
                    period_target = raw_week_target
                else:
                    period_target = min(
                        active_days,
                        max(1, math.ceil(raw_week_target * active_days / 7)),
                    )
                c_full, c_min, c_miss, c_left, c_wt, p_wds, m_wds = _score_flexible_window(
                    activity,
                    day_map,
                    win_start,
                    win_end,
                    period_target,
                    as_of_dt,
                )
                planned += period_target
                completed += c_full
                minimum_rescued += c_min
                missed += c_miss
                left += c_left
                weighted_completed += c_wt
                for wd in p_wds:
                    weekday_planned[wd] += 1
                for wd in m_wds:
                    weekday_misses[wd] += 1
                week_mon = week_mon + timedelta(days=7)

        elif mode == "times_per_month":
            cur_y, cur_m = run_start.year, run_start.month
            while (cur_y, cur_m) <= (run_end.year, run_end.month):
                days_in_month = calendar.monthrange(cur_y, cur_m)[1]
                m_start = date(cur_y, cur_m, 1)
                m_end = date(cur_y, cur_m, days_in_month)
                win_start = max(m_start, run_start)
                win_end = min(m_end, run_end)
                active_days = (win_end - win_start).days + 1
                raw_month_target = _compute_prorated_monthly_target(activity, goal_phases, cur_y, cur_m)
                if active_days == days_in_month:
                    period_target = raw_month_target
                else:
                    period_target = min(
                        active_days,
                        max(1, math.ceil(raw_month_target * active_days / days_in_month)),
                    )
                c_full, c_min, c_miss, c_left, c_wt, p_wds, m_wds = _score_flexible_window(
                    activity,
                    day_map,
                    win_start,
                    win_end,
                    period_target,
                    as_of_dt,
                )
                planned += period_target
                completed += c_full
                minimum_rescued += c_min
                missed += c_miss
                left += c_left
                weighted_completed += c_wt
                for wd in p_wds:
                    weekday_planned[wd] += 1
                for wd in m_wds:
                    weekday_misses[wd] += 1
                if cur_m == 12:
                    cur_y, cur_m = cur_y + 1, 1
                else:
                    cur_m += 1

        else:  # "every_n_days"
            for c_start, c_end in _locate_every_n_days_cycles(activity, goal_phases, run_start, run_end):
                win_start = max(c_start, run_start)
                win_end = min(c_end, run_end)
                planned += 1
                due_wd = win_end.weekday()
                weekday_planned[due_wd] += 1
                has_full = False
                best_min_wt = 0.0
                has_doable = False
                c_span = (win_end - win_start).days + 1
                for offset in range(c_span):
                    d = win_start + timedelta(days=offset)
                    st, wt = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
                    if st == "full":
                        has_full = True
                    elif st == "minimum":
                        best_min_wt = max(best_min_wt, wt)
                    elif st == "none" and as_of_dt is not None and d >= as_of_dt:
                        has_doable = True
                if has_full:
                    completed += 1
                    weighted_completed += 1.0
                elif best_min_wt > 0.0:
                    minimum_rescued += 1
                    weighted_completed += best_min_wt
                elif has_doable:
                    left += 1
                else:
                    missed += 1
                    weekday_misses[due_wd] += 1

    elapsed_denom = completed + minimum_rescued + missed
    adherence_pct = (
        round(min(100.0, max(0.0, 100.0 * weighted_completed / elapsed_denom)), 1)
        if elapsed_denom > 0
        else 0.0
    )
    return ActivityPeriodStats(
        activity_id=activity.activity_id,
        title=activity.title,
        planned_actions=planned,
        completed_actions=completed,
        minimum_rescued_actions=minimum_rescued,
        missed_actions=missed,
        left_actions=left,
        weighted_completed=round(weighted_completed, 4),
        adherence_pct=adherence_pct,
        per_weekday_planned=dict(weekday_planned),
        per_weekday_misses=dict(weekday_misses),
    )


def compute_activity_today_urgency(
    activity: Activity,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    today_date: date | str,
    goal_phases: Sequence[GoalPhase] = (),
) -> ActivityTodayUrgency:
    """Computes actionable today urgency state, `unrecoverable_misses`, and `days_left_in_window`."""
    today_dt = _coerce_date(today_date)
    today_iso = today_dt.isoformat()
    created_dt = parse_iso_date(activity.created_local_date)

    if activity.archived or activity.habit_state == "paused" or today_dt < created_dt:
        return ActivityTodayUrgency(
            urgency_state="not_due",
            unrecoverable_misses=0,
            days_left_in_window=0,
            window_done=0,
            window_target=0,
            is_due_today=False,
        )

    spec = resolve_effective_habit_spec(activity, goal_phases, today_dt)
    day_map = normalize_activity_day_summaries(
        activity,
        month_rollups_or_entries,
        goal_phases=goal_phases,
    )

    def _day_credited(d_iso: str) -> bool:
        st, _w = _classify_day_credit(activity, d_iso, day_map.get(d_iso))
        return st in ("full", "minimum")

    def _day_slipped(d_iso: str) -> bool:
        st, _w = _classify_day_credit(activity, d_iso, day_map.get(d_iso))
        return st == "slip"

    if spec.schedule_mode == "fixed_days":
        if today_dt.weekday() not in spec.schedule_days:
            return ActivityTodayUrgency("not_due", 0, 0, 0, 0, False)
        if _day_credited(today_iso):
            return ActivityTodayUrgency("met_window", 0, 0, 1, 1, True)
        if _day_slipped(today_iso):
            return ActivityTodayUrgency("behind_window", 1, 0, 0, 1, True)
        return ActivityTodayUrgency("due_today", 0, 1, 0, 1, True)

    if spec.schedule_mode in ("times_per_week", "times_per_month"):
        if spec.schedule_mode == "times_per_week":
            p_start = today_dt - timedelta(days=today_dt.weekday())
            p_end = p_start + timedelta(days=6)
            total_p_days = 7
            raw_target = compute_prorated_weekly_target(activity, goal_phases, p_start)
        else:
            days_in_month = calendar.monthrange(today_dt.year, today_dt.month)[1]
            p_start = date(today_dt.year, today_dt.month, 1)
            p_end = date(today_dt.year, today_dt.month, days_in_month)
            total_p_days = days_in_month
            raw_target = _compute_prorated_monthly_target(
                activity, goal_phases, today_dt.year, today_dt.month
            )

        win_start = max(p_start, created_dt)
        active_p_days = (p_end - win_start).days + 1
        if win_start > p_start:
            window_target = min(
                active_p_days,
                max(1, math.ceil(raw_target * active_p_days / total_p_days)),
            )
        else:
            window_target = raw_target

        window_done = sum(
            1
            for off in range((today_dt - win_start).days + 1)
            if _day_credited((win_start + timedelta(days=off)).isoformat())
        )
        today_resolved = _day_credited(today_iso) or _day_slipped(today_iso)
        days_left = (p_end - today_dt).days + (0 if today_resolved else 1)
        needed = max(0, window_target - window_done)

        if window_done >= window_target:
            return ActivityTodayUrgency(
                "met_window", 0, days_left, window_done, window_target, False
            )
        if needed > days_left:
            return ActivityTodayUrgency(
                "behind_window",
                needed - days_left,
                days_left,
                window_done,
                window_target,
                not today_resolved,
            )
        if needed == days_left:
            if not today_resolved:
                return ActivityTodayUrgency(
                    "urgent_must_do_today", 0, days_left, window_done, window_target, True
                )
            return ActivityTodayUrgency(
                "flexible_open", 0, days_left, window_done, window_target, False
            )
        return ActivityTodayUrgency(
            "flexible_open", 0, days_left, window_done, window_target, not today_resolved
        )

    # "every_n_days"
    cycles = _locate_every_n_days_cycles(activity, goal_phases, today_dt, today_dt)
    c_start, c_end = cycles[0] if cycles else (today_dt, today_dt)
    c_len = (c_end - c_start).days + 1
    win_start = max(c_start, created_dt)
    window_done = (
        1
        if any(
            _day_credited((win_start + timedelta(days=off)).isoformat())
            for off in range((today_dt - win_start).days + 1)
        )
        else 0
    )
    today_resolved = _day_credited(today_iso) or _day_slipped(today_iso)
    days_left = (c_end - today_dt).days + (0 if today_resolved else 1)

    if window_done >= 1:
        return ActivityTodayUrgency("met_window", 0, days_left, 1, 1, False)
    if days_left <= 0:
        return ActivityTodayUrgency("behind_window", 1, 0, 0, 1, False)
    if today_dt == c_end:
        state: UrgencyStateType = "due_today" if c_len == 1 else "urgent_must_do_today"
        return ActivityTodayUrgency(state, 0, days_left, 0, 1, True)
    return ActivityTodayUrgency("flexible_open", 0, days_left, 0, 1, not today_resolved)


def is_activity_due_on_date(
    activity: Activity,
    target_date: date,
    *,
    goal_phases: Sequence[GoalPhase] = (),
) -> bool:
    """Returns True when `activity` is active, not paused, created on or before `target_date`, and due."""
    if activity.archived or activity.habit_state == "paused":
        return False
    created = parse_iso_date(activity.created_local_date)
    if target_date < created:
        return False
    spec = resolve_effective_habit_spec(activity, goal_phases, target_date)
    if spec.schedule_mode == "fixed_days":
        return target_date.weekday() in spec.schedule_days
    return True


def evaluate_activity_day(
    activity: Activity,
    entries_on_day: Sequence[TimeEntry],
    *,
    local_date: str = "",
    goal_phases: Sequence[GoalPhase] = (),
) -> ActivityDayEvaluation:
    """Evaluates logged minutes/counts, outcome precedence, minimum version, and target satisfaction for one day."""
    active = [
        e
        for e in entries_on_day
        if e.undone_at is None and e.activity_id == activity.activity_id
    ]
    resolved_date = local_date or (active[0].local_date if active else "")
    effective_target = (
        resolve_effective_habit_spec(activity, goal_phases, resolved_date).daily_target
        if resolved_date
        else (1 if activity.kind in ("yes_no", "avoid") else int(activity.daily_target))
    )
    logged_minutes = sum(int(e.minutes) for e in active)
    logged_count = sum(
        (
            int(e.count_value)
            if e.count_value > 0
            else (1 if e.outcome == "done" else 0)
        )
        for e in active
    )
    has_slip = activity.kind == "avoid" and any(e.outcome == "slip" for e in active)
    has_kept = activity.kind == "avoid" and any(e.outcome == "kept" for e in active)
    has_minimum = any(e.outcome == "minimum" for e in active)

    if not active:
        today_outcome: TimeEntryOutcomeType | None = None
    elif has_slip:
        today_outcome = "slip"
    elif has_kept:
        today_outcome = "kept"
    else:
        today_outcome = active[-1].outcome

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

    return ActivityDayEvaluation(
        local_date=resolved_date,
        logged_minutes=logged_minutes,
        logged_count=logged_count,
        today_outcome=today_outcome,
        is_met=is_met,
        has_minimum=has_minimum,
        has_slip=has_slip,
    )


def is_activity_met_on_date(
    activity: Activity,
    active_entries_on_date: Sequence[TimeEntry],
    *,
    goal_phases: Sequence[GoalPhase] = (),
) -> bool:
    """Convenience predicate returning True iff `activity` met its full daily target on that date."""
    return evaluate_activity_day(
        activity, active_entries_on_date, goal_phases=goal_phases
    ).is_met


def are_all_due_activities_met(
    activities: Sequence[Activity],
    active_entries_on_date: Sequence[TimeEntry],
    target_local_date: str,
) -> bool:
    """Returns True when at least one active activity is due on `target_local_date` and every due one is met."""
    target_dt = parse_iso_date(target_local_date)
    due = [a for a in activities if is_activity_due_on_date(a, target_dt)]
    if not due:
        return False
    by_act: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in active_entries_on_date:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act[entry.activity_id].append(entry)
    return all(
        evaluate_activity_day(a, by_act.get(a.activity_id, ()), local_date=target_local_date).is_met
        for a in due
    )


def are_all_due_activities_met_on_date(
    repo: StrideRepository,
    user_id: str,
    local_date: str,
) -> bool:
    """Repository-backed check of whether all due activities for `user_id` on `local_date` are met."""
    activities = repo.list_activities(user_id, include_archived=False)
    entries = repo.list_time_entries(
        user_id,
        start_date=local_date,
        end_date=local_date,
        include_undone=False,
    )
    return are_all_due_activities_met(activities, entries, local_date)


def _index_active_entries_by_date(
    activity_id: str,
    entries: Sequence[TimeEntry],
) -> dict[str, list[TimeEntry]]:
    by_date: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in entries:
        if entry.undone_at is None and entry.activity_id == activity_id:
            by_date[entry.local_date].append(entry)
    return by_date


def _build_monday_to_sunday_week_strip(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]],
    today_dt: date,
    created_dt: date,
) -> list[dict[str, str]]:
    monday = today_dt - timedelta(days=today_dt.weekday())
    strip: list[dict[str, str]] = []
    for offset in range(7):
        day_dt = monday + timedelta(days=offset)
        day_iso = day_dt.isoformat()
        if day_dt < created_dt or day_dt.weekday() not in activity.schedule_days:
            status: WeekStripStatus = "not_due"
        elif day_dt > today_dt:
            status = "pending"
        else:
            ev = evaluate_activity_day(
                activity,
                by_date.get(day_iso, ()),
                local_date=day_iso,
            )
            if ev.has_slip:
                status = "missed"
            elif ev.is_met or ev.has_minimum:
                status = "met"
            elif day_dt == today_dt:
                status = "pending"
            else:
                status = "missed"
        strip.append({"date": day_iso, "status": status})
    return strip


def compute_activity_consistency(
    activity: Activity,
    active_entries: Sequence[TimeEntry],
    today_local: str,
    *,
    window_days: int = 7,
) -> dict[str, Any]:
    """Computes trailing `window_days` consistency (`days_met / days_due`) and duration hours vs target."""
    if window_days < 1:
        raise ValueError("window_days must be >= 1.")
    today_dt = parse_iso_date(today_local)
    created_dt = parse_iso_date(activity.created_local_date)
    by_date = _index_active_entries_by_date(activity.activity_id, active_entries)

    window_dates = [
        today_dt - timedelta(days=offset)
        for offset in range(window_days - 1, -1, -1)
    ]
    due_dates = [
        d
        for d in window_dates
        if d >= created_dt and d.weekday() in activity.schedule_days
    ]
    days_due = len(due_dates)
    days_met = sum(
        1
        for d in due_dates
        if evaluate_activity_day(
            activity,
            by_date.get(d.isoformat(), ()),
            local_date=d.isoformat(),
        ).is_met
    )
    pct = half_up_round_pct(days_met, days_due)

    logged_minutes = sum(
        int(e.minutes)
        for d in window_dates
        if d >= created_dt
        for e in by_date.get(d.isoformat(), ())
    )
    target_minutes = days_due * int(activity.daily_target) if activity.kind == "duration" else 0
    logged_hours = round(logged_minutes / 60.0, 1) if activity.kind == "duration" else 0.0
    target_hours = round(target_minutes / 60.0, 1) if activity.kind == "duration" else 0.0

    result: dict[str, Any] = {
        "activity_id": activity.activity_id,
        "title": activity.title,
        "category_id": activity.category_id,
        "kind": activity.kind,
        "daily_target": int(activity.daily_target),
        "window_days": window_days,
        "days_met": days_met,
        "days_due": days_due,
        "pct": pct,
        "logged_minutes": logged_minutes,
        "target_minutes": target_minutes,
        "logged_hours": logged_hours,
        "target_hours": target_hours,
    }
    if window_days == 7:
        result["week_strip"] = _build_monday_to_sunday_week_strip(
            activity,
            by_date,
            today_dt,
            created_dt,
        )
    return result


def to_consistency_7d_model(c7_dict: dict[str, Any]) -> ActivityConsistency7d:
    """Converts a 7-day consistency dictionary into the `ActivityConsistency7d` response model."""
    raw_strip = c7_dict.get("week_strip") or []
    return ActivityConsistency7d(
        days_met=int(c7_dict["days_met"]),
        days_due=int(c7_dict["days_due"]),
        pct=int(c7_dict["pct"]),
        week_strip=[
            item if isinstance(item, WeekStripDay) else WeekStripDay.model_validate(item)
            for item in raw_strip
        ],
    )


def _score_streak_segments(
    segments: list[list[tuple[str, Literal["hit", "miss"]]]],
    freezes_cap: int,
) -> tuple[int, int, list[str]]:
    """Applies sliding-window freeze bridging over slip-delimited hit/miss segments."""
    longest_streak = 0
    for seg in segments:
        left = 0
        miss_count = 0
        hit_count = 0
        for _key, st in seg:
            if st == "hit":
                hit_count += 1
            else:
                miss_count += 1
            while miss_count > freezes_cap and left < len(seg):
                if seg[left][1] == "hit":
                    hit_count -= 1
                else:
                    miss_count -= 1
                left += 1
            longest_streak = max(longest_streak, hit_count)

    final_seg = segments[-1]
    suffix_reversed: list[tuple[str, Literal["hit", "miss"]]] = []
    misses_seen = 0
    for key, st in reversed(final_seg):
        if st == "hit":
            suffix_reversed.append((key, st))
        else:
            if misses_seen + 1 > freezes_cap:
                break
            misses_seen += 1
            suffix_reversed.append((key, st))

    suffix = list(reversed(suffix_reversed))
    while suffix and suffix[0][1] == "miss":
        suffix.pop(0)

    current_streak = sum(1 for _key, st in suffix if st == "hit")
    freeze_used_dates = (
        [key for key, st in suffix if st == "miss"]
        if current_streak > 0
        else []
    )
    longest_streak = max(longest_streak, current_streak)
    return current_streak, longest_streak, freeze_used_dates


def compute_activity_streak(
    activity: Activity,
    active_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    today_local: str,
    *,
    streak_freezes_available: int = 1,
    goal_phases: Sequence[GoalPhase] = (),
) -> dict[str, Any]:
    """Computes consecutive `current_streak` & `longest_streak` across all 4 modes with freeze bridges and hard slip resets."""
    today_dt = parse_iso_date(today_local)
    created_dt = parse_iso_date(activity.created_local_date)
    freezes_cap = max(0, int(streak_freezes_available))

    today_spec = resolve_effective_habit_spec(activity, goal_phases, today_dt)
    if today_spec.schedule_mode == "fixed_days":
        streak_unit: StreakUnitLiteral = "days"
    elif today_spec.schedule_mode == "times_per_week":
        streak_unit = "weeks"
    else:
        streak_unit = "cycles"

    if today_dt < created_dt:
        return {
            "activity_id": activity.activity_id,
            "title": activity.title,
            "kind": activity.kind,
            "current_streak": 0,
            "longest_streak": 0,
            "freezes_used": 0,
            "freeze_used_dates": [],
            "streak_unit": streak_unit,
        }

    day_map = normalize_activity_day_summaries(
        activity,
        active_entries,
        goal_phases=goal_phases,
    )
    segments: list[list[tuple[str, Literal["hit", "miss"]]]] = [[]]

    if today_spec.schedule_mode == "fixed_days":
        span_days = (today_dt - created_dt).days
        for offset in range(span_days + 1):
            d = created_dt + timedelta(days=offset)
            spec = resolve_effective_habit_spec(activity, goal_phases, d)
            if d.weekday() not in spec.schedule_days:
                continue
            d_iso = d.isoformat()
            st, _wt = _classify_day_credit(activity, d_iso, day_map.get(d_iso))
            if st == "slip":
                segments.append([])
            elif st in ("full", "minimum"):
                segments[-1].append((d_iso, "hit"))
            elif d == today_dt:
                continue
            else:
                segments[-1].append((d_iso, "miss"))

    elif today_spec.schedule_mode == "times_per_week":
        week_mon = created_dt - timedelta(days=created_dt.weekday())
        while week_mon <= today_dt:
            week_sun = week_mon + timedelta(days=6)
            win_start = max(week_mon, created_dt)
            win_end = min(week_sun, today_dt)
            raw_target = compute_prorated_weekly_target(activity, goal_phases, week_mon)
            if win_start > week_mon:
                active_days = (week_sun - win_start).days + 1
                week_target = min(
                    active_days,
                    max(1, math.ceil(raw_target * active_days / 7)),
                )
            else:
                week_target = raw_target

            had_slip = False
            credited = 0
            today_resolved = False
            for off in range((win_end - win_start).days + 1):
                d = win_start + timedelta(days=off)
                st, _wt = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
                if st == "slip":
                    had_slip = True
                elif st in ("full", "minimum"):
                    credited += 1
                if d == today_dt and st in ("full", "minimum", "slip"):
                    today_resolved = True

            if had_slip:
                segments.append([])
            elif credited >= week_target:
                segments[-1].append((week_mon.isoformat(), "hit"))
            elif week_sun >= today_dt:
                days_left = (week_sun - today_dt).days + (0 if today_resolved else 1)
                if (week_target - credited) > days_left:
                    segments[-1].append((week_mon.isoformat(), "miss"))
            else:
                segments[-1].append((week_mon.isoformat(), "miss"))
            week_mon = week_mon + timedelta(days=7)

    elif today_spec.schedule_mode == "times_per_month":
        cur_y, cur_m = created_dt.year, created_dt.month
        while (cur_y, cur_m) <= (today_dt.year, today_dt.month):
            days_in_month = calendar.monthrange(cur_y, cur_m)[1]
            m_start = date(cur_y, cur_m, 1)
            m_end = date(cur_y, cur_m, days_in_month)
            win_start = max(m_start, created_dt)
            win_end = min(m_end, today_dt)
            raw_target = _compute_prorated_monthly_target(activity, goal_phases, cur_y, cur_m)
            if win_start > m_start:
                active_days = (m_end - win_start).days + 1
                month_target = min(
                    active_days,
                    max(1, math.ceil(raw_target * active_days / days_in_month)),
                )
            else:
                month_target = raw_target

            had_slip = False
            credited = 0
            today_resolved = False
            for off in range((win_end - win_start).days + 1):
                d = win_start + timedelta(days=off)
                st, _wt = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
                if st == "slip":
                    had_slip = True
                elif st in ("full", "minimum"):
                    credited += 1
                if d == today_dt and st in ("full", "minimum", "slip"):
                    today_resolved = True

            ym_key = f"{cur_y:04d}-{cur_m:02d}"
            if had_slip:
                segments.append([])
            elif credited >= month_target:
                segments[-1].append((ym_key, "hit"))
            elif m_end >= today_dt:
                days_left = (m_end - today_dt).days + (0 if today_resolved else 1)
                if (month_target - credited) > days_left:
                    segments[-1].append((ym_key, "miss"))
            else:
                segments[-1].append((ym_key, "miss"))

            if cur_m == 12:
                cur_y, cur_m = cur_y + 1, 1
            else:
                cur_m += 1

    else:  # "every_n_days"
        for c_start, c_end in _locate_every_n_days_cycles(activity, goal_phases, created_dt, today_dt):
            win_start = max(c_start, created_dt)
            win_end = min(c_end, today_dt)
            had_slip = False
            credited = 0
            for off in range((win_end - win_start).days + 1):
                d = win_start + timedelta(days=off)
                st, _wt = _classify_day_credit(activity, d.isoformat(), day_map.get(d.isoformat()))
                if st == "slip":
                    had_slip = True
                elif st in ("full", "minimum"):
                    credited += 1
            if had_slip:
                segments.append([])
            elif credited >= 1:
                segments[-1].append((c_start.isoformat(), "hit"))
            elif c_end >= today_dt:
                continue
            else:
                segments[-1].append((c_start.isoformat(), "miss"))

    current_streak, longest_streak, freeze_used_dates = _score_streak_segments(
        segments,
        freezes_cap,
    )
    return {
        "activity_id": activity.activity_id,
        "title": activity.title,
        "kind": activity.kind,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "freezes_used": len(freeze_used_dates),
        "freeze_used_dates": freeze_used_dates,
        "streak_unit": streak_unit,
    }


def compute_activity_streak_detail(
    activity: Activity,
    month_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    today_local: str,
    *,
    streak_freezes_available: int = 1,
    goal_phases: Sequence[GoalPhase] = (),
) -> tuple[int, StreakUnitLiteral]:
    """Returns `(current_streak, streak_unit)` across all 4 recurrence modes (`days` | `weeks` | `cycles`)."""
    info = compute_activity_streak(
        activity,
        month_rollups_or_entries,
        today_local,
        streak_freezes_available=streak_freezes_available,
        goal_phases=goal_phases,
    )
    return int(info["current_streak"]), info["streak_unit"]


def compute_discipline_score(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
    *,
    month_rollups: Sequence[HabitMonthRollup] | None = None,
    goal_phases_by_goal: dict[str, Sequence[GoalPhase]] | None = None,
) -> tuple[int, DisciplineFormulaDisplay]:
    """Computes the reproducible 0-100 weighted trailing 7-day discipline score and formula breakdown."""
    today_dt = parse_iso_date(today_local)
    start_7d = today_dt - timedelta(days=6)
    source_data: Sequence[HabitMonthRollup] | Sequence[TimeEntry] = (
        month_rollups if month_rollups is not None else active_entries
    )
    phases_lookup = goal_phases_by_goal or {}

    terms: list[DisciplineFormulaTerm] = []
    for act in activities:
        if act.archived or act.habit_state == "paused":
            continue
        act_phases = phases_lookup.get(act.goal_id, ()) if act.goal_id else ()
        today_spec = resolve_effective_habit_spec(act, act_phases, today_dt)
        if today_spec.schedule_mode == "fixed_days" and month_rollups is None and not act_phases and not act.frequency_history:
            c7 = compute_activity_consistency(act, active_entries, today_local, window_days=7)
            days_due = int(c7["days_due"])
            days_met = int(c7["days_met"])
        else:
            stats = compute_activity_period_stats(
                act,
                source_data,
                start_7d,
                today_dt,
                goal_phases=act_phases,
            )
            days_due = int(stats.planned_actions)
            days_met = int(stats.completed_actions)
        if days_due <= 0:
            continue
        weight = (
            int(today_spec.daily_target)
            if act.kind == "duration"
            else CHECK_ACTIVITY_WEIGHT_MINUTES
        )
        terms.append(
            DisciplineFormulaTerm(
                activity_id=act.activity_id,
                title=act.title,
                weight=weight,
                days_met=days_met,
                days_due=days_due,
            )
        )

    total_weight = sum(t.weight for t in terms)
    if total_weight <= 0:
        empty_display = DisciplineFormulaDisplay(score=0, total_weight=0, terms=[])
        return 0, empty_display

    weighted_sum = sum(
        (Fraction(t.weight * t.days_met, t.days_due) for t in terms),
        start=Fraction(0, 1),
    )
    raw_score = half_up_round_pct(weighted_sum, Fraction(total_weight, 1))
    score = min(100, max(0, raw_score))
    display = DisciplineFormulaDisplay(
        score=score,
        total_weight=total_weight,
        terms=terms,
    )
    return score, display


def is_positive_effort_vote_day(
    activity: Activity,
    entries_on_day: Sequence[TimeEntry],
    *,
    local_date: str = "",
) -> bool:
    """Returns True when `entries_on_day` cast a positive-effort identity vote (`1` max per day)."""
    ev = evaluate_activity_day(activity, entries_on_day, local_date=local_date)
    if activity.kind == "avoid":
        return ev.is_met
    return bool(
        ev.is_met or ev.has_minimum or ev.logged_minutes > 0 or ev.logged_count > 0
    )


def count_activity_identity_votes(
    activities: Sequence[Activity],
    active_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry],
    today_local: str,
) -> tuple[int, int]:
    """Computes `(votes_30d, votes_total)` across full non-undone history (`1` vote per `(activity_id, local_date)`)."""
    today_dt = parse_iso_date(today_local)
    start_30d_iso = (today_dt - timedelta(days=29)).isoformat()

    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    rollup_days_by_act: dict[str, dict[str, HabitDaySummary]] = defaultdict(dict)
    for item in active_entries:
        if isinstance(item, HabitMonthRollup):
            for day_iso, summary in item.days.items():
                rollup_days_by_act[item.activity_id][day_iso] = summary
        elif (
            isinstance(item, TimeEntry)
            and item.undone_at is None
            and item.activity_id is not None
        ):
            by_act_date[item.activity_id][item.local_date].append(item)

    votes_30d = 0
    votes_total = 0
    seen_ids: set[str] = set()
    for act in activities:
        if act.archived or act.activity_id in seen_ids:
            continue
        seen_ids.add(act.activity_id)
        if act.activity_id in by_act_date:
            for day_iso, day_entries in by_act_date[act.activity_id].items():
                if not (act.created_local_date <= day_iso <= today_local):
                    continue
                if is_positive_effort_vote_day(act, day_entries, local_date=day_iso):
                    votes_total += 1
                    if day_iso >= start_30d_iso:
                        votes_30d += 1
        elif act.activity_id in rollup_days_by_act:
            for day_iso, summary in rollup_days_by_act[act.activity_id].items():
                if not (act.created_local_date <= day_iso <= today_local):
                    continue
                if act.kind == "avoid":
                    voted = bool(summary.has_kept and not summary.has_slip)
                else:
                    voted = bool(
                        summary.is_met
                        or summary.has_minimum
                        or summary.logged_minutes > 0
                        or summary.logged_count > 0
                    )
                if voted:
                    votes_total += 1
                    if day_iso >= start_30d_iso:
                        votes_30d += 1
    return votes_30d, votes_total


def evaluate_miss_twice_state(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]] | dict[str, HabitDaySummary],
    target_dt: date,
    *,
    goal_phases: Sequence[GoalPhase] = (),
) -> tuple[str | None, bool, bool]:
    """Inspects the most recent scheduled due date strictly `< target_dt` (`>= created_local_date`).

    Returns `(previous_due_date, at_risk_of_miss_twice, rescued_miss_twice_today)`.
    """
    if activity.archived or activity.habit_state == "paused":
        return None, False, False
    created_dt = parse_iso_date(activity.created_local_date)
    prev_due_dt: date | None = None
    cursor = target_dt - timedelta(days=1)
    while cursor >= created_dt:
        c_spec = resolve_effective_habit_spec(activity, goal_phases, cursor)
        if c_spec.schedule_mode == "fixed_days" and cursor.weekday() in c_spec.schedule_days:
            prev_due_dt = cursor
            break
        cursor -= timedelta(days=1)

    if prev_due_dt is None:
        return None, False, False

    def _day_flags(day_iso: str) -> tuple[bool, bool, bool]:
        raw = by_date.get(day_iso)
        if isinstance(raw, HabitDaySummary):
            spec = resolve_effective_habit_spec(activity, goal_phases, day_iso)
            checked = _reevaluate_summary_for_spec(activity, raw, spec)
            return checked.is_met, checked.has_minimum, checked.has_slip
        ev = evaluate_activity_day(
            activity,
            raw if raw is not None else (),
            local_date=day_iso,
            goal_phases=goal_phases,
        )
        return ev.is_met, ev.has_minimum, ev.has_slip

    prev_iso = prev_due_dt.isoformat()
    prev_met, prev_min, prev_slip = _day_flags(prev_iso)
    prev_missed = prev_slip or not (prev_met or prev_min)
    target_spec = resolve_effective_habit_spec(activity, goal_phases, target_dt)
    due_on_target = (
        target_spec.schedule_mode == "fixed_days"
        and is_activity_due_on_date(activity, target_dt, goal_phases=goal_phases)
    )
    if not (prev_missed and due_on_target):
        return prev_iso, False, False

    target_iso = target_dt.isoformat()
    target_met, target_min, target_slip = _day_flags(target_iso)
    rescued = (target_met or target_min) and not target_slip
    at_risk = (not rescued) and (not target_slip)
    return prev_iso, at_risk, rescued


def compute_avoid_kept_counts(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]],
    today_dt: date,
) -> tuple[int, int]:
    """Returns full-history `(avoid_days_kept, avoid_days_due)` for `avoid` habits (`(0, 0)` otherwise)."""
    if activity.kind != "avoid" or activity.archived:
        return 0, 0
    created_dt = parse_iso_date(activity.created_local_date)
    if today_dt < created_dt:
        return 0, 0
    days_kept = 0
    days_due = 0
    span_days = (today_dt - created_dt).days
    for offset in range(span_days + 1):
        d = created_dt + timedelta(days=offset)
        if d.weekday() in activity.schedule_days:
            days_due += 1
            d_iso = d.isoformat()
            if evaluate_activity_day(
                activity,
                by_date.get(d_iso, ()),
                local_date=d_iso,
            ).is_met:
                days_kept += 1
    return days_kept, days_due


def sort_activities_for_today(
    activities: Sequence[Activity],
) -> tuple[list[Activity], dict[str, str]]:
    """Topologically orders timed roots + pre-order followers, then untimed roots + pre-order followers."""
    active_list = [a for a in activities if not a.archived]
    active_by_id = {a.activity_id: a for a in active_list}
    stack_labels: dict[str, str] = {}
    children_by_parent: dict[str, list[Activity]] = defaultdict(list)
    timed_roots: list[Activity] = []
    untimed_roots: list[Activity] = []

    for act in active_list:
        raw_pid = act.stack_after_activity_id
        valid_parent_id: str | None = None
        if raw_pid is not None and raw_pid in active_by_id and raw_pid != act.activity_id:
            stack_labels[act.activity_id] = active_by_id[raw_pid].title
            seen_ancestors: set[str] = {act.activity_id}
            cur_id: str | None = raw_pid
            has_cycle = False
            while cur_id is not None and cur_id in active_by_id:
                if cur_id in seen_ancestors:
                    has_cycle = True
                    break
                seen_ancestors.add(cur_id)
                cur_id = active_by_id[cur_id].stack_after_activity_id
            if not has_cycle:
                valid_parent_id = raw_pid
        else:
            stack_labels[act.activity_id] = act.stack_after_text

        if valid_parent_id is not None:
            children_by_parent[valid_parent_id].append(act)
        elif act.cue_time is not None:
            timed_roots.append(act)
        else:
            untimed_roots.append(act)

    timed_roots.sort(key=lambda a: (a.cue_time or "", a.created_local_date, a.activity_id))
    untimed_roots.sort(key=lambda a: (a.created_local_date, a.activity_id))
    for children in children_by_parent.values():
        children.sort(
            key=lambda c: (
                0 if c.cue_time else 1,
                c.cue_time or "",
                c.created_local_date,
                c.activity_id,
            )
        )

    ordered: list[Activity] = []
    emitted: set[str] = set()

    def _emit_subtree(node: Activity) -> None:
        if node.activity_id in emitted:
            return
        emitted.add(node.activity_id)
        ordered.append(node)
        for child in children_by_parent.get(node.activity_id, ()):
            _emit_subtree(child)

    for root in timed_roots:
        _emit_subtree(root)
    for root in untimed_roots:
        _emit_subtree(root)
    for fallback in sorted(active_list, key=lambda a: (a.created_local_date, a.activity_id)):
        if fallback.activity_id not in emitted:
            _emit_subtree(fallback)

    return ordered, stack_labels


def resolve_activity_identity_statement(
    activity: Activity,
    active_goals: Sequence[Goal],
) -> str:
    """Resolves inherited `Goal.identity_statement` from the first active linked goal, else `activity.identity_label`."""
    for goal in active_goals:
        if (
            goal.status == "active"
            and (
                activity.goal_id == goal.goal_id
                or activity.activity_id in goal.linked_activity_ids
            )
            and goal.identity_statement
        ):
            return goal.identity_statement
    return activity.identity_label


def build_30_day_chain(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> list[ChainDayItem]:
    """Builds 30 chronological `ChainDayItem`s for `[today_dt - 29d .. today_dt]` ascending."""
    today_dt = parse_iso_date(today_local)
    active_acts = [a for a in activities if not a.archived]
    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    chain: list[ChainDayItem] = []
    for offset in range(29, -1, -1):
        d = today_dt - timedelta(days=offset)
        d_iso = d.isoformat()
        due_acts = [a for a in active_acts if is_activity_due_on_date(a, d)]
        if not due_acts:
            status: ChainDayStatusLiteral = "not_due"
        else:
            evs = [
                evaluate_activity_day(
                    a,
                    by_act_date[a.activity_id].get(d_iso, ()),
                    local_date=d_iso,
                )
                for a in due_acts
            ]
            if any(ev.has_slip for ev in evs):
                status = "slip"
            elif all(ev.is_met for ev in evs):
                status = "met"
            elif all(ev.is_met or ev.has_minimum for ev in evs):
                status = "minimum"
            elif d == today_dt:
                status = "pending"
            elif any(ev.has_minimum for ev in evs):
                status = "minimum"
            else:
                status = "missed"
        chain.append(ChainDayItem(local_date=d_iso, status=status))
    return chain


def compute_consistency_7d_delta_pct(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> int | None:
    """Computes `cur_7d_pct - prev_7d_pct` (`None` when prior 7d `[today_dt - 13d .. today_dt - 7d]` had `0` due days)."""
    today_dt = parse_iso_date(today_local)
    prev_end_iso = (today_dt - timedelta(days=7)).isoformat()
    active_acts = [a for a in activities if not a.archived]
    if not active_acts:
        return None

    prev_c7s = [
        compute_activity_consistency(act, active_entries, prev_end_iso, window_days=7)
        for act in active_acts
    ]
    prev_due = sum(int(c["days_due"]) for c in prev_c7s)
    if prev_due <= 0:
        return None
    prev_met = sum(int(c["days_met"]) for c in prev_c7s)

    cur_c7s = [
        compute_activity_consistency(act, active_entries, today_local, window_days=7)
        for act in active_acts
    ]
    cur_due = sum(int(c["days_due"]) for c in cur_c7s)
    if cur_due <= 0:
        return None
    cur_met = sum(int(c["days_met"]) for c in cur_c7s)

    return int(half_up_round_pct(cur_met, cur_due) - half_up_round_pct(prev_met, prev_due))


def _resolve_phases_for_activity(
    activity: Activity,
    goals_by_id: dict[str, Goal],
    active_goals: Sequence[Goal],
) -> Sequence[GoalPhase]:
    if activity.goal_id is not None and activity.goal_id in goals_by_id:
        return goals_by_id[activity.goal_id].phases
    for g in active_goals:
        if activity.activity_id in g.linked_activity_ids:
            return g.phases
    return ()


def compute_today_consistency_bundle(
    repo: StrideRepository,
    user: User,
    local_date: str,
    *,
    month_rollups: Sequence[HabitMonthRollup] | None = None,
    goal_phases_by_goal: dict[str, Sequence[GoalPhase]] | None = None,
) -> tuple[
    list[TodayActivityCard],
    dict[str, dict[str, int | float]],
    int,
    DisciplineFormulaDisplay,
    int,
]:
    """Builds `TodayActivityCard`s, per-activity 7d hour/minute extras, `discipline_score`, `formula_display`, and `streak_days`."""
    today_dt = parse_iso_date(local_date)
    activities = repo.list_activities(user.user_id, include_archived=False)
    sorted_activities, stack_labels = sort_activities_for_today(activities)
    active_goals = repo.list_goals(user.user_id, status="active")
    goals_by_id = {g.goal_id: g for g in active_goals}
    resolved_goal_phases: dict[str, Sequence[GoalPhase]] = {
        g.goal_id: g.phases for g in active_goals
    }
    if goal_phases_by_goal is not None:
        resolved_goal_phases.update(goal_phases_by_goal)
    categories = repo.list_categories(user.user_id, include_archived=True)
    color_by_cat = {c.category_id: c.color for c in categories}

    # Fetch all active entries up to `local_date` so full consecutive due-day streaks & 7d consistency resolve.
    active_entries = repo.list_time_entries(
        user.user_id,
        end_date=local_date,
        include_undone=False,
    )
    source_rollups_or_entries: Sequence[HabitMonthRollup] | Sequence[TimeEntry] = (
        month_rollups if (month_rollups is not None and len(month_rollups) > 0) else active_entries
    )
    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    cards: list[TodayActivityCard] = []
    c7_extras_by_act: dict[str, dict[str, int | float]] = {}
    for act in sorted_activities:
        if act.goal_id is not None and act.goal_id in resolved_goal_phases:
            act_phases = resolved_goal_phases[act.goal_id]
        else:
            act_phases = _resolve_phases_for_activity(act, goals_by_id, active_goals)
        spec = resolve_effective_habit_spec(act, act_phases, today_dt)
        act_by_date = by_act_date[act.activity_id]
        day_ev = evaluate_activity_day(
            act,
            act_by_date.get(local_date, ()),
            local_date=local_date,
            goal_phases=act_phases,
        )
        c7_dict = compute_activity_consistency(
            act,
            active_entries,
            local_date,
            window_days=7,
        )
        streak_info = compute_activity_streak(
            act,
            source_rollups_or_entries,
            local_date,
            streak_freezes_available=user.streak_freezes_available,
            goal_phases=act_phases,
        )
        urgency = compute_activity_today_urgency(
            act,
            source_rollups_or_entries,
            today_dt,
            goal_phases=act_phases,
        )
        c7_extras_by_act[act.activity_id] = {
            "logged_minutes": int(c7_dict["logged_minutes"]),
            "target_minutes": int(c7_dict["target_minutes"]),
            "logged_hours": float(c7_dict["logged_hours"]),
            "target_hours": float(c7_dict["target_hours"]),
        }
        due_today = urgency.is_due_today
        prev_due_iso, at_risk_miss_twice, rescued_miss_twice = evaluate_miss_twice_state(
            act,
            act_by_date,
            today_dt,
            goal_phases=act_phases,
        )
        avoid_kept, avoid_due = compute_avoid_kept_counts(act, act_by_date, today_dt)
        _v30, act_votes_total = count_activity_identity_votes([act], active_entries, local_date)
        should_surface_if_then = bool(
            at_risk_miss_twice
            or urgency.urgency_state in ("urgent_must_do_today", "behind_window")
        )
        surfaced_if_then = list(act.if_then_plans) if should_surface_if_then else []
        cat_color = (
            color_by_cat.get(act.category_id, DEFAULT_CATEGORY_COLOR)
            if act.category_id is not None
            else DEFAULT_CATEGORY_COLOR
        )
        cards.append(
            TodayActivityCard(
                activity_id=act.activity_id,
                title=act.title,
                category_id=act.category_id,
                category_color=cat_color,
                kind=act.kind,
                daily_target=int(spec.daily_target),
                logged_today_minutes=day_ev.logged_minutes,
                logged_today_count=day_ev.logged_count,
                today_outcome=day_ev.today_outcome,
                is_met_today=day_ev.is_met,
                quick_increments=[int(x) for x in act.quick_increments],
                minimum_version=act.minimum_version,
                current_streak=int(streak_info["current_streak"]),
                consistency_7d=to_consistency_7d_model(c7_dict),
                due_today=due_today,
                identity_label=act.identity_label,
                identity_statement=resolve_activity_identity_statement(act, active_goals),
                cue_time=act.cue_time,
                cue_location=act.cue_location,
                stack_after_activity_id=act.stack_after_activity_id,
                stack_after_text=act.stack_after_text,
                stack_after_label=stack_labels.get(act.activity_id, act.stack_after_text),
                reward_bundle=act.reward_bundle,
                friction_plan=act.friction_plan,
                previous_due_date=prev_due_iso,
                at_risk_of_miss_twice=at_risk_miss_twice,
                rescued_miss_twice_today=rescued_miss_twice,
                avoid_days_kept=avoid_kept,
                avoid_days_due=avoid_due,
                goal_id=act.goal_id,
                schedule_mode=spec.schedule_mode,
                frequency_target=spec.frequency_target,
                target_unit=act.target_unit,
                phase_id=spec.active_phase_id,
                phase_title=spec.active_phase_title,
                urgency_state=urgency.urgency_state,
                unrecoverable_misses=urgency.unrecoverable_misses,
                days_left_in_window=urgency.days_left_in_window,
                window_done=urgency.window_done,
                window_target=urgency.window_target,
                surfaced_if_then_plans=surfaced_if_then,
                habit_state=act.habit_state,
                recovery_until_date=act.recovery_until_date,
                streak_unit=streak_info["streak_unit"],
                identity_votes_total=act_votes_total,
            )
        )

    discipline_score, formula_display = compute_discipline_score(
        activities,
        active_entries,
        local_date,
        month_rollups=(month_rollups if (month_rollups is not None and len(month_rollups) > 0) else None),
        goal_phases_by_goal=resolved_goal_phases,
    )
    streak_days = max((c.current_streak for c in cards), default=0)
    return cards, c7_extras_by_act, discipline_score, formula_display, streak_days


def compute_today_activity_cards_and_discipline(
    repo: StrideRepository,
    user: User,
    local_date: str,
) -> tuple[list[TodayActivityCard], int, DisciplineFormulaDisplay, int]:
    """Builds `TodayActivityCard`s, 0-100 `discipline_score`, `formula_display`, and headline `streak_days`."""
    (
        cards,
        _c7_extras,
        discipline_score,
        formula_display,
        streak_days,
    ) = compute_today_consistency_bundle(repo, user, local_date)
    return cards, discipline_score, formula_display, streak_days
