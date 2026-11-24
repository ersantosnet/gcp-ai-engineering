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
"""Full-duplex input_schema and output_schema validation for TheLook analyst requests."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


class TheLookQueryRequest(BaseModel):
    """Strict inbound request contract validated before any LLM call executes."""

    category: str = Field(..., min_length=2, description="TheLook product category to analyze.")
    lookback_days: int = Field(default=30, ge=1, le=365, description="Rolling analysis window in days.")
    include_returns: bool = Field(default=True, description="Include returned items in risk commentary.")


class TheLookQueryBrief(BaseModel):
    """Strict outbound brief contract persisted into session state."""

    category: str = Field(..., description="Validated TheLook product category.")
    window_days: int = Field(..., ge=1, le=365, description="Applied rolling window in days.")
    recommended_metric: str = Field(..., description="Primary KPI to compute for this request.")
    guardrail_note: str = Field(..., description="Query cost or governance reminder.")


root_agent = LlmAgent(
    name="thelook_contract_analyst",
    model=DEFAULT_MODEL,
    description="Validates structured TheLookQueryRequest JSON and emits a typed TheLookQueryBrief.",
    instruction=(
        "You are a typed TheLook analytics planner. Read the validated JSON request "
        "(category, lookback_days, include_returns) and return a TheLookQueryBrief JSON "
        "object recommending the primary KPI and a BigQuery maximum_bytes_billed guardrail."
    ),
    input_schema=TheLookQueryRequest,
    output_schema=TheLookQueryBrief,
    output_key="thelook_query_brief",
)
