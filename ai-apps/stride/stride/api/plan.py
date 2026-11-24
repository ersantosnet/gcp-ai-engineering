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
"""Plan screen routes: 5-period plan-vs-actual, Mon-Sun capacity strip, 100% budget editor, activities, and weekly review."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.deps import get_clock, get_repo, require_current_user
from stride.models import (
    ActivityResponse,
    ActivityUpsertRequest,
    BudgetResponse,
    BudgetUpdateRequest,
    PlanPeriodType,
    PlanResponse,
    User,
    WeeklyReviewRequest,
    WeeklyReviewResponse,
)
from stride.services.budget_service import (
    BudgetValidationError,
    ResourceNotFoundError,
    build_plan_response,
    submit_weekly_review,
    update_time_budget,
    upsert_planned_activity,
)
from stride.storage.base import StrideRepository

router = APIRouter(tags=["plan"], route_class=FiniteSafeAPIRoute)


@router.get("/api/plan", response_model=PlanResponse)
def get_plan(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    period: PlanPeriodType = "today",
    week_start: str | None = None,
) -> PlanResponse:
    """Returns `TimeBudget`, Mon-Sun `capacity_strip`, 5-period `plan_vs_actual`, tasks, and `latest_weekly_review`."""
    try:
        return build_plan_response(
            repo,
            clock,
            user,
            period=period,
            week_start=week_start,
        )
    except (BudgetValidationError, ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/plan/budget", response_model=BudgetResponse)
def post_plan_budget(
    payload: BudgetUpdateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> BudgetResponse:
    """Updates daily tracked hours and category percentages (`422` if sum != 100 or unowned `category_id`)."""
    try:
        budget = update_time_budget(repo, clock, user, payload)
        return BudgetResponse(budget=budget)
    except (BudgetValidationError, ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/plan/activities", response_model=ActivityResponse)
def post_plan_activity(
    payload: ActivityUpsertRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ActivityResponse:
    """Creates or updates a scheduled `Activity` (`404` on cross-tenant `activity_id`, `422` on bad `category_id`)."""
    try:
        activity = upsert_planned_activity(repo, clock, user, payload)
        return ActivityResponse(activity=activity)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (BudgetValidationError, ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/plan/weekly-review", response_model=WeeklyReviewResponse)
def post_plan_weekly_review(
    payload: WeeklyReviewRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> WeeklyReviewResponse:
    """Saves the 5-minute Sunday `WeeklyReview` and atomically applies optional `next_week_allocations`."""
    try:
        return submit_weekly_review(repo, clock, user, payload)
    except (BudgetValidationError, ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
