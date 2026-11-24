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
"""Learner exercise for Lesson l02_2: Input Schema Validation and Full-Duplex Contracts."""

from __future__ import annotations

import asyncio

from google.adk.agents import LlmAgent

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent


async def verify_root_input_rejection(agent: LlmAgent, bad_payload: str) -> str:
    """Invoke `agent` with `bad_payload`, catch `ValidationError`, and return `'ValidationError'`.

    TODO:
      1. Run `agent` through `InMemoryRunner` with `bad_payload` as a user `types.Content`.
      2. Catch `pydantic.ValidationError` raised by `LlmAgent._validate_input_data()` and
         return `"ValidationError"`.
      3. Raise `AssertionError` if the invalid payload was not rejected.
    """
    raise NotImplementedError("TODO: implement verify_root_input_rejection() in l02_2/exercise.py")


def inspect_agent_tool_schema(agent: LlmAgent) -> list[str]:
    """Wrap `agent` in `AgentTool(agent=agent, include_plugins=False)` and return sorted parameter keys.

    TODO:
      1. Construct `AgentTool(agent=agent, include_plugins=False)`.
      2. Call `_get_declaration()` and extract the sorted parameter property names from
         `parameters_json_schema` (or `parameters.properties`).
    """
    raise NotImplementedError("TODO: implement inspect_agent_tool_schema() in l02_2/exercise.py")


def run_checks() -> None:
    err_kind = asyncio.run(
        verify_root_input_rejection(lesson_agent.root_agent, "Not JSON at all")
    )
    assert err_kind == "ValidationError"
    fields = inspect_agent_tool_schema(lesson_agent.root_agent)
    assert fields == ["category", "include_returns", "lookback_days"]
    print("[OK] Lesson l02_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
