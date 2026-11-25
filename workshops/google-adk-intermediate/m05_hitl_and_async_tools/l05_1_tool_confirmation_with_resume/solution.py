# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l05_1_tool_confirmation_with_resume."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models


def build_cost_gate_predicate(
    dry_run_fn: Callable[[str], int], *, threshold_bytes: int = 50_000_000
) -> Callable[[str], bool]:
    """Return a dynamic `require_confirmation` predicate comparing dry-run bytes against threshold."""

    def needs_confirm(sql: str) -> bool:
        return int(dry_run_fn(sql)) > threshold_bytes

    return needs_confirm


def build_confirmation_resume_content(confirm_call_id: str, *, confirmed: bool) -> types.Content:
    """Build the exact ADK 2.15 Turn-2 `FunctionResponse` resuming `adk_request_confirmation`."""
    return types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=confirm_call_id,
                    name="adk_request_confirmation",
                    response={"confirmed": bool(confirmed)},
                )
            )
        ],
    )


async def _verify_solution(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    bq = FakeBigQueryClient(project=cfg.project_id)
    predicate = build_cost_gate_predicate(bq.dry_run_bytes, threshold_bytes=50_000_000)
    assert predicate("SELECT * FROM orders LIMIT 5") is False
    assert predicate("SELECT * FROM order_items CROSS JOIN products") is True

    calls: list[str] = []

    def run_sql(sql: str) -> dict[str, Any]:
        calls.append(sql)
        return {"status": "EXECUTED", "bytes": bq.dry_run_bytes(sql)}

    agent = LlmAgent(
        name="sol_hitl_agent",
        model=cfg.gemini_model,
        instruction="ROLE:SOL_HITL Execute run_sql when requested.",
        tools=[FunctionTool(func=run_sql, require_confirmation=predicate)],
    )
    app = App(
        name="l05_1_solution",
        root_agent=agent,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )
    if offline:
        patch_agent_models(
            app,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {
                            "function_call": {
                                "name": "run_sql",
                                "args": {"sql": "SELECT * FROM order_items CROSS JOIN products"},
                            }
                        },
                        {"text": "[offline] Expensive query approved and completed."},
                    ]
                }
            ),
        )
    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(app_name=app.name, user_id="u1", session_id="s1")
    ev1 = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run cross join scan.")]
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    assert len(calls) == 0, "Tool must pause before execution!"
    cid = next(
        p.function_call.id
        for e in ev1
        for p in (e.content.parts if e.content else []) or []
        if p.function_call and p.function_call.name == "adk_request_confirmation"
    )
    inv = next(e.invocation_id for e in ev1 if e.invocation_id)
    resume = build_confirmation_resume_content(cid, confirmed=True)
    _ev2 = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            invocation_id=inv,
            new_message=resume,
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    assert len(calls) == 1
    print("[offline] l05_1 solution checks passed (paused before execution, resumed on confirmed=True).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l05_1 solution.")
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
