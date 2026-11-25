# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l05_1_tool_confirmation_with_resume."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.events import collect_tool_responses
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models

if __package__:
    from .agent import EXECUTION_LOG, app, configure_clients, publish_kpi_snapshot
else:
    from agent import EXECUTION_LOG, app, configure_clients, publish_kpi_snapshot

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l05_1_tool_confirmation_with_resume"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure BigQuery client (fake offline, real live) and return resumable `app`."""
    cfg.apply_warning_free_env()
    EXECUTION_LOG.clear()
    if offline:
        configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id))
    else:
        configure_clients(bq_client=None)
    return app


def _find_confirmation_call(events: Sequence[Any]) -> tuple[str | None, str | None]:
    """Return `(confirm_call_id, paused_invocation_id)` when ADK pauses for HITL confirmation."""
    for ev in events:
        content = getattr(ev, "content", None)
        for part in getattr(content, "parts", None) or ():
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
                return str(fc.id), str(getattr(ev, "invocation_id", ""))
    return None, None


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run cheap query (no pause), then expensive query (pause -> approve -> resume)."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="operator_01", session_id="hitl_session"
    )
    all_events: list[Any] = []
    confirm_call_id: str | None = None
    resumed_ok = False

    # Turn 1: cheap query executes immediately without confirmation pause
    cheap_prompt = prompts[0]
    cheap_events = [
        ev
        async for ev in runner.run_async(
            user_id="operator_01",
            session_id="hitl_session",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=cheap_prompt)]),
            run_config=run_config,
        )
    ]
    all_events.extend(cheap_events)
    if offline:
        cheap_cid, _ = _find_confirmation_call(cheap_events)
        if cheap_cid is not None:
            raise AssertionError("Cheap query (<= 50 MB) should NOT require confirmation.")

    # Turn 2: expensive query (> 50 MB) pauses for operator confirmation, then resumes on approval
    if len(prompts) > 1:
        before_count = len(EXECUTION_LOG)
        exp_events = [
            ev
            async for ev in runner.run_async(
                user_id="operator_01",
                session_id="hitl_session",
                new_message=types.Content(
                    role="user", parts=[types.Part.from_text(text=prompts[1])]
                ),
                run_config=run_config,
            )
        ]
        all_events.extend(exp_events)
        confirm_call_id, paused_inv = _find_confirmation_call(exp_events)
        saw_action = any(
            bool(getattr(getattr(e, "actions", None), "requested_tool_confirmations", None))
            for e in exp_events
        )
        if confirm_call_id and paused_inv:
            if len(EXECUTION_LOG) != before_count:
                raise AssertionError("Tool executed BEFORE operator confirmation!")
            if offline and not saw_action:
                raise AssertionError("Expected event.actions.requested_tool_confirmations to be populated.")
            resume_msg = types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=confirm_call_id,
                            name="adk_request_confirmation",
                            response={"confirmed": True},
                        )
                    )
                ],
            )
            resumed_events = [
                ev
                async for ev in runner.run_async(
                    user_id="operator_01",
                    session_id="hitl_session",
                    invocation_id=paused_inv,
                    new_message=resume_msg,
                    run_config=run_config,
                )
            ]
            all_events.extend(resumed_events)
            resumed_ok = len(EXECUTION_LOG) > before_count

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="operator_01", session_id="hitl_session"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": all_events,
        "state": state,
        "extra": {
            "confirmation_requested": bool(confirm_call_id),
            "confirmation_resumed": resumed_ok,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: reject publish_kpi_snapshot (`confirmed=False`) and confirm 0 executions."""
    reject_log: list[str] = []

    def guarded_publish(report_title: str) -> dict[str, Any]:
        reject_log.append(report_title)
        return publish_kpi_snapshot(report_title)

    probe_agent = LlmAgent(
        name="thelook_reject_probe",
        model=cfg.gemini_model,
        instruction="ROLE:REJECT_PROBE Call guarded_publish for Daily Revenue Brief.",
        tools=[FunctionTool(func=guarded_publish, require_confirmation=True)],
    )
    probe_app = App(
        name="l05_1_reject_probe",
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
                                "name": "guarded_publish",
                                "args": {"report_title": "Daily Revenue Brief"},
                            }
                        },
                        {"text": "[offline] Publish aborted after operator rejection."},
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(probe_app, cfg)
    runner = InMemoryRunner(app=probe_app)
    await runner.session_service.create_session(
        app_name=probe_app.name, user_id="op_01", session_id="rej_01"
    )
    ev1 = [
        ev
        async for ev in runner.run_async(
            user_id="op_01",
            session_id="rej_01",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Publish Daily Revenue Brief.")]
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    cid, inv = _find_confirmation_call(ev1)
    if not cid or not inv:
        raise AssertionError("Expected adk_request_confirmation for publish_kpi_snapshot.")
    ev2 = [
        ev
        async for ev in runner.run_async(
            user_id="op_01",
            session_id="rej_01",
            invocation_id=inv,
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=cid,
                            name="adk_request_confirmation",
                            response={"confirmed": False},
                        )
                    )
                ],
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    if reject_log:
        raise AssertionError(f"Rejected tool should NOT have executed; log={reject_log}")
    responses = collect_tool_responses(ev2)
    saw_rejected = any(
        isinstance(r.get("response"), dict) and "reject" in str(r["response"]).lower()
        for r in responses
    )
    if not saw_rejected:
        raise AssertionError(f"Expected ADK rejection payload, got {responses!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: confirmed=False rejected publish_kpi_snapshot "
        f"(executions={len(reject_log)}, ADK returned rejection error)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Run a lightweight query: SELECT status, COUNT(*) AS orders FROM `bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5",
            "Run a heavy scan query: SELECT * FROM `bigquery-public-data.thelook_ecommerce.order_items` CROSS JOIN `bigquery-public-data.thelook_ecommerce.products` LIMIT 3",
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
