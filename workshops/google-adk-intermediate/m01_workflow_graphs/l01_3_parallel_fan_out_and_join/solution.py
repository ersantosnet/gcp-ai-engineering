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
"""Reference solution for Lesson l01_3: 2-branch tuple fan-out into JoinNode."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import JoinNode, Workflow
from google.genai import types
from pydantic import BaseModel

if __package__:
    from .agent import MODEL_ID
else:
    from agent import MODEL_ID


class TwoBranchMetric(BaseModel):
    """Structured metric schema emitted by each parallel branch."""

    branch_name: str
    value: str


def build_two_branch_join_workflow() -> Workflow:
    """Build a 2-branch tuple fan-out Workflow synchronized through JoinNode."""
    branch_sales = LlmAgent(
        name="branch_sales",
        model=MODEL_ID,
        instruction="ROLE:SOL_SALES Emit TwoBranchMetric JSON for sales.",
        output_schema=TwoBranchMetric,
        output_key="sales_metric",
    )
    branch_returns = LlmAgent(
        name="branch_returns",
        model=MODEL_ID,
        instruction="ROLE:SOL_RETURNS Emit TwoBranchMetric JSON for returns.",
        output_schema=TwoBranchMetric,
        output_key="returns_metric",
    )
    join_two = JoinNode(name="join_two_branches")
    return Workflow(
        name="two_branch_join_solution",
        max_concurrency=2,
        edges=[("START", (branch_sales, branch_returns), join_two)],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_two_branch_join_workflow()
    with offline_mode_context(offline):
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_SALES": [{"json": {"branch_name": "sales", "value": "$184,250"}}],
                        "ROLE:SOL_RETURNS": [{"json": {"branch_name": "returns", "value": "33.3%"}}],
                    }
                }
            )
            patch_agent_models(wf, llm)

        runner = InMemoryRunner(agent=wf, app_name="l01_3_solution")
        await runner.session_service.create_session(
            app_name="l01_3_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user", parts=[types.Part.from_text(text="Run 2-branch KPI join.")]
                ),
                run_config=RunConfig(max_llm_calls=6),
            )
        ]
        join_dicts = [
            ev.output
            for ev in events
            if isinstance(getattr(ev, "output", None), dict)
            and set(ev.output.keys()) == {"branch_sales", "branch_returns"}
        ]
        assert len(join_dicts) == 1, f"Expected JoinNode 2-key dict, events={events}"
        print("[offline] [PASS] l01_3 solution verified 2-branch tuple fan-out and JoinNode dict.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l01_3 reference solution.")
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
