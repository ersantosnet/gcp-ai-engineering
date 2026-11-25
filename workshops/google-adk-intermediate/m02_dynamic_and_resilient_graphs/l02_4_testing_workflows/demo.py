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
"""6-stage demo runner for Lesson l02_4: Deterministic Workflow Regression Testing."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import evaluate_expectations, run_lesson_demo
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_4_testing_workflows"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free env and return the testable triage Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=None)
    return root_agent


async def run_triage_test_case(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the primary 'alert' regression case and expose `e.actions.route`."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="alert_case"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="alert_case",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    routes = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="alert_case"
    )
    state = dict(getattr(session, "state", None) or {})
    assert state.get("audit_logged") is True, f"Expected audit_logged=True, got {state}"
    return {
        "events": events,
        "state": state,
        "extra": {"route_taken": routes[-1] if routes else "", "all_routes": routes},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Run the 'routine' branch and prove evaluate_expectations catches a wrong-route regression."""
    if offline:
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
        patch_agent_models(root_agent, ScriptedLlm(script_data=script_data))

    runner = InMemoryRunner(agent=root_agent, app_name="l02_4_routine_probe")
    await runner.session_service.create_session(
        app_name="l02_4_routine_probe", user_id="learner_01", session_id="routine_case"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="routine_case",
            new_message=types.Content(
                role="user",
                parts=[types.Part.from_text(text="Daily check: TheLook KPIs steady at +1.5%")],
            ),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    routes = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    session = await runner.session_service.get_session(
        app_name="l02_4_routine_probe", user_id="learner_01", session_id="routine_case"
    )
    state = dict(session.state or {})
    final_text = extract_final_text(events)

    # Assert that expecting 'alert' on a 'routine' run FAILS (proving harness detects regressions!)
    wrong_expect = {"route_taken": "alert", "state_equals": {"final_route": "alert"}}
    failures = evaluate_expectations(
        wrong_expect,
        events=events,
        final_text=final_text,
        state=state,
        extra={"route_taken": routes[-1] if routes else ""},
    )
    assert len(failures) == 2, f"Expected 2 caught regression failures, got {failures}"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified regression detection:\n"
        f"  1. Routine session ran `DEFAULT_ROUTE` -> `routine_brief_agent` -> `audit_record_node` "
        f"(route={routes[-1]}, audit_logged={state.get('audit_logged')}).\n"
        f"  2. evaluate_expectations() caught {len(failures)} intentional mismatches -> {failures[0]}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["ALERT: Return-rate spike detected on Outerwear & Coats (+19%)."],
        runner_fn=run_triage_test_case,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
