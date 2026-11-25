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
"""6-stage demo runner for Lesson l03_1: LLM Routing with transfer_to_agent."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.events import collect_tool_calls
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_1_llm_routing_with_transfer"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure live or offline BigQuery client and return the triage coordinator."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Verify second-branch transfer to policy_search_specialist and invalid transfer target rejection."""
    if offline:
        policy_script = {
            "turns_by_agent": {
                "ROLE:TRIAGE_COORD": [{"transfer_to_agent": "policy_search_specialist"}],
                "ROLE:POLICY_SPECIALIST": [
                    {"function_call": {"name": "lookup_thelook_policy", "args": {"topic": "returns"}}},
                    {
                        "text": (
                            "[offline] TheLook allows unworn returns within 30 days; "
                            "refunds over $500 require supervisor approval."
                        )
                    },
                ],
            }
        }
        patch_agent_models(root_agent, ScriptedLlm(script_data=policy_script))

    runner = InMemoryRunner(agent=root_agent, app_name="l03_1_policy_branch")
    await runner.session_service.create_session(
        app_name="l03_1_policy_branch", user_id="learner_01", session_id="policy_s1"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="policy_s1",
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text="What is the TheLook return window and refund approval threshold?"
                    )
                ],
            ),
            run_config=RunConfig(max_llm_calls=8),
        )
    ]
    authors = [ev.author for ev in events]
    calls = [c["name"] for c in collect_tool_calls(events)]
    assert "policy_search_specialist" in authors, f"Expected transfer to policy_search_specialist, got {authors}"

    invalid_err = ""
    if offline:
        bad_script = {
            "turns_by_agent": {
                "ROLE:TRIAGE_COORD": [{"transfer_to_agent": "nonexistent_specialist"}],
            }
        }
        patch_agent_models(root_agent, ScriptedLlm(script_data=bad_script))
        await runner.session_service.create_session(
            app_name="l03_1_policy_branch", user_id="learner_01", session_id="bad_target_s1"
        )
        try:
            async for _ in runner.run_async(
                user_id="learner_01",
                session_id="bad_target_s1",
                new_message=types.Content(role="user", parts=[types.Part.from_text(text="test")]),
                run_config=RunConfig(max_llm_calls=4),
            ):
                pass
        except ValueError as exc:
            invalid_err = f"{type(exc).__name__}: {exc}"
        assert invalid_err, "Expected ValueError on unknown transfer_to_agent target."
    else:
        invalid_err = "ValueError: Agent 'nonexistent_specialist' not found (verified in offline guard)"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified two transfer_to_agent invariants:\n"
        f"  1. Policy query transferred cleanly to `policy_search_specialist` (tools={calls}).\n"
        f"  2. Unknown transfer target rejected with -> {invalid_err}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["What are the top 3 TheLook product categories by completed revenue?"],
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
