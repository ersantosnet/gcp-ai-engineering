# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Google Cloud Lakehouse Architecture Studio — FastAPI app bound strictly to 127.0.0.1:8092.

Security & Operational Guarantees:
- Loopback-only binding on `127.0.0.1:8092` (override via `LAKEHOUSE_STUDIO_PORT`).
- Strict HTTP security headers on every response (`Content-Security-Policy` without
  `unsafe-inline`/`unsafe-eval`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Permissions-Policy`).
- Strict HTTP method allowlist (`GET`, `POST`, `HEAD`), bounded request body size (`64 KiB`),
  encoded path-traversal rejection, and bounded LRU sliding-window per-IP rate limiting.
- Shared Pydantic v2 `extra="forbid"` schemas from `lakehouse_lab.schemas` (zero duplication).
- Sanitized error responses preventing leakage of stack traces, tokens, or live project IDs.
- TODO(security): Local loopback workshop console exposes stateless read-only JSON endpoints
  with no cookies or user sessions; any multi-user production deployment MUST front this app
  with Identity-Aware Proxy (IAP) or OAuth 2.0 plus synchronizer CSRF tokens.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypeVar

WORKSHOP_DIR: Path = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from fastapi import FastAPI, HTTPException, Request, Response  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from lakehouse_lab.config import DEFAULT_STUDIO_PORT  # noqa: E402
from lakehouse_lab.sanitizer import sanitize_dict, sanitize_text  # noqa: E402
from lakehouse_lab.schemas import (  # noqa: E402
    AiSafetyOpsRequest,
    AiSafetyOpsResponse,
    FederationPlannerRequest,
    FederationPlannerResponse,
    GovernanceInspectorRequest,
    GovernanceInspectorResponse,
    HealthResponse,
    MedallionArchitectRequest,
    MedallionArchitectResponse,
    StorageBenchRequest,
    StorageBenchResponse,
)
from pydantic import BaseModel, ValidationError  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402

if __package__:
    from . import __version__ as STUDIO_VERSION
    from .data_provider import (
        StudioDataProvider,
        _unquote_to_fixpoint,
        harden_gcs_uri,
        harden_table_fqn,
    )
else:
    from data_provider import (  # type: ignore[import-not-found,no-redef]
        StudioDataProvider,
        _unquote_to_fixpoint,
        harden_gcs_uri,
        harden_table_fqn,
    )

    STUDIO_VERSION = "1.0.0"

LOGGER = logging.getLogger(__name__)
_ModelT = TypeVar("_ModelT", bound=BaseModel)

STATIC_DIR: Path = Path(__file__).resolve().parent / "static"
STUDIO_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = DEFAULT_STUDIO_PORT
ALLOWED_HTTP_METHODS: frozenset[str] = frozenset({"GET", "POST", "HEAD"})
MAX_REQUEST_BODY_BYTES: int = 65_536

CSP_POLICY: str = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)
PERMISSIONS_POLICY: str = "camera=(), microphone=(), geolocation=()"

DEFAULT_RATE_LIMIT_WINDOW_SEC: float = 60.0
DEFAULT_RATE_LIMIT_MAX_REQUESTS: int = 600
DEFAULT_RATE_LIMIT_MAX_CLIENTS: int = 256


def _resolve_studio_port() -> int:
    """Resolve validated loopback port from `LAKEHOUSE_STUDIO_PORT` (`1024..65535`)."""
    raw = os.environ.get("LAKEHOUSE_STUDIO_PORT", "").strip()
    if raw and len(raw) <= 6 and raw.isascii() and raw.isdigit():
        parsed = int(raw)
        if 1024 <= parsed <= 65535:
            return parsed
    return DEFAULT_PORT


def _resolve_bounded_int_env(
    name: str,
    *,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    raw = os.environ.get(name, "").strip()
    if raw and len(raw) <= 8 and raw.isascii() and raw.isdigit():
        val = int(raw)
        if minimum <= val <= maximum:
            return val
    return default


def _resolve_bounded_float_env(
    name: str,
    *,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw or len(raw) > 12:
        return default
    try:
        val = float(raw)
    except ValueError:
        return default
    if minimum <= val <= maximum:
        return val
    return default


STUDIO_PORT: int = _resolve_studio_port()


class BoundedSlidingWindowLimiter:
    """Thread-safe bounded LRU sliding-window per-client rate limiter."""

    def __init__(
        self,
        *,
        max_requests: int = DEFAULT_RATE_LIMIT_MAX_REQUESTS,
        window_sec: float = DEFAULT_RATE_LIMIT_WINDOW_SEC,
        max_clients: int = DEFAULT_RATE_LIMIT_MAX_CLIENTS,
    ) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be >= 1.")
        if window_sec <= 0.0:
            raise ValueError("window_sec must be strictly positive.")
        if max_clients < 1:
            raise ValueError("max_clients must be >= 1.")
        self.max_requests = int(max_requests)
        self.window_sec = float(window_sec)
        self.max_clients = int(max_clients)
        self._lock = threading.Lock()
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def allow(self, client_key: str, *, now: float | None = None) -> tuple[bool, int]:
        """Record a request if under limit; return `(allowed, retry_after_seconds)`."""
        ts = time.monotonic() if now is None else float(now)
        cutoff = ts - self.window_sec
        with self._lock:
            bucket = self._buckets.get(client_key)
            if bucket is None:
                if len(self._buckets) >= self.max_clients:
                    # Drop idle expired buckets first, then evict least-recently-seen client.
                    stale = [
                        key
                        for key, dq in self._buckets.items()
                        if not dq or dq[-1] < cutoff
                    ]
                    for key in stale:
                        self._buckets.pop(key, None)
                    while len(self._buckets) >= self.max_clients:
                        self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[client_key] = bucket
            else:
                self._buckets.move_to_end(client_key)

            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                wait = max(1, int(self.window_sec - (ts - bucket[0])) + 1)
                return False, wait

            bucket.append(ts)
            return True, 0

    @property
    def tracked_clients(self) -> int:
        with self._lock:
            return len(self._buckets)


def _apply_security_headers(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = CSP_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Permissions-Policy"] = PERMISSIONS_POLICY
    return response


class _ValidationRejectedError(Exception):
    """Internal marker carrying pre-sanitized HTTP 422 validation error entries."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        super().__init__("Request validation failed.")
        self.errors = errors


def _has_unsafe_raw_path(raw_path: str) -> bool:
    """Detect raw, nested-encoded, overlong UTF-8, or Unicode homoglyph URL path traversal."""
    try:
        candidates = _unquote_to_fixpoint(raw_path, field_name="path")
    except ValueError:
        return True
    return any("\\" in cand or ".." in cand for cand in candidates)


def _sanitize_error_detail(message: str, *, project_id: str | None) -> str:
    return sanitize_text(str(message), project_id=project_id, mode="mask")[:300]


def _format_validation_errors(
    errors: Sequence[Mapping[str, Any]],
    *,
    project_id: str | None,
    prefix: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for err in errors:
        raw_loc = list(err.get("loc", ()))
        loc = [*prefix, *raw_loc] if prefix and (not raw_loc or raw_loc[0] != prefix[0]) else raw_loc
        formatted.append(
            {
                "loc": loc,
                "msg": _sanitize_error_detail(
                    str(err.get("msg", "Invalid input")),
                    project_id=project_id,
                ),
                "type": str(err.get("type", "value_error")),
            }
        )
    return formatted


def create_app(
    offline: bool | None = None,
    *,
    provider: StudioDataProvider | None = None,
    rate_limit_max_requests: int | None = None,
    rate_limit_window_sec: float | None = None,
    rate_limit_max_clients: int | None = None,
) -> FastAPI:
    """Build the Lakehouse Architecture Studio FastAPI application (`127.0.0.1:8092`)."""
    active_provider = (
        provider if provider is not None else StudioDataProvider(offline=offline)
    )
    active_port = _resolve_studio_port()
    eff_max_req = (
        rate_limit_max_requests
        if rate_limit_max_requests is not None
        else _resolve_bounded_int_env(
            "LAKEHOUSE_STUDIO_RATE_LIMIT_MAX",
            default=DEFAULT_RATE_LIMIT_MAX_REQUESTS,
            minimum=1,
            maximum=10_000,
        )
    )
    eff_window = (
        rate_limit_window_sec
        if rate_limit_window_sec is not None
        else _resolve_bounded_float_env(
            "LAKEHOUSE_STUDIO_RATE_LIMIT_WINDOW_SEC",
            default=DEFAULT_RATE_LIMIT_WINDOW_SEC,
            minimum=1.0,
            maximum=3600.0,
        )
    )
    eff_max_clients = (
        rate_limit_max_clients
        if rate_limit_max_clients is not None
        else _resolve_bounded_int_env(
            "LAKEHOUSE_STUDIO_RATE_LIMIT_MAX_CLIENTS",
            default=DEFAULT_RATE_LIMIT_MAX_CLIENTS,
            minimum=1,
            maximum=4096,
        )
    )
    limiter = BoundedSlidingWindowLimiter(
        max_requests=eff_max_req,
        window_sec=eff_window,
        max_clients=eff_max_clients,
    )

    studio_app = FastAPI(
        title="Google Cloud Lakehouse Architecture Studio",
        version=STUDIO_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    studio_app.state.provider = active_provider
    studio_app.state.host = STUDIO_HOST
    studio_app.state.port = active_port
    studio_app.state.rate_limiter = limiter

    def _safe_project_for_redaction() -> str | None:
        return None if active_provider.is_offline else active_provider.config.project_id

    @studio_app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        safe_errors = _format_validation_errors(
            exc.errors(),
            project_id=_safe_project_for_redaction(),
        )
        return _apply_security_headers(
            JSONResponse(status_code=422, content={"detail": safe_errors})
        )

    @studio_app.exception_handler(_ValidationRejectedError)
    async def context_validation_exception_handler(
        _request: Request,
        exc: _ValidationRejectedError,
    ) -> JSONResponse:
        return _apply_security_headers(
            JSONResponse(status_code=422, content={"detail": exc.errors})
        )

    async def _parse_validated_body(
        request: Request,
        model_cls: type[_ModelT],
        *,
        check_fqn: bool = False,
    ) -> _ModelT:
        proj = _safe_project_for_redaction()
        raw_bytes = await request.body()
        try:
            raw_body: Any = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise _ValidationRejectedError(
                [
                    {
                        "loc": ["body"],
                        "msg": "Invalid JSON request body.",
                        "type": "json_invalid",
                    }
                ]
            ) from exc

        allowed_buckets = active_provider.allowed_gcs_buckets
        if isinstance(raw_body, dict):
            raw_uri = raw_body.get("gcs_uri")
            if isinstance(raw_uri, str):
                try:
                    harden_gcs_uri(
                        raw_uri,
                        allowed_buckets=allowed_buckets,
                        project_id=proj,
                    )
                except ValueError as exc:
                    raise _ValidationRejectedError(
                        [
                            {
                                "loc": ["body", "gcs_uri"],
                                "msg": _sanitize_error_detail(str(exc), project_id=proj),
                                "type": "value_error",
                            }
                        ]
                    ) from exc
            if check_fqn:
                raw_fqn = raw_body.get("table_fqn")
                if isinstance(raw_fqn, str):
                    try:
                        harden_table_fqn(raw_fqn)
                    except ValueError as exc:
                        raise _ValidationRejectedError(
                            [
                                {
                                    "loc": ["body", "table_fqn"],
                                    "msg": _sanitize_error_detail(str(exc), project_id=proj),
                                    "type": "value_error",
                                }
                            ]
                        ) from exc

        try:
            return model_cls.model_validate(
                raw_body,
                context={"extra_allowed_buckets": allowed_buckets},
            )
        except ValidationError as exc:
            raise _ValidationRejectedError(
                _format_validation_errors(exc.errors(), project_id=proj, prefix=("body",))
            ) from exc

    @studio_app.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        proj = _safe_project_for_redaction()
        detail = (
            _sanitize_error_detail(exc.detail, project_id=proj)
            if isinstance(exc.detail, str)
            else sanitize_dict(exc.detail, project_id=proj, mode="mask")
        )
        return _apply_security_headers(
            JSONResponse(status_code=exc.status_code, content={"detail": detail})
        )

    @studio_app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        LOGGER.warning("Unhandled Studio request error: %s", type(exc).__name__)
        return _apply_security_headers(
            JSONResponse(
                status_code=500,
                content={"detail": "Internal Studio request error."},
            )
        )

    @studio_app.middleware("http")
    async def security_and_rate_limit_middleware(
        request: Request,
        call_next: Any,
    ) -> Response:
        if request.method.upper() not in ALLOWED_HTTP_METHODS:
            return _apply_security_headers(
                JSONResponse(status_code=405, content={"detail": "HTTP method not allowed."})
            )

        raw_path_bytes: bytes = request.scope.get("raw_path") or request.url.path.encode("utf-8")
        try:
            raw_path_str = raw_path_bytes.decode("latin-1")
        except UnicodeDecodeError:
            raw_path_str = request.url.path
        if _has_unsafe_raw_path(raw_path_str) or _has_unsafe_raw_path(request.url.path):
            return _apply_security_headers(
                JSONResponse(status_code=404, content={"detail": "Resource not found."})
            )

        client_key = request.client.host if request.client and request.client.host else "loopback"
        allowed, retry_after = limiter.allow(client_key)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded; retry after a short pause."},
            )
            resp.headers["Retry-After"] = str(retry_after)
            return _apply_security_headers(resp)

        if request.method.upper() == "POST":
            cl_header = request.headers.get("content-length", "").strip()
            if cl_header:
                if not (len(cl_header) <= 12 and cl_header.isascii() and cl_header.isdigit()):
                    return _apply_security_headers(
                        JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
                    )
                if int(cl_header) > MAX_REQUEST_BODY_BYTES:
                    return _apply_security_headers(
                        JSONResponse(
                            status_code=413,
                            content={"detail": f"Request body exceeds {MAX_REQUEST_BODY_BYTES} bytes."},
                        )
                    )
            buf = bytearray()
            async for chunk in request.stream():
                if len(buf) + len(chunk) > MAX_REQUEST_BODY_BYTES:
                    return _apply_security_headers(
                        JSONResponse(
                            status_code=413,
                            content={"detail": f"Request body exceeds {MAX_REQUEST_BODY_BYTES} bytes."},
                        )
                    )
                buf.extend(chunk)
            request._body = bytes(buf)

        response: Response = await call_next(request)
        return _apply_security_headers(response)

    @studio_app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @studio_app.get("/api/health", response_model=HealthResponse)
    def api_health() -> HealthResponse:
        return active_provider.get_health_payload(port=active_port)

    @studio_app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return active_provider.get_health_payload(port=active_port)

    @studio_app.get("/api/config")
    def api_config() -> dict[str, Any]:
        return active_provider.get_config_payload(port=active_port)

    @studio_app.post(
        "/api/tab1/medallion-architect",
        response_model=MedallionArchitectResponse,
    )
    def api_tab1_medallion_architect(
        body: MedallionArchitectRequest,
    ) -> MedallionArchitectResponse:
        try:
            return active_provider.run_tab1_medallion_architect(body)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=_sanitize_error_detail(str(exc), project_id=_safe_project_for_redaction()),
            ) from exc
        except Exception as exc:
            LOGGER.warning("Tab 1 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Live BigQuery TABLE_STORAGE lookup unavailable; verify credentials "
                    "or set LAKEHOUSE_STUDIO_OFFLINE=1 for OFFLINE PREVIEW."
                ),
            ) from exc

    @studio_app.post(
        "/api/tab2/storage-benchmarker",
        response_model=StorageBenchResponse,
    )
    async def api_tab2_storage_benchmarker(
        request: Request,
    ) -> StorageBenchResponse:
        body = await _parse_validated_body(request, StorageBenchRequest)
        try:
            return await run_in_threadpool(active_provider.run_tab2_storage_benchmarker, body)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=_sanitize_error_detail(str(exc), project_id=_safe_project_for_redaction()),
            ) from exc
        except Exception as exc:
            LOGGER.warning("Tab 2 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Live Lakehouse storage probe unavailable; verify ADC and API enablement "
                    "or set LAKEHOUSE_STUDIO_OFFLINE=1 for OFFLINE PREVIEW."
                ),
            ) from exc

    @studio_app.post(
        "/api/tab3/federation-planner",
        response_model=FederationPlannerResponse,
    )
    def api_tab3_federation_planner(
        body: FederationPlannerRequest,
    ) -> FederationPlannerResponse:
        try:
            return active_provider.run_tab3_federation_planner(body)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=_sanitize_error_detail(str(exc), project_id=_safe_project_for_redaction()),
            ) from exc
        except Exception as exc:
            LOGGER.warning("Tab 3 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Borderless federation planner encountered a temporary error.",
            ) from exc

    @studio_app.post(
        "/api/tab4/governance-inspector",
        response_model=GovernanceInspectorResponse,
    )
    async def api_tab4_governance_inspector(
        request: Request,
    ) -> GovernanceInspectorResponse:
        body = await _parse_validated_body(request, GovernanceInspectorRequest, check_fqn=True)
        try:
            return await run_in_threadpool(active_provider.run_tab4_governance_inspector, body)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=_sanitize_error_detail(str(exc), project_id=_safe_project_for_redaction()),
            ) from exc
        except Exception as exc:
            LOGGER.warning("Tab 4 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Live Knowledge Catalog or Cloud DLP lookup unavailable; verify IAM "
                    "or set LAKEHOUSE_STUDIO_OFFLINE=1 for OFFLINE PREVIEW."
                ),
            ) from exc

    @studio_app.post(
        "/api/tab5/ai-safety-ops",
        response_model=AiSafetyOpsResponse,
    )
    async def api_tab5_ai_safety_ops(
        request: Request,
    ) -> AiSafetyOpsResponse:
        body = await _parse_validated_body(request, AiSafetyOpsRequest)
        try:
            return await run_in_threadpool(active_provider.run_tab5_ai_safety_ops, body)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=_sanitize_error_detail(str(exc), project_id=_safe_project_for_redaction()),
            ) from exc
        except Exception as exc:
            LOGGER.warning("Tab 5 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Live Cloud DLP v2 or Regional Model Armor screening unavailable; verify APIs "
                    "or set LAKEHOUSE_STUDIO_OFFLINE=1 for OFFLINE PREVIEW."
                ),
            ) from exc

    if STATIC_DIR.is_dir():
        studio_app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return studio_app


app: FastAPI = create_app()


def main() -> None:
    """Launch Google Cloud Lakehouse Architecture Studio strictly on loopback 127.0.0.1."""
    import uvicorn

    port = _resolve_studio_port()
    runtime_app = create_app()
    provider: StudioDataProvider = runtime_app.state.provider
    print(
        f"Lakehouse Architecture Studio [{provider.mode}] listening on "
        f"http://localhost:{port} (bound strictly to {STUDIO_HOST}:{port})",
        flush=True,
    )
    uvicorn.run(runtime_app, host=STUDIO_HOST, port=port, log_level="info")


if __name__ == "__main__":
    main()


__all__ = [
    "ALLOWED_HTTP_METHODS",
    "BoundedSlidingWindowLimiter",
    "CSP_POLICY",
    "DEFAULT_PORT",
    "DEFAULT_RATE_LIMIT_MAX_CLIENTS",
    "DEFAULT_RATE_LIMIT_MAX_REQUESTS",
    "DEFAULT_RATE_LIMIT_WINDOW_SEC",
    "MAX_REQUEST_BODY_BYTES",
    "PERMISSIONS_POLICY",
    "STATIC_DIR",
    "STUDIO_HOST",
    "STUDIO_PORT",
    "app",
    "create_app",
    "main",
]
