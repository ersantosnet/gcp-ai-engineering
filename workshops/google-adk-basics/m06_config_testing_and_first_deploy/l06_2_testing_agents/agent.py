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
"""Deterministic TheLook margin analyst designed for pytest, adk eval, and adk test."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


def calculate_gross_margin(
    revenue_usd: float,
    cost_usd: float,
    tool_context: ToolContext,
) -> dict[str, float | str]:
    """Compute exact gross margin USD and percentage and persist `last_margin_pct` in state."""
    if revenue_usd <= 0:
        return {"error": "revenue_usd must be positive."}
    margin_usd = round(revenue_usd - cost_usd, 2)
    margin_pct = round((margin_usd / revenue_usd) * 100.0, 2)
    tool_context.state["last_margin_pct"] = margin_pct
    return {
        "revenue_usd": revenue_usd,
        "cost_usd": cost_usd,
        "margin_usd": margin_usd,
        "margin_pct": margin_pct,
    }


root_agent = LlmAgent(
    name="thelook_testable_analyst",
    model=DEFAULT_MODEL,
    description="Deterministic TheLook gross-margin analyst testable via pytest, adk eval, and adk test.",
    instruction=(
        "You are the TheLook financial analyst.\n"
        "Always call `calculate_gross_margin` when given revenue and cost figures, "
        "and report exact USD gross profit and percentage margin."
    ),
    tools=[calculate_gross_margin],
)
