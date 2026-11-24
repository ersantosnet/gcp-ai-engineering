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
"""FastAPI request dependencies backed by `request.app.state` (zero mutable global singletons)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request

from stride.clock import Clock
from stride.config import AppConfig
from stride.models import SessionRecord, User
from stride.security import (
    OAuthVerificationError,
    SessionAndSecurityManager,
    get_request_session_id,
)
from stride.storage.base import StrideRepository


def get_config(request: Request) -> AppConfig:
    return request.app.state.config


def get_repo(request: Request) -> StrideRepository:
    return request.app.state.repo


def get_clock(request: Request) -> Clock:
    return request.app.state.clock


def get_security_manager(request: Request) -> SessionAndSecurityManager:
    return request.app.state.security


def get_optional_session(
    request: Request,
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> SessionRecord | None:
    """Resolves the active session if present (reusing middleware cache on validated POSTs)."""
    cached = getattr(request.state, "session", None)
    if cached is not None:
        return cached
    raw_session_id = get_request_session_id(request)
    session = security.get_valid_session(raw_session_id, roll_expiry=True)
    request.state.session = session
    return session


def require_session(
    session: Annotated[SessionRecord | None, Depends(get_optional_session)],
) -> SessionRecord:
    """Requires a valid authenticated `SessionRecord` or raises `HTTP 401`."""
    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Valid authentication session required.",
        )
    return session


def require_current_user(
    session: Annotated[SessionRecord, Depends(require_session)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> User:
    """Returns the authenticated `User` for `session.user_id`, revoking stale sessions if deleted."""
    user = repo.get_user(session.user_id)
    if user is None:
        security.revoke_session_by_hash(session.session_hash)
        raise HTTPException(
            status_code=401,
            detail="Authenticated user account no longer exists.",
        )
    return user


def require_cron_oidc(
    request: Request,
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> dict[str, Any]:
    """Verifies Cloud Scheduler Bearer OIDC token on `/api/cron/{window}` or raises `HTTP 401`."""
    try:
        return security.verify_cron_oidc_bearer(request.headers.get("Authorization"))
    except OAuthVerificationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
