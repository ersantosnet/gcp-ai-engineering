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
"""Time-budget validation, real-time active-window pace, 5-period plan-vs-actual, capacity strip, and weekly review."""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta

from pydantic import ValidationError

from stride.clock import (
    Clock,
    parse_hhmm_minutes,
    parse_iso_date,
    parse_utc_timestamp,
    validate_timezone,
)
from stride.models import (
    ALL_POSTPONE_REASON_CODES,
    Activity,
    ActivityUpsertRequest,
    BudgetUpdateRequest,
    CapacityStripDay,
    CatchUpStep,
    Category,
    CategoryPaceSummary,
    GoldilocksSuggestion,
    PaceSummary,
    PlanCategoryComparison,
    PlanResponse,
    PlanVsActualSummary,
    RawPlanPeriodLiteral,
    RawPostponeReasonLiteral,
    ReviewDigestSummary,
    Task,
    TimeBudget,
    TimeEntry,
    ToneType,
    User,
    WeeklyReview,
    WeeklyReviewRequest,
    WeeklyReviewResponse,
    new_id,
)
from stride.services.consistency_service import (
    compute_activity_consistency,
    evaluate_activity_day,
    evaluate_miss_twice_state,
    is_activity_due_on_date,
    is_positive_effort_vote_day,
)
from stride.storage.base import StrideRepository

WEEKDAY_LABELS: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class BudgetValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


class ResourceNotFoundError(LookupError):
    """Domain anti-IDOR / missing-entity error mapped to HTTP 404."""


def round_half_up(value: float) -> int:
    """Rounds a non-negative float to the nearest integer using mathematical half-up semantics."""
    return math.floor(value + 0.5)


def ensure_user_budget(repo: StrideRepository, user_id: str) -> TimeBudget:
    """Returns the user's `TimeBudget`, idempotently seeding defaults if not yet initialized."""
    budget = repo.get_time_budget(user_id)
    if budget is not None:
        return budget
    _categories, seeded_budget = repo.initialize_user_defaults(user_id)
    return seeded_budget


def validate_owned_categories(
    repo: StrideRepository,
    user_id: str,
    category_ids: Iterable[str],
    *,
    reject_archived_positive: set[str] | None = None,
) -> dict[str, Category]:
    """Verifies every `category_id` belongs to `user_id` and rejects archived categories receiving >0% allocation."""
    resolved: dict[str, Category] = {}
    for cid in category_ids:
        cat = repo.get_category(user_id, cid)
        if cat is None:
            raise BudgetValidationError(f"Unknown or unowned category_id: {cid!r}")
        if (
            reject_archived_positive is not None
            and cid in reject_archived_positive
            and cat.archived
        ):
            raise BudgetValidationError(
                f"Cannot allocate positive budget share to archived category: {cid!r}"
            )
        resolved[cid] = cat
    return resolved


def is_category_allocated_in_budget(
    repo: StrideRepository,
    user_id: str,
    category_id: str,
) -> bool:
    """Returns True when `category_id` currently holds a strictly positive share (`> 0%`) in `TimeBudget`."""
    budget = repo.get_time_budget(user_id)
    if budget is None:
        return False
    return any(
        alloc.category_id == category_id and float(alloc.percent) > 0.0
        for alloc in budget.allocations
    )


def update_time_budget(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: BudgetUpdateRequest,
) -> TimeBudget:
    """Validates category ownership and persists an updated 100%-sum daily `TimeBudget`."""
    positive_cids = {
        alloc.category_id
        for alloc in payload.allocations
        if float(alloc.percent) > 0.0
    }
    validate_owned_categories(
        repo,
        user.user_id,
        [alloc.category_id for alloc in payload.allocations],
        reject_archived_positive=positive_cids,
    )
    try:
        budget = TimeBudget(
            user_id=user.user_id,
            tracked_hours_per_day=payload.tracked_hours_per_day,
            allocations=payload.allocations,
            updated_at=clock.now_utc_iso(),
        )
    except (ValidationError, ValueError) as exc:
        raise BudgetValidationError(str(exc)) from exc
    return repo.upsert_time_budget(user.user_id, budget)


def _resolve_optional_text_upsert(
    incoming: str | None,
    existing_val: str | None,
) -> str:
    if incoming is None:
        return existing_val if existing_val is not None else ""
    return incoming


