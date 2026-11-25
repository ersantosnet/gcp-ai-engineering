# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Appendix l90_3: Legacy LoopAgent with built-in exit_loop tool (deprecated; migrate to Workflow)."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent
from google.adk.tools import exit_loop

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

draft_sql_agent = LlmAgent(
    name="thelook_sql_drafter",
    model=MODEL_ID,
    description="Drafts an initial BigQuery Standard SQL query for TheLook revenue.",
    instruction=(
        "ROLE:SQL_DRAFTER Draft a BigQuery SQL query summarizing TheLook category revenue."
    ),
    output_key="sql_draft",
)

critic_sql_agent = LlmAgent(
    name="thelook_sql_critic",
    model=MODEL_ID,
    description="Reviews sql_draft and calls exit_loop once read-only SELECT + LIMIT are present.",
    instruction=(
        "ROLE:SQL_CRITIC Review this SQL draft: {sql_draft}. "
        "If it is read-only SELECT and contains LIMIT, call exit_loop immediately; "
        "otherwise return an improved SQL query with LIMIT 5."
    ),
    tools=[exit_loop],
    output_key="sql_draft",
)

refinement_loop = LoopAgent(
    name="legacy_thelook_sql_loop",
    description="Deprecated ADK 1.x LoopAgent that terminates early via exit_loop.",
    sub_agents=[critic_sql_agent],
    max_iterations=4,
)

root_agent = SequentialAgent(
    name="legacy_thelook_loop_pipeline",
    description="Deprecated ADK 1.x SequentialAgent wrapping draft + LoopAgent.",
    sub_agents=[draft_sql_agent, refinement_loop],
)
