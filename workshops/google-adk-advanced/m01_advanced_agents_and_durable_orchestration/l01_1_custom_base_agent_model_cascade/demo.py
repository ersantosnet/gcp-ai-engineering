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
"""6-stage demo runner for Lesson l01_1: Custom BaseAgent 3-Tier Model Cascade."""

from __future__ import annotations

import sys
from collections.abc import AsyncGenerator, Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent, RunConfig
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_1_custom_base_agent_model_cascade"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the 3-tier custom BaseAgent cascade."""
    cfg.apply_warning_free_env()
    return root_agent


async def run_cascade_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute the 3-tier model cascade with an elevated max_llm_calls guardrail."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="cascade_session"
    )
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="cascade_session",
            new_message=msg,
            run_config=effective_run_config,
        ):
            events.append(ev)

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="cascade_session"
    )
    state = dict(getattr(session, "state", None) or {})
    final_events = [ev for ev in events if ev.is_final_response()]
    return {
        "events": events,
        "state": state,
        "extra": {"final_event_count": len(final_events)},
    }


class _DirectStateMutatingAgent(BaseAgent):
    """Anti-pattern probe: mutates ctx.session.state directly without EventActions(state_delta=...)."""

    worker: LlmAgent

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        ctx.session.state["selected_tier"] = "lite_lost_on_persist"
        async for ev in self.worker.run_async(ctx):
            yield ev


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove direct ctx.session.state mutation inside BaseAgent is lost without state_delta."""
    probe_worker = LlmAgent(
        name="thelook_probe_worker",
        model=cfg.gemini_lite_model,
        instruction="Reply in one short sentence confirming Outerwear & Coats is a valid TheLook category.",
    )
    broken_agent = _DirectStateMutatingAgent(
        name="broken_direct_mutation_cascade",
        description="Demonstrates why EventActions(state_delta=...) is required in BaseAgent.",
        worker=probe_worker,
        sub_agents=[probe_worker],
    )
    if offline:
        patch_agent_models(
            broken_agent,
            ScriptedLlm(
                script_data={
                    "turns": [{"text": "[offline] Outerwear & Coats is a valid TheLook category."}]
                }
            ),
        )
    else:
        bind_live_model_locations(broken_agent, cfg)

    runner = InMemoryRunner(agent=broken_agent, app_name=f"{LESSON_NAME}_break_it")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_break_it", user_id="op_01", session_id="probe_s1"
    )
    async for _ev in runner.run_async(
        user_id="op_01",
        session_id="probe_s1",
        new_message=types.Content(
            role="user", parts=[types.Part.from_text(text="Verify Outerwear & Coats.")]
        ),
        run_config=RunConfig(max_llm_calls=6),
    ):
        pass

    persisted = await runner.session_service.get_session(
        app_name=f"{LESSON_NAME}_break_it", user_id="op_01", session_id="probe_s1"
    )
    persisted_state = dict(getattr(persisted, "state", None) or {})
    lost_key = "selected_tier" not in persisted_state
    assert lost_key, f"Expected direct mutation NOT to persist, got {persisted_state!r}"
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified BaseAgent state persistence contract:\n"
        f"  Direct `ctx.session.state['selected_tier'] = ...` persisted to get_session(): {not lost_key}\n"
        "  Fix: always emit `Event(author=self.name, actions=EventActions(state_delta={...}))` "
        "and register child agents in `sub_agents=[...]`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Run a multi-quarter cohort LTV elasticity breakdown across TheLook Outerwear & Coats vs Jeans."
        ],
        runner_fn=run_cascade_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