def upsert_planned_activity(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: ActivityUpsertRequest,
) -> Activity:
    """Creates or updates a user-owned `Activity` (enforcing anti-IDOR 404, preserve-on-None, and habit-stack DAG invariants)."""
    existing: Activity | None = None
    if payload.activity_id is not None:
        existing = repo.get_activity(user.user_id, payload.activity_id)
        if existing is None:
            raise ResourceNotFoundError("Activity not found.")

    cat = repo.get_category(user.user_id, payload.category_id)
    if cat is None or (existing is None and cat.archived):
        raise BudgetValidationError("Unknown, unauthorized, or archived category_id.")

    target_id = existing.activity_id if existing is not None else new_id("act")

    if payload.cue_time is None:
        resolved_cue_time = existing.cue_time if existing is not None else None
    elif payload.cue_time == "":
        resolved_cue_time = None
    else:
        resolved_cue_time = payload.cue_time

    if payload.stack_after_activity_id is None:
        resolved_stack_id = (
            existing.stack_after_activity_id if existing is not None else None
        )
    elif payload.stack_after_activity_id == "":
        resolved_stack_id = None
    else:
        resolved_stack_id = payload.stack_after_activity_id

    if (
        payload.stack_after_activity_id is not None
        and payload.stack_after_activity_id != ""
    ):
        assert resolved_stack_id is not None
        if resolved_stack_id == target_id:
            raise BudgetValidationError("An activity cannot stack after itself.")
        anchor = repo.get_activity(user.user_id, resolved_stack_id)
        if anchor is None:
            raise ResourceNotFoundError(
                f"Stack anchor activity '{resolved_stack_id}' not found."
            )
        if anchor.archived:
            raise BudgetValidationError("Cannot stack after an archived activity.")

    if resolved_stack_id is not None:
        if resolved_stack_id == target_id:
            raise BudgetValidationError("An activity cannot stack after itself.")
        all_acts = {
            a.activity_id: a
            for a in repo.list_activities(user.user_id, include_archived=True)
        }
        visited: set[str] = {target_id}
        cur_id: str | None = resolved_stack_id
        while cur_id is not None:
            if cur_id in visited:
                raise BudgetValidationError("Habit stack cannot form a cycle.")
            visited.add(cur_id)
            cur_act = all_acts.get(cur_id)
            cur_id = cur_act.stack_after_activity_id if cur_act is not None else None

    created_local_date = (
        existing.created_local_date
        if existing is not None
        else clock.today_local(user.timezone)
    )
    created_at = (
        existing.created_at
        if existing is not None
        else clock.now_utc_iso()
    )
    activity = Activity(
        activity_id=target_id,
        user_id=user.user_id,
        category_id=cat.category_id,
        title=payload.title,
        kind=payload.kind,
        daily_target=payload.daily_target,
        schedule_days=list(payload.schedule_days),
        quick_increments=[int(x) for x in (payload.quick_increments or [])],
        minimum_version=_resolve_optional_text_upsert(
            payload.minimum_version,
            existing.minimum_version if existing is not None else None,
        ),
        identity_label=_resolve_optional_text_upsert(
            payload.identity_label,
            existing.identity_label if existing is not None else None,
        ),
        cue_time=resolved_cue_time,
        cue_location=_resolve_optional_text_upsert(
            payload.cue_location,
            existing.cue_location if existing is not None else None,
        ),
        stack_after_activity_id=resolved_stack_id,
        stack_after_text=_resolve_optional_text_upsert(
            payload.stack_after_text,
            existing.stack_after_text if existing is not None else None,
        ),
        reward_bundle=_resolve_optional_text_upsert(
            payload.reward_bundle,
            existing.reward_bundle if existing is not None else None,
        ),
        friction_plan=_resolve_optional_text_upsert(
            payload.friction_plan,
            existing.friction_plan if existing is not None else None,
        ),
        created_local_date=created_local_date,
        archived=payload.archived,
        created_at=created_at,
    )
    return repo.upsert_activity(user.user_id, activity)


def format_catch_up_message(
    tone: ToneType,
    *,
    category_name: str,
    deficit_minutes: int,
    suggested_minutes: int,
    title: str,
) -> str:
    """Formats the catch-up recommendation with identical left-to-right numeric sequence across all 3 tones."""
    if tone == "supportive":
        return (
            f"On {category_name}, you're {deficit_minutes} min behind — "
            f"a gentle +{suggested_minutes} min on {title} gets your rhythm moving."
        )
    if tone == "direct":
        return (
            f"{category_name} deficit: {deficit_minutes} min. "
            f"Log +{suggested_minutes} min on {title} now."
        )
    return (
        f"Behind on {category_name} by {deficit_minutes} min. "
        f"Next step: +{suggested_minutes} min on {title}."
    )


