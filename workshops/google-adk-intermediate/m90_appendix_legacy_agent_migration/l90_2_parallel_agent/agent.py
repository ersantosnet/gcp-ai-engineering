# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Appendix l90_2: Legacy ParallelAgent + SequentialAgent fan-out (deprecated; migrate to Workflow)."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

revenue_branch = LlmAgent(
    name="thelook_revenue_branch",
    model=MODEL_ID,
    description="Summarizes TheLook top revenue category.",
    instruction="ROLE:REVENUE_BRANCH Report the top TheLook revenue category in one sentence.",
    output_key="revenue_summary",
)

returns_branch = LlmAgent(
    name="thelook_returns_branch",
    model=MODEL_ID,
    description="Summarizes TheLook top return-rate category.",
    instruction="ROLE:RETURNS_BRANCH Report the highest return-rate TheLook category in one sentence.",
    output_key="returns_summary",
)

parallel_fanout = ParallelAgent(
    name="legacy_thelook_parallel_fanout",
    description="Deprecated ADK 1.x ParallelAgent fan-out for migration reference.",
    sub_agents=[revenue_branch, returns_branch],
)

merger_agent = LlmAgent(
    name="thelook_merger_agent",
    model=MODEL_ID,
    description="Merges parallel revenue and return summaries into an executive brief.",
    instruction=(
        "ROLE:MERGER Synthesize revenue ({revenue_summary}) and returns ({returns_summary}) "
        "into a concise two-sentence executive brief."
    ),
)

root_agent = SequentialAgent(
    name="legacy_thelook_parallel_pipeline",
    description="Deprecated ADK 1.x SequentialAgent wrapping ParallelAgent + merger.",
    sub_agents=[parallel_fanout, merger_agent],
)
