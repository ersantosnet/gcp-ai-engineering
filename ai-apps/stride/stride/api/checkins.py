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
"""Check-ins hub routes: cross-objective audit, Sunday weekly review, day-placement, and weekly capacity."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import get_clock, get_config, get_repo, require_current_user
from stride.models import (
    CheckinsPeriodType,
    CheckinsResponse,
    User,
    WeeklyCapacityUpdateRequest,
    WeeklyCapacityUpdateResponse,
    WeeklyReviewRequest,
    WeeklyReviewV2Response,
)
from stride.services.schedule_service import (
    ResourceNotFoundError as ScheduleResourceNotFoundError,
)
from stride.services.schedule_service import (
    ScheduleValidationError,
    build_checkins_response,
    compute_weekly_capacity_summary,
    resolve_week_monday,
    submit_weekly_review_v2,
)
from stride.storage.base import StrideRepository

router = APIRouter(tags=["checkins"], route_class=FiniteSafeAPIRoute)


@router.get("/api/checkins", response_model=CheckinsResponse)
def get_checkins(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
    period: CheckinsPeriodType = "this_week",
    week_start: str | None = None,
) -> CheckinsResponse:
    """Returns due/upcoming checkpoints, cross-objective audit, hotspots, Goldilocks, and weekly review state."""
    try:
        return build_checkins_response(
            repo,
            clock,
            user,
            period=period,
            week_start=week_start,
            config=config,
        )
    except (ScheduleValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/checkins/weekly-review", response_model=WeeklyReviewV2Response)
def post_checkins_weekly_review(
    payload: WeeklyReviewRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> WeeklyReviewV2Response:
    """Saves the 5-minute Sunday reflection and applies optional flexible-habit `planned_week_days`."""
    try:
        return submit_weekly_review_v2(repo, clock, user, payload)
    except ScheduleResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ScheduleValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/me/capacity", response_model=WeeklyCapacityUpdateResponse)
def post_me_capacity(
    payload: WeeklyCapacityUpdateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> WeeklyCapacityUpdateResponse:
    """Updates optional `User.weekly_capacity_hours` (`1..112` or `null` to disable soft warning)."""
    try:
        updated_user = User.model_validate(
            {
                **user.model_dump(),
                "weekly_capacity_hours": payload.weekly_capacity_hours,
            }
        )
        saved_user = repo.upsert_user(updated_user)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    today_dt = clock.today_local_date(saved_user.timezone)
    week_mon = resolve_week_monday(today_dt, None)
    capacity_summary = compute_weekly_capacity_summary(repo, saved_user, week_mon)
    return WeeklyCapacityUpdateResponse(
        user=saved_user.to_public(),
        weekly_capacity=capacity_summary,
    )
