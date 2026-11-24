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
"""Streamable HTTP FastMCP server for TheLook regional revenue (binds 127.0.0.1:8081 locally)."""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "TheLook Remote KPI MCP",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("PORT", "8081")),
)

REGIONAL_SUMMARIES: dict[str, dict[str, object]] = {
    "United States": {
        "country": "United States",
        "top_category": "Outerwear & Coats",
        "completed_orders": 1420,
        "revenue_usd": 184250.00,
    },
    "United Kingdom": {
        "country": "United Kingdom",
        "top_category": "Jeans",
        "completed_orders": 640,
        "revenue_usd": 69120.50,
    },
    "Brazil": {
        "country": "Brazil",
        "top_category": "Active",
        "completed_orders": 510,
        "revenue_usd": 44890.00,
    },
}


@mcp.tool()
def get_regional_revenue_summary(country: str) -> dict[str, object]:
    """Return completed TheLook order volume and top category revenue for a country."""
    cleaned = country.strip()
    for name, payload in REGIONAL_SUMMARIES.items():
        if name.lower() == cleaned.lower():
            return dict(payload)
    return {
        "error": f"Unknown region: {country!r}",
        "supported_countries": sorted(REGIONAL_SUMMARIES),
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
