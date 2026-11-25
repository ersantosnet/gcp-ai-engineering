# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_3: Model callbacks with client-side response cache, prompt cap, and usage telemetry."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_PROMPT_CHARS = 2000
LOCAL_RESPONSE_CACHE: dict[str, str] = {
    "thelook sla": (
        "TheLook Analytics SLA: maximum_bytes_billed <= 100 MB per query and zero raw PII."
    ),
    "health check": (
        "TheLook analyst model callback layer is healthy (local cache hit, 0 tokens billed)."
    ),
}


def _latest_user_text(llm_request: LlmRequest) -> str:
    """Extract the most recent user text message from `llm_request.contents`."""
    for content in reversed(llm_request.contents or []):
        if content.role != "user":
            continue
        chunks = [str(p.text) for p in (content.parts or []) if getattr(p, "text", None)]
        if chunks:
            return " ".join(chunks).strip()
    return ""


def cache_and_guard_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    """Block oversized prompts and serve exact local cache hits before calling Gemini."""
    prompt_text = _latest_user_text(llm_request)
    if len(prompt_text) > MAX_PROMPT_CHARS:
        callback_context.state["prompt_blocked"] = True
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text=(
                            f"Prompt blocked locally: {len(prompt_text)} chars exceeds "
                            f"MAX_PROMPT_CHARS ({MAX_PROMPT_CHARS})."
                        )
                    )
                ],
            )
        )
    normalized = prompt_text.lower()
    if normalized in LOCAL_RESPONSE_CACHE:
        callback_context.state["local_cache_hits"] = (
            int(callback_context.state.get("local_cache_hits", 0)) + 1
        )
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=LOCAL_RESPONSE_CACHE[normalized])],
            )
        )
    callback_context.state["local_cache_misses"] = (
        int(callback_context.state.get("local_cache_misses", 0)) + 1
    )
    return None


def record_usage_after_model(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    """Record real token counts from `llm_response.usage_metadata` into session state."""
    usage: Any = getattr(llm_response, "usage_metadata", None)
    callback_context.state["last_token_metrics"] = {
        "prompt_token_count": int(getattr(usage, "prompt_token_count", 0) or 0),
        "candidates_token_count": int(getattr(usage, "candidates_token_count", 0) or 0),
        "cached_content_token_count": int(getattr(usage, "cached_content_token_count", 0) or 0),
    }
    return None


root_agent = LlmAgent(
    name="thelook_model_callback_agent",
    model=MODEL_ID,
    description="TheLook analyst with local response cache, prompt cap, and token telemetry.",
    instruction=(
        "ROLE:MODEL_CB_ANALYST Answer TheLook e-commerce KPI questions concisely in two sentences."
    ),
    before_model_callback=cache_and_guard_before_model,
    after_model_callback=record_usage_after_model,
)
