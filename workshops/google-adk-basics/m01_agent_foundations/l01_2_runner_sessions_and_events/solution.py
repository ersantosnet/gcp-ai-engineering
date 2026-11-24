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
"""Reference solution for Lesson l01_2: Runner, Sessions, and Event Streams."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


async def run_multi_turn_conversation(
    agent: LlmAgent,
    prompts: list[str],
) -> tuple[list[str], int]:
    """Run all `prompts` in one session and return `(final_responses, total_session_events)`."""
    app_name = "l01_2_solution"
    user_id = "learner_01"
    session_id = "session_01"
    session_service = InMemorySessionService()
    runner = Runner(app_name=app_name, agent=agent, session_service=session_service)

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    final_responses: list[str] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=msg,
            run_config=RunConfig(max_llm_calls=6),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts).strip()
                if text:
                    final_responses.append(text)

    fresh_session = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    total_events = len(fresh_session.events) if fresh_session is not None else 0
    return final_responses, total_events


def run_checks() -> None:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    prompts = [
        "I am analyzing TheLook Q4 performance for Outerwear & Coats in the United States.",
        "Define Net Revenue vs. Gross Merchandise Value (GMV) for this analysis.",
        "Remind me which category, quarter, and country we scoped in Turn 1.",
    ]
    with offline_mode_context(True):
        target = lesson_agent.root_agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        finals, total_events = asyncio.run(run_multi_turn_conversation(target, prompts))

    assert len(finals) == 3, f"Expected 3 final responses, got {len(finals)}"
    assert total_events >= 6, f"Expected >= 6 persisted session events (3 user + 3 model), got {total_events}"
    for token in ("Outerwear & Coats", "Q4", "United States"):
        assert token in finals[-1], f"Expected {token!r} in Turn 3 recall: {finals[-1]!r}"
    print("[offline] [OK] Lesson l01_2 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l01_2 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
