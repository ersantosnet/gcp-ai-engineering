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
"""Lesson l06_1 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.artifacts import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.tool_configs import ToolConfig
from google.genai import types
from pydantic import ValidationError

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l06_1_declarative_yaml_agents"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_yaml_agent_turn(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Stage a policy artifact, inspect YAML-derived attributes, and run the agent."""
    _ = (cfg, offline)
    gen_cfg = target.generate_content_config
    print(
        f"Loaded YAML agent `{target.name}` | model={target.model!r} | "
        f"temperature={gen_cfg.temperature if gen_cfg else None} | tools={len(target.tools)}"
    )
    session_service = InMemorySessionService()
    artifact_service = InMemoryArtifactService()
    runner = Runner(
        app_name=APP_NAME,
        agent=target,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    await session_service.create_session(app_name=APP_NAME, user_id="u1", session_id="yaml_01")
    await artifact_service.save_artifact(
        app_name=APP_NAME,
        user_id="u1",
        session_id="yaml_01",
        filename="thelook_policy.txt",
        artifact=types.Part.from_bytes(
            data=b"TheLook KPI SLA: maximum_bytes_billed <= 100 MB; gross margin target 42.5%.",
            mime_type="text/plain",
        ),
    )

    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="u1",
            session_id="yaml_01",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    fresh = await session_service.get_session(app_name=APP_NAME, user_id="u1", session_id="yaml_01")
    return {"events": events, "state": dict(fresh.state) if fresh else {}, "extra": {}}


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove legacy YAML `module:` key under `tools:` is rejected by ToolConfig (`extra='forbid'`)."""
    _ = (cfg, offline)
    try:
        ToolConfig.model_validate({"module": "legacy_tools", "name": "fetch_kpi"})
    except ValidationError as exc:
        first_err = exc.errors()[0]["msg"]
        return (
            f"Expected Pydantic ValidationError on forbidden `module:` key: {first_err}. "
            "In ADK 2.15 YAML, specify only `name:` (and optional `args:`) under `tools:`."
        )
    raise AssertionError("Expected ValidationError for forbidden module: key in ToolConfig")


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Load `thelook_policy.txt` and summarize the TheLook KPI SLA rules."],
        owner_tag="basics:l06_1",
        runner_fn=run_yaml_agent_turn,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
