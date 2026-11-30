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
"""Family collaboration routes: households, admin invitations, TaskRequest inbox/decisions, and privacy cards."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import get_clock, get_config, get_repo, require_current_user
from stride.models import (
    HouseholdCreateRequest,
    HouseholdCreateResponse,
    HouseholdInviteRequest,
    HouseholdInviteResponse,
    SendCheerRequest,
    SendCheerResponse,
    TaskRequestCreateRequest,
    TaskRequestDecideRequest,
    TaskRequestDecideResponse,
    TaskRequestResponse,
    User,
)
from stride.services.family_service import (
    FamilyConflictError,
    FamilyNotFoundError,
    FamilyPermissionError,
    FamilyValidationError,
    create_household,
    decide_task_request,
    get_family_view,
    invite_household_member,
    send_household_cheer,
    send_task_request,
)
from stride.storage.base import StrideRepository

router = APIRouter(
    prefix="/api/family",
    tags=["family"],
    route_class=FiniteSafeAPIRoute,
)


@router.get("")
def get_family(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> dict[str, Any]:
    """Returns household state, privacy-filtered member cards with shared objectives, requests, and on-time rate."""
    return get_family_view(repo, clock, user, config=config).model_dump()


@router.post("/households", response_model=HouseholdCreateResponse)
def post_family_household(
    payload: HouseholdCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> HouseholdCreateResponse:
    """Creates a household and assigns `admin` role to the creator (`409` if already in a household)."""
    try:
        return create_household(repo, clock, user, payload)
    except FamilyConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (FamilyValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/invitations", response_model=HouseholdInviteResponse)
def post_family_invitation(
    payload: HouseholdInviteRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> HouseholdInviteResponse:
    """Invites an email address into the caller's household (`403` for non-admin, `409` if already member)."""
    try:
        return invite_household_member(repo, clock, user, payload)
    except FamilyPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FamilyConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (FamilyValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/requests", response_model=TaskRequestResponse)
def post_family_request(
    payload: TaskRequestCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> TaskRequestResponse:
    """Sends a `TaskRequest` within a shared household (`403` for non-shared household, `422` for self-send)."""
    try:
        return send_task_request(repo, clock, user, payload)
    except FamilyPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (FamilyValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/requests/{request_id}/decide", response_model=TaskRequestDecideResponse)
def post_family_request_decide(
    request_id: str,
    payload: TaskRequestDecideRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> TaskRequestDecideResponse:
    """Accepts, declines, or counter-proposes a `TaskRequest` (`403` non-recipient, `409` decided, `422` bad fields)."""
    try:
        return decide_task_request(repo, clock, user, request_id, payload)
    except FamilyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FamilyPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FamilyConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (FamilyValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/cheers", response_model=SendCheerResponse)
def post_family_cheer(
    payload: SendCheerRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> SendCheerResponse:
    """Sends a 1/day/pair idempotent `HouseholdCheer` (`422` self-cheer, `403` cross-household or locked-down)."""
    try:
        return send_household_cheer(repo, clock, user, payload)
    except FamilyPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (FamilyValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
