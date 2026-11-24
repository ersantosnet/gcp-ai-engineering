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
"""Reference solution for Lesson l01_4: Packaging with `App` and the ADK CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
ALLOWED_LOCAL_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost"})


def package_as_app(app_name: str, agent: LlmAgent) -> App:
    """Validate `app_name` as a Python identifier and wrap `agent` in an ADK `App`."""
    if not app_name.isidentifier():
        raise ValueError(f"Invalid ADK App name {app_name!r}: must be a valid Python identifier.")
    return App(name=app_name, root_agent=agent)


def build_local_cli_commands(
    lesson_rel_path: str,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> dict[str, str]:
    """Return loopback-safe `adk` CLI commands for local execution and telemetry checks."""
    if host not in ALLOWED_LOCAL_HOSTS:
        raise ValueError(f"Non-loopback host {host!r} rejected; use '127.0.0.1' or 'localhost'.")
    if not 1024 <= port <= 65535:
        raise ValueError(f"Unprivileged port 1024..65535 required, got {port}.")
    return {
        "run": f"adk run {lesson_rel_path}",
        "web": f"adk web --host {host} --port {port} .",
        "api_server": f"adk api_server --host {host} --port {port} .",
        "telemetry_status": "adk telemetry status",
    }


async def _run_offline_app_smoke(packaged: App) -> str:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target_app = App(
            name=packaged.name,
            root_agent=packaged.root_agent.model_copy(deep=True),
        )
        patch_agent_models(target_app, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(app=target_app)
        await runner.session_service.create_session(
            app_name=target_app.name,
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text="Explain adk telemetry disable vs ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false."
                )
            ],
        )
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=4),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return final_text


def run_checks() -> None:
    packaged = package_as_app("l01_4_app_and_adk_cli", lesson_agent.root_agent)
    assert packaged.name == "l01_4_app_and_adk_cli"

    try:
        package_as_app("01-bad-app", lesson_agent.root_agent)
        raise AssertionError("Expected ValueError for non-identifier App name.")
    except ValueError:
        pass

    cmds = build_local_cli_commands("m01_agent_foundations/l01_4_app_and_adk_cli", port=8000)
    assert cmds["run"] == "adk run m01_agent_foundations/l01_4_app_and_adk_cli"
    assert "--host 127.0.0.1 --port 8000" in cmds["web"]
    assert cmds["telemetry_status"] == "adk telemetry status"

    try:
        build_local_cli_commands("m01_agent_foundations/l01_4_app_and_adk_cli", host="0.0.0.0")
        raise AssertionError("Expected ValueError for non-loopback host.")
    except ValueError:
        pass

    reply = asyncio.run(_run_offline_app_smoke(packaged))
    for needle in ("adk telemetry", "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false", ".adk/"):
        assert needle in reply, f"Expected {needle!r} in reply: {reply!r}"
    print("[offline] [OK] Lesson l01_4 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l01_4 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
