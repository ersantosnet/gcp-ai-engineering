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
"""Goal CRUD, directional metrics, nearest-integer progress math, measurement bounds, and 4-cadence due checks."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from pydantic import ValidationError

from stride.clock import Clock, parse_iso_date
from stride.models import (
    Activity,
    DueMeasurementPrompt,
    EnrichedGoalView,
    EnrichedMetricView,
    Goal,
    GoalLinkedActivityView,
    GoalMomentumSignal,
    GoalMomentumStateLiteral,
    GoalsListResponse,
    GoalStatusType,
    GoalUpsertRequest,
    Measurement,
    MeasurementCreateRequest,
    MeasurementCreateResponse,
    Metric,
    MetricCreateRequest,
    RawMetricCadenceLiteral,
    TimeEntry,
    User,
    validate_safe_id,
)
from stride.services.consistency_service import (
    compute_activity_consistency,
    compute_activity_streak,
    count_activity_identity_votes,
    half_up_round_pct,
    is_activity_due_on_date,
    next_monotonic_id,
)
from stride.storage.base import StrideRepository

CADENCE_MIN_DAYS: dict[RawMetricCadenceLiteral, int] = {
    "daily": 1,
    "weekly": 7,
    "every_two_weeks": 14,
    "monthly": 30,
}
MAX_LINKED_ACTIVITIES_PER_GOAL: int = 100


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


def upsert_goal(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: GoalUpsertRequest,
) -> Goal:
    """Creates or updates a tenant-owned Goal with validated effort/avoid activity links."""
    existing: Goal | None = None
    if payload.goal_id is not None:
        existing = _lookup_owned_goal(repo, user.user_id, payload.goal_id)

    linked_ids = _validate_and_resolve_linked_activity_ids(
        repo,
        user.user_id,
        payload.linked_activity_ids,
    )
    resolved_identity = (
        (existing.identity_statement if existing is not None else "")
        if payload.identity_statement is None
        else payload.identity_statement
    )
    now_iso = clock.now_utc_iso()
    try:
        goal = Goal(
            goal_id=existing.goal_id if existing is not None else next_monotonic_id("goal"),
            user_id=user.user_id,
            title=payload.title,
            why=payload.why,
            identity_statement=resolved_identity,
            target_date=payload.target_date,
            linked_activity_ids=linked_ids,
            status=payload.status,
            created_at=existing.created_at if existing is not None else now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    return repo.upsert_goal(user.user_id, goal)


def create_metric(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
    payload: MetricCreateRequest,
) -> Metric:
    """Attaches a directional Metric with validated bounds and cadence to an owned Goal."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    try:
        metric = Metric(
            metric_id=next_monotonic_id("met"),
            goal_id=goal.goal_id,
            user_id=user.user_id,
            name=payload.name,
            unit=payload.unit,
            direction=payload.direction,
            baseline=payload.baseline,
            target=payload.target,
            min_valid=float(payload.min_valid) if payload.min_valid is not None else 0.0,
            max_valid=float(payload.max_valid) if payload.max_valid is not None else 100_000.0,
            cadence=payload.cadence,
            created_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise GoalsValidationError(str(exc)) from exc

    return repo.upsert_metric(user.user_id, metric)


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
) -> EnrichedMetricView:
    latest = resolve_latest_measurement(measurements)
    latest_value = float(latest.value) if latest is not None else None
    last_date = latest.local_date if latest is not None else None
    return EnrichedMetricView(
        metric=metric,
        progress_pct=compute_metric_progress_pct(metric, latest_value),
        is_due=is_metric_due(metric, last_date, today_local, goal_status=goal_status),
        latest_value=latest_value,
        measurements=measurements,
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
        activities_by_id[aid]
        for aid in goal.linked_activity_ids
        if aid in activities_by_id and not activities_by_id[aid].archived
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
            f"{avg_effort_pct}% 14d effort — results often lag behind consistent habits "
            "(Plateau of Latent Potential)."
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


def list_enriched_goals(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    include_archived: bool = False,
) -> GoalsListResponse:
    """Assembles enriched Goal cards (metrics, measurements, and linked effort consistency) in <= 5 reads."""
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

    needs_activities = any(g.linked_activity_ids for g in goals)
    activities_by_id: dict[str, Activity] = {}
    active_entries: list[TimeEntry] = []
    if needs_activities:
        activities_by_id = {
            a.activity_id: a
            for a in repo.list_activities(user.user_id, include_archived=True)
        }
        active_entries = repo.list_time_entries(
            user.user_id,
            end_date=today_local,
            include_undone=False,
        )

    linked_cache: dict[str, GoalLinkedActivityView] = {}
    enriched_goals: list[EnrichedGoalView] = []
    for goal in goals:
        metric_views = [
            _build_enriched_metric_view(
                m,
                measurements_by_metric.get(m.metric_id, []),
                today_local,
                goal.status,
            )
            for m in metrics_by_goal.get(goal.goal_id, ())
        ]
        linked_views: list[GoalLinkedActivityView] = []
        for aid in goal.linked_activity_ids:
            act = activities_by_id.get(aid)
            if act is None:
                continue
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
        enriched_goals.append(
            EnrichedGoalView(
                goal=goal,
                metrics=metric_views,
                linked_activities=linked_views,
                identity_votes_30d=votes_30d,
                identity_votes_total=votes_total,
                momentum_signal=momentum_signal,
            )
        )
    return GoalsListResponse(goals=enriched_goals)


def get_enriched_goal(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    goal_id: str,
) -> EnrichedGoalView:
    """Returns a single enriched Goal (`404` if missing or owned by another tenant)."""
    goal = _lookup_owned_goal(repo, user.user_id, goal_id)
    today_local = clock.today_local(user.timezone)

    metrics = repo.list_metrics(user.user_id, goal_id=goal.goal_id)
    measurements_by_metric: dict[str, list[Measurement]] = defaultdict(list)
    for ms in repo.list_measurements(user.user_id, goal_id=goal.goal_id):
        measurements_by_metric[ms.metric_id].append(ms)

    metric_views = [
        _build_enriched_metric_view(
            m,
            measurements_by_metric.get(m.metric_id, []),
            today_local,
            goal.status,
        )
        for m in metrics
    ]

    activities_by_id: dict[str, Activity] = {}
    active_entries: list[TimeEntry] = []
    linked_views: list[GoalLinkedActivityView] = []
    if goal.linked_activity_ids:
        activities_by_id = {
            a.activity_id: a
            for a in repo.list_activities(user.user_id, include_archived=True)
        }
        active_entries = repo.list_time_entries(
            user.user_id,
            end_date=today_local,
            include_undone=False,
        )
        for aid in goal.linked_activity_ids:
            act = activities_by_id.get(aid)
            if act is not None:
                linked_views.append(
                    _build_linked_activity_view(
                        act,
                        active_entries,
                        today_local,
                        int(user.streak_freezes_available),
                    )
                )

    votes_30d, votes_total, momentum_signal = _compute_goal_votes_and_momentum(
        goal,
        metric_views,
        activities_by_id,
        active_entries,
        today_local,
    )
    return EnrichedGoalView(
        goal=goal,
        metrics=metric_views,
        linked_activities=linked_views,
        identity_votes_30d=votes_30d,
        identity_votes_total=votes_total,
        momentum_signal=momentum_signal,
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
