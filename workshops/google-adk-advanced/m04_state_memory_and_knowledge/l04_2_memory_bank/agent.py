# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_2: Cross-session TheLook institutional memory with preload_memory and load_memory."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools import load_memory, preload_memory

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"

root_agent = LlmAgent(
    name="thelook_memory_analyst",
    model=MODEL_ID,
    description="TheLook merchandising analyst recalling cross-session margin decisions via Vertex AI Memory Bank.",
    instruction=(
        "ROLE:THELOOK_MEMORY_ANALYST Remember historical TheLook quarterly merchandising decisions across "
        "separate sessions. Use preloaded memories automatically and call load_memory when an analyst asks "
        "for specific past margin floors or shipping thresholds."
    ),
    tools=[preload_memory, load_memory],
)
