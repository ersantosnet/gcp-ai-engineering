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
"""Reference solution for Lesson l01_5: Tightened 20 MB dry-run cyclic SQL refinement."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

if __package__:
    from .agent import (
        MODEL_ID,
        _estimate_dry_run_bytes,
        _strip_sql_fences,
        configure_clients,
        publish_approved_sql,
    )
else:
    from agent import (
        MODEL_ID,
        _estimate_dry_run_bytes,
        _strip_sql_fences,
        configure_clients,
        publish_approved_sql,
    )


def build_tight_budget_loop(max_bytes: int = 20_000_000) -> Workflow:
    """Build a cyclic SQL refinement Workflow enforcing `max_bytes` with `output_key` fix."""
    drafter = LlmAgent(
        name="sol_sql_drafter",
        model=MODEL_ID,
        instruction="ROLE:SOL_DRAFTER Output raw BigQuery SQL for TheLook categories.",
        output_key="current_sql",
    )
    refiner = LlmAgent(
        name="sol_sql_refiner",
        model=MODEL_ID,
        instruction="ROLE:SOL_REFINER Fix SQL:\n{current_sql}\nFeedback: {critic_feedback}",
        output_key="current_sql",
    )

    def tight_dry_run_critic(node_input: str, ctx: Context) -> Event:
        attempts = int(ctx.state.get("loop_attempts", 0)) + 1
        sql = _strip_sql_fences(str(ctx.state.get("current_sql", node_input)))
        est_bytes = _estimate_dry_run_bytes(sql)
        passed = est_bytes <= max_bytes
        route = "approved" if (passed or attempts >= 3) else "revise"
        feedback = "PASS" if passed else f"Estimated {est_bytes:,} B > {max_bytes:,} B cap."
        return Event(
            output=f"attempt={attempts};route={route}",
            route=route,
            state={
                "current_sql": sql,
                "loop_attempts": attempts,
                "estimated_bytes": est_bytes,
                "critic_feedback": feedback,
            },
        )

    return Workflow(
        name="tight_budget_sql_loop_solution",
        edges=[
            ("START", drafter, tight_dry_run_critic),
            (tight_dry_run_critic, {"revise": refiner, "approved": publish_approved_sql}),
            (refiner, tight_dry_run_critic),
        ],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_tight_budget_loop(max_bytes=20_000_000)
    with offline_mode_context(offline):
        configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_DRAFTER": [
                            {
                                "text": (
                                    "SELECT * FROM `bigquery-public-data.thelook_ecommerce.order_items` "
                                    "CROSS JOIN `bigquery-public-data.thelook_ecommerce.products`"
                                )
                            }
                        ],
                        "ROLE:SOL_REFINER": [
                            {
                                "text": (
                                    "SELECT p.category, SUM(oi.sale_price) AS rev "
                                    "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
                                    "JOIN `bigquery-public-data.thelook_ecommerce.products` p "
                                    "ON oi.product_id = p.id GROUP BY p.category LIMIT 5"
                                )
                            }
                        ],
                    }
                }
            )
            patch_agent_models(wf, llm)

        runner = InMemoryRunner(agent=wf, app_name="l01_5_solution")
        await runner.session_service.create_session(
            app_name="l01_5_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user", parts=[types.Part.from_text(text="Draft top 5 category SQL.")]
                ),
                run_config=RunConfig(max_llm_calls=8),
            )
        ]
        routes = [
            ev.actions.route
            for ev in events
            if getattr(ev, "actions", None) is not None and ev.actions.route is not None
        ]
        session = await runner.session_service.get_session(
            app_name="l01_5_solution", user_id="learner", session_id="s1"
        )
        state = dict(session.state or {})
        assert routes == ["revise", "approved"], f"Expected ['revise', 'approved'], got {routes}"
        assert state["loop_attempts"] == 2
        assert state["estimated_bytes"] == 14_500_000
        assert "GROUP BY" in state["current_sql"]
        print("[offline] [PASS] l01_5 solution verified 2-pass revise -> approved cyclic refinement.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l01_5 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
