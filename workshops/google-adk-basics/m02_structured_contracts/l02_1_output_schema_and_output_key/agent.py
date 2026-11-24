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
"""TheLook KPI row extraction combining output_schema, output_key, and a typed tool."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

THELOOK_BENCHMARKS: dict[str, dict[str, float | int | str]] = {
    "outerwear & coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
    "jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 11.2},
    "sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 9.1},
}


class TheLookCategoryKpiRow(BaseModel):
    """BigQuery-compatible KPI summary row for a TheLook product category."""

    category: str = Field(..., description="TheLook product category name.")
    orders: int = Field(..., ge=0, description="Total completed order count.")
    revenue_usd: float = Field(..., ge=0.0, description="Total net revenue in USD.")
    return_rate_pct: float = Field(..., ge=0.0, le=100.0, description="Item return rate percentage.")
    risk_flag: str = Field(..., description="Operational status: HEALTHY or WATCH_RETURNS.")


def get_thelook_category_snapshot(category: str) -> dict[str, float | int | str | list[str]]:
    """Return the latest TheLook KPI snapshot for a product category."""
    key = category.strip().lower()
    row = THELOOK_BENCHMARKS.get(key)
    if row is None:
        return {"error": f"Unknown category '{category}'", "available": sorted(THELOOK_BENCHMARKS)}
    return {"category": category, **row}


root_agent = LlmAgent(
    name="thelook_kpi_formatter",
    model=DEFAULT_MODEL,
    description="Looks up a TheLook category snapshot and emits a BigQuery-ready KPI row.",
    instruction=(
        "You are the TheLook KPI contract agent. Always call `get_thelook_category_snapshot` "
        "first, then return a strict TheLookCategoryKpiRow JSON object. Set risk_flag to "
        "'WATCH_RETURNS' if return_rate_pct >= 10.0, otherwise 'HEALTHY'."
    ),
    tools=[get_thelook_category_snapshot],
    output_schema=TheLookCategoryKpiRow,
    output_key="thelook_kpi_row",
)
