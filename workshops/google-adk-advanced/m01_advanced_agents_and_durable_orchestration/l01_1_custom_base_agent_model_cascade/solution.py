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
"""Reference solution for Lesson l01_1: Budget-Aware BaseAgent Model Cascade."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import AsyncGenerator

from adk_lab.config import AdkLabConfig
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent, RunConfig
from google.adk.events import Event, EventActions
from google.adk.runners import InMemoryRunner
from google.genai import types

TIER_ORDER: tuple[str, ...] = ("lite", "flash", "pro")


class BudgetAwareCascadeAgent(BaseAgent):
    """3-tier cascade enforcing an explicit `max_tier` ceiling (`lite`, `flash`, or `pro`)."""

    lite_agent: LlmAgent
    flash_agent: LlmAgent
    pro_agent: LlmAgent
    max_tier: str = "pro"

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        ceiling_idx = TIER_ORDER.index(self.max_tier)
        tiers = (
            ("lite", self.lite_agent, "ESCALATE_FLASH"),
            ("flash", self.flash_agent, "ESCALATE_PRO"),
            ("pro", self.pro_agent, ""),
        )
        trace: list[str] = []
        for idx, (stage, tier_agent, marker) in enumerate(tiers):
            trace.append(stage)
            buffered = [ev async for ev in tier_agent.run_async(ctx)]
            text = "".join(
                part.text
                for ev in buffered
                if ev.content and ev.content.parts
                for part in ev.content.parts
                if getattr(part, "text", None)
            )
            wants_escalation = bool(marker) and (marker in text)
            if not wants_escalation or idx >= ceiling_idx:
                yield Event(
                    author=self.name,
                    actions=EventActions(
                        state_delta={
                            "selected_tier": stage,
                            "cascade_trace": list(trace),
                            "capped": wants_escalation and idx >= ceiling_idx,
                        }
                    ),
                )
                for ev in buffered:
                    yield ev
                return


def build_budget_aware_cascade(max_tier: str = "pro") -> BudgetAwareCascadeAgent:
    """Build a budget-capped 3-tier BaseAgent cascade for TheLook analytics."""
    norm = max_tier.strip().lower()
    if norm not in TIER_ORDER:
        raise ValueError(f"Unsupported max_tier={max_tier!r}; expected one of {TIER_ORDER}.")
    lite = LlmAgent(
        name="sol_lite_analyst",
        model=os.getenv("GEMINI_LITE_MODEL", "").strip() or "gemini-3.5-flash-lite",
        instruction="[TIER:LITE] Answer simple queries or reply ESCALATE_FLASH.",
    )
    flash = LlmAgent(
        name="sol_flash_analyst",
        model=os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash",
        instruction="[TIER:FLASH] Answer standard KPIs or reply ESCALATE_PRO.",
    )
    pro = LlmAgent(
        name="sol_pro_analyst",
        model=os.getenv("GEMINI_PRO_MODEL", "").strip() or "gemini-4-argon",
        instruction="[TIER:PRO] Perform deep cohort LTV elasticity synthesis.",
    )
    return BudgetAwareCascadeAgent(
        name=f"thelook_budget_cascade_{norm}",
        description=f"Budget-aware TheLook model cascade capped at {norm}.",
        lite_agent=lite,
        flash_agent=flash,
        pro_agent=pro,
        max_tier=norm,
        sub_agents=[lite, flash, pro],
    )


async def _run_case(max_tier: str) -> dict[str, object]:
    cascade = build_budget_aware_cascade(max_tier=max_tier)
    patch_agent_models(
        cascade,
        ScriptedLlm(
            script_data={
                "turns_by_agent": {
                    "[TIER:LITE]": [{"text": "ESCALATE_FLASH"}],
                    "[TIER:FLASH]": [{"text": "ESCALATE_PRO"}],
                    "[TIER:PRO]": [{"text": "[offline] Pro cohort LTV synthesis complete."}],
                }
            }
        ),
    )
    runner = InMemoryRunner(agent=cascade, app_name=f"sol_l01_1_{max_tier}")
    await runner.session_service.create_session(
        app_name=f"sol_l01_1_{max_tier}", user_id="u1", session_id="s1"
    )
    final_count = 0
    async for ev in runner.run_async(
        user_id="u1",
        session_id="s1",
        new_message=types.Content(
            role="user", parts=[types.Part.from_text(text="Compute multi-quarter LTV elasticity.")]
        ),
        run_config=RunConfig(max_llm_calls=12),
    ):
        if ev.is_final_response():
            final_count += 1
    assert final_count >= 1
    sess = await runner.session_service.get_session(
        app_name=f"sol_l01_1_{max_tier}", user_id="u1", session_id="s1"
    )
    return dict(getattr(sess, "state", None) or {})


async def run_checks() -> None:
    """Assert `max_tier='flash'` caps escalation while `max_tier='pro'` reaches Pro."""
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    flash_state = await _run_case("flash")
    assert flash_state["selected_tier"] == "flash", f"Unexpected flash state: {flash_state}"
    assert flash_state["cascade_trace"] == ["lite", "flash"]
    assert flash_state["capped"] is True

    pro_state = await _run_case("pro")
    assert pro_state["selected_tier"] == "pro", f"Unexpected pro state: {pro_state}"
    assert pro_state["cascade_trace"] == ["lite", "flash", "pro"]
    assert pro_state["capped"] is False
    print("[offline] l01_1 solution checks passed (flash cap + uncapped pro cascade verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l01_1 solution.")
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
        asyncio.run(run_checks())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