def _select_catch_up_step(
    *,
    repo: StrideRepository,
    user: User,
    today_date: date,
    today_iso: str,
    best_cat: CategoryPaceSummary,
    display_deficit: int,
) -> CatchUpStep:
    entries_today = repo.list_time_entries(
        user.user_id,
        start_date=today_iso,
        end_date=today_iso,
        include_undone=False,
    )
    entries_by_act: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in entries_today:
        if entry.activity_id is not None:
            entries_by_act[entry.activity_id].append(entry)

    cat_activities = [
        act
        for act in repo.list_activities(
            user.user_id,
            include_archived=False,
            category_id=best_cat.category_id,
        )
        if is_activity_due_on_date(act, today_date)
    ]
    cat_todo_tasks = [
        t
        for t in repo.list_tasks(user.user_id, status="todo")
        if t.category_id == best_cat.category_id
        and (t.planned_date or t.due_date) == today_iso
    ]

    # 1. Hard task due today in the largest-deficit category
    hard_tasks = [t for t in cat_todo_tasks if t.is_hard_task]
    if hard_tasks:
        chosen_task = hard_tasks[0]
        suggested = max(5, min(int(chosen_task.estimated_minutes), max(5, display_deficit)))
        return CatchUpStep(
            category_id=best_cat.category_id,
            category_name=best_cat.name,
            target_type="task",
            target_id=chosen_task.task_id,
            title=chosen_task.title,
            suggested_minutes=suggested,
            message=format_catch_up_message(
                user.tone,
                category_name=best_cat.name,
                deficit_minutes=display_deficit,
                suggested_minutes=suggested,
                title=chosen_task.title,
            ),
        )

    # 2. Unfinished due duration activity in the largest-deficit category
    for act in cat_activities:
        if act.kind != "duration":
            continue
        ev = evaluate_activity_day(
            act,
            entries_by_act.get(act.activity_id, ()),
            local_date=today_iso,
        )
        if not ev.is_met:
            smallest_inc = min(act.quick_increments) if act.quick_increments else 15
            remaining_target = max(1, int(act.daily_target) - ev.logged_minutes)
            suggested = max(1, min(int(smallest_inc), remaining_target))
            return CatchUpStep(
                category_id=best_cat.category_id,
                category_name=best_cat.name,
                target_type="activity",
                target_id=act.activity_id,
                title=act.title,
                suggested_minutes=suggested,
                message=format_catch_up_message(
                    user.tone,
                    category_name=best_cat.name,
                    deficit_minutes=display_deficit,
                    suggested_minutes=suggested,
                    title=act.title,
                ),
            )

    # 3. Unfinished standard todo task due today in the largest-deficit category
    if cat_todo_tasks:
        chosen_task = cat_todo_tasks[0]
        suggested = max(5, min(int(chosen_task.estimated_minutes), max(5, display_deficit)))
        return CatchUpStep(
            category_id=best_cat.category_id,
            category_name=best_cat.name,
            target_type="task",
            target_id=chosen_task.task_id,
            title=chosen_task.title,
            suggested_minutes=suggested,
            message=format_catch_up_message(
                user.tone,
                category_name=best_cat.name,
                deficit_minutes=display_deficit,
                suggested_minutes=suggested,
                title=chosen_task.title,
            ),
        )

    # 4. Unfinished due check-style (`count`, `yes_no`) activity today (skip `avoid`: 0-min restraint)
    for act in cat_activities:
        if act.kind in ("duration", "avoid"):
            continue
        ev = evaluate_activity_day(
            act,
            entries_by_act.get(act.activity_id, ()),
            local_date=today_iso,
        )
        if not ev.is_met:
            suggested = min(15, max(5, display_deficit))
            return CatchUpStep(
                category_id=best_cat.category_id,
                category_name=best_cat.name,
                target_type="activity",
                target_id=act.activity_id,
                title=act.title,
                suggested_minutes=suggested,
                message=format_catch_up_message(
                    user.tone,
                    category_name=best_cat.name,
                    deficit_minutes=display_deficit,
                    suggested_minutes=suggested,
                    title=act.title,
                ),
            )

    # 5. Already-met duration activity scheduled today when category budget still has a deficit
    duration_acts = [act for act in cat_activities if act.kind == "duration"]
    if duration_acts:
        chosen_act = duration_acts[0]
        suggested = int(min(chosen_act.quick_increments)) if chosen_act.quick_increments else 15
        return CatchUpStep(
            category_id=best_cat.category_id,
            category_name=best_cat.name,
            target_type="activity",
            target_id=chosen_act.activity_id,
            title=chosen_act.title,
            suggested_minutes=suggested,
            message=format_catch_up_message(
                user.tone,
                category_name=best_cat.name,
                deficit_minutes=display_deficit,
                suggested_minutes=suggested,
                title=chosen_act.title,
            ),
        )

    # 6. Category-level fallback (`target_id=""` so `today.js` logs directly against `category_id`)
    fallback_min = 15 if display_deficit >= 15 else max(1, display_deficit)
    return CatchUpStep(
        category_id=best_cat.category_id,
        category_name=best_cat.name,
        target_type="category",
        target_id="",
        title=best_cat.name,
        suggested_minutes=fallback_min,
        message=format_catch_up_message(
            user.tone,
            category_name=best_cat.name,
            deficit_minutes=display_deficit,
            suggested_minutes=fallback_min,
            title=best_cat.name,
        ),
    )


