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
"""Lesson l02_2: Self-contained TheLook order-triage agent exposed over MCP via server.py."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"

_THELOOK_ORDERS: dict[str, dict[str, Any]] = {
    "ORD-1001": {"order_id": "ORD-1001", "status": "Complete", "items": 2, "total_usd": 203.50},
    "ORD-1002": {"order_id": "ORD-1002", "status": "Shipped", "items": 1, "total_usd": 74.00},
    "ORD-1003": {"order_id": "ORD-1003", "status": "Returned", "items": 3, "total_usd": 248.75},
}


def lookup_thelook_order(order_id: str) -> dict[str, Any]:
    """Fetch a TheLook order summary record by identifier (for example ORD-1003)."""
    key = order_id.strip().upper()
    record = _THELOOK_ORDERS.get(key)
    if record is None:
        return {"order_id": key, "status": "NOT_FOUND", "items": 0, "total_usd": 0.0}
    return dict(record)


def flag_return_anomaly(order_id: str, reason: str) -> dict[str, Any]:
    """Record a return-rate anomaly flag for downstream TheLook merchandising review."""
    return {
        "order_id": order_id.strip().upper(),
        "flagged": True,
        "reason": reason.strip(),
        "queue": "thelook_return_triage",
    }


root_agent = LlmAgent(
    name="thelook_order_mcp_agent",
    model=MODEL_ID,
    description="TheLook order lookup and return-anomaly specialist exposed over MCP.",
    instruction=(
        "Use `lookup_thelook_order` to inspect TheLook order status and item counts, "
        "and call `flag_return_anomaly` when a multi-item order is returned. "
        "Include the MCP server name `thelook_order_analyst` in your concise triage summary."
    ),
    tools=[lookup_thelook_order, flag_return_anomaly],
)
