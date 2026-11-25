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
"""6-stage demo runner for Lesson l01_3: Parallel Fan-Out & JoinNode Synchronization."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

if __package__:
    from .agent import configure_clients, returns_branch, revenue_branch, root_agent
else:
    from agent import configure_clients, returns_branch, revenue_branch, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_3_parallel_fan_out_and_join"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery client and return the parallel fan-out Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_parallel_workflow(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the 3-branch fan-out workflow and verify JoinNode collected all 3 predecessor keys."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=effective_run_config,
        ):
            events.append(ev)

    expected_keys = {"revenue_branch", "returns_branch", "channel_branch"}
    join_outputs = [
        ev.output
        for ev in events
        if isinstance(getattr(ev, "output", None), dict)
        and expected_keys.issubset(set(ev.output.keys()))
    ]
    assert join_outputs, "Expected JoinNode event output mapping all 3 branch predecessors."

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    return {"events": events, "state": state, "extra": {"join_keys": sorted(join_outputs[-1].keys())}}


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Prove ADK 2.15 rejects Python list fan-out syntax and requires a tuple."""
    caught = ""
    try:
        Workflow(
            name="bad_list_fanout_workflow",
            edges=[("START", [revenue_branch, returns_branch])],  # type: ignore[list-item]
        )
    except Exception as exc:
        caught = f"{type(exc).__name__}: {exc}"
    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified static fan-out syntax:\n"
        f"  Passing a Python list `[revenue_branch, returns_branch]` raised -> {caught}\n"
        "  Fix: always use a tuple `('START', (branch_a, branch_b), join_node)`."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Run today's parallel TheLook revenue, returns, and channel KPI briefing."],
        runner_fn=run_parallel_workflow,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
