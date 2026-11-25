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
"""Telemetry defaults ensuring trace span content capture is disabled by default."""

from __future__ import annotations

import os

ADK_215_OTEL_SPAN_NAMES: tuple[str, ...] = (
    "invocation",
    "invoke_agent",
    "generate_content",
    "execute_tool",
    "invoke_node",
)


def ensure_safe_telemetry_defaults() -> dict[str, str]:
    """Set safe default span-capture and warning-free Vertex AI environment flags."""
    os.environ.setdefault("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
    if (
        "GOOGLE_GENAI_USE_VERTEXAI" in os.environ
        and "GOOGLE_GENAI_USE_ENTERPRISE" not in os.environ
    ):
        os.environ["GOOGLE_GENAI_USE_ENTERPRISE"] = os.environ["GOOGLE_GENAI_USE_VERTEXAI"]
    return {
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": os.environ["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"],
        "OTEL_TO_CLOUD": os.environ.get("OTEL_TO_CLOUD", "false"),
    }
