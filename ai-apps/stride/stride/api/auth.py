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
"""Authentication routes: session status, Google OAuth PKCE code flow, invite gate, dev-login, logout."""

from __future__ import annotations

import hashlib
import re
from typing import Annotated, Any
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from stride.api.goals import FiniteSafeAPIRoute
from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import (
    get_clock,
    get_config,
    get_optional_session,
    get_repo,
    get_security_manager,
    require_session,
)
from stride.models import (
    DevLoginRequest,
    Membership,
    SessionRecord,
    User,
    mask_email,
)
from stride.security import (
    GOOGLE_AUTH_ENDPOINT,
    OAuthVerificationError,
    SessionAndSecurityManager,
    get_request_session_id,
    is_request_https,
)
from stride.storage.base import StrideRepository

router = APIRouter(prefix="/api/auth", tags=["auth"], route_class=FiniteSafeAPIRoute)
_ASCII_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _normalize_bootstrap_emails(config: AppConfig) -> set[str]:
    raw = getattr(config, "bootstrap_admin_emails", ())
    if isinstance(raw, str):
        items = raw.split(",")
    else:
        items = list(raw)
    return {item.strip().lower() for item in items if item and item.strip()}


def _is_dev_auth_enabled(config: AppConfig) -> bool:
    return bool(config.local_dev_auth and config.app_env != "production")


def _sanitize_next_path(next_path: str | None) -> str:
    if not next_path or not isinstance(next_path, str):
        return "/"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in next_path):
        return "/"
    candidate = next_path.strip()
    if (
        not candidate
        or len(candidate) > 512
        or not candidate.startswith("/")
        or candidate.startswith("//")
        or "\\" in candidate
    ):
        return "/"
    parsed = urlsplit(candidate)
    if parsed.scheme or parsed.netloc:
        return "/"
    return candidate


def _resolve_oauth_client_id(config: AppConfig) -> str:
    client_id = config.google_oauth_client_id.strip()
    if client_id:
        return client_id
    if config.app_env == "production":
        raise HTTPException(
            status_code=503,
            detail="Google OAuth client ID is not configured.",
        )
    return "stride-local-dev-client"


def _resolve_redirect_uri(request: Request, config: AppConfig) -> str:
    configured = getattr(config, "google_oauth_redirect_uri", "").strip()
    if configured:
        return configured
    url = request.url_for("oauth_google_callback")
    if is_request_https(request) and url.scheme != "https":
        url = url.replace(scheme="https")
    return str(url)


