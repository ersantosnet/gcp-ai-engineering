# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l05_2_long_running_bigquery_jobs."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import LongRunningFunctionTool
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import evaluate_expectations
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models


def build_lro_resume_content(
    lro_call_id: str, tool_name: str, job_id: str, rows: list[dict[str, Any]]
) -> types.Content:
    """Build the Turn-2 `FunctionResponse` resuming a `LongRunningFunctionTool` pause."""
    return types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=lro_call_id,
                    name=tool_name,
                    response={"status": "DONE", "job_id": job_id, "rows": rows},
                )
            )
        ],
    )


async def _verify_solution(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    def queue_bq_job(sql: str) -> dict[str, Any]:
        return {"status": "pending", "job_id": "bqjob-sol-001", "sql_preview": sql[:40]}

    agent = LlmAgent(
        name="sol_lro_agent",
        model=cfg.gemini_model,
        instruction="ROLE:SOL_LRO Queue queue_bq_job and summarize completed rows.",
        tools=[LongRunningFunctionTool(func=queue_bq_job)],
    )
    app = App(
        name="l05_2_solution",
        root_agent=agent,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )
    llm: ScriptedLlm | None = None
    if offline:
        llm = ScriptedLlm(
            script_data={
                "turns": [
                    {"function_call": {"name": "queue_bq_job", "args": {"sql": "SELECT 1"}}},
                    {"text": "[offline] Queued bqjob-sol-001; waiting for completion."},
                    {"text": "[offline] Completed bqjob-sol-001: Outerwear & Coats $184,250."},
                ]
            }
        )
        patch_agent_models(app, llm)

    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(app_name=app.name, user_id="u1", session_id="s1")
    ev1 = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run async category aggregation.")]
            ),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    lid = next(str(next(iter(e.long_running_tool_ids))) for e in ev1 if e.long_running_tool_ids)
    resume = build_lro_resume_content(
        lid,
        "queue_bq_job",
        "bqjob-sol-001",
        [{"category": "Outerwear & Coats", "revenue_usd": 184250.0}],
    )
    _ev2 = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=resume,
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    sess = await runner.session_service.get_session(app_name=app.name, user_id="u1", session_id="s1")
    assert sess is not None
    failures = evaluate_expectations(
        {"long_running_resumed": True, "final_contains": ["184,250"]},
        events=list(sess.events),
        final_text=extract_final_text(list(sess.events)),
        state=dict(sess.state or {}),
    )
    assert not failures, f"LRO expectations failed: {failures}"
    if llm is not None:
        assert llm.turn_counter == 3
    print("[offline] l05_2 solution checks passed (3 LLM turns, long_running_resumed=True).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l05_2 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(_verify_solution(offline=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
