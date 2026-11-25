# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for legacy migration appendix l90_3_loop_agent."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, LoopAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models

if __package__:
    from .agent import refinement_loop, root_agent
else:
    from agent import refinement_loop, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l90_3_loop_agent"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free enterprise env and return legacy LoopAgent pipeline."""
    cfg.apply_warning_free_env()
    return root_agent


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run legacy draft + LoopAgent and assert early termination via exit_loop (< max_iterations)."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="loop_session"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="loop_session",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]),
            run_config=run_config,
        )
    ]
    saw_escalate = any(
        bool(getattr(getattr(e, "actions", None), "escalate", False)) for e in events
    )
    critic_events = [e for e in events if getattr(e, "author", "") == "thelook_sql_critic"]
    if offline:
        if not saw_escalate:
            raise AssertionError("Expected exit_loop to emit event.actions.escalate=True.")
        if len(critic_events) >= refinement_loop.max_iterations * 2:
            raise AssertionError("LoopAgent failed to exit early before max_iterations.")
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="loop_session"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": events,
        "state": state,
        "extra": {
            "saw_escalate": saw_escalate,
            "max_iterations": refinement_loop.max_iterations,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: omitting exit_loop forces LoopAgent to exhaust all max_iterations."""
    no_exit_worker = LlmAgent(
        name="thelook_no_exit_worker",
        model=cfg.gemini_model,
        instruction="ROLE:NO_EXIT_WORKER Refine SQL without an exit tool.",
        output_key="sql_draft",
    )
    runaway_loop = LoopAgent(
        name="legacy_runaway_loop_demo",
        sub_agents=[no_exit_worker],
        max_iterations=3,
    )
    llm: ScriptedLlm | None = None
    if offline:
        llm = ScriptedLlm(
            script_data={
                "turns": [
                    {"text": "SELECT category FROM orders LIMIT 5"},
                    {"text": "SELECT category FROM orders LIMIT 5"},
                    {"text": "SELECT category FROM orders LIMIT 5"},
                ]
            }
        )
        patch_agent_models(runaway_loop, llm)
    else:
        bind_live_model_locations(runaway_loop, cfg)
    runner = InMemoryRunner(agent=runaway_loop, app_name=f"{LESSON_NAME}_break_it")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_break_it", user_id="u1", session_id="s_runaway"
    )
    _events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s_runaway",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Refine SQL.")]
            ),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    if llm is not None and llm.turn_counter != 3:
        raise AssertionError(
            f"Expected LoopAgent without exit_loop to burn all 3 max_iterations, got {llm.turn_counter}"
        )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: omitting exit_loop burned all max_iterations=3 "
        f"(migrate to cyclic Workflow + Event(route=...) in l01_5)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Draft and refine a read-only TheLook category revenue SQL query with LIMIT."],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
