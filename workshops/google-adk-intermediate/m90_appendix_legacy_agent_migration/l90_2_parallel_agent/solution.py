# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l90_2_parallel_agent."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import JoinNode, Workflow
from google.genai import types
from pydantic import BaseModel

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models

if __package__:
    from . import agent as legacy_agent_mod
else:
    import agent as legacy_agent_mod


class BranchSummary(BaseModel):
    """Structured branch output schema for persistent JoinNode rehydration."""

    topic: str
    headline: str


def migrate_parallel_to_workflow(
    name: str, branches: tuple[Any, ...], merger: Any
) -> Workflow:
    """Convert legacy `ParallelAgent` branches + merger into `Workflow` tuple fan-out + `JoinNode`."""
    if len(branches) < 2:
        raise ValueError("Provide at least two parallel branch nodes.")
    join_node = JoinNode(name=f"{name}_join", description="Barrier joining parallel branch outputs.")
    return Workflow(name=name, edges=[("START", tuple(branches), join_node, merger)])


async def _verify_solution(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    _ = legacy_agent_mod.root_agent  # Exercise legacy module import for deprecation check

    b1 = LlmAgent(
        name="mig_rev_branch",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_REV Report top revenue category.",
        output_schema=BranchSummary,
        output_key="revenue_summary",
    )
    b2 = LlmAgent(
        name="mig_ret_branch",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_RET Report top return-rate category.",
        output_schema=BranchSummary,
        output_key="returns_summary",
    )
    merger = LlmAgent(
        name="mig_merger",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_MERGE Combine {revenue_summary} and {returns_summary}.",
    )
    wf = migrate_parallel_to_workflow("migrated_thelook_par", (b1, b2), merger)
    if offline:
        patch_agent_models(
            wf,
            ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:MIG_REV": [
                            {"json": {"topic": "revenue", "headline": "Outerwear & Coats $184,250"}}
                        ],
                        "ROLE:MIG_RET": [
                            {"json": {"topic": "returns", "headline": "Accessories 11.2% returns"}}
                        ],
                        "ROLE:MIG_MERGE": [
                            {
                                "text": "[offline] Migrated JoinNode brief: Outerwear & Coats ($184,250) and Accessories (11.2% returns)."
                            }
                        ],
                    }
                }
            ),
        )
    runner = InMemoryRunner(agent=wf, app_name="l90_2_solution")
    await runner.session_service.create_session(
        app_name="l90_2_solution", user_id="u1", session_id="s1"
    )
    events = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run migrated parallel workflow.")]
            ),
            run_config=RunConfig(max_llm_calls=8),
        )
    ]
    final_text = extract_final_text(events)
    assert "Outerwear & Coats" in final_text and "Accessories" in final_text
    print("[offline] l90_2 solution checks passed (ParallelAgent migrated to tuple fan-out + JoinNode).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l90_2 migration solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(_verify_solution(offline=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
