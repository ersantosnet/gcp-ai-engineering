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
"""Hardened sessions, scheme-aware cookies, CSRF, CSP, rate limiting, OAuth & OIDC verifiers.

# TODO(security): Enable optional step-up WebAuthn Passkey / TOTP Multi-Factor Authentication (MFA)
# for sensitive account-deletion or household-admin security operations.
# TODO(security): File uploads are intentionally disabled across Stride to eliminate file-upload
# attack surface. If file uploads are ever introduced, enforce magic-byte content inspection,
# strict MIME allow-lists, 5 MB size caps, UUID renaming outside the web root, non-executable
# storage permissions, `Content-Disposition: attachment`, XXE-disabled XML parsing, sandboxed
# malware scanning, and CDR macro stripping.
# TODO(security): Sliding-window rate limiting runs per process memory, which is sufficient for
# 1-2 households on Cloud Run (`--max-instances=2`); migrate to a shared store before public multi-tenant exposure.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import inspect
import math
import secrets
from collections import deque
from collections.abc import Callable
from typing import Any

import httpx
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from stride.clock import Clock
from stride.config import AppConfig
from stride.models import OAuthPendingState, SessionRecord, normalize_email
from stride.storage.base import StrideRepository

SESSION_COOKIE_NAME_HTTPS = "__Host-stride_session"
SESSION_COOKIE_NAME_LOCAL = "stride_session"
CSRF_HEADER_NAME = "X-CSRF-Token"
ALLOWED_HTTP_METHODS = frozenset({"GET", "POST", "OPTIONS"})
SESSION_TTL_SECONDS = 2_592_000  # 30 days rolling expiration
OAUTH_STATE_TTL_SECONDS = 600.0  # 10 minutes single-use PKCE state lifetime
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
TRUSTED_GOOGLE_ISSUERS = frozenset({
    "accounts.google.com",
    "https://accounts.google.com",
})

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "font-src 'self' data:; "
    "img-src 'self' data:; "
    "media-src 'self'; "
    "connect-src 'self'; "
    "manifest-src 'self'; "
    "worker-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self' https://accounts.google.com"
)


class OAuthVerificationError(ValueError):
    """Raised when Google OAuth code exchange or ID/OIDC token verification fails."""


def hash_session_id(raw_session_id: str) -> str:
    """Returns the 64-character hex SHA-256 digest of a raw session cookie value."""
    return hashlib.sha256(raw_session_id.encode("utf-8", "surrogatepass")).hexdigest()


def _constant_time_str_equal(left: str, right: str) -> bool:
    """Constant-time string comparison safe against non-ASCII `obs-text` (`0x80..0xFF`) and surrogates."""
    return hmac.compare_digest(
        left.encode("utf-8", "surrogatepass"),
        right.encode("utf-8", "surrogatepass"),
    )


def generate_pkce_pair() -> tuple[str, str]:
    """Generates an RFC 7636 PKCE `(code_verifier, code_challenge)` pair using S256."""
    code_verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


def is_request_https(request: Request) -> bool:
    """Detects direct HTTPS or TLS-terminating reverse proxies (`X-Forwarded-Proto: https`)."""
    if request.url.scheme.lower() == "https":
        return True
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    first_proto = forwarded_proto.split(",")[0].strip().lower()
    return first_proto == "https"


def get_request_session_id(request: Request) -> str | None:
    """Extracts the scheme-appropriate session cookie (`__Host-stride_session` on HTTPS, `stride_session` on HTTP)."""
    if is_request_https(request):
        return request.cookies.get(SESSION_COOKIE_NAME_HTTPS)
    return request.cookies.get(SESSION_COOKIE_NAME_LOCAL) or request.cookies.get(
        SESSION_COOKIE_NAME_HTTPS
    )


def build_security_headers(*, is_api: bool = True) -> dict[str, str]:
    """Returns mandatory security response headers without `unsafe-inline` or `unsafe-eval`."""
    headers = {
        "Content-Security-Policy": CSP_POLICY,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    }
    if is_api:
        headers["Cache-Control"] = "no-store"
    return headers


def default_oauth_code_exchanger(
    code: str,
    code_verifier: str,
    redirect_uri: str,
    *,
    client_id: str,
    client_secret: str,
) -> dict[str, Any]:
    """Exchanges an OAuth 2.0 authorization code + PKCE verifier against Google's token endpoint."""
    try:
        resp = httpx.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        raise OAuthVerificationError("Failed to reach Google OAuth token endpoint.") from exc

    if resp.status_code != 200:
        raise OAuthVerificationError("Google OAuth authorization code exchange failed.")
    payload = resp.json()
    if not isinstance(payload, dict) or not payload.get("id_token"):
        raise OAuthVerificationError("Google OAuth response did not include an id_token.")
    return payload


