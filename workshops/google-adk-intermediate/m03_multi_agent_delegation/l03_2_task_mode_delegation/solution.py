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
"""Reference solution for Lesson l03_2: mode='task' leaf worker `kpi_threshold_worker`."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from adk_lab.events import collect_tool_calls, extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel

if __package__:
    from .agent import MODEL_ID
else:
    from agent import MODEL_ID


class ThresholdCheckInput(BaseModel):
    """Typed task input contract for KPI return-rate threshold evaluation."""

    category: str
    return_rate_pct: float


class ThresholdCheckOutput(BaseModel):
    """Typed finish_task completion contract."""

    status: str
    breached: bool
    action: str


def build_threshold_task_coordinator() -> LlmAgent:
    """Build a coordinator delegating to isolated leaf worker `kpi_threshold_worker`."""
    worker = LlmAgent(
        name="kpi_threshold_worker",
        model=MODEL_ID,
        description="Evaluates whether a TheLook category return rate breaches the 15% SLA ceiling.",
        instruction=(
            "ROLE:SOL_THRESHOLD_WORKER Evaluate whether return_rate_pct > 15.0 and call "
            "finish_task with status, breached, and action."
        ),
        mode="task",
        input_schema=ThresholdCheckInput,
        output_schema=ThresholdCheckOutput,
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )
    return LlmAgent(
        name="thelook_threshold_coordinator",
        model=MODEL_ID,
        description="Delegates structured return-rate checks to kpi_threshold_worker.",
        instruction="ROLE:SOL_THRESHOLD_COORD Call kpi_threshold_worker and report its verdict.",
        sub_agents=[worker],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    coord = build_threshold_task_coordinator()
    worker = coord.sub_agents[0]
    assert type(worker._llm_flow).__name__ == "SingleFlow"
    assert "kpi_threshold_worker" in [getattr(t, "name", "") for t in coord.tools]

    with offline_mode_context(offline):
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_THRESHOLD_COORD": [
                            {
                                "function_call": {
                                    "name": "kpi_threshold_worker",
                                    "args": {"category": "Jeans", "return_rate_pct": 21.5},
                                }
                            },
                            {"text": "[offline] Jeans breached the 15% return-rate ceiling (21.5%)."},
                        ],
                        "ROLE:SOL_THRESHOLD_WORKER": [
                            {
                                "function_call": {
                                    "name": "finish_task",
                                    "args": {
                                        "status": "BREACH",
                                        "breached": True,
                                        "action": "Inspect Jeans sizing feedback",
                                    },
                                }
                            }
                        ],
                    }
                }
            )
            patch_agent_models(coord, llm)

        runner = InMemoryRunner(agent=coord, app_name="l03_2_solution")
        await runner.session_service.create_session(
            app_name="l03_2_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text="Check Jeans return rate of 21.5%.")],
                ),
                run_config=RunConfig(max_llm_calls=8),
            )
        ]
        called = [c["name"] for c in collect_tool_calls(events)]
        final_text = extract_final_text(events)
        assert "kpi_threshold_worker" in called and "finish_task" in called
        assert "transfer_to_agent" not in called
        assert "21.5%" in final_text
        print("[offline] [PASS] l03_2 solution verified mode='task' worker-name delegation and finish_task.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l03_2 reference solution.")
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
