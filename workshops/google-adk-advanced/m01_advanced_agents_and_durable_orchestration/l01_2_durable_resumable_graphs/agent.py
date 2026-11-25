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
"""Lesson l01_2: Durable resumable Workflow surviving full Runner/process restarts."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event, EventActions, RequestInput
from google.adk.workflow import FunctionNode, Workflow
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
INTERRUPT_ID = "backfill_approval"

classifier = LlmAgent(
    name="thelook_ops_classifier",
    model=MODEL_ID,
    instruction=(
        'Classify the TheLook data-ops request into exactly one label: '
        '"SCHEMA_BACKFILL", "POLICY_AUDIT", or "STANDARD_KPI". Output only the label.'
    ),
    output_key="ops_route",
)


def route_ops(node_input: str) -> Event:
    """Deterministically route classifier output into one of three named ops handlers."""
    upper = str(node_input).upper()
    route = (
        "SCHEMA_BACKFILL"
        if "SCHEMA_BACKFILL" in upper
        else ("POLICY_AUDIT" if "POLICY_AUDIT" in upper else "STANDARD_KPI")
    )
    return Event(output=route, route=route, state={"ops_route": route})


def standard_kpi_handler(node_input: str) -> Event:
    """Execute lightweight TheLook KPI refresh without human suspension."""
    msg = f"Completed STANDARD_KPI refresh for TheLook ({node_input})."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        actions=EventActions(state_delta={"ops_status": "completed"}),
    )


def policy_audit_handler(node_input: str) -> Event:
    """Record TheLook governance policy audit completion."""
    msg = f"Completed POLICY_AUDIT inspection for TheLook ({node_input})."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        actions=EventActions(state_delta={"ops_status": "audited"}),
    )


def backfill_approval_gate(node_input: str, ctx: Context) -> Event | RequestInput:
    """Suspend Turn 1 via RequestInput; resume in a fresh process via ctx.resume_inputs."""
    resume_val = ctx.resume_inputs.get(INTERRUPT_ID)
    if resume_val is None:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 90-day TheLook order_items partition backfill?",
            payload={"route": str(node_input), "partitions_days": 90},
        )
    raw = resume_val.get("result", resume_val) if isinstance(resume_val, dict) else resume_val
    decision = str(raw).strip().upper()
    outcome = "executed" if decision == "APPROVE" else "blocked"
    msg = f"Durable backfill decision={decision}: 90-day TheLook order_items backfill {outcome}."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        actions=EventActions(state_delta={"backfill_decision": decision, "ops_status": outcome}),
    )


root_agent = Workflow(
    name="thelook_durable_ops_workflow",
    description="Resumable multi-branch TheLook data-ops graph surviving process restarts.",
    edges=[
        ("START", classifier, route_ops),
        (
            route_ops,
            {
                "SCHEMA_BACKFILL": FunctionNode(
                    func=backfill_approval_gate,
                    rerun_on_resume=True,
                ),
                "POLICY_AUDIT": policy_audit_handler,
                "STANDARD_KPI": standard_kpi_handler,
            },
        ),
    ],
)

app = App(
    name="thelook_durable_ops_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
