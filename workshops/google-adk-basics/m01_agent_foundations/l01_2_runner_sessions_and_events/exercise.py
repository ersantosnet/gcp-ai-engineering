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
"""Learner exercise for Lesson l01_2: Runner, Sessions, and Event Streams."""

from __future__ import annotations

import asyncio

from google.adk.agents import LlmAgent


async def run_multi_turn_conversation(
    agent: LlmAgent,
    prompts: list[str],
) -> tuple[list[str], int]:
    """Run all `prompts` in one session and return `(final_responses, total_session_events)`.

    TODO:
      1. Create an `InMemorySessionService` and `Runner(app_name=..., agent=agent, session_service=...)`.
      2. Create one session with `await session_service.create_session(...)`.
      3. Run each prompt via `runner.run_async(..., run_config=RunConfig(max_llm_calls=6))`.
      4. Collect text ONLY from events where `event.is_final_response()` is True.
      5. Re-fetch the session via `await session_service.get_session(...)` and return
         `(final_responses, len(fresh_session.events))`.
    """
    raise NotImplementedError("TODO: implement run_multi_turn_conversation() in l01_2/exercise.py")


def run_checks() -> None:
    agent = LlmAgent(name="thelook_analyst", model="gemini-3.8-flash")
    finals, total_events = asyncio.run(
        run_multi_turn_conversation(
            agent,
            ["Scope: Q4 Outerwear & Coats in the United States."],
        )
    )
    assert len(finals) == 1
    assert total_events >= 2
    print("[OK] Lesson l01_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