def default_google_id_token_verifier(
    raw_id_token: str,
    expected_audience: str | None = None,
) -> dict[str, Any]:
    """Verifies a Google-signed RS256 ID token via `google.oauth2.id_token`."""
    audience_clean = (expected_audience or "").strip()
    if not audience_clean:
        raise OAuthVerificationError("Google ID/OIDC token audience must be configured.")

    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(
            raw_id_token,
            google_requests.Request(),
            audience=audience_clean,
        )
    except Exception as exc:
        raise OAuthVerificationError("Invalid Google ID token signature or claims.") from exc
    return dict(claims)


def validate_google_id_claims(
    claims: dict[str, Any],
    *,
    expected_client_id: str,
    expected_nonce: str | None,
    now_ts: float,
) -> dict[str, Any]:
    """Strictly validates `iss`, `aud`, `exp`, `nonce`, `email_verified`, `sub`, and `email`."""
    if not isinstance(claims, dict):
        raise OAuthVerificationError("Malformed ID token claims payload.")

    raw_iss = claims.get("iss")
    issuer = raw_iss.strip() if isinstance(raw_iss, str) else ""
    if issuer not in TRUSTED_GOOGLE_ISSUERS:
        raise OAuthVerificationError("Untrusted OAuth token issuer.")

    raw_aud = claims.get("aud")
    aud = raw_aud.strip() if isinstance(raw_aud, str) else ""
    if expected_client_id:
        if aud != expected_client_id:
            raise OAuthVerificationError("OAuth ID token audience mismatch.")
    elif not aud:
        raise OAuthVerificationError("OAuth ID token missing audience.")

    exp = claims.get("exp")
    if (
        not isinstance(exp, (int, float))
        or isinstance(exp, bool)
        or not math.isfinite(float(exp))
        or float(exp) <= now_ts
    ):
        raise OAuthVerificationError("OAuth ID token has expired.")

    if expected_nonce is not None:
        token_nonce = claims.get("nonce")
        if not isinstance(token_nonce, str) or not _constant_time_str_equal(
            token_nonce, expected_nonce
        ):
            raise OAuthVerificationError("OAuth ID token nonce mismatch.")

    if claims.get("email_verified") is not True:
        raise OAuthVerificationError("Google account email is not verified.")

    raw_sub = claims.get("sub")
    sub = raw_sub.strip() if isinstance(raw_sub, str) else ""
    if not sub or len(sub) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in sub):
        raise OAuthVerificationError("Google ID token missing or invalid subject.")

    raw_email = claims.get("email")
    if not isinstance(raw_email, str):
        raise OAuthVerificationError("Google ID token missing email.")
    try:
        email = normalize_email(raw_email)
    except ValueError as exc:
        raise OAuthVerificationError("Google ID token contains malformed email.") from exc

    normalized = dict(claims)
    normalized["sub"] = sub
    normalized["email"] = email
    return normalized


def _resolve_maybe_coroutine(value: Any) -> Any:
    if inspect.iscoroutine(value):
        return asyncio.run(value)
    return value


def _invoke_flexible_exchanger(
    fn: Callable[..., Any],
    *,
    code: str,
    code_verifier: str,
    redirect_uri: str,
) -> Any:
    """Invokes an injected `oauth_exchanger` accepting `(code, verifier, redirect_uri)`, `(code, verifier)`, or `(code)`."""
    sig = inspect.signature(fn)
    params = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
    if has_varargs or len(params) >= 3:
        res = fn(code, code_verifier, redirect_uri)
    elif len(params) == 2:
        res = fn(code, code_verifier)
    elif len(params) == 1:
        res = fn(code)
    else:
        res = fn()
    return _resolve_maybe_coroutine(res)


