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
"""FastAPI backend for the 5-tab Knowledge Catalog & Conversational AI Showcase Studio."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS
from kc_ai_lab.config import (
    CANONICAL_MODELS,
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
)
from pydantic import BaseModel, Field, field_validator
from studio.data_provider import StudioDataProvider, validate_allowlisted_gcs_uri

STUDIO_HOST: str = "127.0.0.1"
STUDIO_PORT: int = DEFAULT_STUDIO_PORT
STATIC_DIR: Path = Path(__file__).resolve().parent / "static"

CSP_HEADER: str = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)


class Tab1SearchRequest(BaseModel):
    """Payload for Tab 1 Catalog Search & `lookup_context` inspector."""

    query: str = Field(default="retail margin", min_length=1, max_length=240)
    output_format: Literal["yaml", "xml", "json"] = "yaml"
    context_budget: int = Field(default=2400, ge=200, le=16000)


class Tab2OkfRequest(BaseModel):
    """Payload for Tab 2 OKF v0.2 Context Set workbench with allowlisted GCS URI guard."""

    context_budget: int = Field(default=2400, ge=200, le=16000)
    source_uri: str = Field(
        default="gs://kc-ai-workshop-signals/okf_context_set/agents.md",
        min_length=6,
        max_length=512,
        examples=["gs://kc-ai-workshop-signals/okf_context_set/agents.md"],
    )

    @field_validator("source_uri")
    @classmethod
    def _validate_uri_syntax(cls, value: str) -> str:
        from kc_ai_lab.config import load_config

        return validate_allowlisted_gcs_uri(value, load_config())


class Tab5ChatRequest(BaseModel):
    """Payload for Tab 5 Governed Data Agent & 3-Layer Safety Gate chat."""

    prompt: str = Field(
        default="What is our Net Realized Margin by region?",
        min_length=1,
        max_length=1000,
    )
    target_table: str = Field(
        default="kc_ai_workshop.retail_fct_orders_certified",
        min_length=3,
        max_length=200,
    )
    sql_candidate: str = Field(default="", max_length=4000)


def create_app(*, force_offline: bool = False) -> FastAPI:
    """Create the hardened FastAPI Showcase Studio application."""
    provider = StudioDataProvider(force_offline=force_offline)
    app = FastAPI(
        title="Knowledge Catalog & Conversational AI Showcase Studio",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url=None,
    )

    @app.middleware("http")
    async def _apply_security_headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP_HEADER
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    def _health_payload() -> dict[str, Any]:
        return {
            "status": "ok",
            "host": STUDIO_HOST,
            "port": STUDIO_PORT,
            "badge": provider.badge,
        }

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return _health_payload()

    @app.get("/health")
    def root_health() -> dict[str, Any]:
        return _health_payload()

    @app.get("/api/config")
    def api_config() -> dict[str, Any]:
        return {
            "badge": provider.badge,
            "studio_host": STUDIO_HOST,
            "studio_port": STUDIO_PORT,
            "project_masked": provider.cfg.masked_project_id or "<unset>",
            "bq_dataset": provider.cfg.bq_dataset,
            "max_bytes_billed_floor": MIN_BYTES_BILLED,
            "models": list(CANONICAL_MODELS),
            "mcp_endpoints": list(HOSTED_MCP_ENDPOINTS.keys()),
        }

    @app.post("/api/tab1/search")
    def tab1_search(payload: Tab1SearchRequest) -> dict[str, Any]:
        return provider.search_and_context(
            query=payload.query,
            output_format=payload.output_format,
            context_budget=payload.context_budget,
        )

    @app.post("/api/tab2/okf")
    def tab2_okf(payload: Tab2OkfRequest) -> dict[str, Any]:
        try:
            clean_uri = validate_allowlisted_gcs_uri(payload.source_uri, provider.cfg)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return provider.inspect_okf(context_budget=payload.context_budget, source_uri=clean_uri)

    @app.get("/api/tab3/health-lineage")
    def tab3_health_lineage() -> dict[str, Any]:
        return provider.health_and_lineage()

    @app.get("/api/tab4/ablation-finops")
    def tab4_ablation_finops() -> dict[str, Any]:
        return provider.ablation_and_finops()

    @app.post("/api/tab5/chat")
    def tab5_chat(payload: Tab5ChatRequest) -> dict[str, Any]:
        return provider.run_guarded_chat(
            prompt=payload.prompt,
            target_table=payload.target_table,
            sql_candidate=payload.sql_candidate,
        )

    return app


app = create_app()


def main() -> None:
    """Run Showcase Studio strictly on loopback 127.0.0.1 (honoring `KC_AI_STUDIO_PORT`)."""
    import uvicorn

    port = int(os.environ.get("KC_AI_STUDIO_PORT", str(STUDIO_PORT)))
    print(f"Showcase Studio running at http://localhost:{port} (bound to {STUDIO_HOST}:{port})")
    uvicorn.run(create_app(), host=STUDIO_HOST, port=port)


if __name__ == "__main__":
    main()
