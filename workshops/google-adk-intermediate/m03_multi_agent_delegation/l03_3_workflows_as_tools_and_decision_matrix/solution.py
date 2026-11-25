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
"""Reference solution for Lesson l03_3: Wrapping a 2-step Workflow as NodeTool."""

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
from google.adk.workflow import Workflow
from google.genai import types
from pydantic import BaseModel

if __package__:
    from .agent import MODEL_ID
else:
    from agent import MODEL_ID


class RegionMetricInput(BaseModel):
    """Typed NodeTool argument contract."""

    region: str


def fetch_region_snapshot(node_input: RegionMetricInput) -> dict[str, Any]:
    """Return a deterministic regional TheLook KPI snapshot."""
    snapshots = {
        "US": {"region": "US", "revenue_usd": 184250.0, "orders": 1420},
        "EU": {"region": "EU", "revenue_usd": 112400.0, "orders": 910},
    }
    return snapshots.get(node_input.region.upper(), {"region": node_input.region, "revenue_usd": 50000.0, "orders": 400})


def build_node_tool_orchestrator() -> LlmAgent:
    """Wrap a 2-step Workflow natively as a NodeTool inside an LlmAgent."""
    writer = LlmAgent(
        name="sol_region_writer",
        model=MODEL_ID,
        instruction="ROLE:SOL_REGION_WRITER Summarize the regional TheLook metrics concisely.",
    )
    wf = Workflow(
        name="region_snapshot_workflow",
        description="Deterministic 2-step regional KPI extract and summary workflow.",
        input_schema=RegionMetricInput,
        edges=[("START", fetch_region_snapshot, writer)],
    )
    return LlmAgent(
        name="sol_node_tool_orchestrator",
        model=MODEL_ID,
        instruction="ROLE:SOL_ORCH Call region_snapshot_workflow and present the summary.",
        tools=[wf],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    orch = build_node_tool_orchestrator()
    assert type(orch.tools[0]).__name__ == "NodeTool", f"Expected NodeTool, got {type(orch.tools[0])}"

    with offline_mode_context(offline):
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_ORCH": [
                            {
                                "function_call": {
                                    "name": "region_snapshot_workflow",
                                    "args": {"region": "US"},
                                }
                            },
                            {"text": "[offline] US snapshot: $184,250.00 across 1,420 orders."},
                        ],
                        "ROLE:SOL_REGION_WRITER": [
                            {"text": "[offline] US generated $184,250.00 across 1,420 orders."}
                        ],
                    }
                }
            )
            patch_agent_models(orch, llm)

        runner = InMemoryRunner(agent=orch, app_name="l03_3_solution")
        await runner.session_service.create_session(
            app_name="l03_3_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user", parts=[types.Part.from_text(text="Summarize US TheLook KPIs.")]
                ),
                run_config=RunConfig(max_llm_calls=8),
            )
        ]
        called = [c["name"] for c in collect_tool_calls(events)]
        final_text = extract_final_text(events)
        assert "region_snapshot_workflow" in called
        assert "184,250" in final_text
        print("[offline] [PASS] l03_3 solution verified Workflow wrapped natively as NodeTool.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l03_3 reference solution.")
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