def compute_pace_summary(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    local_date: str | None = None,
) -> PaceSummary:
    """Computes active-window (`07:00`-`22:00` default) real-time pace and largest-deficit catch-up step."""
    today_date = (
        parse_iso_date(local_date)
        if local_date is not None
        else clock.today_local_date(user.timezone)
    )
    today_iso = today_date.isoformat()
    now_minutes = clock.minutes_since_midnight_local(user.timezone)

    start_min = parse_hhmm_minutes(user.active_window_start)
    end_min = parse_hhmm_minutes(user.active_window_end)
    window_span = end_min - start_min
    if window_span <= 0:
        raise BudgetValidationError("active_window_end must exceed active_window_start.")

    raw_fraction = min(1.0, max(0.0, (now_minutes - start_min) / float(window_span)))
    elapsed_fraction = round(raw_fraction, 6)

    budget = ensure_user_budget(repo, user.user_id)
    daily_budget_raw = float(budget.tracked_hours_per_day) * 60.0
    daily_budget_minutes = round_half_up(daily_budget_raw)
    alloc_map = {a.category_id: float(a.percent) for a in budget.allocations}

    rollups_today = repo.list_daily_rollups(
        user.user_id,
        start_date=today_iso,
        end_date=today_iso,
    )
    logged_by_cat: dict[str, int] = defaultdict(int)
    for rollup in rollups_today:
        logged_by_cat[rollup.category_id] += int(rollup.logged_minutes)

    all_cats = repo.list_categories(user.user_id, include_archived=True)
    cat_summaries: list[CategoryPaceSummary] = []
    ranked_candidates: list[tuple[CategoryPaceSummary, float, int]] = []

    for cat in all_cats:
        pct = alloc_map.get(cat.category_id, 0.0)
        cat_logged = logged_by_cat.get(cat.category_id, 0)
        if cat.archived and pct <= 0.0 and cat_logged <= 0:
            continue
        cat_daily_raw = daily_budget_raw * (pct / 100.0)
        planned_daily = round_half_up(cat_daily_raw)
        cat_expected_raw = cat_daily_raw * raw_fraction
        expected_now = round_half_up(cat_expected_raw)
        cat_deficit = max(0, expected_now - cat_logged)
        summary = CategoryPaceSummary(
            category_id=cat.category_id,
            name=cat.name,
            color=cat.color,
            percent=pct,
            planned_daily_minutes=planned_daily,
            expected_now_minutes=expected_now,
            logged_minutes=cat_logged,
            deficit_minutes=cat_deficit,
        )
        cat_summaries.append(summary)
        ranked_candidates.append((summary, cat_expected_raw - cat_logged, int(cat.sort_order)))

    expected_minutes = round_half_up(daily_budget_raw * raw_fraction)
    logged_minutes = sum(logged_by_cat.values())
    deficit_minutes = max(0, expected_minutes - logged_minutes)
    unlogged_minutes = max(0, daily_budget_minutes - logged_minutes)
    status = "behind" if deficit_minutes > 0 else "on_pace"

    catch_up_step: CatchUpStep | None = None
    if status == "behind" and ranked_candidates:
        deficit_candidates = [
            item for item in ranked_candidates if item[0].deficit_minutes > 0 or item[1] > 0.0
        ]
        pool = deficit_candidates if deficit_candidates else ranked_candidates
        best_cat, _raw_diff, _sort_ord = max(
            pool,
            key=lambda item: (
                item[0].deficit_minutes,
                item[1],
                -item[2],
                item[0].category_id,
            ),
        )
        display_deficit = (
            best_cat.deficit_minutes if best_cat.deficit_minutes > 0 else deficit_minutes
        )
        catch_up_step = _select_catch_up_step(
            repo=repo,
            user=user,
            today_date=today_date,
            today_iso=today_iso,
            best_cat=best_cat,
            display_deficit=display_deficit,
        )

    return PaceSummary(
        status=status,
        elapsed_fraction=elapsed_fraction,
        expected_minutes=expected_minutes,
        logged_minutes=logged_minutes,
        deficit_minutes=deficit_minutes,
        categories=cat_summaries,
        unlogged_minutes=unlogged_minutes,
        catch_up_step=catch_up_step,
    )


