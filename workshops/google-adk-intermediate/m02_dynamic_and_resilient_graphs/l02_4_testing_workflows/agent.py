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
"""Lesson l02_4: Testable multi-branch TheLook KPI triage Workflow for CI regression testing."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import DEFAULT_ROUTE, Workflow
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def parse_kpi_delta(node_input: str, ctx: Context) -> Event:
    """Classify a TheLook KPI delta into explicit 'alert' or unmapped 'routine' route."""
    text = str(node_input)
    lowered = text.lower()
    route = "alert" if any(tok in lowered for tok in ("alert", "spike", "drop")) else "routine"
    return Event(
        output=f"triage_route={route}",
        route=route,
        state={"triage_route": route, "raw_metric": text},
    )


incident_brief_agent = LlmAgent(
    name="incident_brief_agent",
    model=MODEL_ID,
    instruction="ROLE:INCIDENT_BRIEF Write a 1-sentence ALERT brief for TheLook:\n{raw_metric}",
    output_key="triage_brief",
)

routine_brief_agent = LlmAgent(
    name="routine_brief_agent",
    model=MODEL_ID,
    instruction="ROLE:ROUTINE_BRIEF Write a 1-sentence ROUTINE brief for TheLook:\n{raw_metric}",
    output_key="triage_brief",
)


def audit_record_node(node_input: str, ctx: Context) -> Event:
    """Converging terminal audit node stamping audit_logged and final_route into state."""
    route = str(ctx.state.get("triage_route", "unknown"))
    brief = str(ctx.state.get("triage_brief", node_input))
    final_msg = f"[audit:{route}] {brief}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=final_msg)]),
        output=final_msg,
        state={"audit_logged": True, "final_route": route},
    )


root_agent = Workflow(
    name="thelook_testable_kpi_workflow",
    description="Multi-branch KPI triage workflow designed for deterministic branch regression tests.",
    edges=[
        ("START", parse_kpi_delta),
        (
            parse_kpi_delta,
            {
                "alert": incident_brief_agent,
                DEFAULT_ROUTE: routine_brief_agent,
            },
        ),
        (incident_brief_agent, audit_record_node),
        (routine_brief_agent, audit_record_node),
    ],
)
