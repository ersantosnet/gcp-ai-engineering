"""Hardened Authentication, Session Management, CSRF, Rate Limiting & Security Headers (`services/security.py`).

Enforces `mandatory-secure-web-skills`:
- Google OAuth 2.0 / Firebase ID Token verification (`google.oauth2.id_token`) + local dev persona switcher.
- Server-side session store with cryptographically random session IDs (`secrets.token_urlsafe(32)`),
  bounded expiration (`Max-Age=86400`), and immediate revocation on logout or account deactivation.
- Cookie hardening: `__Host-stride_session` (`HttpOnly=True`, `Secure=True`, `SameSite=lax`, no `Domain` attribute).
- Synchronizer / Double-Submit CSRF Token (`X-CSRF-Token`) required on all state-changing `POST` endpoints.
- Strict HTTP Method Allow-List (`GET`, `POST`, `OPTIONS` only; `PUT`, `DELETE`, `PATCH`, `TRACE` -> `405`).
- Sliding-window rate limiting (`429 Too Many Requests`).
- Strict `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Permissions-Policy: camera=(), geolocation=()`, and `Cache-Control: no-store`.

# TODO(security): Enable optional step-up WebAuthn Passkey / TOTP Multi-Factor Authentication (MFA)
# in GCP Identity Platform for sensitive account-deletion or security-settings operations.
# TODO(security): File attachments on tasks are disabled by default to eliminate upload attack surface.
# If file uploads are ever enabled in the future, enforce magic-byte validation, UUID renaming outside
# web root, `Content-Disposition: attachment`, sandboxed antivirus scanning, and CDR macro stripping.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import hashlib
import hmac
import time
from typing import Any
import secrets

from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from backend.config import CONFIG

SESSION_COOKIE_NAME_HTTPS = "__Host-stride_session"
SESSION_COOKIE_NAME_LOCAL = "stride_session"
CSRF_HEADER_NAME = "X-CSRF-Token"
ALLOWED_HTTP_METHODS = frozenset({"GET", "POST", "OPTIONS"})


def is_request_https(request: Request) -> bool:
  """Detects direct HTTPS or TLS-terminating reverse proxies (`X-Forwarded-Proto: https`)."""
  if request.url.scheme == "https":
    return True
  forwarded_proto = request.headers.get("x-forwarded-proto", "")
  return forwarded_proto.split(",")[0].strip().lower() == "https"


def get_request_session_id(request: Request) -> str | None:
  """Reads `__Host-stride_session` first, falling back to `stride_session` on non-production HTTP."""
  host_cookie = request.cookies.get(SESSION_COOKIE_NAME_HTTPS)
  if host_cookie:
    return host_cookie
  if CONFIG.app_env != "production":
    return request.cookies.get(SESSION_COOKIE_NAME_LOCAL)
  return None


@dataclass
class SessionRecord:
  """Server-side authenticated session state."""

  session_id: str
  user_id: str
  csrf_token: str
  created_at: float
  expires_at: float


class SessionAndSecurityManager:
  """Manages server-side sessions, CSRF tokens, Google OAuth verification, and rate limits."""

  def __init__(self, max_age_seconds: int = CONFIG.session_max_age_seconds) -> None:
    self._max_age = max_age_seconds
    self._sessions: dict[str, SessionRecord] = {}
    self._rate_windows: dict[str, deque[float]] = defaultdict(deque)

  def create_session(self, user_id: str) -> SessionRecord:
    """Creates a bounded server-side session with cryptographically random ID and CSRF token."""
    now = time.time()
    session_id = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_hex(24)
    sig = hmac.new(
        CONFIG.csrf_secret_key.encode("utf-8"),
        f"{session_id}:{raw_csrf}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]
    csrf_token = f"{raw_csrf}.{sig}"
    record = SessionRecord(
        session_id=session_id,
        user_id=user_id,
        csrf_token=csrf_token,
        created_at=now,
        expires_at=now + self._max_age,
    )
    self._sessions[session_id] = record
    return record

  def get_valid_session(self, session_id: str | None) -> SessionRecord | None:
    if not session_id:
      return None
    record = self._sessions.get(session_id)
    if not record:
      return None
    if time.time() > record.expires_at:
      self._sessions.pop(session_id, None)
      return None
    return record

  def revoke_session(self, session_id: str | None) -> None:
    """Invalidates a single session upon user logout."""
    if session_id:
      self._sessions.pop(session_id, None)

  def revoke_all_user_sessions(self, user_id: str) -> int:
    """Invalidates all active sessions for a user upon account deactivation or removal."""
    to_remove = [
        sid for sid, rec in self._sessions.items() if rec.user_id == user_id
    ]
    for sid in to_remove:
      self._sessions.pop(sid, None)
    return len(to_remove)

  def verify_csrf_token(self, session: SessionRecord, presented_token: str | None) -> bool:
    if not presented_token:
      return False
    return hmac.compare_digest(session.csrf_token, presented_token.strip())

  def check_rate_limit(
      self,
      bucket_key: str,
      max_requests: int = 60,
      window_seconds: float = 60.0,
  ) -> bool:
    """Sliding-window rate limiter returning False when `max_requests` is exceeded."""
    now = time.time()
    dq = self._rate_windows[bucket_key]
    while dq and (now - dq[0]) > window_seconds:
      dq.popleft()
    if len(dq) >= max_requests:
      return False
    dq.append(now)
    return True

  def verify_google_id_token(self, raw_id_token: str) -> dict[str, Any]:
    """Verifies a Google OAuth 2.0 / Firebase ID Token using `google.oauth2.id_token`."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    audience = CONFIG.google_oauth_client_id or None
    claims = id_token.verify_oauth2_token(
        raw_id_token,
        google_requests.Request(),
        audience=audience,
    )
    if claims.get("iss") not in (
        "accounts.google.com",
        "https://accounts.google.com",
    ) and not str(claims.get("iss", "")).startswith(
        "https://securetoken.google.com/"
    ):
      raise ValueError("Untrusted OAuth token issuer.")
    return dict(claims)

  def attach_session_cookie(
      self, response: Response, session: SessionRecord, is_https: bool = True
  ) -> None:
    """Sets `__Host-stride_session` (`Secure`) on HTTPS, or `stride_session` on local plain HTTP."""
    use_host_cookie = is_https or CONFIG.app_env == "production"
    cookie_name = (
        SESSION_COOKIE_NAME_HTTPS
        if use_host_cookie
        else SESSION_COOKIE_NAME_LOCAL
    )
    response.set_cookie(
        key=cookie_name,
        value=session.session_id,
        max_age=self._max_age,
        httponly=True,
        secure=use_host_cookie,
        samesite="lax",
        path="/",
    )

  def clear_session_cookie(self, response: Response) -> None:
    for cookie_name in (SESSION_COOKIE_NAME_HTTPS, SESSION_COOKIE_NAME_LOCAL):
      response.delete_cookie(
          key=cookie_name,
          path="/",
          httponly=True,
          samesite="lax",
      )