@router.get("/session")
def get_auth_session(
    request: Request,
    response: Response,
    session: Annotated[SessionRecord | None, Depends(get_optional_session)],
    config: Annotated[AppConfig, Depends(get_config)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> dict[str, Any]:
    """Returns current authentication status, masked user profile, CSRF token, and dev personas."""
    dev_enabled = _is_dev_auth_enabled(config)
    personas = (
        [{"user_id": u.user_id, "name": u.name} for u in repo.list_users()]
        if dev_enabled
        else []
    )

    if session is not None:
        user = repo.get_user(session.user_id)
        if user is None:
            security.revoke_session_by_hash(session.session_hash)
            security.clear_session_cookie(response)
        else:
            raw_session_id = get_request_session_id(request)
            if raw_session_id:
                security.attach_session_cookie(
                    response,
                    raw_session_id,
                    is_https=is_request_https(request),
                )
            return {
                "authenticated": True,
                "user": user.to_public().model_dump(),
                "csrf_token": session.csrf_token,
                "local_dev_auth": dev_enabled,
                "personas": personas,
            }

    return {
        "authenticated": False,
        "user": None,
        "csrf_token": None,
        "local_dev_auth": dev_enabled,
        "personas": personas,
    }


@router.get("/google/start", name="oauth_google_start")
def oauth_google_start(
    request: Request,
    config: Annotated[AppConfig, Depends(get_config)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
    next: str | None = None,
) -> RedirectResponse:
    """Starts server-side Google OAuth 2.0 authorization-code flow with PKCE S256, `state`, and `nonce`."""
    client_id = _resolve_oauth_client_id(config)
    redirect_uri = _resolve_redirect_uri(request, config)
    safe_next = _sanitize_next_path(next)
    pending, code_challenge = security.create_oauth_pending_state(
        redirect_after=safe_next,
        redirect_uri=redirect_uri,
    )

    query = urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": pending.state,
        "nonce": pending.nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    })
    return RedirectResponse(url=f"{GOOGLE_AUTH_ENDPOINT}?{query}", status_code=302)


@router.get("/google/callback", name="oauth_google_callback")
def oauth_google_callback(
    request: Request,
    config: Annotated[AppConfig, Depends(get_config)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Validates `state` (`400`), ID token (`401`), invite gate (`403`), and seeds 4 categories + 40/30/20/10 budget."""
    if error or not code or not state:
        raise HTTPException(
            status_code=400,
            detail="Invalid OAuth callback request (missing code/state or authorization error).",
        )

    pending = repo.consume_oauth_state(state)
    now_ts = clock.now_utc().timestamp()
    if pending is None or now_ts > pending.expires_at:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OAuth state parameter.",
        )

    expected_client_id = _resolve_oauth_client_id(config)
    redirect_uri = pending.redirect_uri or _resolve_redirect_uri(request, config)

    try:
        claims = security.exchange_and_verify_google_oauth(
            code=code,
            pending=pending,
            redirect_uri=redirect_uri,
            expected_client_id=expected_client_id,
        )
    except OAuthVerificationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    email_norm = claims["email"]
    google_sub = claims["sub"]
    raw_claim_name = claims.get("name")
    cleaned_name = (
        _ASCII_CTRL_RE.sub("", raw_claim_name).strip()
        if isinstance(raw_claim_name, str)
        else ""
    )
    fallback_local = _ASCII_CTRL_RE.sub("", email_norm.split("@", 1)[0]).strip()
    candidate_name = (cleaned_name or fallback_local or "Stride Member")[:80].strip()
    display_name = candidate_name or "Stride Member"

    user = repo.get_user_by_google_sub(google_sub)
    matched_by_sub = user is not None
    if user is None:
        user_by_email = repo.get_user_by_email(email_norm)
        if user_by_email is not None:
            if user_by_email.google_sub is not None and user_by_email.google_sub != google_sub:
                raise HTTPException(
                    status_code=403,
                    detail="Email address is already bound to a different Google account.",
                )
            user = user_by_email

    pending_invites = repo.list_pending_invitations_by_email(email_norm)
    is_bootstrap_admin = email_norm in _normalize_bootstrap_emails(config)

    if user is None and not is_bootstrap_admin and not pending_invites:
        raise HTTPException(
            status_code=403,
            detail="Stride access is invite-only. Ask a household admin to invite your email.",
        )

    now_iso = clock.now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        if user is None:
            uid_digest = hashlib.sha256(google_sub.encode("utf-8")).hexdigest()[:16]
            user = User(
                user_id=f"user_{uid_digest}",
                google_sub=google_sub,
                email=email_norm,
                email_masked=mask_email(email_norm),
                name=display_name,
                created_at=now_iso,
            )
            user = repo.upsert_user(user)
        elif user.google_sub is None:
            user = repo.upsert_user(user.model_copy(update={"google_sub": google_sub}))
        elif matched_by_sub and user.email != email_norm:
            user = repo.upsert_user(
                user.model_copy(
                    update={"email": email_norm, "email_masked": mask_email(email_norm)}
                )
            )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # Atomically initialize the 4 default categories + 40/30/20/10 TimeBudget (idempotent if already present)
    repo.initialize_user_defaults(user.user_id)

    # Accept any pending household invitations for this normalized Google email
    for inv in pending_invites:
        repo.upsert_membership(
            Membership(
                household_id=inv.household_id,
                user_id=user.user_id,
                role=inv.role,
                joined_at=now_iso,
            )
        )
        repo.upsert_invitation(inv.model_copy(update={"status": "accepted"}))

    raw_session_id, _ = security.create_session(user.user_id)
    target = _sanitize_next_path(getattr(pending, "redirect_after", "/"))
    redirect = RedirectResponse(url=target, status_code=302)
    security.attach_session_cookie(
        redirect,
        raw_session_id,
        is_https=is_request_https(request),
    )
    return redirect


@router.post("/dev-login")
def dev_login(
    payload: DevLoginRequest,
    request: Request,
    response: Response,
    config: Annotated[AppConfig, Depends(get_config)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> dict[str, Any]:
    """Local development persona login (strictly disabled with `403` in production or when `LOCAL_DEV_AUTH=false`)."""
    if not _is_dev_auth_enabled(config):
        raise HTTPException(
            status_code=403,
            detail="Local development authentication is disabled.",
        )

    user = repo.get_user(payload.user_id)
    try:
        if user is None:
            email_norm = (payload.email or f"{payload.user_id}@example.com").strip().lower()
            display_name = (payload.name or payload.user_id).strip()[:80]
            now_iso = clock.now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
            user_kwargs: dict[str, Any] = {
                "user_id": payload.user_id,
                "email": email_norm,
                "email_masked": mask_email(email_norm),
                "name": display_name,
                "created_at": now_iso,
            }
            if payload.timezone:
                user_kwargs["timezone"] = payload.timezone
            user = repo.upsert_user(User(**user_kwargs))
        else:
            updates: dict[str, Any] = {}
            if payload.timezone and payload.timezone != user.timezone:
                updates["timezone"] = payload.timezone
            if payload.name and payload.name != user.name:
                updates["name"] = payload.name
            if updates:
                user = repo.upsert_user(user.model_copy(update=updates))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    repo.initialize_user_defaults(user.user_id)
    raw_session_id, session = security.create_session(user.user_id)
    security.attach_session_cookie(
        response,
        raw_session_id,
        is_https=is_request_https(request),
    )
    return {
        "authenticated": True,
        "user": user.to_public().model_dump(),
        "csrf_token": session.csrf_token,
    }


@router.post("/logout")
def logout(
    response: Response,
    session: Annotated[SessionRecord, Depends(require_session)],
    security: Annotated[SessionAndSecurityManager, Depends(get_security_manager)],
) -> dict[str, str]:
    """Revokes the persisted SHA-256 session and clears scheme-aware session cookies."""
    security.revoke_session_by_hash(session.session_hash)
    security.clear_session_cookie(response)
    return {"status": "logged_out"}
