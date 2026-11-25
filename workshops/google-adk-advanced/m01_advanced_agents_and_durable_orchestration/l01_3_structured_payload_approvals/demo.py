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
"""6-stage demo runner for Lesson l01_3: Structured Payload HITL Approvals."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.events import collect_tool_responses
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import app, export_thelook_cohort
else:
    from agent import app, export_thelook_cohort

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_3_structured_payload_approvals"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the resumable structured-payload approval App."""
    cfg.apply_warning_free_env()
    return app


def _find_confirmation_call(events: Sequence[Any]) -> tuple[str | None, str | None]:
    """Locate `adk_request_confirmation` via public `event.get_function_calls()`."""
    for ev in events:
        for fc in ev.get_function_calls():
            if fc.name == "adk_request_confirmation":
                return str(fc.id), str(getattr(ev, "invocation_id", ""))
    return None, None


async def run_payload_approval_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Turn 1 pause (`adk_request_confirmation`) and full Turn 2 structured payload resume."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="analyst_01", session_id="approval_s1"
    )
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    prompt = prompts[0]
    t1_events = [
        ev
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="approval_s1",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
            run_config=effective_run_config,
        )
    ]
    conf_fc_id, paused_inv = _find_confirmation_call(t1_events)
    saw_requested_actions = any(
        bool(getattr(getattr(ev, "actions", None), "requested_tool_confirmations", None))
        for ev in t1_events
    )
    assert conf_fc_id and paused_inv, "Expected Turn 1 pause emitting `adk_request_confirmation`."
    assert saw_requested_actions, (
        "Expected `event.actions.requested_tool_confirmations` to be populated on Turn 1."
    )

    resume_msg = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=conf_fc_id,
                    name="adk_request_confirmation",
                    response={
                        "confirmed": True,
                        "payload": {"approval_code": "TL-4821", "cost_center": "FIN-09"},
                    },
                )
            )
        ],
    )
    t2_events = [
        ev
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="approval_s1",
            invocation_id=paused_inv,
            new_message=resume_msg,
            run_config=effective_run_config,
        )
    ]
    all_events = t1_events + t2_events
    tool_responses = collect_tool_responses(t2_events)
    exported = any(
        isinstance(r.get("response"), dict) and r["response"].get("status") == "EXPORTED"
        for r in tool_responses
    )
    assert exported, f"Expected Stage 2 export receipt status=='EXPORTED', got {tool_responses!r}"
    final_events = [ev for ev in t2_events if ev.is_final_response()]
    assert final_events, "Expected final text response after Turn 2 resume."

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="analyst_01", session_id="approval_s1"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": all_events,
        "state": state,
        "extra": {
            "confirmation_requested": True,
            "confirmation_resumed": True,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Send an invalid `approval_code='BAD-0000'` on Turn 2 and verify deterministic REJECTED."""
    probe_agent = LlmAgent(
        name="thelook_bad_payload_probe",
        model=cfg.gemini_model,
        instruction="Call export_thelook_cohort for adk_workshop.thelook_orders_copy with row_limit=25000.",
        tools=[export_thelook_cohort],
    )
    probe_app = App(
        name="l01_3_bad_payload_probe",
        root_agent=probe_agent,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )
    if offline:
        patch_agent_models(
            probe_app,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {
                            "function_call": {
                                "name": "export_thelook_cohort",
                                "args": {
                                    "dataset_table": "adk_workshop.thelook_orders_copy",
                                    "row_limit": 25000,
                                },
                            }
                        },
                        {"text": "[offline] Export rejected due to invalid approval_code BAD-0000."},
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(probe_app, cfg)

    runner = InMemoryRunner(app=probe_app)
    await runner.session_service.create_session(
        app_name=probe_app.name, user_id="op_01", session_id="bad_s1"
    )
    t1 = [
        ev
        async for ev in runner.run_async(
            user_id="op_01",
            session_id="bad_s1",
            new_message=types.Content(
                role="user",
                parts=[types.Part.from_text(text="Export 25000 rows from adk_workshop.thelook_orders_copy.")],
            ),
            run_config=RunConfig(max_llm_calls=8),
        )
    ]
    cid, inv = _find_confirmation_call(t1)
    assert cid and inv, "Expected Turn 1 adk_request_confirmation in Break-It probe."
    t2 = [
        ev
        async for ev in runner.run_async(
            user_id="op_01",
            session_id="bad_s1",
            invocation_id=inv,
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=cid,
                            name="adk_request_confirmation",
                            response={
                                "confirmed": True,
                                "payload": {"approval_code": "BAD-0000", "cost_center": "FIN-09"},
                            },
                        )
                    )
                ],
            ),
            run_config=RunConfig(max_llm_calls=8),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name=probe_app.name, user_id="op_01", session_id="bad_s1"
    )
    state = dict(getattr(sess, "state", None) or {})
    assert state.get("last_export_status") == "REJECTED", (
        f"Expected REJECTED on BAD-0000 payload, got {state!r}"
    )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified structured payload tamper defense:\n"
        f"  Turn 2 payload approval_code='BAD-0000' -> last_export_status=`{state['last_export_status']}` "
        f"(events={len(t2)}, export blocked cleanly)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Export 25,000 rows from adk_workshop.thelook_orders_copy for our quarterly finance audit."
        ],
        runner_fn=run_payload_approval_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
