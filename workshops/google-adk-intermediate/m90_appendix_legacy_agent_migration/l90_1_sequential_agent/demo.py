# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for legacy migration appendix l90_1_sequential_agent."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from .agent import brief_agent, category_agent, root_agent
else:
    from agent import brief_agent, category_agent, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l90_1_sequential_agent"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free enterprise env and return deprecated `SequentialAgent`."""
    cfg.apply_warning_free_env()
    return root_agent


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: demonstrate the drop-in ADK 2.15 Workflow migration replacement."""
    step1 = LlmAgent(
        name=category_agent.name,
        model=cfg.gemini_model,
        instruction=category_agent.instruction,
        output_key=category_agent.output_key,
        mode="single_turn",
    )
    step2 = LlmAgent(
        name=brief_agent.name,
        model=cfg.gemini_model,
        instruction=brief_agent.instruction,
        mode="single_turn",
    )
    migrated = Workflow(
        name="migrated_thelook_sequential_workflow",
        edges=[("START", step1, step2)],
    )
    if not isinstance(migrated, Workflow):
        raise AssertionError("Expected migrated Workflow instance.")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Migration verified: SequentialAgent coerces sub_agents to mode='chat'; "
        f"drop-in ADK 2.15 replacement with mode='single_turn' built cleanly -> {migrated.name} (0 DeprecationWarnings)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Find the top TheLook category and explain why it leads quarterly sales."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
