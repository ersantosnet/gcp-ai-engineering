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
"""Today screen, two-tap quick logging, undo, task lifecycle, and timestamp hard-task timer routes."""

from __future__ import annotations

import importlib
import importlib.util
import inspect
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock, parse_iso_date
from stride.deps import get_clock, get_repo, require_current_user
from stride.models import (
    DueMeasurementPrompt,
    HardTaskSummary,
    HardTimerRequest,
    HardTimerResponse,
    LogEntryRequest,
    LogEntryResponse,
    Task,
    TaskCompleteRequest,
    TaskCompleteResponse,
    TaskCreateRequest,
    TaskPostponeRequest,
    TaskResponse,
    TodayResponse,
    TodayTaskCard,
    TodayUserSummary,
    UndoEntryResponse,
    User,
)
from stride.services import (
    budget_service,
    consistency_service,
    family_service,
    logging_service,
    scoring_service,
)
from stride.storage.base import StrideRepository

router = APIRouter(prefix="/api", tags=["today"], route_class=FiniteSafeAPIRoute)

_CADENCE_MIN_DAYS: dict[str, int] = {
    "daily": 1,
    "weekly": 7,
    "every_two_weeks": 14,
    "monthly": 30,
}
_DEFAULT_TASK_COLOR: str = "#2F66D0"


def _resolve_due_measurements(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    local_date: str,
) -> list[DueMeasurementPrompt]:
    """Dynamically delegates to M3 `stride.services.goals_service` when present, with exact repository fallback."""
    if importlib.util.find_spec("stride.services.goals_service") is not None:
        goals_mod = importlib.import_module("stride.services.goals_service")
        for fn_name in (
            "list_due_measurements",
            "get_due_measurements",
            "compute_due_measurements",
        ):
            fn = getattr(goals_mod, fn_name, None)
            if callable(fn):
                sig = inspect.signature(fn)
                kwargs: dict[str, Any] = {}
                for param_name in sig.parameters:
                    if param_name == "repo":
                        kwargs["repo"] = repo
                    elif param_name == "clock":
                        kwargs["clock"] = clock
                    elif param_name == "user":
                        kwargs["user"] = user
                    elif param_name == "user_id":
                        kwargs["user_id"] = user.user_id
                    elif param_name == "local_date":
                        kwargs["local_date"] = local_date
                    elif param_name == "today_local_date":
                        kwargs["today_local_date"] = local_date
                    elif param_name == "today_local":
                        kwargs["today_local"] = local_date
                raw_items = fn(**kwargs)
                return [
                    item
                    if isinstance(item, DueMeasurementPrompt)
                    else DueMeasurementPrompt.model_validate(item)
                    for item in raw_items
                ]

    today_d = parse_iso_date(local_date)
    active_goals = {
        g.goal_id: g for g in repo.list_goals(user.user_id, status="active")
    }
    if not active_goals:
        return []

    prompts: list[DueMeasurementPrompt] = []
    for metric in repo.list_metrics(user.user_id):
        goal = active_goals.get(metric.goal_id)
        if goal is None:
            continue
        measurements = repo.list_measurements(user.user_id, metric_id=metric.metric_id)
        last_date_str = measurements[-1].local_date if measurements else None
        min_days = _CADENCE_MIN_DAYS.get(metric.cadence, 7)
        is_due = (
            True
            if last_date_str is None
            else (today_d - parse_iso_date(last_date_str)).days >= min_days
        )
        if is_due:
            prompts.append(
                DueMeasurementPrompt(
                    metric_id=metric.metric_id,
                    goal_id=goal.goal_id,
                    goal_title=goal.title,
                    metric_name=metric.name,
                    unit=metric.unit,
                    cadence=metric.cadence,
                    last_measured_date=last_date_str,
                )
            )
    return prompts


def _select_primary_hard_task(
    visible_tasks: list[Task],
    local_date: str,
) -> Task | None:
    hard_candidates = [
        t for t in visible_tasks if t.status == "todo" and t.is_hard_task
    ]
    if not hard_candidates:
        return None
    hard_candidates.sort(
        key=lambda t: (
            0 if (t.planned_date or t.due_date) == local_date else 1,
            t.planned_date or t.due_date or "",
            t.task_id,
        )
    )
    return hard_candidates[0]


