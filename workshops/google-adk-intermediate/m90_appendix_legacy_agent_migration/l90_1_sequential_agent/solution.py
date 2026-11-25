# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l90_1_sequential_agent."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models

if __package__:
    from . import agent as legacy_agent_mod
else:
    import agent as legacy_agent_mod


def migrate_sequential_to_workflow(name: str, steps: list[Any]) -> Workflow:
    """Convert legacy `SequentialAgent` sub-agents into an ADK 2.15 `Workflow` chain."""
    if not steps:
        raise ValueError("steps must contain at least one node.")
    return Workflow(name=name, edges=[("START", *steps)])


async def _verify_solution(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    _ = legacy_agent_mod.root_agent  # Ensures legacy module import is exercised in appendix

    step1 = LlmAgent(
        name="mig_category_finder",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_FINDER Return top category.",
        output_key="top_category",
    )
    step2 = LlmAgent(
        name="mig_category_brief",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_BRIEF Summarize {top_category}.",
    )
    wf = migrate_sequential_to_workflow("migrated_thelook_seq", [step1, step2])
    assert isinstance(wf, Workflow)
    if offline:
        patch_agent_models(
            wf,
            ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:MIG_FINDER": [{"text": "Outerwear & Coats"}],
                        "ROLE:MIG_BRIEF": [
                            {"text": "[offline] Migrated Workflow brief for Outerwear & Coats."}
                        ],
                    }
                }
            ),
        )
    runner = InMemoryRunner(agent=wf, app_name="l90_1_solution")
    await runner.session_service.create_session(
        app_name="l90_1_solution", user_id="u1", session_id="s1"
    )
    events = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run migrated workflow.")]
            ),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name="l90_1_solution", user_id="u1", session_id="s1"
    )
    assert sess is not None and sess.state.get("top_category") == "Outerwear & Coats"
    assert "Outerwear & Coats" in extract_final_text(events)
    print("[offline] l90_1 solution checks passed (SequentialAgent migrated cleanly to Workflow).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l90_1 migration solution.")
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
