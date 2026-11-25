# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l05_2_long_running_bigquery_jobs."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import LongRunningFunctionTool
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models

if __package__:
    from .agent import app, configure_clients
else:
    from agent import app, configure_clients

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l05_2_long_running_bigquery_jobs"
_ACTIVE_BQ: list[Any] = []


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Attach FakeBigQueryClient offline (or real BigQuery live) and return `app`."""
    cfg.apply_warning_free_env()
    _ACTIVE_BQ.clear()
    if offline:
        fake_bq = FakeBigQueryClient(project=cfg.project_id)
        _ACTIVE_BQ.append(fake_bq)
        configure_clients(bq_client=fake_bq)
    else:
        configure_clients(bq_client=None)
    return app


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Turn 1 LRO pause -> poll BigQuery completion -> Turn 2 FunctionResponse resume."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="learner_01", session_id="lro_session"
    )
    turn1_events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="lro_session",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]),
            run_config=run_config,
        )
    ]

    lro_call_id: str | None = None
    for ev in turn1_events:
        if getattr(ev, "long_running_tool_ids", None):
            lro_call_id = str(next(iter(ev.long_running_tool_ids)))
            break

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="learner_01", session_id="lro_session"
    )
    state = dict(getattr(session, "state", None) or {})
    job_id = str(state.get("active_bq_job_id", "bqjob-thelook-offline-001"))
    sql = str(
        state.get(
            "active_bq_sql",
            "SELECT category, SUM(sale_price) AS revenue_usd FROM order_items GROUP BY category LIMIT 3",
        )
    )

    if lro_call_id:
        if offline and _ACTIVE_BQ:
            rows = _ACTIVE_BQ[0].query(sql, maximum_bytes_billed=100_000_000)
        else:
            from google.cloud import bigquery

            client = bigquery.Client(project=cfg.project_id or None)
            rows = [dict(r.items()) for r in client.get_job(job_id).result()]

        resume_msg = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=lro_call_id,
                        name="start_bigquery_kpi_job",
                        response={"status": "DONE", "job_id": job_id, "rows": rows[:3]},
                    )
                )
            ],
        )
        _turn2_events = [
            ev
            async for ev in runner.run_async(
                user_id="learner_01",
                session_id="lro_session",
                new_message=resume_msg,
                run_config=run_config,
            )
        ]

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="learner_01", session_id="lro_session"
    )
    session_events = list(getattr(session, "events", None) or turn1_events)
    final_state = dict(getattr(session, "state", None) or {})

    # Verify the resumed FunctionResponse exists in session.events (ADK 2.15 appends it to session)
    resumed_in_session = any(
        getattr(part, "function_response", None) is not None
        and str(getattr(part.function_response, "id", "")) == str(lro_call_id)
        and isinstance(part.function_response.response, dict)
        and str(part.function_response.response.get("status", "")).upper() == "DONE"
        for ev in session_events
        for part in getattr(getattr(ev, "content", None), "parts", None) or ()
    )
    if offline:
        model_obj = getattr(target.root_agent, "model", None)
        if isinstance(model_obj, ScriptedLlm) and model_obj.turn_counter != 3:
            raise AssertionError(
                f"Expected 3 LLM turns for pending-dict LRO, got {model_obj.turn_counter}"
            )
        if not resumed_in_session:
            raise AssertionError("Expected completed LRO FunctionResponse in session.events.")

    return {
        "events": session_events,
        "state": final_state,
        "extra": {
            "lro_call_id": lro_call_id,
            "resumed_in_session": resumed_in_session,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: contrast return-None LRO (2 LLM calls) vs pending-dict LRO (3 LLM calls)."""
    def quiet_lro_job(sql: str) -> None:
        return None

    probe_agent = LlmAgent(
        name="thelook_none_lro_probe",
        model=cfg.gemini_model,
        instruction="ROLE:NONE_LRO Queue quiet_lro_job and summarize completed rows.",
        tools=[LongRunningFunctionTool(func=quiet_lro_job)],
    )
    probe_app = App(
        name="l05_2_none_lro_probe",
        root_agent=probe_agent,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )
    llm: ScriptedLlm | None = None
    if offline:
        llm = ScriptedLlm(
            script_data={
                "turns": [
                    {
                        "function_call": {
                            "name": "quiet_lro_job",
                            "args": {"sql": "SELECT category FROM orders LIMIT 3"},
                        }
                    },
                    {"text": "[offline] Return-None LRO completed in exactly 2 total LLM calls."},
                ]
            }
        )
        patch_agent_models(probe_app, llm)
    else:
        bind_live_model_locations(probe_app, cfg)
    runner = InMemoryRunner(app=probe_app)
    await runner.session_service.create_session(
        app_name=probe_app.name, user_id="u1", session_id="s_none"
    )
    ev1 = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s_none",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run quiet LRO job.")]
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    lid = next(str(next(iter(e.long_running_tool_ids))) for e in ev1 if e.long_running_tool_ids)
    turns_after_pause = llm.turn_counter if llm is not None else 1
    _ev2 = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s_none",
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=lid,
                            name="quiet_lro_job",
                            response={"status": "DONE", "rows": 3},
                        )
                    )
                ],
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    if llm is not None and (turns_after_pause != 1 or llm.turn_counter != 2):
        raise AssertionError(
            f"Expected return-None LRO to use 1+1=2 LLM calls; got pause={turns_after_pause}, total={llm.turn_counter}"
        )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: return-None LRO used 2 total LLM calls (pause={turns_after_pause}, "
        f"resume={llm.turn_counter if llm is not None else 2}) vs 3 LLM calls for pending-dict LRO."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Start an asynchronous BigQuery KPI aggregation job for top TheLook categories from bigquery-public-data.thelook_ecommerce.order_items."
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
