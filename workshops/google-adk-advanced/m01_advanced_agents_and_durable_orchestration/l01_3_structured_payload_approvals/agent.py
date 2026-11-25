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
"""Lesson l01_3: Dynamic structured-payload HITL confirmation with full Turn 2 resume."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
BULK_EXPORT_THRESHOLD = 10_000
VALID_APPROVAL_CODE = "TL-4821"


def export_thelook_cohort(
    dataset_table: str,
    row_limit: int,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Export a TheLook BigQuery cohort, requiring a structured approval payload above 10,000 rows."""
    if row_limit <= BULK_EXPORT_THRESHOLD:
        tool_context.state["last_export_status"] = "EXPORTED"
        return {
            "status": "EXPORTED",
            "dataset_table": dataset_table,
            "row_limit": row_limit,
            "approval_required": False,
        }

    conf = tool_context.tool_confirmation
    if conf is None:
        tool_context.request_confirmation(
            hint=(
                f"Approve bulk export of {row_limit:,} rows from `{dataset_table}` "
                "by supplying `approval_code` and `cost_center`."
            ),
            payload={"approval_code": "", "cost_center": ""},
        )
        return {
            "status": "PENDING_CONFIRMATION",
            "required_fields": ["approval_code", "cost_center"],
        }

    payload = conf.payload if isinstance(conf.payload, dict) else {}
    approval_code = str(payload.get("approval_code", "")).strip()
    cost_center = str(payload.get("cost_center", "")).strip()
    is_approved = bool(conf.confirmed) and approval_code == VALID_APPROVAL_CODE and bool(cost_center)
    status = "EXPORTED" if is_approved else "REJECTED"
    tool_context.state["last_export_status"] = status
    tool_context.state["last_cost_center"] = cost_center if is_approved else ""
    return {
        "status": status,
        "dataset_table": dataset_table,
        "row_limit": row_limit,
        "cost_center": cost_center,
        "reason": "approved" if is_approved else "invalid_or_rejected_approval_payload",
    }


root_agent = LlmAgent(
    name="thelook_export_approver",
    model=MODEL_ID,
    description="Exports TheLook cohorts with structured operator payload confirmation above 10,000 rows.",
    instruction=(
        "Call `export_thelook_cohort` with the requested `dataset_table` and `row_limit`. "
        "Report the final status, row count, and cost_center concisely."
    ),
    tools=[export_thelook_cohort],
)

app = App(
    name="thelook_payload_approval_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