compute_today_pace = compute_pace_summary


def resolve_week_monday(today_date: date, week_start: str | None) -> date:
    """Resolves the ISO Monday (`weekday == 0`) for `week_start` (or `today_date` when omitted)."""
    if week_start is not None and week_start.strip():
        parsed = parse_iso_date(week_start)
        return parsed - timedelta(days=parsed.weekday())
    return today_date - timedelta(days=today_date.weekday())


def resolve_period_bounds(
    period: RawPlanPeriodLiteral,
    today_date: date,
    week_monday: date,
) -> tuple[date, date, int]:
    """Resolves inclusive `[start_date, end_date]` and `days_in_period` for all 5 plan periods."""
    if period == "today":
        return today_date, today_date, 1
    if period == "this_week":
        return week_monday, week_monday + timedelta(days=6), 7
    if period == "last_7_days":
        return today_date - timedelta(days=6), today_date, 7
    if period == "this_month":
        last_day = calendar.monthrange(today_date.year, today_date.month)[1]
        return today_date.replace(day=1), today_date.replace(day=last_day), last_day
    if period == "last_30_days":
        return today_date - timedelta(days=29), today_date, 30
    raise BudgetValidationError(f"Unsupported plan period: {period!r}")


def compute_plan_vs_actual(
    repo: StrideRepository,
    user: User,
    budget: TimeBudget,
    *,
    period: RawPlanPeriodLiteral,
    today_date: date,
    week_monday: date,
) -> PlanVsActualSummary:
    """Computes planned vs actual category minutes and explicit `unlogged_minutes` from `DailyRollup` rows."""
    start_date, end_date, days_in_period = resolve_period_bounds(
        period,
        today_date,
        week_monday,
    )
    rollups = repo.list_daily_rollups(
        user.user_id,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
    )
    logged_by_cat: dict[str, int] = defaultdict(int)
    for rollup in rollups:
        logged_by_cat[rollup.category_id] += int(rollup.logged_minutes)

    daily_budget_raw = float(budget.tracked_hours_per_day) * 60.0
    daily_budget_minutes = round_half_up(daily_budget_raw)
    total_budget_minutes = days_in_period * daily_budget_minutes
    alloc_map = {a.category_id: float(a.percent) for a in budget.allocations}

    all_cats = repo.list_categories(user.user_id, include_archived=True)
    category_rows: list[PlanCategoryComparison] = []
    for cat in all_cats:
        pct = alloc_map.get(cat.category_id, 0.0)
        cat_logged = logged_by_cat.get(cat.category_id, 0)
        if cat.archived and pct <= 0.0 and cat_logged <= 0:
            continue
        planned_minutes = round_half_up(days_in_period * daily_budget_raw * (pct / 100.0))
        category_rows.append(
            PlanCategoryComparison(
                category_id=cat.category_id,
                name=cat.name,
                color=cat.color,
                planned_minutes=planned_minutes,
                logged_minutes=cat_logged,
            )
        )

    total_logged_minutes = sum(item.logged_minutes for item in category_rows)
    unlogged_minutes = max(0, total_budget_minutes - total_logged_minutes)
    return PlanVsActualSummary(
        days_in_period=days_in_period,
        total_budget_minutes=total_budget_minutes,
        total_logged_minutes=total_logged_minutes,
        unlogged_minutes=unlogged_minutes,
        categories=category_rows,
    )


