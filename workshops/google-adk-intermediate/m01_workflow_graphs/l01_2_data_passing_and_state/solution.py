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
"""Reference solution for Lesson l01_2: Currency state propagation via parameter_binding='state'."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow, node
from google.genai import types

if __package__:
    from .agent import MODEL_ID
else:
    from agent import MODEL_ID


def normalize_with_currency(node_input: str, ctx: Context) -> Event:
    """Extract target_region, metric_window, and regional currency into session state."""
    upper = str(node_input).upper()
    region = "US" if "US" in upper else ("EU" if "EU" in upper else "GLOBAL")
    window = "7d" if "7D" in upper else "30d"
    currency = "USD" if region in {"US", "GLOBAL"} else "EUR"
    return Event(
        output=f"region={region};window={window};currency={currency}",
        state={"target_region": region, "metric_window": window, "currency": currency},
    )


@node(parameter_binding="state")
def format_currency_brief(
    target_region: str, metric_window: str, currency: str, kpi_draft: str
) -> Event:
    """Bind four state keys directly into function parameters."""
    brief = f"[{target_region} | {metric_window} | {currency}] {kpi_draft}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
        output=brief,
        state={"final_brief": brief},
    )


def build_currency_workflow() -> Workflow:
    """Construct the 3-node currency-aware data-passing Workflow."""
    drafter = LlmAgent(
        name="draft_currency_summary",
        model=MODEL_ID,
        instruction=(
            "ROLE:SOL_REGION_DRAFTER Draft a 1-sentence KPI note for {target_region} "
            "({metric_window}, {currency})."
        ),
        output_key="kpi_draft",
    )
    return Workflow(
        name="thelook_currency_data_passing_workflow",
        edges=[("START", normalize_with_currency, drafter, format_currency_brief)],
    )


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_currency_workflow()
    with offline_mode_context(offline):
        if offline:
            llm = ScriptedLlm(
                script_data={
                    "turns_by_agent": {
                        "ROLE:SOL_REGION_DRAFTER": [
                            {"text": "[offline] Outerwear & Coats led US 7d sales at $184,250."}
                        ]
                    }
                }
            )
            patch_agent_models(wf, llm)

        runner = InMemoryRunner(agent=wf, app_name="l01_2_solution")
        await runner.session_service.create_session(
            app_name="l01_2_solution", user_id="learner", session_id="s1"
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id="s1",
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text="Summarize US 7d revenue")],
                ),
                run_config=RunConfig(max_llm_calls=6),
            )
        ]
        session = await runner.session_service.get_session(
            app_name="l01_2_solution", user_id="learner", session_id="s1"
        )
        state = dict(session.state or {})
        final_text = extract_final_text(events)
        assert state["currency"] == "USD", f"Expected USD, got {state}"
        assert "[US | 7d | USD]" in state["final_brief"]
        assert "[US | 7d | USD]" in final_text
        print("[offline] [PASS] l01_2 solution verified currency state binding.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l01_2 reference solution.")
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
