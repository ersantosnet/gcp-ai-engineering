#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l01_2 6-stage CLI runner demonstrating explicit Runner, Session, and Events."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l01_2_runner_sessions_and_events"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_multi_turn_session(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute multiple turns on one session_id, call is_final_response(), and re-fetch session."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=target,
        session_service=session_service,
    )
    stale_snapshot = await session_service.create_session(
        app_name=APP_NAME,
        user_id="learner_01",
        session_id="session_01",
    )

    all_events: list[Any] = []
    final_count = 0
    for turn_idx, prompt in enumerate(prompts, start=1):
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=run_config,
        ):
            all_events.append(event)
            if event.is_final_response():
                final_count += 1
                print(
                    f"{prefix}Turn {turn_idx} final event | author={event.author} "
                    f"| invocation_id={event.invocation_id}"
                )

    fresh_session = await session_service.get_session(
        app_name=APP_NAME,
        user_id="learner_01",
        session_id="session_01",
    )
    fresh_events = len(fresh_session.events) if fresh_session is not None else 0
    print(
        f"{prefix}Stale create_session() snapshot events={len(stale_snapshot.events)} "
        f"vs fresh get_session() events={fresh_events}"
    )
    return {
        "events": all_events,
        "state": {
            "turn_count": len(prompts),
            "event_count": fresh_events,
            "final_response_count": final_count,
        },
        "extra": {},
    }


async def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate missing-session failure and verify `is_final_response` is a method."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=lesson_agent.root_agent,
        session_service=session_service,
    )
    msg = types.Content(role="user", parts=[types.Part.from_text(text="Hello")])
    try:
        async for _ in runner.run_async(
            user_id="learner_01",
            session_id="missing_session_id",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=1),
        ):
            pass
    except ValueError as exc:
        lines.append(
            f"{prefix}Caught missing-session error (ValueError): {exc} "
            "-> Always call await session_service.create_session(...) before runner.run_async()."
        )

    from google.adk.events import Event

    sample_event = Event(author="thelook_analyst", invocation_id="inv_check", partial=True)
    is_method = callable(sample_event.is_final_response)
    called_value = sample_event.is_final_response()
    lines.append(
        f"{prefix}Method check on partial chunk: callable(event.is_final_response)={is_method}, "
        f"event.is_final_response()={called_value}. Omitting () would wrongly treat this partial chunk as final!"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        runner_fn=run_multi_turn_session,
        prompts=[
            "I am analyzing TheLook Q4 performance for Outerwear & Coats in the United States.",
            "Define Net Revenue vs. Gross Merchandise Value (GMV) for this analysis.",
            "Remind me which category, quarter, and country we scoped in Turn 1.",
        ],
        owner_tag="basics:l01_2",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
