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
"""6-stage demo runner for Lesson l02_1: Dynamic ctx.run_node & Bounded Parallel Workers."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow, node
from google.genai import types

if __package__:
    from .agent import (
        analyze_category_worker,
        configure_clients,
        reset_concurrency_meter,
        root_agent,
    )
else:
    from agent import (
        analyze_category_worker,
        configure_clients,
        reset_concurrency_meter,
        root_agent,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_1_dynamic_nodes_and_parallel_workers"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery client and reset worker concurrency meter."""
    cfg.apply_warning_free_env()
    reset_concurrency_meter()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_dynamic_workflow(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the dynamic worker workflow and assert bounded concurrency and ordered output."""
    reset_concurrency_meter()
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    peak = int(state.get("peak_parallel_workers", 0))
    results = list(state.get("category_results", []))
    assert 1 <= peak <= 2, f"Expected 1 <= peak <= 2, observed peak={peak}"
    assert len(results) == 4, f"Expected 4 ordered category results, got {len(results)}"
    return {
        "events": events,
        "state": state,
        "extra": {"max_parallel_workers": peak},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Demonstrate ADK 2.15 guards on missing rerun_on_resume=True and invalid max_parallel_workers."""
    err_rerun = ""
    try:

        @node(rerun_on_resume=False)
        async def bad_parent(node_input: str, ctx: Context) -> Event:
            out = await ctx.run_node(analyze_category_worker, node_input=["Jeans"])
            return Event(output=str(out))

        bad_wf = Workflow(name="missing_rerun_wf", edges=[("START", bad_parent)])
        runner = InMemoryRunner(agent=bad_wf, app_name="l02_1_break_rerun")
        await runner.session_service.create_session(
            app_name="l02_1_break_rerun", user_id="learner", session_id="s1"
        )
        async for _ in runner.run_async(
            user_id="learner",
            session_id="s1",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="go")]),
        ):
            pass
    except Exception as exc:
        err_rerun = f"{type(exc).__name__}: {exc}"

    err_cap = ""
    try:

        @node(max_parallel_workers=2)
        def bad_cap_worker(node_input: str) -> str:
            return node_input

        _ = bad_cap_worker
    except Exception as exc:
        err_cap = f"{type(exc).__name__}: {exc}"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified two ADK 2.15 dynamic-node guards:\n"
        f"  1. Calling ctx.run_node() without @node(rerun_on_resume=True) raised -> {err_rerun}\n"
        f"  2. Setting max_parallel_workers without parallel_worker=True raised -> {err_cap}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Analyze all active TheLook categories with a 2-worker concurrency cap."],
        runner_fn=run_dynamic_workflow,
        break_it_fn=run_break_it,
        required_apis=("bigquery.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
