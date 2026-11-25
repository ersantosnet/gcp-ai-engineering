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
"""6-stage demo runner for Lesson l01_5: Cyclic SQL Refinement & Dry-Run Critic."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

if __package__:
    from .agent import (
        MODEL_ID,
        configure_clients,
        dry_run_critic,
        publish_approved_sql,
        root_agent,
        sql_drafter,
    )
else:
    from agent import (
        MODEL_ID,
        configure_clients,
        dry_run_critic,
        publish_approved_sql,
        root_agent,
        sql_drafter,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_5_loops_and_self_correction"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery dry-run client and return the cyclic Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_cyclic_workflow(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the cyclic workflow and collect every `e.actions.route` emitted across iterations."""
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

    routes = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    if offline:
        assert routes == ["revise", "approved"], f"Expected ['revise', 'approved'], got {routes}"

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": events,
        "state": state,
        "extra": {"route_taken": routes[-1] if routes else "", "all_routes": routes},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Reproduce the legacy missing-`output_key` refiner bug that loops until MAX_LOOP_ATTEMPTS."""
    broken_drafter = LlmAgent(
        name="broken_sql_drafter",
        model=MODEL_ID,
        instruction=sql_drafter.instruction,
        output_key="current_sql",
    )
    broken_refiner = LlmAgent(
        name="broken_sql_refiner",
        model=MODEL_ID,
        instruction="ROLE:SQL_REFINER Rewrite SQL:\n{current_sql}\nFeedback: {critic_feedback}",
        # BUG: intentionally omits output_key="current_sql" so state never updates!
    )
    broken_wf = Workflow(
        name="broken_missing_output_key_loop",
        edges=[
            ("START", broken_drafter, dry_run_critic),
            (dry_run_critic, {"revise": broken_refiner, "approved": publish_approved_sql}),
            (broken_refiner, dry_run_critic),
        ],
    )
    if offline:
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
        # Supply two refiner turns so it reaches the 3-attempt hard cap cleanly
        script_data["turns_by_agent"]["ROLE:SQL_REFINER"] = (
            script_data["turns_by_agent"]["ROLE:SQL_REFINER"] * 2
        )
        patch_agent_models(broken_wf, ScriptedLlm(script_data=script_data))
    else:
        bind_live_model_locations(broken_wf, cfg)

    runner = InMemoryRunner(agent=broken_wf, app_name="l01_5_break_it")
    await runner.session_service.create_session(
        app_name="l01_5_break_it", user_id="learner_01", session_id="break_s1"
    )
    async for _ in runner.run_async(
        user_id="learner_01",
        session_id="break_s1",
        new_message=types.Content(
            role="user", parts=[types.Part.from_text(text="Draft top 5 TheLook category SQL.")]
        ),
        run_config=RunConfig(max_llm_calls=8),
    ):
        pass
    session = await runner.session_service.get_session(
        app_name="l01_5_break_it", user_id="learner_01", session_id="break_s1"
    )
    state = dict(session.state or {})
    if offline:
        assert state.get("loop_attempts") == 3, f"Expected loop cap 3, got {state}"
    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It reproduced the legacy missing-`output_key` refiner bug:\n"
        f"  Without `output_key='current_sql'` on refiner, critic re-evaluated Draft 1 every pass "
        f"until hitting MAX_LOOP_ATTEMPTS={state.get('loop_attempts')} "
        f"(last feedback: {state.get('critic_feedback')})."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Draft a cost-bounded BigQuery query for the top 5 TheLook product categories."],
        runner_fn=run_cyclic_workflow,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
