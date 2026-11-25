# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Appendix l90_1: Legacy SequentialAgent pipeline (intentionally deprecated; migrate to Workflow)."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent, SequentialAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

category_agent = LlmAgent(
    name="thelook_category_finder",
    model=MODEL_ID,
    description="Identifies the top TheLook e-commerce product category.",
    instruction=(
        "ROLE:CATEGORY_FINDER Identify the top TheLook revenue category and return ONLY "
        "the category name."
    ),
    output_key="top_category",
)

brief_agent = LlmAgent(
    name="thelook_category_brief",
    model=MODEL_ID,
    description="Summarizes quarterly sales drivers for the selected TheLook category.",
    instruction=(
        "ROLE:CATEGORY_BRIEF Summarize why {top_category} leads TheLook quarterly sales "
        "in two concise sentences."
    ),
)

root_agent = SequentialAgent(
    name="legacy_thelook_sequential_pipeline",
    description="Deprecated ADK 1.x SequentialAgent example for migration reference.",
    sub_agents=[category_agent, brief_agent],
)
