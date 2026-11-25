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
"""FastAPI ASGI wrapper for TheLook Analyst Stage 4 (Cloud Run, GKE, and local loopback)."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app

from .app_utils import services
from .app_utils.telemetry import ensure_safe_telemetry_defaults
from .app_utils.typing import Feedback

ensure_safe_telemetry_defaults()

AGENT_DIR = str(Path(__file__).resolve().parent.parent)
_std_logger = logging.getLogger("thelook_analyst.fast_api")
_cloud_logger: Any = None
_cloud_logger_checked = False


def _get_logger() -> Any:
    """Lazily initialize Cloud Logging in live GCP runtimes; use stdlib logging offline."""
    global _cloud_logger, _cloud_logger_checked
    if os.environ.get("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
        return _std_logger
    if _cloud_logger_checked:
        return _cloud_logger or _std_logger
    _cloud_logger_checked = True
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project_id or project_id.lower() in {"your-gcp-project-id", "my-project-id"}:
        return _std_logger
    try:
        from google.cloud import logging as google_cloud_logging

        _cloud_logger = google_cloud_logging.Client(project=project_id).logger("thelook_analyst")
    except Exception:  # noqa: BLE001
        _cloud_logger = None
    return _cloud_logger or _std_logger


allow_origins = [
    origin.strip()
    for origin in os.environ.get("ALLOW_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080").split(",")
    if origin.strip()
]
otel_enabled = os.environ.get("OTEL_TO_CLOUD", "false").strip().lower() in {"1", "true", "yes"}

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    web=False,
    artifact_service_uri=services.ARTIFACT_SERVICE_URI,
    session_service_uri=services.SESSION_SERVICE_URI,
    allow_origins=allow_origins,
    bind_host=None,
    otel_to_cloud=otel_enabled,
)
app.title = "TheLook Analyst Stage 4 API"
app.description = "Production ADK FastAPI service managed by agents-cli 1.15.0."
app.router.routes = [
    route for route in app.router.routes if getattr(route, "path", None) != "/health"
]


@app.get("/health")
def health() -> dict[str, str]:
    """Cloud Run and GKE compatible health endpoint (never uses Cloud Run's reserved path)."""
    return {
        "status": "ok",
        "service": "thelook-analyst",
        "agent": "app",
    }


@app.post("/feedback")
def collect_feedback(feedback: Feedback) -> dict[str, Any]:
    """Record structured user feedback for online evaluation triage."""
    payload = feedback.model_dump()
    logger = _get_logger()
    if hasattr(logger, "log_struct"):
        logger.log_struct(payload, severity="INFO")
    else:
        logger.info("feedback_recorded: %s", payload)
    return {
        "status": "recorded",
        "score": feedback.score,
        "invocation_id": feedback.invocation_id,
    }


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    print(f"TheLook Analyst API listening on http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)