def _invoke_flexible_id_verifier(
    fn: Callable[..., Any],
    *,
    raw_id_token: str,
    expected_client_id: str,
) -> dict[str, Any]:
    sig = inspect.signature(fn)
    params = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
    if has_varargs or len(params) >= 2:
        res = fn(raw_id_token, expected_client_id or None)
    else:
        res = fn(raw_id_token)
    return dict(_resolve_maybe_coroutine(res))


def _invoke_flexible_oidc_verifier(
    fn: Callable[..., Any],
    *,
    raw_token: str,
    expected_audience: str,
) -> Any:
    sig = inspect.signature(fn)
    params = [
        p
        for p in sig.parameters.values()
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    kw_only = {
        p.name for p in sig.parameters.values() if p.kind == inspect.Parameter.KEYWORD_ONLY
    }
    has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
    has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    if has_varargs or len(params) >= 2:
        res = fn(raw_token, expected_audience or None)
    elif len(params) == 1:
        res = fn(raw_token)
    elif "token" in kw_only or has_varkw:
        call_kwargs: dict[str, Any] = {"token": raw_token}
        if "audience" in kw_only or has_varkw:
            call_kwargs["audience"] = expected_audience or None
        res = fn(**call_kwargs)
    else:
        res = fn()
    return _resolve_maybe_coroutine(res)


class SessionAndSecurityManager:
    """Manages repository-persisted SHA-256 rolling sessions, CSRF, rate limiting, OAuth, and OIDC."""

    def __init__(
        self,
        *,
        config: AppConfig,
        repo: StrideRepository,
        clock: Clock,
        oauth_exchanger: Callable[..., Any] | None = None,
        id_token_verifier: Callable[..., Any] | None = None,
        oidc_verifier: Callable[..., Any] | None = None,
    ) -> None:
        self._config = config
        self._repo = repo
        self._clock = clock
        self._max_age = int(config.session_max_age_seconds)
        self._oauth_ttl = float(getattr(config, "oauth_state_ttl_seconds", OAUTH_STATE_TTL_SECONDS))
        self._rate_max = int(getattr(config, "rate_limit_max_requests", 120))
        self._rate_window = float(getattr(config, "rate_limit_window_seconds", 60.0))
        self._rate_windows: dict[str, deque[float]] = {}
        self._rate_last_sweep: float = 0.0
        self._oauth_exchanger = oauth_exchanger
        self._id_token_verifier = id_token_verifier or default_google_id_token_verifier
        self._oidc_verifier = oidc_verifier

    def _compute_csrf_sig(self, session_hash: str, raw_csrf: str) -> str:
        return hmac.new(
            self._config.csrf_secret_key.encode("utf-8", "surrogatepass"),
            f"{session_hash}:{raw_csrf}".encode("utf-8", "surrogatepass"),
            hashlib.sha256,
        ).hexdigest()[:32]

    def _mint_csrf_token(self, session_hash: str) -> str:
        raw_csrf = secrets.token_hex(24)
        sig = self._compute_csrf_sig(session_hash, raw_csrf)
        return f"{raw_csrf}.{sig}"

    def verify_csrf_token_signature(self, session: SessionRecord) -> bool:
        """Returns `True` iff `session.csrf_token` carries a valid HMAC for `(session_hash, csrf_secret_key)`."""
        token = (session.csrf_token or "").strip()
        if "." not in token:
            return False
        raw_csrf, presented_sig = token.split(".", 1)
        if not raw_csrf or not presented_sig:
            return False
        expected_sig = self._compute_csrf_sig(session.session_hash, raw_csrf)
        return _constant_time_str_equal(expected_sig, presented_sig)

    def create_session(self, user_id: str) -> tuple[str, SessionRecord]:
        """Creates and persists a SHA-256 hashed 30-day rolling session; returns `(raw_id, record)`."""
        now = self._clock.now_utc().timestamp()
        raw_session_id = secrets.token_urlsafe(32)
        session_hash = hash_session_id(raw_session_id)
        csrf_token = self._mint_csrf_token(session_hash)
        record = SessionRecord(
            session_hash=session_hash,
            user_id=user_id,
            csrf_token=csrf_token,
            created_at=now,
            expires_at=now + self._max_age,
        )
        self._repo.upsert_session(record)
        return raw_session_id, record

    def get_valid_session(
        self,
        raw_session_id: str | None,
        *,
        roll_expiry: bool = True,
    ) -> SessionRecord | None:
        """Looks up `sha256(raw_session_id)`, purges if expired, rolls 30-day expiry, and re-binds CSRF on key rotation."""
        if not raw_session_id:
            return None
        session_hash = hash_session_id(raw_session_id)
        record = self._repo.get_session(session_hash)
        if record is None:
            return None

        now = self._clock.now_utc().timestamp()
        if now >= record.expires_at:
            self._repo.delete_session(session_hash)
            return None

        new_expires = now + self._max_age
        if not self.verify_csrf_token_signature(record):
            updated_expires = (
                new_expires
                if (roll_expiry and new_expires > record.expires_at)
                else record.expires_at
            )
            record = self._repo.upsert_session(
                record.model_copy(
                    update={
                        "csrf_token": self._mint_csrf_token(session_hash),
                        "expires_at": updated_expires,
                    }
                )
            )
        elif roll_expiry and new_expires > record.expires_at:
            touched = self._repo.touch_session(session_hash, new_expires)
            if touched is not None:
                record = touched
        return record

    def revoke_session(self, raw_session_id: str | None) -> None:
        if raw_session_id:
            self._repo.delete_session(hash_session_id(raw_session_id))

    def revoke_session_by_hash(self, session_hash: str) -> None:
        if session_hash:
            self._repo.delete_session(session_hash)

    def revoke_all_user_sessions(self, user_id: str) -> int:
        return self._repo.delete_user_sessions(user_id)

    def verify_csrf_token(
        self,
        session: SessionRecord,
        presented_token: str | None,
    ) -> bool:
        """Constant-time verification of synchronizer + HMAC-SHA256 `X-CSRF-Token`."""
        if not presented_token:
            return False
        candidate = presented_token.strip()
        if not _constant_time_str_equal(session.csrf_token, candidate):
            return False
        if "." not in candidate:
            return False
        raw_csrf, presented_sig = candidate.split(".", 1)
        expected_sig = self._compute_csrf_sig(session.session_hash, raw_csrf)
        return _constant_time_str_equal(expected_sig, presented_sig)

    def prune_rate_windows(self, window_seconds: float | None = None) -> int:
        """Removes empty or expired sliding-window deques from `_rate_windows`."""
        window = self._rate_window if window_seconds is None else window_seconds
        now = self._clock.now_utc().timestamp()
        removed = 0
        for key, dq in list(self._rate_windows.items()):
            while dq and (now - dq[0]) > window:
                dq.popleft()
            if not dq:
                self._rate_windows.pop(key, None)
                removed += 1
        self._rate_last_sweep = now
        return removed

    def check_rate_limit(
        self,
        bucket_key: str,
        max_requests: int | None = None,
        window_seconds: float | None = None,
    ) -> bool:
        """Clock-aware sliding-window rate limiter returning `False` when limit is exceeded."""
        limit = self._rate_max if max_requests is None else max_requests
        window = self._rate_window if window_seconds is None else window_seconds
        now = self._clock.now_utc().timestamp()

        if now < self._rate_last_sweep:
            self._rate_last_sweep = now
        elif (now - self._rate_last_sweep) > window or len(self._rate_windows) > 512:
            self.prune_rate_windows(window_seconds=window)

        dq = self._rate_windows.get(bucket_key)
        if dq is not None:
            while dq and (now - dq[0]) > window:
                dq.popleft()
            if not dq:
                self._rate_windows.pop(bucket_key, None)
                dq = None

        if limit <= 0 or (dq is not None and len(dq) >= limit):
            return False

        if dq is None:
            dq = deque()
            self._rate_windows[bucket_key] = dq
        dq.append(now)
        return True

    def attach_session_cookie(
        self,
        response: Response,
        raw_session_id: str,
        *,
        is_https: bool,
    ) -> None:
        """Sets `__Host-stride_session` (`Secure`) on HTTPS, or `stride_session` on plain HTTP."""
        cookie_name = SESSION_COOKIE_NAME_HTTPS if is_https else SESSION_COOKIE_NAME_LOCAL
        response.set_cookie(
            key=cookie_name,
            value=raw_session_id,
            max_age=self._max_age,
            httponly=True,
            secure=is_https,
            samesite="lax",
            path="/",
        )

    def clear_session_cookie(self, response: Response) -> None:
        """Clears both HTTPS and local HTTP session cookies."""
        response.delete_cookie(
            key=SESSION_COOKIE_NAME_HTTPS,
            path="/",
            secure=True,
            httponly=True,
            samesite="lax",
        )
        response.delete_cookie(
            key=SESSION_COOKIE_NAME_LOCAL,
            path="/",
            httponly=True,
            samesite="lax",
        )

    def create_oauth_pending_state(
        self,
        *,
        redirect_after: str = "/",
        redirect_uri: str = "",
    ) -> tuple[OAuthPendingState, str]:
        """Creates and persists a 10-minute single-use `OAuthPendingState` + `code_challenge`."""
        code_verifier, code_challenge = generate_pkce_pair()
        now = self._clock.now_utc().timestamp()
        pending = OAuthPendingState(
            state=secrets.token_urlsafe(32),
            code_verifier=code_verifier,
            nonce=secrets.token_urlsafe(32),
            redirect_after=redirect_after,
            redirect_uri=redirect_uri,
            created_at=now,
            expires_at=now + self._oauth_ttl,
        )
        self._repo.save_oauth_state(pending)
        return pending, code_challenge

    def exchange_and_verify_google_oauth(
        self,
        *,
        code: str,
        pending: OAuthPendingState,
        redirect_uri: str,
        expected_client_id: str,
    ) -> dict[str, Any]:
        """Exchanges auth code with PKCE `code_verifier` and validates all ID token claims."""
        try:
            if self._oauth_exchanger is None:
                token_payload = default_oauth_code_exchanger(
                    code,
                    pending.code_verifier,
                    redirect_uri,
                    client_id=expected_client_id,
                    client_secret=self._config.google_oauth_client_secret,
                )
            else:
                token_payload = _invoke_flexible_exchanger(
                    self._oauth_exchanger,
                    code=code,
                    code_verifier=pending.code_verifier,
                    redirect_uri=redirect_uri,
                )
        except OAuthVerificationError:
            raise
        except Exception as exc:
            raise OAuthVerificationError("OAuth code exchange failed.") from exc

        if not isinstance(token_payload, dict):
            raise OAuthVerificationError("Invalid OAuth token exchange response.")

        raw_id_token = token_payload.get("id_token")
        if isinstance(raw_id_token, str):
            try:
                claims = _invoke_flexible_id_verifier(
                    self._id_token_verifier,
                    raw_id_token=raw_id_token,
                    expected_client_id=expected_client_id,
                )
            except OAuthVerificationError:
                raise
            except Exception as exc:
                raise OAuthVerificationError("Google ID token verification failed.") from exc
        elif isinstance(raw_id_token, dict):
            claims = raw_id_token
        else:
            claims = token_payload

        return validate_google_id_claims(
            claims,
            expected_client_id=expected_client_id,
            expected_nonce=pending.nonce,
            now_ts=self._clock.now_utc().timestamp(),
        )

    def verify_cron_oidc_bearer(self, authorization_header: str | None) -> dict[str, Any]:
        """Verifies a Cloud Scheduler `Authorization: Bearer <oidc_jwt>` header (fail-closed)."""
        if not authorization_header:
            raise OAuthVerificationError("Missing Authorization Bearer header.")
        parts = authorization_header.strip().split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise OAuthVerificationError("Malformed Authorization Bearer header.")
        raw_token = parts[1].strip()
        if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in raw_token):
            raise OAuthVerificationError("Malformed Authorization Bearer token.")

        expected_aud = self._config.cron_oidc_audience.strip()
        expected_sa = self._config.cron_service_account_email.strip().lower()
        now_ts = self._clock.now_utc().timestamp()

        if not expected_aud and (
            self._oidc_verifier is None or self._config.app_env == "production"
        ):
            raise OAuthVerificationError(
                "CRON_OIDC_AUDIENCE is not configured; refusing fail-open OIDC verification."
            )

        if self._oidc_verifier is not None:
            try:
                result = _invoke_flexible_oidc_verifier(
                    self._oidc_verifier,
                    raw_token=raw_token,
                    expected_audience=expected_aud,
                )
            except OAuthVerificationError:
                raise
            except Exception as exc:
                raise OAuthVerificationError("OIDC token rejected by verifier.") from exc

            if isinstance(result, bool):
                if not result:
                    raise OAuthVerificationError("OIDC token verification returned False.")
                if self._config.app_env == "production":
                    raise OAuthVerificationError(
                        "Boolean OIDC verifier stub is not permitted in production."
                    )
                return {"verified": True}
            if not isinstance(result, dict) or not result:
                raise OAuthVerificationError("OIDC token verification returned invalid claims.")
            claims = dict(result)
        else:
            claims = default_google_id_token_verifier(raw_token, expected_aud)

        if expected_aud:
            raw_aud = claims.get("aud")
            token_aud = raw_aud.strip() if isinstance(raw_aud, str) else ""
            if token_aud != expected_aud:
                raise OAuthVerificationError("OIDC audience mismatch.")

        raw_iss = claims.get("iss")
        issuer = raw_iss.strip() if isinstance(raw_iss, str) else ""
        if issuer not in TRUSTED_GOOGLE_ISSUERS:
            raise OAuthVerificationError("Untrusted OIDC issuer.")

        exp = claims.get("exp")
        if (
            not isinstance(exp, (int, float))
            or isinstance(exp, bool)
            or not math.isfinite(float(exp))
            or float(exp) <= now_ts
        ):
            raise OAuthVerificationError("OIDC token expired.")

        email_verified = claims.get("email_verified")
        if email_verified is False or (email_verified is not None and email_verified is not True):
            raise OAuthVerificationError("OIDC token email is not verified.")

        if expected_sa:
            raw_email = claims.get("email")
            token_email = raw_email.strip().lower() if isinstance(raw_email, str) else ""
            if token_email != expected_sa:
                raise OAuthVerificationError("OIDC service account email mismatch.")

        return claims


