# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l04_1_agent_lifecycle_callbacks."""

from __future__ import annotations

import json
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
from adk_lab.fakes import format_offline_lines
from adk_lab.sanitizer import sanitize_dict

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l04_1_agent_lifecycle_callbacks"
CAPTURED_LOGS: list[dict[str, Any]] = []


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure Cloud Logging sink (offline capture vs live Cloud Logging) and return root_agent."""
    cfg.apply_warning_free_env()
    CAPTURED_LOGS.clear()
    if offline:
        def _offline_log_sink(payload: dict[str, Any]) -> None:
            safe = sanitize_dict(payload, project_id=cfg.project_id, mode="mask")
            CAPTURED_LOGS.append(safe)
            print(format_offline_lines(f"Cloud Logging struct: {json.dumps(safe, sort_keys=True)}"))

        configure_clients(log_sink=_offline_log_sink)
    else:
        configure_clients(log_sink=None)
    return root_agent


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: demonstrate maintenance_mode short-circuit skipping the LLM completely."""
    runner = InMemoryRunner(agent=root_agent, app_name=f"{LESSON_NAME}_break_it")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_break_it",
        user_id="operator_01",
        session_id="maint_session",
        state={"maintenance_mode": True},
    )
    msg = types.Content(
        role="user",
        parts=[types.Part.from_text(text="Run a full TheLook revenue audit right now.")],
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="operator_01",
            session_id="maint_session",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=1),
        )
    ]
    text = extract_final_text(events)
    if "maintenance mode" not in text.lower():
        raise AssertionError(f"Expected maintenance short-circuit response, got: {text!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: before_agent_callback short-circuited with 0 LLM calls -> {text}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Summarize how daily return rates affect TheLook gross margin."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "logging.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