def compute_capacity_strip_and_week_tasks(
    repo: StrideRepository,
    user: User,
    budget: TimeBudget,
    week_monday: date,
) -> tuple[list[CapacityStripDay], list[Task]]:
    """Computes the Mon-Sun capacity strip (`duration` activities + non-archived task estimates vs budget)."""
    week_sunday = week_monday + timedelta(days=6)
    monday_iso = week_monday.isoformat()
    sunday_iso = week_sunday.isoformat()

    active_activities = repo.list_activities(user.user_id, include_archived=False)
    all_tasks = repo.list_tasks(user.user_id)

    week_tasks: list[Task] = []
    tasks_by_date: dict[str, list[Task]] = defaultdict(list)
    for task in all_tasks:
        if task.status == "archived":
            continue
        eff_date = task.planned_date or task.due_date
        if eff_date and monday_iso <= eff_date <= sunday_iso:
            week_tasks.append(task)
            tasks_by_date[eff_date].append(task)

    budget_minutes = round_half_up(float(budget.tracked_hours_per_day) * 60.0)
    strip: list[CapacityStripDay] = []
    for offset in range(7):
        day_dt = week_monday + timedelta(days=offset)
        day_iso = day_dt.isoformat()
        wd = day_dt.weekday()
        scheduled_activity_minutes = sum(
            int(act.daily_target)
            for act in active_activities
            if act.kind == "duration" and wd in act.schedule_days
        )
        planned_task_minutes = sum(
            int(task.estimated_minutes)
            for task in tasks_by_date.get(day_iso, ())
        )
        committed_minutes = scheduled_activity_minutes + planned_task_minutes
        strip.append(
            CapacityStripDay(
                date=day_iso,
                weekday=WEEKDAY_LABELS[wd],
                committed_minutes=committed_minutes,
                budget_minutes=budget_minutes,
                overloaded=committed_minutes > budget_minutes,
            )
        )
    return strip, week_tasks


def submit_weekly_review(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    payload: WeeklyReviewRequest,
) -> WeeklyReviewResponse:
    """Atomically validates optional `next_week_allocations`, persists `WeeklyReview`, and updates `TimeBudget`."""
    budget = ensure_user_budget(repo, user.user_id)
    now_iso = clock.now_utc_iso()
    next_budget: TimeBudget | None = None
    if payload.next_week_allocations is not None:
        positive_cids = {
            alloc.category_id
            for alloc in payload.next_week_allocations
            if float(alloc.percent) > 0.0
        }
        validate_owned_categories(
            repo,
            user.user_id,
            [alloc.category_id for alloc in payload.next_week_allocations],
            reject_archived_positive=positive_cids,
        )
        try:
            next_budget = TimeBudget(
                user_id=user.user_id,
                tracked_hours_per_day=budget.tracked_hours_per_day,
                allocations=payload.next_week_allocations,
                updated_at=now_iso,
            )
        except (ValidationError, ValueError) as exc:
            raise BudgetValidationError(str(exc)) from exc

    existing = repo.get_weekly_review_by_week(user.user_id, payload.week_start_date)
    try:
        review = WeeklyReview(
            review_id=existing.review_id if existing is not None else new_id("rev"),
            user_id=user.user_id,
            week_start_date=payload.week_start_date,
            wins_note=payload.wins_note,
            misses_note=payload.misses_note,
            adjustment_note=payload.adjustment_note,
            next_week_allocations=payload.next_week_allocations,
            created_at=now_iso,
        )
    except (ValidationError, ValueError) as exc:
        raise BudgetValidationError(str(exc)) from exc

    saved_review = repo.upsert_weekly_review(user.user_id, review)
    if next_budget is not None:
        budget = repo.upsert_time_budget(user.user_id, next_budget)
    return WeeklyReviewResponse(weekly_review=saved_review, budget=budget)


def round_to_5(value: float) -> int:
    """Rounds a non-negative float to the nearest 5-minute increment using half-up semantics."""
    return int(round_half_up(value / 5.0) * 5)


