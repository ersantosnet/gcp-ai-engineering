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
"""Lesson l03_5: Standard, Flex (global-only), and Priority PayGo HTTP headers on generate_content."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"

TIER_HEADERS: dict[str, dict[str, str]] = {
    "standard": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
    },
    "flex": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
        "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
        "X-Server-Timeout": "600",
    },
    "priority": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
        "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
    },
}


def inject_consumption_tier_headers(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    """Attach Vertex AI PayGo HTTP headers for generate_content based on `state['paygo_tier']`."""
    tier = str(callback_context.state.get("paygo_tier", "standard")).strip().lower()
    tier_headers = dict(TIER_HEADERS.get(tier, TIER_HEADERS["standard"]))
    if llm_request.config is None:
        llm_request.config = types.GenerateContentConfig()
    existing_opts = getattr(llm_request.config, "http_options", None)
    merged = dict(getattr(existing_opts, "headers", None) or {})
    merged.update(tier_headers)
    llm_request.config.http_options = types.HttpOptions(headers=merged)
    callback_context.state["applied_headers"] = dict(merged)
    return None


root_agent = LlmAgent(
    name="thelook_consumption_tier_analyst",
    model=MODEL_ID,
    description="Routes TheLook workloads across Standard, Flex, and Priority PayGo tiers.",
    instruction=(
        "Answer the TheLook analyst request concisely in 1-2 sentences, noting the active "
        "PayGo tier (Standard, Flex, or Priority) and trafficType audit posture."
    ),
    before_model_callback=inject_consumption_tier_headers,
)
