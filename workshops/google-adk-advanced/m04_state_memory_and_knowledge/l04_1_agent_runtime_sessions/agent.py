# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_1: Durable TheLook analyst session preferences backed by Agent Runtime Sessions."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"


def save_analyst_filter(key: str, value: str, tool_context: ToolContext) -> dict[str, str]:
    """Persist a user-scoped TheLook reporting filter in session state."""
    clean_key = key.strip().lower().replace(" ", "_")
    clean_val = value.strip()
    state_key = f"user:filter_{clean_key}"
    tool_context.state[state_key] = clean_val
    return {"saved_key": state_key, "value": clean_val, "status": "saved"}


def get_analyst_filters(tool_context: ToolContext) -> dict[str, Any]:
    """Read all persisted user-scoped TheLook reporting filters from session state."""
    filters = {
        k.removeprefix("user:filter_"): v
        for k, v in tool_context.state.to_dict().items()
        if isinstance(k, str) and k.startswith("user:filter_")
    }
    return {"filters": filters, "count": len(filters)}


root_agent = LlmAgent(
    name="thelook_session_analyst",
    model=MODEL_ID,
    description="TheLook analyst storing and rehydrating durable user-scoped filters via Agent Runtime Sessions.",
    instruction=(
        "ROLE:THELOOK_SESSION_ANALYST Help analysts save and retrieve TheLook e-commerce reporting filters. "
        "Call save_analyst_filter whenever the user specifies a region or category filter, and call "
        "get_analyst_filters when asked to list saved preferences."
    ),
    tools=[save_analyst_filter, get_analyst_filters],
)