def build_today_payload(
    repo: StrideRepository,
    clock: Clock,
    user: User,
) -> dict[str, Any]:
    """Computes the complete server-authoritative `GET /api/today` dashboard payload."""
    now_local = clock.now_local(user.timezone)
    local_date = now_local.strftime("%Y-%m-%d")
    local_time = now_local.strftime("%H:%M")

    all_cats = repo.list_categories(user.user_id, include_archived=True)
    if not all_cats:
        all_cats, _budget = repo.initialize_user_defaults(user.user_id)
    cat_color_map = {c.category_id: c.color for c in all_cats}

    (
        activity_cards,
        c7_extras_by_act,
        discipline_score,
        formula_display,
        streak_days,
    ) = consistency_service.compute_today_consistency_bundle(
        repo,
        user,
        local_date,
    )
    pace = budget_service.compute_today_pace(
        repo,
        clock,
        user,
        local_date=local_date,
    )

    all_tasks = repo.list_tasks(user.user_id)
    visible_tasks: list[Task] = []
    for task in all_tasks:
        eff_date = task.planned_date or task.due_date
        if (
            task.status == "todo" and (eff_date is None or eff_date <= local_date)
        ) or (task.status == "done" and task.completed_local_date == local_date):
            visible_tasks.append(task)

    primary_hard = _select_primary_hard_task(visible_tasks, local_date)
    task_cards = [
        TodayTaskCard(
            task_id=t.task_id,
            title=t.title,
            category_id=t.category_id,
            category_color=cat_color_map.get(t.category_id, _DEFAULT_TASK_COLOR),
            due_date=t.due_date,
            planned_date=t.planned_date,
            estimated_minutes=int(t.estimated_minutes),
            status=t.status,
            is_hard_task=(primary_hard is not None and t.task_id == primary_hard.task_id),
            carry_over_count=int(t.carry_over_count),
            sender_name=t.sender_name,
        )
        for t in visible_tasks
    ]

    hard_task_summary = (
        HardTaskSummary(
            task_id=primary_hard.task_id,
            title=primary_hard.title,
            carry_over_count=int(primary_hard.carry_over_count),
            hard_timer_started_at=primary_hard.hard_timer_started_at,
            hard_timer_completed_at=primary_hard.hard_timer_completed_at,
            estimated_minutes=int(primary_hard.estimated_minutes),
            category_id=primary_hard.category_id,
        )
        if primary_hard is not None
        else None
    )

    due_measurements = _resolve_due_measurements(repo, clock, user, local_date)
    inbox_pending_count = len(
        repo.list_task_requests_for_recipient(user.user_id, status="pending")
    )
    points_today = repo.sum_score_points(user.user_id, local_date=local_date)
    total_points = repo.sum_score_points(user.user_id)
    level, _next_level_pts = scoring_service.compute_level(total_points)
    recent_cheers = family_service.list_recent_cheers_for_today(repo, user, local_date)

    validated = TodayResponse(
        local_date=local_date,
        local_time=local_time,
        user=TodayUserSummary(
            user_id=user.user_id,
            name=user.name,
            tone=user.tone,
            theme=user.theme,
            sound_enabled=user.sound_enabled,
            motion_enabled=user.motion_enabled,
        ),
        discipline_score=discipline_score,
        formula_display=formula_display,
        pace=pace,
        hard_task=hard_task_summary,
        activities=activity_cards,
        tasks=task_cards,
        due_measurements=due_measurements,
        inbox_pending_count=inbox_pending_count,
        points_today=points_today,
        total_points=total_points,
        level=level,
        streak_days=streak_days,
        recent_cheers=recent_cheers,
    )
    payload = validated.model_dump()
    for act_item in payload["activities"]:
        extras = c7_extras_by_act.get(act_item["activity_id"])
        if extras is not None:
            act_item["consistency_7d"].update(extras)
    return payload


@router.get("/today")
def get_today(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> dict[str, Any]:
    """Returns Today's discipline score, active-window pace, quick-log cards, tasks, and due metrics."""
    return build_today_payload(repo, clock, user)


@router.post("/log", response_model=LogEntryResponse)
def post_log(
    payload: LogEntryRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> LogEntryResponse:
    """Appends an idempotent `TimeEntry`, updating `DailyRollup` and `ScoreEvent` points."""
    return logging_service.log_time_entry(repo, clock, user, payload)


@router.post("/log/{entry_id}/undo", response_model=UndoEntryResponse)
def post_undo_log(
    entry_id: str,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> UndoEntryResponse:
    """Soft-voids a user-owned `TimeEntry` (`404` on cross-tenant/missing ID) and reverses awarded points."""
    return logging_service.undo_time_entry(repo, clock, user, entry_id)


@router.post("/tasks", response_model=TaskResponse)
def post_create_task(
    payload: TaskCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> TaskResponse:
    """Creates a category-linked `Task` (`422` if `category_id` missing/unowned or duplicate daily hard task)."""
    return logging_service.create_task(repo, clock, user, payload)


@router.post("/tasks/{task_id}/complete", response_model=TaskCompleteResponse)
def post_complete_task(
    task_id: str,
    payload: TaskCompleteRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> TaskCompleteResponse:
    """Completes a user-owned `Task` (`404` on cross-tenant/missing ID) and awards standard or 2x hard-task points."""
    return logging_service.complete_task(repo, clock, user, task_id, payload)


@router.post("/tasks/{task_id}/postpone", response_model=TaskResponse)
def post_postpone_task(
    task_id: str,
    payload: TaskPostponeRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> TaskResponse:
    """Postpones a `todo` task with a required `PostponeReasonCode` (`422` if missing/invalid, `404` if foreign)."""
    return logging_service.postpone_task(repo, clock, user, task_id, payload)


@router.post("/tasks/{task_id}/hard-timer", response_model=HardTimerResponse)
def post_hard_timer(
    task_id: str,
    payload: HardTimerRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> HardTimerResponse:
    """Starts or finishes the timestamp-based 10-minute (`>=600s`) start timer on a daily hard task."""
    return logging_service.handle_hard_timer(repo, clock, user, task_id, payload)
