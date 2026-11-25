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
"""Reference solution for Lesson l03_1: 3-specialist coordinator with inventory_specialist."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.events import collect_tool_calls, extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import MODEL_ID, lookup_thelook_policy, query_thelook_revenue
else:
    from agent import MODEL_ID, lookup_thelook_policy, query_thelook_revenue


def check_category_stock(category: str) -> dict[str, Any]:
    """Return sample TheLook distribution center stock counts for a product category."""
    stock_map = {"Outerwear & Coats": 412, "Jeans": 685, "Sweaters": 290}
    return {"category": category, "units_available": stock_map.get(category, 150)}


def build_three_specialist_coordinator() -> LlmAgent:
    """Build a 3-specialist coordinator isolating inventory_specialist from peer transfers."""
    bq_spec = LlmAgent(
        name="sol_bq_specialist",
        model=MODEL_ID,
        description="Answers TheLook revenue and order KPI questions.",
        instruction="ROLE:SOL_BQ Answer KPI questions via query_thelook_revenue.",
        tools=[query_thelook_revenue],
    )
    policy_spec = LlmAgent(
        name="sol_policy_specialist",
        model=MODEL_ID,
        description="Answers TheLook return policy and SLA questions.",
        instruction="ROLE:SOL_POLICY Answer policy questions via lookup_thelook_policy.",
        tools=[lookup_thelook_policy],
    )
    inventory_spec = LlmAgent(
        name="inventory_specialist",
        model=MODEL_ID,
        description="Checks warehouse inventory stock levels for TheLook product categories.",
        instruction="ROLE:SOL_INVENTORY Check stock using check_category_stock and answer concisely.",
        tools=[check_category_stock],
        disallow_transfer_to_peers=True,
    )
    return LlmAgent(
        name="thelook_three_specialist_coordinator",
        model=MODEL_ID,
        description="Routes KPI, policy, and warehouse inventory questions to specialists.",
        instruction=(
            "ROLE:SOL_COORD Transfer revenue questions to sol_bq_specialist, policy questions "
            "to sol_policy_specialist, and stock questions to inventory_specialist."
        ),
        sub_agents=[bq_spec, policy_spec, inventory_spec],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    coord = build_three_specialist_coordinator()
    inv = next(s for s in coord.sub_agents if s.name == "inventory_specialist")
    assert inv.disallow_transfer_to_peers is True

    with offline_mode_context(offline):
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_COORD": [{"transfer_to_agent": "inventory_specialist"}],
                        "ROLE:SOL_INVENTORY": [
                            {
                                "function_call": {
                                    "name": "check_category_stock",
                                    "args": {"category": "Outerwear & Coats"},
                                }
                            },
                            {
                                "text": "[offline] Outerwear & Coats has 412 units available in warehouse stock."
                            },
                        ],
                    }
                }
            )
            patch_agent_models(coord, llm)

        runner = InMemoryRunner(agent=coord, app_name="l03_1_solution")
        await runner.session_service.create_session(
            app_name="l03_1_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text="How many Outerwear & Coats units are in stock?")],
                ),
                run_config=RunConfig(max_llm_calls=8),
            )
        ]
        authors = [ev.author for ev in events]
        tools = [c["name"] for c in collect_tool_calls(events)]
        final_text = extract_final_text(events)
        assert "inventory_specialist" in authors, f"Expected inventory_specialist in {authors}"
        assert "transfer_to_agent" in tools and "check_category_stock" in tools
        assert "412" in final_text
        print("[offline] [PASS] l03_1 solution verified transfer_to_agent routing to inventory_specialist.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l03_1 reference solution.")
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
