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
"""Lesson l02_2 6-stage CLI runner for root input_schema validation and AgentTool schemas."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import AgentTool
from google.genai import types
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


def describe_agent_tool_declaration() -> list[str]:
    """Wrap `root_agent` in `AgentTool(include_plugins=False)` and return typed parameter keys."""
    tool = AgentTool(agent=lesson_agent.root_agent, include_plugins=False)
    decl = tool._get_declaration()
    if decl is None:
        return []
    if decl.parameters_json_schema and isinstance(decl.parameters_json_schema, dict):
        props = decl.parameters_json_schema.get("properties", {})
        return sorted(props.keys())
    if decl.parameters and decl.parameters.properties:
        return sorted(decl.parameters.properties.keys())
    return []


async def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove root input_schema rejects malformed payloads with ValidationError and 0 LLM calls."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    target = lesson_agent.root_agent.model_copy(deep=True)
    probe_llm: ScriptedLlm | None = None
    if offline:
        probe_llm = ScriptedLlm(script_data={"turns": [{"text": "SHOULD NOT BE CALLED"}]})
        patch_agent_models(target, probe_llm)

    runner = InMemoryRunner(agent=target, app_name="l02_2_break_it")
    await runner.session_service.create_session(
        app_name="l02_2_break_it",
        user_id="learner_01",
        session_id="bad_session",
    )

    bad_payloads = (
        ("plain text", "Show me Jeans sales for the last 30 days"),
        ("out-of-bounds JSON", json.dumps({"category": "J", "lookback_days": 999})),
    )
    for label, payload in bad_payloads:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=payload)])
        try:
            async for _ in runner.run_async(
                user_id="learner_01",
                session_id="bad_session",
                new_message=msg,
                run_config=RunConfig(max_llm_calls=1),
            ):
                pass
            raise AssertionError(f"Expected ValidationError for {label} payload!")
        except ValidationError as exc:
            lines.append(
                f"{prefix}Root input_schema rejected {label} via LlmAgent._validate_input_data() "
                f"({exc.error_count()} validation error(s))."
            )

    if probe_llm is not None:
        assert probe_llm.turn_counter == 0, f"Expected 0 LLM calls, got {probe_llm.turn_counter}"
        lines.append(f"{prefix}Confirmed zero LLM calls executed on rejected inputs (turn_counter=0).")

    param_names = describe_agent_tool_declaration()
    lines.append(
        f"{prefix}Path B — AgentTool(include_plugins=False)._get_declaration() typed parameters: {param_names}"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    valid_payload = lesson_agent.TheLookQueryRequest(
        category="Jeans",
        lookback_days=30,
        include_returns=True,
    ).model_dump_json()

    summary = run_lesson_demo(
        lesson_name="l02_2_input_schema_validation",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[valid_payload],
        owner_tag="basics:l02_2",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    saved = summary.get("state", {}).get("thelook_query_brief")
    if saved is not None:
        brief = lesson_agent.TheLookQueryBrief.model_validate(saved)
        print(f"Validated session.state['thelook_query_brief']: {brief.model_dump()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
