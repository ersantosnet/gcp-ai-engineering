# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for legacy migration appendix l90_2_parallel_agent."""

from __future__ import annotations

import inspect
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode, Workflow

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from .agent import merger_agent, parallel_fanout, returns_branch, revenue_branch, root_agent
else:
    from agent import merger_agent, parallel_fanout, returns_branch, revenue_branch, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l90_2_parallel_agent"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free enterprise env and return legacy parallel-then-merge pipeline."""
    cfg.apply_warning_free_env()
    return root_agent


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: show ParallelAgent run_live limitation and Workflow tuple + JoinNode fix."""
    src = inspect.getsource(parallel_fanout._run_live_impl)
    lacks_live = "NotImplementedError" in src
    rev_node = LlmAgent(
        name=revenue_branch.name,
        model=cfg.gemini_model,
        instruction=revenue_branch.instruction,
        output_key=revenue_branch.output_key,
        mode="single_turn",
    )
    ret_node = LlmAgent(
        name=returns_branch.name,
        model=cfg.gemini_model,
        instruction=returns_branch.instruction,
        output_key=returns_branch.output_key,
        mode="single_turn",
    )
    merge_node = LlmAgent(
        name=merger_agent.name,
        model=cfg.gemini_model,
        instruction=merger_agent.instruction,
        mode="single_turn",
    )
    migrated = Workflow(
        name="migrated_thelook_parallel_workflow",
        edges=[
            (
                "START",
                (rev_node, ret_node),
                JoinNode(name="join_thelook_branches"),
                merge_node,
            )
        ],
    )
    if not isinstance(migrated, Workflow) or not lacks_live:
        raise AssertionError("Expected ParallelAgent run_live NotImplementedError and Workflow migration.")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Migration verified: ParallelAgent._run_live_impl raises NotImplementedError; "
        f"ADK 2.15 tuple fan-out + JoinNode replacement built cleanly -> {migrated.name}."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Analyze TheLook revenue and return-rate categories in parallel and merge the brief."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