SECURITY_MANAGER = SessionAndSecurityManager()


def build_security_headers() -> dict[str, str]:
  """Returns mandatory hardening HTTP headers per `mandatory-secure-web-skills`."""
  csp = (
      "default-src 'self'; "
      "script-src 'self'; "
      "style-src 'self' https://fonts.googleapis.com; "
      "font-src 'self' https://fonts.gstatic.com data:; "
      "img-src 'self' data:; "
      "connect-src 'self'; "
      "object-src 'none'; "
      "base-uri 'self'; "
      "frame-ancestors 'none'; "
      "form-action 'self'"
  )
  return {
      "Content-Security-Policy": csp,
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      "Permissions-Policy": "camera=(), geolocation=(), payment=(), usb=()",
      "Cache-Control": "no-store",
  }


class HardenedBFFMiddleware(BaseHTTPMiddleware):
  """Enforces HTTP method allow-list, rate limits, CSRF protection, and security headers."""

  def __init__(
      self,
      app: Any,
      security_manager: SessionAndSecurityManager = SECURITY_MANAGER,
      csrf_exempt_paths: set[str] | None = None,
  ) -> None:
    super().__init__(app)
    self._sec = security_manager
    # Only initial session bootstrap and public capability invite-link submission (which uses
    # a SHA-256 capability token instead of cookie auth) or OIDC cron triggers are exempt from cookie CSRF.
    self._csrf_exempt_prefixes = csrf_exempt_paths or {
        "/api/v1/auth/session",
        "/api/v1/public/share/",
        "/api/v1/cron/",
    }

  async def dispatch(self, request: Request, call_next: Any) -> Response:
    if request.method not in ALLOWED_HTTP_METHODS:
      return JSONResponse(
          status_code=405,
          content={"detail": f"HTTP method '{request.method}' is not allowed."},
          headers=build_security_headers(),
      )

    client_ip = request.client.host if request.client else "127.0.0.1"
    is_public_share = request.url.path.startswith("/api/v1/public/share/")
    limit = 10 if is_public_share else 120
    bucket = f"{client_ip}:{'share' if is_public_share else 'api'}"
    if not self._sec.check_rate_limit(bucket, max_requests=limit, window_seconds=60.0):
      return JSONResponse(
          status_code=429,
          content={"detail": "Rate limit exceeded. Please slow down and try again shortly."},
          headers=build_security_headers(),
      )

    if request.method == "POST":
      path = request.url.path
      is_exempt = any(path.startswith(p) for p in self._csrf_exempt_prefixes)
      if not is_exempt:
        session_id = get_request_session_id(request)
        session = self._sec.get_valid_session(session_id)
        if not session:
          return JSONResponse(
              status_code=401,
              content={"detail": "Authentication session required."},
              headers=build_security_headers(),
          )
        csrf_header = request.headers.get(CSRF_HEADER_NAME)
        if not self._sec.verify_csrf_token(session, csrf_header):
          return JSONResponse(
              status_code=403,
              content={"detail": "CSRF token validation failed (missing or invalid X-CSRF-Token)."},
              headers=build_security_headers(),
          )

    response = await call_next(request)
    for hdr_k, hdr_v in build_security_headers().items():
      response.headers.setdefault(hdr_k, hdr_v)
    return response


def require_authenticated_session(
    request: Request,
) -> SessionRecord:
  """FastAPI dependency returning the verified `SessionRecord` or raising `401 Unauthorized`."""
  session_id = get_request_session_id(request)
  session = SECURITY_MANAGER.get_valid_session(session_id)
  if not session:
    raise HTTPException(
        status_code=401, detail="Valid authentication session required."
    )
  return session


def make_session_dependency(
    security_manager: SessionAndSecurityManager,
) -> Any:
  """Returns a typed FastAPI dependency bound to `security_manager`."""

  def _dep(request: Request) -> SessionRecord:
    session_id = get_request_session_id(request)
    session = security_manager.get_valid_session(session_id)
    if not session:
      raise HTTPException(
          status_code=401, detail="Valid authentication session required."
      )
    return session

  return _dep

