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
"""6-stage demo runner for Lesson l01_2: Workflow Data Passing & State Channels."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow, node
from google.genai import types

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_2_data_passing_and_state"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free env and return the data-passing Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=None)
    return root_agent


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Demonstrate the exact error raised when a state-bound parameter is missing from ctx.state."""

    @node(parameter_binding="state")
    def require_missing_currency(missing_currency_code: str) -> Event:
        return Event(output=missing_currency_code)

    broken_wf = Workflow(
        name="missing_state_key_workflow",
        edges=[("START", require_missing_currency)],
    )
    runner = InMemoryRunner(agent=broken_wf, app_name="l01_2_break_it")
    await runner.session_service.create_session(
        app_name="l01_2_break_it", user_id="learner", session_id="break_s1"
    )
    caught = ""
    try:
        async for _ in runner.run_async(
            user_id="learner",
            session_id="break_s1",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="test")]),
        ):
            pass
    except Exception as exc:
        caught = f"{type(exc).__name__}: {exc}"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified strict state parameter_binding:\n"
        f"  Missing state key `missing_currency_code` raised -> {caught}\n"
        "  Remediation: populate the key in an upstream node, provide a default argument, "
        "or use optional `{key?}` syntax inside LlmAgent instructions."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Summarize US 7d TheLook category revenue."],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