def compute_review_digest(
    repo: StrideRepository,
    user: User,
    budget: TimeBudget,
    activities: list[Activity],
    active_entries: list[TimeEntry],
    today_date: date,
) -> ReviewDigestSummary:
    """Computes the 4-tile trailing 7-day review digest (`[today_date - 6d .. today_date]`)."""
    today_iso = today_date.isoformat()
    start_7d = today_date - timedelta(days=6)
    start_7d_iso = start_7d.isoformat()
    daily_budget_minutes = round_half_up(float(budget.tracked_hours_per_day) * 60.0)

    rollups_7d = repo.list_daily_rollups(
        user.user_id,
        start_date=start_7d_iso,
        end_date=today_iso,
    )
    rollup_minutes_by_date: dict[str, int] = defaultdict(int)
    for rollup in rollups_7d:
        rollup_minutes_by_date[rollup.local_date] += int(rollup.logged_minutes)

    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    on_pace_days_7d = 0
    chains_rescued_7d = 0
    identity_votes_7d = 0
    active_acts = [a for a in activities if not a.archived]

    for offset in range(7):
        d = start_7d + timedelta(days=offset)
        d_iso = d.isoformat()
        due_acts = [a for a in active_acts if is_activity_due_on_date(a, d)]
        evs = [
            evaluate_activity_day(
                a,
                by_act_date[a.activity_id].get(d_iso, ()),
                local_date=d_iso,
            )
            for a in due_acts
        ]
        due_all_ok = bool(due_acts) and all(
            (ev.is_met or ev.has_minimum) and not ev.has_slip for ev in evs
        )
        budget_ok = (
            daily_budget_minutes > 0
            and rollup_minutes_by_date.get(d_iso, 0) >= daily_budget_minutes
            and not any(ev.has_slip for ev in evs)
        )
        if due_all_ok or budget_ok:
            on_pace_days_7d += 1

        for act in active_acts:
            if evaluate_miss_twice_state(act, by_act_date[act.activity_id], d)[2]:
                chains_rescued_7d += 1
            if act.created_local_date <= d_iso <= today_iso and is_positive_effort_vote_day(
                act,
                by_act_date[act.activity_id].get(d_iso, ()),
                local_date=d_iso,
            ):
                identity_votes_7d += 1

    user_tz = validate_timezone(user.timezone)
    reason_counts: dict[RawPostponeReasonLiteral, int] = defaultdict(int)
    for task in repo.list_tasks(user.user_id):
        for p in task.postponements:
            p_date_iso: str | None = None
            if p.postponed_at:
                try:
                    p_date_iso = (
                        parse_utc_timestamp(p.postponed_at)
                        .astimezone(user_tz)
                        .strftime("%Y-%m-%d")
                    )
                except ValueError:
                    p_date_iso = p.from_date
            else:
                p_date_iso = p.from_date
            if p_date_iso is not None and start_7d_iso <= p_date_iso <= today_iso:
                reason_counts[p.reason_code] += 1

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


