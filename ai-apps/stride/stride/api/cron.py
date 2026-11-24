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
"""OIDC-authenticated `/api/cron/{window}` reminder dispatcher and stateless `/api/calendar/{link,ics}` routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import (
    get_clock,
    get_config,
    get_repo,
    require_cron_oidc,
    require_current_user,
)
from stride.models import (
    CalendarLinkResponse,
    CronDispatchResponse,
    SafeInt,
    User,
)
from stride.services.calendar_service import (
    CalendarNotFoundError,
    CalendarValidationError,
    build_google_calendar_url,
    build_ics_document,
    resolve_calendar_block,
)
from stride.services.reminders_service import (
    ReminderValidationError,
    dispatch_cron_window,
)
from stride.storage.base import StrideRepository

router = APIRouter(tags=["cron", "calendar"], route_class=FiniteSafeAPIRoute)


@router.post("/api/cron/{window}", response_model=CronDispatchResponse)
def post_cron_window(
    window: str,
    request: Request,
    _oidc_claims: Annotated[dict[str, Any], Depends(require_cron_oidc)],
    config: Annotated[AppConfig, Depends(get_config)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> CronDispatchResponse:
    """Verifies Cloud Scheduler Bearer OIDC (`401` first), then validates `window` (`422`) and dispatches reminders."""
    push_sender = getattr(request.app.state, "push_sender", None)
    email_sender = getattr(request.app.state, "email_sender", None)
    try:
        return dispatch_cron_window(
            repo=repo,
            clock=clock,
            config=config,
            window=window,
            push_sender=push_sender,
            email_sender=email_sender,
        )
    except ReminderValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/calendar/link", response_model=CalendarLinkResponse)
def get_calendar_link(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    title: Annotated[str | None, Query()] = None,
    date: Annotated[str | None, Query()] = None,
    start_hhmm: Annotated[str | None, Query()] = None,
    minutes: Annotated[SafeInt | None, Query()] = None,
    task_id: Annotated[str | None, Query()] = None,
    activity_id: Annotated[str | None, Query()] = None,
) -> CalendarLinkResponse:
    """Builds a stateless Google Calendar template URL without requesting OAuth calendar scopes."""
    try:
        block = resolve_calendar_block(
            repo=repo,
            clock=clock,
            user=user,
            title=title,
            date_str=date,
            start_hhmm=start_hhmm,
            minutes=minutes,
            task_id=task_id,
            activity_id=activity_id,
        )
    except CalendarNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (CalendarValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return CalendarLinkResponse(google_calendar_url=build_google_calendar_url(block))


@router.get("/api/calendar/ics")
def get_calendar_ics(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    title: Annotated[str | None, Query()] = None,
    date: Annotated[str | None, Query()] = None,
    start_hhmm: Annotated[str | None, Query()] = None,
    minutes: Annotated[SafeInt | None, Query()] = None,
    task_id: Annotated[str | None, Query()] = None,
    activity_id: Annotated[str | None, Query()] = None,
) -> Response:
    """Downloads a stateless RFC 5545 `.ics` file (`text/calendar; charset=utf-8`) with CRLF line endings."""
    try:
        block = resolve_calendar_block(
            repo=repo,
            clock=clock,
            user=user,
            title=title,
            date_str=date,
            start_hhmm=start_hhmm,
            minutes=minutes,
            task_id=task_id,
            activity_id=activity_id,
        )
    except CalendarNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (CalendarValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    ics_text = build_ics_document(block, clock)
    return Response(
        content=ics_text.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{block.filename}"',
        },
    )
