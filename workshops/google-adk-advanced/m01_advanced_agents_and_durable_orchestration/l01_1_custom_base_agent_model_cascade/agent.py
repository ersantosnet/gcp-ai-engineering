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
"""Lesson l01_1: Custom BaseAgent implementing a 3-tier Vertex AI model cascade."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
from google.adk.events import Event, EventActions

LITE_MODEL = os.getenv("GEMINI_LITE_MODEL", "").strip() or "gemini-3.5-flash-lite"
FLASH_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "").strip() or "gemini-4-argon"

lite_analyst = LlmAgent(
    name="thelook_lite_analyst",
    model=LITE_MODEL,
    instruction=(
        "[TIER:LITE] Answer simple TheLook catalog lookups concisely. "
        "If the request asks for multi-step KPI reasoning or cohort elasticity, reply strictly with ESCALATE_FLASH."
    ),
)

flash_analyst = LlmAgent(
    name="thelook_flash_analyst",
    model=FLASH_MODEL,
    instruction=(
        "[TIER:FLASH] Answer standard TheLook SQL and category KPI synthesis queries. "
        "If the request asks for multi-quarter cohort LTV elasticity or executive anomaly attribution, reply strictly with ESCALATE_PRO."
    ),
)

pro_analyst = LlmAgent(
    name="thelook_pro_analyst",
    model=PRO_MODEL,
    instruction=(
        "[TIER:PRO] Provide a rigorous executive TheLook cohort LTV elasticity breakdown "
        "comparing Outerwear & Coats versus Jeans with concrete actionable recommendations."
    ),
)


class TheLookCascadeAgent(BaseAgent):
    """Deterministic 3-tier model cascade (Flash-Lite -> Flash -> Argon) with persisted state_delta."""

    lite_agent: LlmAgent
    flash_agent: LlmAgent
    pro_agent: LlmAgent

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        trace: list[str] = []
        tiers = (
            ("lite", self.lite_agent, "ESCALATE_FLASH"),
            ("flash", self.flash_agent, "ESCALATE_PRO"),
        )
        for stage, tier_agent, marker in tiers:
            trace.append(stage)
            buffered = [ev async for ev in tier_agent.run_async(ctx)]
            text = "".join(
                part.text
                for ev in buffered
                if ev.content and ev.content.parts
                for part in ev.content.parts
                if getattr(part, "text", None)
            )
            if marker not in text:
                yield Event(
                    author=self.name,
                    actions=EventActions(state_delta={"selected_tier": stage, "cascade_trace": list(trace)}),
                )
                for ev in buffered:
                    yield ev
                return
        trace.append("pro")
        yield Event(
            author=self.name,
            actions=EventActions(state_delta={"selected_tier": "pro", "cascade_trace": list(trace)}),
        )
        async for ev in self.pro_agent.run_async(ctx):
            yield ev


root_agent = TheLookCascadeAgent(
    name="thelook_model_cascade",
    description="Deterministic 3-tier Vertex AI model cascade for TheLook Stage 3 analytics.",
    lite_agent=lite_analyst,
    flash_agent=flash_analyst,
    pro_agent=pro_analyst,
    sub_agents=[lite_analyst, flash_analyst, pro_analyst],
)
