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
"""BigQuery AI Showcase Studio — FastAPI application bound strictly to 127.0.0.1:8091.

Architecture & Security Guarantees:
- Loopback-only binding on `127.0.0.1:8091` (overridable via `BQ_AI_STUDIO_PORT`).
- Strict HTTP security headers on every response (`Content-Security-Policy`,
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Permissions-Policy`).
- Strict HTTP method allow-list (`GET`, `POST`, `HEAD`) and bounded sliding-window
  in-memory rate limiting.
- Live-first read-only parameterized BigQuery execution with visibly badged
  `OFFLINE PREVIEW` fallback when unauthenticated or explicitly toggled offline.
- TODO(security): Local loopback workshop studio serves stateless JSON APIs with no
  authentication cookies or user sessions; production multi-user deployments MUST
  front this service with Identity-Aware Proxy or OAuth 2.0 plus synchronizer CSRF tokens.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any, Literal

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from fastapi import FastAPI, HTTPException, Request, Response  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, field_validator  # noqa: E402

if __package__:
    from .data_provider import (
        _ACTIVE_ALLOWED_BUCKETS,
        StudioDataProvider,
        validate_allowed_gcs_uri,
    )
else:
    from data_provider import (  # type: ignore[import-not-found,no-redef]
        _ACTIVE_ALLOWED_BUCKETS,
        StudioDataProvider,
        validate_allowed_gcs_uri,
    )

LOGGER = logging.getLogger(__name__)

STATIC_DIR: Path = Path(__file__).resolve().parent / "static"
STUDIO_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8091
ALLOWED_HTTP_METHODS: frozenset[str] = frozenset({"GET", "POST", "HEAD"})
CSP_POLICY: str = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)
PERMISSIONS_POLICY: str = "camera=(), microphone=(), geolocation=()"

_RATE_LIMIT_WINDOW_SEC: float = 60.0
_RATE_LIMIT_MAX_REQUESTS: int = 600
_RATE_LIMIT_MAX_CLIENTS: int = 256


def _resolve_studio_port() -> int:
    raw = os.environ.get("BQ_AI_STUDIO_PORT", "").strip()
    if not raw:
        return DEFAULT_PORT
    if len(raw) <= 6 and raw.isdigit():
        parsed = int(raw)
        if 1024 <= parsed <= 65535:
            return parsed
    return DEFAULT_PORT


STUDIO_PORT: int = _resolve_studio_port()


class SqlPlaygroundRequest(BaseModel):
    """Pydantic v2 contract for `POST /api/tab1/sql-playground`."""

    model_config = ConfigDict(extra="forbid")

    operation: Literal["generate", "classify", "score", "agg", "translate", "pipe_finops"]
    prompt: str = Field(..., min_length=1, max_length=2000)
    target_language: str = Field(default="en", pattern=r"^[a-z]{2}(?:-[A-Z]{2})?$")
    limit: int = Field(default=5, ge=1, le=25)

    @field_validator("prompt")
    @classmethod
    def _validate_non_blank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Input text must not be blank.")
        return cleaned


class DocumentExplorerRequest(BaseModel):
    """Pydantic v2 contract for `POST /api/tab2/document-explorer`."""

    model_config = ConfigDict(extra="forbid")

    gcs_uri: str = Field(..., min_length=6, max_length=1024)
    parse_mode: Literal["layout-v1", "raw-docai"] = "raw-docai"
    chunk_size: int = Field(default=500, ge=1, le=2000)

    @field_validator("gcs_uri")
    @classmethod
    def _validate_gcs_uri(cls, value: str) -> str:
        return validate_allowed_gcs_uri(value)


class HybridRankRequest(BaseModel):
    """Pydantic v2 contract for `POST /api/tab3/hybrid-rank`."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=500)
    search_mode: Literal["VECTOR", "HYBRID", "AUTO"] = "HYBRID"
    top_k: int = Field(default=20, ge=1, le=50)
    rerank_top_n: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def _validate_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Search query must not be blank.")
        return cleaned


class FoundationMlRequest(BaseModel):
    """Pydantic v2 contract for `POST /api/tab4/foundation-ml`."""

    model_config = ConfigDict(extra="forbid")

    scenario: Literal["tabfm_vs_xgb", "timesfm3_multivariate", "causal_effect"]
    horizon: int = Field(default=7, ge=1, le=30)
    ensemble_size: int = Field(default=8, ge=1, le=32)


class SafetyAgentRequest(BaseModel):
    """Pydantic v2 contract for `POST /api/tab5/safety-agent`."""

    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(..., min_length=1, max_length=2000)
    tool_output: str = Field(default="", max_length=4000)
    include_graph_preview: bool = True

    @field_validator("prompt")
    @classmethod
    def _validate_input_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Screening input text must not be blank.")
        return cleaned