def compute_goldilocks_suggestions(
    activities: list[Activity],
    active_entries: list[TimeEntry],
    today_date: date,
) -> list[GoldilocksSuggestion]:
    """Evaluates cold-start- and no-op-guarded Goldilocks resize rules (`<= 3` items)."""
    today_iso = today_date.isoformat()
    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    primary_matches: list[GoldilocksSuggestion] = []
    secondary_matches: list[GoldilocksSuggestion] = []

    for act in activities:
        if act.archived:
            continue
        c14 = compute_activity_consistency(
            act,
            active_entries,
            today_iso,
            window_days=14,
        )
        days_due_14d = int(c14["days_due"])
        consistency_14d_pct = int(c14["pct"])
        current_target = int(act.daily_target)
        act_suggestions: list[GoldilocksSuggestion] = []

        # 1. scale_down
        floor = 10 if act.kind == "duration" else 2
        if (
            act.kind in ("duration", "count")
            and days_due_14d >= 7
            and consistency_14d_pct < 50
            and current_target > floor
        ):
            suggested_down = (
                max(10, round_to_5(0.75 * current_target))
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
                        days_due_14d=days_due_14d,
                        consistency_14d_pct=consistency_14d_pct,
                        current_target=current_target,
                        suggested_target=suggested_down,
                        suggested_minimum_version="",
                        summary=(
                            f"{consistency_14d_pct}% over {days_due_14d} due days — "
                            f"scale down from {current_target}{unit_suffix} to {suggested_down}{unit_suffix}."
                        ),
                    )
                )

        # 2. add_minimum
        if (
            act.kind in ("duration", "count", "yes_no")
            and days_due_14d >= 5
            and consistency_14d_pct < 65
            and act.minimum_version == ""
        ):
            starter = f"2-min starter: {act.title}"[:80].rstrip()
            act_suggestions.append(
                GoldilocksSuggestion(
                    activity_id=act.activity_id,
                    title=act.title,
                    kind=act.kind,
                    rule="add_minimum",
                    days_due_14d=days_due_14d,
                    consistency_14d_pct=consistency_14d_pct,
                    current_target=current_target,
                    suggested_target=current_target,
                    suggested_minimum_version=starter,
                    summary=(
                        f"{consistency_14d_pct}% over {days_due_14d} due days — "
                        "add a 2-minute starter so busy days keep the chain alive."
                    ),
                )
            )

        # 3. level_up
        cap = 180 if act.kind == "duration" else 500
        if (
            act.kind in ("duration", "count")
            and days_due_14d >= 10
            and consistency_14d_pct >= 90
            and current_target < cap
        ):
            created_dt = parse_iso_date(act.created_local_date)
            if today_date >= created_dt:
                span = (today_date - created_dt).days
                all_due = [
                    created_dt + timedelta(days=idx)
                    for idx in range(span + 1)
                    if (created_dt + timedelta(days=idx)).weekday() in act.schedule_days
                ]
                act_by_date = by_act_date[act.activity_id]
                if (
                    all_due
                    and all_due[-1] == today_date
                    and not act_by_date.get(today_iso)
                ):
                    eval_due = all_due[:-1]
                else:
                    eval_due = all_due

                if len(eval_due) >= 5 and all(
                    evaluate_activity_day(
                        act,
                        act_by_date.get(d.isoformat(), ()),
                        local_date=d.isoformat(),
                    ).is_met
                    for d in eval_due[-5:]
                ):
                    if act.kind == "duration":
                        step = max(5, min(15, round_to_5(0.10 * current_target)))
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
                                days_due_14d=days_due_14d,
                                consistency_14d_pct=consistency_14d_pct,
                                current_target=current_target,
                                suggested_target=suggested_up,
                                suggested_minimum_version="",
                                summary=(
                                    f"{consistency_14d_pct}% over {days_due_14d} due days — "
                                    f"level up from {current_target}{unit_suffix} to {suggested_up}{unit_suffix}."
                                ),
                            )
                        )

        if act_suggestions:
            primary_matches.append(act_suggestions[0])
            secondary_matches.extend(act_suggestions[1:])

    selected = list(primary_matches[:3])
    if len(selected) < 3:
        selected.extend(secondary_matches[: 3 - len(selected)])
    return selected[:3]


def build_plan_response(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    period: RawPlanPeriodLiteral = "today",
    week_start: str | None = None,
) -> PlanResponse:
    """Assembles the complete `GET /api/plan` payload for the requested period and week anchor."""
    today_date = clock.today_local_date(user.timezone)
    today_iso = today_date.isoformat()
    week_monday = resolve_week_monday(today_date, week_start)
    budget = ensure_user_budget(repo, user.user_id)
    categories = repo.list_categories(user.user_id, include_archived=False)
    activities = repo.list_activities(user.user_id, include_archived=False)
    active_entries = repo.list_time_entries(
        user.user_id,
        end_date=today_iso,
        include_undone=False,
    )
    capacity_strip, week_tasks = compute_capacity_strip_and_week_tasks(
        repo,
        user,
        budget,
        week_monday,
    )
    plan_vs_actual = compute_plan_vs_actual(
        repo,
        user,
        budget,
        period=period,
        today_date=today_date,
        week_monday=week_monday,
    )

    reviews = repo.list_weekly_reviews(user.user_id)
    latest_review = reviews[0] if reviews else None
    if week_start is not None and week_start.strip():
        week_rev = repo.get_weekly_review_by_week(user.user_id, week_monday.isoformat())
        if week_rev is not None:
            latest_review = week_rev

    review_digest = compute_review_digest(
        repo,
        user,
        budget,
        activities,
        active_entries,
        today_date,
    )
    goldilocks_suggestions = compute_goldilocks_suggestions(
        activities,
        active_entries,
        today_date,
    )

    return PlanResponse(
        period=period,
        budget=budget,
        categories=categories,
        activities=activities,
        capacity_strip=capacity_strip,
        plan_vs_actual=plan_vs_actual,
        week_tasks=week_tasks,
        latest_weekly_review=latest_review,
        review_digest=review_digest,
        goldilocks_suggestions=goldilocks_suggestions,
    )
