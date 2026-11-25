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
"""Reference solution for Lesson l01_1: 3-stage sequential Workflow with Markdown formatter."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow
from google.genai import types

if __package__:
    from .agent import MODEL_ID, configure_clients, extract_thelook_kpis
else:
    from agent import MODEL_ID, configure_clients, extract_thelook_kpis


def format_markdown_header(node_input: str, ctx: Context) -> Event:
    """Wrap `kpi_brief` with a standardized executive Markdown title."""
    brief = str(ctx.state.get("kpi_brief", node_input))
    formatted = f"# TheLook Daily KPI Brief\n\n{brief}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=formatted)]),
        output=formatted,
        state={"formatted_brief": formatted},
    )


def build_three_stage_workflow() -> Workflow:
    """Build the 3-node sequential Workflow over fresh narrator and formatter nodes."""
    narrator = LlmAgent(
        name="narrate_kpi_brief_sol",
        model=MODEL_ID,
        description="Summarizes extracted TheLook KPIs.",
        instruction=(
            "ROLE:SOL_NARRATOR Summarize the BigQuery extract in 2 concise bullets:\n{kpi_extract}"
        ),
        output_key="kpi_brief",
    )
    return Workflow(
        name="thelook_three_stage_kpi_workflow",
        description="Three-stage sequential KPI extract, narration, and Markdown header workflow.",
        edges=[("START", extract_thelook_kpis, narrator, format_markdown_header)],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_three_stage_workflow()
    ctx = offline_mode_context(True) if offline else offline_mode_context(False)
    with ctx:
        configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_NARRATOR": [
                            {
                                "text": (
                                    "[offline] - Outerwear & Coats led revenue ($184,250).\n"
                                    "- Jeans ranked second ($128,410.50)."
                                )
                            }
                        ]
                    }
                }
            )
            patch_agent_models(wf, llm)

        runner = InMemoryRunner(agent=wf, app_name="l01_1_solution")
        await runner.session_service.create_session(
            app_name="l01_1_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text="Generate the 3-stage TheLook KPI brief.")],
                ),
                run_config=RunConfig(max_llm_calls=6),
            )
        ]
        session = await runner.session_service.get_session(
            app_name="l01_1_solution", user_id="learner", session_id="s1"
        )
        state = dict(session.state or {})
        final_text = extract_final_text(events)
        assert "kpi_brief" in state, f"Missing kpi_brief in state: {state}"
        assert "formatted_brief" in state, f"Missing formatted_brief in state: {state}"
        assert state["formatted_brief"].startswith("# TheLook Daily KPI Brief")
        assert "# TheLook Daily KPI Brief" in final_text
        print("[offline] [PASS] l01_1 solution verified 3-stage sequential Workflow.")


def run_checks(offline: bool = True) -> None:
    """Run synchronous verification wrapper."""
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l01_1 reference solution.")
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