def _apply_security_headers(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = CSP_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Permissions-Policy"] = PERMISSIONS_POLICY
    return response


def create_app(
    *,
    force_offline: bool | None = None,
    provider: StudioDataProvider | None = None,
) -> FastAPI:
    """Create the BigQuery AI Showcase Studio FastAPI application."""
    active_provider = (
        provider if provider is not None else StudioDataProvider(force_offline=force_offline)
    )
    active_port = _resolve_studio_port()
    rate_buckets: dict[str, deque[float]] = {}

    studio_app = FastAPI(
        title="BigQuery AI Showcase Studio",
        version="2.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    studio_app.state.provider = active_provider
    studio_app.state.host = STUDIO_HOST
    studio_app.state.port = active_port

    @studio_app.middleware("http")
    async def security_and_guard_middleware(request: Request, call_next: Any) -> Response:
        if request.method.upper() not in ALLOWED_HTTP_METHODS:
            resp = JSONResponse(
                status_code=405,
                content={"detail": "HTTP method not allowed."},
            )
            return _apply_security_headers(resp)

        client_key = request.client.host if request.client else "loopback"
        now = time.monotonic()
        if client_key not in rate_buckets and len(rate_buckets) >= _RATE_LIMIT_MAX_CLIENTS:
            oldest_key = next(iter(rate_buckets))
            rate_buckets.pop(oldest_key, None)
        bucket = rate_buckets.setdefault(client_key, deque())
        cutoff = now - _RATE_LIMIT_WINDOW_SEC
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _RATE_LIMIT_MAX_REQUESTS:
            resp = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded; retry after a short pause."},
            )
            return _apply_security_headers(resp)
        bucket.append(now)

        token = _ACTIVE_ALLOWED_BUCKETS.set(active_provider.allowed_gcs_buckets)
        try:
            response: Response = await call_next(request)
        finally:
            _ACTIVE_ALLOWED_BUCKETS.reset(token)
        return _apply_security_headers(response)

    @studio_app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @studio_app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return active_provider.get_health_payload(host=STUDIO_HOST, port=active_port)

    @studio_app.get("/health")
    def health() -> dict[str, Any]:
        return active_provider.get_health_payload(host=STUDIO_HOST, port=active_port)

    @studio_app.get("/api/config")
    def api_config() -> dict[str, Any]:
        return active_provider.get_config_payload(port=active_port)

    @studio_app.post("/api/tab1/sql-playground")
    def api_tab1_sql_playground(body: SqlPlaygroundRequest) -> dict[str, Any]:
        try:
            return active_provider.run_tab1_sql_playground(
                operation=body.operation,
                prompt_text=body.prompt,
                target_language=body.target_language,
                limit=body.limit,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            LOGGER.warning("Tab 1 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live BigQuery SQL execution unavailable; verify credentials or use OFFLINE PREVIEW.",
            ) from exc

    @studio_app.post("/api/tab2/document-explorer")
    def api_tab2_document_explorer(body: DocumentExplorerRequest) -> dict[str, Any]:
        try:
            validated_uri = validate_allowed_gcs_uri(
                body.gcs_uri,
                active_provider.allowed_gcs_buckets,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        try:
            return active_provider.run_tab2_document_explorer(
                gcs_uri=validated_uri,
                parse_mode=body.parse_mode,
                chunk_size=body.chunk_size,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            LOGGER.warning("Tab 2 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live Document AI parsing unavailable; verify connection IAM or use OFFLINE PREVIEW.",
            ) from exc

    @studio_app.post("/api/tab3/hybrid-rank")
    def api_tab3_hybrid_rank(body: HybridRankRequest) -> dict[str, Any]:
        try:
            return active_provider.run_tab3_hybrid_rank(
                query=body.query,
                search_mode=body.search_mode,
                top_k=body.top_k,
                rerank_top_n=body.rerank_top_n,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            LOGGER.warning("Tab 3 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live hybrid search and ranking unavailable; verify dataset setup or use OFFLINE PREVIEW.",
            ) from exc

    @studio_app.post("/api/tab4/foundation-ml")
    def api_tab4_foundation_ml(body: FoundationMlRequest) -> dict[str, Any]:
        try:
            return active_provider.run_tab4_foundation_ml(
                scenario=body.scenario,
                horizon=body.horizon,
                ensemble_size=body.ensemble_size,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            LOGGER.warning("Tab 4 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live foundation ML execution unavailable; verify Preview allowlist or use OFFLINE PREVIEW.",
            ) from exc

    @studio_app.post("/api/tab5/safety-agent")
    def api_tab5_safety_agent(body: SafetyAgentRequest) -> dict[str, Any]:
        try:
            return active_provider.run_tab5_safety_agent(
                prompt_text=body.prompt,
                tool_output=body.tool_output,
                include_graph_preview=body.include_graph_preview,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            LOGGER.warning("Tab 5 execution error: %s", type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live DLP and Regional Model Armor screening unavailable; verify APIs or use OFFLINE PREVIEW.",
            ) from exc

    if STATIC_DIR.is_dir():
        studio_app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return studio_app


app: FastAPI = create_app()


def main() -> None:
    """Launch BigQuery AI Showcase Studio strictly on loopback 127.0.0.1."""
    import uvicorn

    port = _resolve_studio_port()
    runtime_app = create_app()
    provider: StudioDataProvider = runtime_app.state.provider
    print(
        f"BigQuery AI Showcase Studio [{provider.badge}] listening on "
        f"http://localhost:{port} (bound strictly to {STUDIO_HOST}:{port})"
    )
    uvicorn.run(runtime_app, host=STUDIO_HOST, port=port, log_level="info")


if __name__ == "__main__":
    main()
