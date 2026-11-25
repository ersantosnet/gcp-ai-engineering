# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l90_3_loop_agent."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models

if __package__:
    from . import agent as legacy_agent_mod
else:
    import agent as legacy_agent_mod


def migrate_loop_to_cyclic_workflow(
    name: str, drafter: Any, critic_fn: Any, refiner: Any, finisher: Any
) -> Workflow:
    """Convert a legacy `LoopAgent` into a cyclic ADK 2.15 `Workflow` driven by `Event(route=...)`."""
    return Workflow(
        name=name,
        edges=[
            ("START", drafter, critic_fn),
            (critic_fn, {"revise": refiner, "approved": finisher}),
            (refiner, critic_fn),
        ],
    )


async def _verify_solution(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    _ = legacy_agent_mod.root_agent  # Exercise legacy LoopAgent + exit_loop import

    drafter = LlmAgent(
        name="mig_sql_drafter",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_SQL_DRAFT Draft SQL.",
        output_key="sql_draft",
    )
    refiner = LlmAgent(
        name="mig_sql_refiner",
        model=cfg.gemini_model,
        instruction="ROLE:MIG_SQL_REFINE Add LIMIT to {sql_draft}.",
        output_key="sql_draft",
    )

    def sql_critic(node_input: str, ctx: Context) -> Event:
        attempts = int(ctx.state.get("attempts", 0)) + 1
        sql = str(ctx.state.get("sql_draft", node_input))
        ok = "limit" in sql.lower() or attempts >= 3
        return Event(
            output=sql,
            route="approved" if ok else "revise",
            state={"attempts": attempts},
        )

    def publish_sql(node_input: str, ctx: Context) -> Event:
        msg = f"[offline] Approved migrated SQL after {ctx.state.get('attempts')} pass(es): {ctx.state.get('sql_draft')}"
        return Event(
            content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
            output=msg,
        )

    wf = migrate_loop_to_cyclic_workflow(
        "migrated_thelook_loop_wf", drafter, sql_critic, refiner, publish_sql
    )
    if offline:
        patch_agent_models(
            wf,
            ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:MIG_SQL_DRAFT": [
                            {"text": "SELECT category, SUM(sale_price) FROM order_items GROUP BY category"}
                        ],
                        "ROLE:MIG_SQL_REFINE": [
                            {"text": "SELECT category, SUM(sale_price) FROM order_items GROUP BY category LIMIT 5"}
                        ],
                    }
                }
            ),
        )
    runner = InMemoryRunner(agent=wf, app_name="l90_3_solution")
    await runner.session_service.create_session(
        app_name="l90_3_solution", user_id="u1", session_id="s1"
    )
    events = [
        e
        async for e in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Run migrated cyclic workflow.")]
            ),
            run_config=RunConfig(max_llm_calls=8),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name="l90_3_solution", user_id="u1", session_id="s1"
    )
    assert sess is not None and sess.state.get("attempts") == 2
    assert "LIMIT 5" in extract_final_text(events)
    print("[offline] l90_3 solution checks passed (LoopAgent migrated to cyclic Workflow in 2 passes).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l90_3 migration solution.")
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