class HardenedBFFMiddleware(BaseHTTPMiddleware):
    """Enforces HTTP verb allow-list (`405`), rate limits (`429`), POST CSRF (`401`/`403`), and CSP headers."""

    def __init__(
        self,
        app: Any,
        *,
        security_manager: SessionAndSecurityManager,
    ) -> None:
        super().__init__(app)
        self._sec = security_manager

    @staticmethod
    def _is_csrf_exempt_post(path: str) -> bool:
        normalized = path.rstrip("/") or "/"
        return normalized == "/api/auth/dev-login" or normalized.startswith("/api/cron/")

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        path = request.url.path
        is_api = path.startswith("/api/") or path == "/api"

        if request.method not in ALLOWED_HTTP_METHODS:
            headers = build_security_headers(is_api=True)
            headers["Allow"] = "GET, POST, OPTIONS"
            return JSONResponse(
                status_code=405,
                content={"detail": f"HTTP method '{request.method}' is not allowed."},
                headers=headers,
            )

        client_ip = request.client.host if request.client else "127.0.0.1"
        if not self._sec.check_rate_limit(f"{client_ip}:bff"):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down and try again."},
                headers=build_security_headers(is_api=True),
            )

        if request.method == "OPTIONS":
            headers = build_security_headers(is_api=is_api)
            headers["Allow"] = "GET, POST, OPTIONS"
            return Response(status_code=204, headers=headers)

        normalized_path = path.rstrip("/") or "/"
        if request.method == "POST" and normalized_path == "/api/auth/dev-login":
            active_cfg = getattr(request.app.state, "config", self._sec._config)
            if not (active_cfg.local_dev_auth and active_cfg.app_env != "production"):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Local development authentication is disabled."},
                    headers=build_security_headers(is_api=True),
                )

        if request.method == "POST" and not self._is_csrf_exempt_post(path):
            raw_session_id = get_request_session_id(request)
            session = self._sec.get_valid_session(raw_session_id, roll_expiry=True)
            if session is None:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Authentication session required."},
                    headers=build_security_headers(is_api=True),
                )
            csrf_header = request.headers.get(CSRF_HEADER_NAME)
            if not self._sec.verify_csrf_token(session, csrf_header):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "CSRF token validation failed (missing or invalid X-CSRF-Token)."
                    },
                    headers=build_security_headers(is_api=True),
                )
            request.state.session = session

        response = await call_next(request)
        for hdr_key, hdr_val in build_security_headers(is_api=is_api).items():
            if hdr_key == "Cache-Control" and is_api:
                response.headers[hdr_key] = hdr_val
            else:
                response.headers.setdefault(hdr_key, hdr_val)
        return response
