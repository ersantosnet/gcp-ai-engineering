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
"""Session and artifact service URI resolution for local and cloud runtimes."""

from __future__ import annotations

import os


def resolve_session_service_uri() -> str | None:
    """Return configured ADK session service URI (`memory://`, `agentengine://`, or DB URL)."""
    if os.environ.get("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
        return "memory://"
    raw = os.environ.get("SESSION_SERVICE_URI", "").strip()
    return raw or "memory://"


def resolve_artifact_service_uri() -> str | None:
    """Return configured ADK artifact service URI (`gs://<bucket>` or `memory://`)."""
    if os.environ.get("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
        return "memory://"
    raw = os.environ.get("ARTIFACT_SERVICE_URI", "").strip()
    if raw:
        return raw
    bucket = os.environ.get("ADK_ARTIFACTS_BUCKET", "").strip()
    if bucket and not bucket.startswith("my-project-id"):
        cleaned = bucket.removeprefix("gs://").strip("/")
        return f"gs://{cleaned}"
    return "memory://"


SESSION_SERVICE_URI: str | None = resolve_session_service_uri()
ARTIFACT_SERVICE_URI: str | None = resolve_artifact_service_uri()
