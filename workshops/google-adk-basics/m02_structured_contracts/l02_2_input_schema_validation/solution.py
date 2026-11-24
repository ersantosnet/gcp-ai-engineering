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
"""Reference solution for Lesson l02_2: Input Schema Validation and Full-Duplex Contracts."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import AgentTool
from google.genai import types
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


async def verify_root_input_rejection(agent: LlmAgent, bad_payload: str) -> str:
    """Invoke `agent` with `bad_payload`, catch `ValidationError`, and return `'ValidationError'`."""
    runner = InMemoryRunner(agent=agent, app_name="l02_2_reject")
    await runner.session_service.create_session(
        app_name="l02_2_reject",
        user_id="learner_01",
        session_id="session_bad",
    )
    msg = types.Content(role="user", parts=[types.Part.from_text(text=bad_payload)])
    try:
        async for _ in runner.run_async(
            user_id="learner_01",
            session_id="session_bad",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=1),
        ):
            pass
    except ValidationError:
        return "ValidationError"
    raise AssertionError(f"Expected ValidationError for malformed payload: {bad_payload!r}")


def inspect_agent_tool_schema(agent: LlmAgent) -> list[str]:
    """Wrap `agent` in `AgentTool(agent=agent, include_plugins=False)` and return sorted parameter keys."""
    tool = AgentTool(agent=agent, include_plugins=False)
    decl = tool._get_declaration()
    assert decl is not None, "Expected non-None FunctionDeclaration from AgentTool."
    if decl.parameters_json_schema and isinstance(decl.parameters_json_schema, dict):
        return sorted(decl.parameters_json_schema.get("properties", {}).keys())
    if decl.parameters and decl.parameters.properties:
        return sorted(decl.parameters.properties.keys())
    return []


async def _run_valid_full_duplex_check() -> lesson_agent.TheLookQueryBrief:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target = lesson_agent.root_agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l02_2_valid")
        await runner.session_service.create_session(
            app_name="l02_2_valid",
            user_id="learner_01",
            session_id="session_ok",
        )
        valid_json = lesson_agent.TheLookQueryRequest(
            category="Jeans",
            lookback_days=30,
            include_returns=True,
        ).model_dump_json()
        msg = types.Content(role="user", parts=[types.Part.from_text(text=valid_json)])
        saw_final = False
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_ok",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=4),
        ):
            if event.is_final_response():
                saw_final = True
        assert saw_final, "Expected final response event for valid JSON request."
        fresh_session = await runner.session_service.get_session(
            app_name="l02_2_valid",
            user_id="learner_01",
            session_id="session_ok",
        )
        assert fresh_session is not None
        return lesson_agent.TheLookQueryBrief.model_validate(fresh_session.state["thelook_query_brief"])


def run_checks() -> None:
    with offline_mode_context(True):
        probe_agent = lesson_agent.root_agent.model_copy(deep=True)
        probe_llm = ScriptedLlm(script_data={"turns": [{"text": "NEVER CALLED"}]})
        patch_agent_models(probe_agent, probe_llm)
        assert asyncio.run(verify_root_input_rejection(probe_agent, "Show me Jeans")) == "ValidationError"
        assert (
            asyncio.run(
                verify_root_input_rejection(probe_agent, json.dumps({"category": "A", "lookback_days": 999}))
            )
            == "ValidationError"
        )
        assert probe_llm.turn_counter == 0, "Expected zero LLM calls on invalid root inputs."

    fields = inspect_agent_tool_schema(lesson_agent.root_agent)
    assert fields == ["category", "include_returns", "lookback_days"], f"Unexpected fields: {fields}"

    brief = asyncio.run(_run_valid_full_duplex_check())
    assert brief.category == "Jeans"
    assert brief.window_days == 30
    print("[offline] [OK] Lesson l02_2 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l02_2 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
