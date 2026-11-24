#!/usr/bin/env python3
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
"""Deterministic local FastMCP stdio server serving TheLook category benchmarks."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("TheLook Local Catalog MCP")

CATEGORY_BENCHMARKS: dict[str, dict[str, object]] = {
    "Accessories": {
        "category": "Accessories",
        "target_gross_margin_pct": 52.0,
        "return_rate_sla_pct": 6.5,
        "avg_order_value_usd": 48.50,
    },
    "Active": {
        "category": "Active",
        "target_gross_margin_pct": 46.5,
        "return_rate_sla_pct": 9.0,
        "avg_order_value_usd": 78.25,
    },
    "Jeans": {
        "category": "Jeans",
        "target_gross_margin_pct": 45.0,
        "return_rate_sla_pct": 9.5,
        "avg_order_value_usd": 107.90,
    },
    "Outerwear & Coats": {
        "category": "Outerwear & Coats",
        "target_gross_margin_pct": 44.0,
        "return_rate_sla_pct": 11.0,
        "avg_order_value_usd": 129.75,
    },
    "Sweaters": {
        "category": "Sweaters",
        "target_gross_margin_pct": 47.0,
        "return_rate_sla_pct": 8.5,
        "avg_order_value_usd": 96.04,
    },
}


@mcp.tool()
def list_thelook_categories() -> list[str]:
    """Return the sorted list of supported TheLook apparel categories."""
    return sorted(CATEGORY_BENCHMARKS)


@mcp.tool()
def get_category_benchmark(category: str) -> dict[str, object]:
    """Return target gross margin, return-rate SLA, and AOV for a TheLook category."""
    cleaned = category.strip()
    for name, payload in CATEGORY_BENCHMARKS.items():
        if name.lower() == cleaned.lower():
            return dict(payload)
    return {
        "error": f"Unknown TheLook category: {category!r}",
        "available": sorted(CATEGORY_BENCHMARKS),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
