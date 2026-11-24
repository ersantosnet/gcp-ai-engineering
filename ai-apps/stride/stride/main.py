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
"""Dynamic FastAPI application factory (`create_app`) and `127.0.0.1:8086` local server entrypoint."""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from stride.api import auth as auth_api
from stride.api.goals import (
    _SAFE_BYTES_ENCODER,
    FiniteSafeAPIRoute,
    _sanitize_nonfinite_json_data,
)
from stride.clock import Clock
from stride.config import CONFIG, AppConfig
from stride.security import (
    HardenedBFFMiddleware,
    SessionAndSecurityManager,
    build_security_headers,
)
from stride.storage.base import StrideRepository
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository

APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = APP_ROOT / "static"
DYNAMIC_API_MODULES = ("today", "plan", "goals", "family", "me", "cron")
MINIMAL_BOOTSTRAP_HTML = (
    "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    "<title>Stride</title></head><body><main><h1>Stride</h1></main></body></html>"
)


def _build_default_repository(config: AppConfig) -> StrideRepository:
    if config.storage_backend == "firestore":
        return FirestoreRepository(
            collection_prefix=config.firestore_collection_prefix,
            project=config.google_cloud_project or None,
        )
    db_path = config.sqlite_db_path.strip()
    if db_path == ":memory:":
        return SQLiteRepository(":memory:")
    resolved = Path(db_path)
    if not resolved.is_absolute():
        resolved = (APP_ROOT / resolved).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return SQLiteRepository(str(resolved))


def _maybe_seed_development_data(
    config: AppConfig,
    repo: StrideRepository,
    clock: Clock,
) -> None:
    """Seeds 14-day sample household ONLY when `APP_ENV == 'development'` and storage has zero users."""
    if config.app_env != "development":
        return
    if repo.count_users() != 0:
        return
    if importlib.util.find_spec("stride.seed") is None:
        return
    seed_module = importlib.import_module("stride.seed")
    seed_fn = getattr(seed_module, "seed_development_data", None)
    if callable(seed_fn):
        seed_fn(repo, clock)


def create_app(
    config: AppConfig | None = None,
    repo: StrideRepository | None = None,
    clock: Clock | None = None,
    oidc_verifier: Callable[..., Any] | None = None,
    oauth_exchanger: Callable[..., Any] | None = None,
    push_sender: Callable[..., Any] | None = None,
    email_sender: Callable[..., Any] | None = None,
    *,
    id_token_verifier: Callable[..., Any] | None = None,
    static_dir: Path | None = None,
) -> FastAPI:
    """Constructs an isolated FastAPI BFF instance, discovering milestone routers & static assets."""
    active_config = config or AppConfig()
    active_clock = clock or Clock()
    active_repo = repo if repo is not None else _build_default_repository(active_config)
    active_static_dir = static_dir if static_dir is not None else DEFAULT_STATIC_DIR

    _maybe_seed_development_data(active_config, active_repo, active_clock)

    security = SessionAndSecurityManager(
        config=active_config,
        repo=active_repo,
        clock=active_clock,
        oauth_exchanger=oauth_exchanger,
        id_token_verifier=id_token_verifier,
        oidc_verifier=oidc_verifier,
    )

    fastapi_app = FastAPI(
        title="Stride — Personal & Family Time Budget, Consistency & Goal Measurement",
        version="0.1.0",
    )
    fastapi_app.router.route_class = FiniteSafeAPIRoute
    fastapi_app.state.config = active_config
    fastapi_app.state.repo = active_repo
    fastapi_app.state.clock = active_clock
    fastapi_app.state.security = security
    fastapi_app.state.oidc_verifier = oidc_verifier
    fastapi_app.state.oauth_exchanger = oauth_exchanger
    fastapi_app.state.id_token_verifier = id_token_verifier
    fastapi_app.state.push_sender = push_sender
    fastapi_app.state.email_sender = email_sender

    fastapi_app.add_middleware(HardenedBFFMiddleware, security_manager=security)

    @fastapi_app.exception_handler(RequestValidationError)
    async def _handle_request_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        is_api = request.url.path.startswith("/api/") or request.url.path == "/api"
        try:
            encoded_errors = jsonable_encoder(exc.errors(), custom_encoder=_SAFE_BYTES_ENCODER)
        except (RecursionError, UnicodeDecodeError):
            encoded_errors = [
                {
                    "type": str(err.get("type", "validation_error")),
                    "loc": [str(part) for part in list(err.get("loc", ()))[:64]],
                    "msg": str(err.get("msg", "Invalid request payload.")),
                }
                for err in exc.errors()
            ]
        safe_detail = _sanitize_nonfinite_json_data(encoded_errors)
        return JSONResponse(
            status_code=422,
            content={"detail": safe_detail},
            headers=build_security_headers(is_api=is_api),
        )

    @fastapi_app.get("/api/health")
    def api_health() -> dict[str, str]:
        return {
            "status": "ok",
            "app": "stride",
            "storage_backend": getattr(active_repo, "backend_name", active_config.storage_backend),
        }

    fastapi_app.include_router(auth_api.router)

    for module_short in DYNAMIC_API_MODULES:
        fq_module = f"stride.api.{module_short}"
        if importlib.util.find_spec(fq_module) is not None:
            loaded = importlib.import_module(fq_module)
            router = getattr(loaded, "router", None)
            if router is not None:
                fastapi_app.include_router(router)

    if active_static_dir.is_dir():
        fastapi_app.mount(
            "/static",
            StaticFiles(directory=str(active_static_dir)),
            name="static",
        )
        for sub_name in ("css", "js", "icons"):
            sub_dir = active_static_dir / sub_name
            if sub_dir.is_dir():
                fastapi_app.mount(
                    f"/{sub_name}",
                    StaticFiles(directory=str(sub_dir)),
                    name=f"static_{sub_name}",
                )

    @fastapi_app.get("/", include_in_schema=False)
    def serve_index() -> Response:
        index_file = active_static_dir / "index.html"
        if index_file.is_file():
            return FileResponse(index_file, media_type="text/html; charset=utf-8")
        return HTMLResponse(content=MINIMAL_BOOTSTRAP_HTML)

    @fastapi_app.get("/prototype.html", include_in_schema=False)
    def serve_prototype() -> FileResponse:
        proto_file = active_static_dir / "prototype.html"
        if not proto_file.is_file():
            raise HTTPException(status_code=404, detail="prototype.html not found.")
        return FileResponse(proto_file, media_type="text/html; charset=utf-8")

    @fastapi_app.get("/manifest.webmanifest", include_in_schema=False)
    def serve_manifest() -> FileResponse:
        manifest_file = active_static_dir / "manifest.webmanifest"
        if not manifest_file.is_file():
            raise HTTPException(status_code=404, detail="manifest.webmanifest not found.")
        return FileResponse(
            manifest_file,
            media_type="application/manifest+json",
        )

    @fastapi_app.get("/sw.js", include_in_schema=False)
    def serve_service_worker() -> FileResponse:
        sw_file = active_static_dir / "sw.js"
        if not sw_file.is_file():
            raise HTTPException(status_code=404, detail="sw.js not found.")
        return FileResponse(
            sw_file,
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/"},
        )

    return fastapi_app


app = create_app(CONFIG)


if __name__ == "__main__":
    print(f"\nStride running at: http://localhost:{CONFIG.web_port}\n")
    uvicorn.run(app, host=CONFIG.web_host, port=CONFIG.web_port)
