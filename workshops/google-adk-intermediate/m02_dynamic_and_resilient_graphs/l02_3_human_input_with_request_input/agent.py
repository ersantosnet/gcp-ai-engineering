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
"""Lesson l02_3: Mid-workflow human checkpoint using RequestInput and ResumabilityConfig."""

from __future__ import annotations

from typing import Any

from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event, RequestInput
from google.adk.workflow import Workflow, node
from google.genai import types
from pydantic import BaseModel, Field

INTERRUPT_ID = "thelook_backfill_budget_gate"
_CLIENTS: dict[str, Any] = {}


class BackfillApproval(BaseModel):
    """Typed human approval response contract for TheLook BigQuery backfill scans."""

    approved: bool = Field(description="True to proceed with the BigQuery backfill scan.")
    max_mb: int = Field(default=100, description="Approved BigQuery scan ceiling in MB.")
    reviewer_note: str = Field(default="approved", description="Short justification from reviewer.")


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


@node(rerun_on_resume=True)
def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
    """Pause Turn 1 with RequestInput; resume Turn 2 and route approved vs rejected."""
    if INTERRUPT_ID not in ctx.resume_inputs:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 120 MB BigQuery backfill scan for TheLook order_items?",
            payload={
                "requested_mb": 120,
                "table": "bigquery-public-data.thelook_ecommerce.order_items",
            },
            response_schema=BackfillApproval,
        )
    decision = ctx.resume_inputs[INTERRUPT_ID]
    is_dict = isinstance(decision, dict)
    approved = bool(decision["approved"] if is_dict else decision.approved)
    max_mb = int(decision.get("max_mb", 100) if is_dict else decision.max_mb)
    note = str(decision.get("reviewer_note", "") if is_dict else decision.reviewer_note)
    return Event(
        output={"approved": approved, "max_mb": max_mb, "note": note},
        route="approved" if approved else "rejected",
        state={
            "backfill_approved": approved,
            "approved_max_mb": max_mb,
            "reviewer_note": note,
        },
    )


def execute_approved_backfill(node_input: dict[str, Any]) -> Event:
    """Record execution after an approved human budget checkpoint."""
    max_mb = int(node_input.get("max_mb", 100))
    note = str(node_input.get("note", "approved"))
    msg = f"Backfill executed with human-approved cap of {max_mb} MB (note: {note})."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        state={"backfill_status": "executed"},
    )


def abort_rejected_backfill(node_input: dict[str, Any]) -> Event:
    """Cancel backfill cleanly when the human reviewer rejects the request."""
    note = str(node_input.get("note", "rejected"))
    msg = f"Backfill cancelled by human reviewer (note: {note})."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        state={"backfill_status": "cancelled"},
    )


root_agent = Workflow(
    name="thelook_request_input_workflow",
    description="Resumable Workflow pausing mid-graph via RequestInput for BigQuery budget approval.",
    edges=[
        ("START", request_budget_approval),
        (
            request_budget_approval,
            {
                "approved": execute_approved_backfill,
                "rejected": abort_rejected_backfill,
            },
        ),
    ],
)

app = App(
    name="l02_3_human_input_with_request_input",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
