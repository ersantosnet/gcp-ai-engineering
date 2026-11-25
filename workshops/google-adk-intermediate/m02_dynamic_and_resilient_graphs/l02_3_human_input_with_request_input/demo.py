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
"""6-stage demo runner for Lesson l02_3: Mid-Workflow Human Checkpoints via RequestInput."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow._errors import NodeInterruptedError
from google.genai import types

if __package__:
    from .agent import INTERRUPT_ID, app, configure_clients
else:
    from agent import INTERRUPT_ID, app, configure_clients

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_3_human_input_with_request_input"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free env and return the resumable ADK App."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=None)
    return app


def _find_pause_call_id(events: list[Any]) -> tuple[str | None, str | None]:
    for ev in events:
        content = getattr(ev, "content", None)
        for part in getattr(content, "parts", None) or ():
            fc = getattr(part, "function_call", None)
            if fc is not None and fc.name == "adk_request_input":
                return str(fc.id or INTERRUPT_ID), str(ev.invocation_id)
    return None, None


async def run_pause_and_resume(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute Turn 1 (pause on RequestInput) and Turn 2 (resume via adk_request_input FunctionResponse)."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="learner_01", session_id="session_01"
    )
    prompt = prompts[0] if prompts else "Run 120 MB TheLook order_items backfill."
    turn1_events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
            run_config=run_config,
        )
    ]
    call_id, paused_inv_id = _find_pause_call_id(turn1_events)
    assert call_id == INTERRUPT_ID, f"Expected adk_request_input id={INTERRUPT_ID!r}, got {call_id!r}"
    assert paused_inv_id, "Expected invocation_id on paused RequestInput event."

    mid_session = await runner.session_service.get_session(
        app_name=target.name, user_id="learner_01", session_id="session_01"
    )
    mid_state = dict(getattr(mid_session, "state", None) or {})
    assert "backfill_status" not in mid_state, f"Workflow should still be paused before Turn 2: {mid_state}"

    resume_msg = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=call_id,
                    name="adk_request_input",
                    response={
                        "approved": True,
                        "max_mb": 150,
                        "reviewer_note": "On-call lead approved",
                    },
                )
            )
        ],
    )
    turn2_events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            invocation_id=paused_inv_id,
            new_message=resume_msg,
            run_config=run_config,
        )
    ]
    all_events = turn1_events + turn2_events
    routes = [
        ev.actions.route
        for ev in all_events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    final_session = await runner.session_service.get_session(
        app_name=target.name, user_id="learner_01", session_id="session_01"
    )
    final_state = dict(getattr(final_session, "state", None) or {})
    return {
        "events": all_events,
        "state": final_state,
        "extra": {
            "route_taken": routes[-1] if routes else "",
            "paused_interrupt_id": call_id,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Verify the human rejection branch and inspect NodeInterruptedError BaseException hierarchy."""
    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(
        app_name=app.name, user_id="learner_01", session_id="reject_s1"
    )
    t1 = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="reject_s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run 120 MB backfill.")]
            ),
        )
    ]
    call_id, inv_id = _find_pause_call_id(t1)
    assert call_id == INTERRUPT_ID and inv_id
    t2 = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="reject_s1",
            invocation_id=inv_id,
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=call_id,
                            name="adk_request_input",
                            response={
                                "approved": False,
                                "max_mb": 0,
                                "reviewer_note": "Over daily budget",
                            },
                        )
                    )
                ],
            ),
        )
    ]
    routes = [
        ev.actions.route
        for ev in t2
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    sess = await runner.session_service.get_session(
        app_name=app.name, user_id="learner_01", session_id="reject_s1"
    )
    state = dict(sess.state or {})
    assert routes == ["rejected"] and state.get("backfill_status") == "cancelled"

    is_base_only = issubclass(NodeInterruptedError, BaseException) and not issubclass(
        NodeInterruptedError, Exception
    )
    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified rejection & interrupt safety:\n"
        f"  1. Rejection resume routed via `{routes[0]}` -> backfill_status=`{state['backfill_status']}`.\n"
        f"  2. NodeInterruptedError is BaseException (not Exception): {is_base_only} — "
        "never write bare `except BaseException:` inside resumable workflows."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Request human approval for a 120 MB TheLook order_items backfill scan."],
        runner_fn=run_pause_and_resume,
        break_it_fn=run_break_it,
        required_apis=(),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
