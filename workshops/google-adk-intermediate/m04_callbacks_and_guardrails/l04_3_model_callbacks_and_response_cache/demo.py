# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l04_3_model_callbacks_and_response_cache."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.events import extract_final_text

if __package__:
    from .agent import MAX_PROMPT_CHARS, root_agent
else:
    from agent import MAX_PROMPT_CHARS, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l04_3_model_callbacks_and_response_cache"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free env and return `root_agent`."""
    cfg.apply_warning_free_env()
    return root_agent


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: send an oversized prompt and confirm before_model_callback blocks it."""
    runner = InMemoryRunner(agent=root_agent, app_name=f"{LESSON_NAME}_break_it")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_break_it",
        user_id="tester_01",
        session_id="oversized_prompt",
    )
    oversized = "TheLook order detail " * ((MAX_PROMPT_CHARS // 20) + 15)
    msg = types.Content(role="user", parts=[types.Part.from_text(text=oversized)])
    events = [
        ev
        async for ev in runner.run_async(
            user_id="tester_01",
            session_id="oversized_prompt",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=1),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name=f"{LESSON_NAME}_break_it",
        user_id="tester_01",
        session_id="oversized_prompt",
    )
    state = dict(getattr(sess, "state", None) or {})
    final_text = extract_final_text(events)
    if not state.get("prompt_blocked") or "blocked locally" not in final_text.lower():
        raise AssertionError(f"Expected oversized prompt to be blocked, got state={state!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: before_model_callback blocked {len(oversized)}-char prompt "
        f"(cap={MAX_PROMPT_CHARS}, 0 LLM calls) -> {final_text}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "thelook sla",
            "Which TheLook category had the highest order volume?",
        ],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
