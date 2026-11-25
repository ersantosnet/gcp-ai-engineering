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
"""Lesson l01_2: Comparing node_input, output_key templating, and state parameter_binding."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow, node
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def normalize_request(node_input: str, ctx: Context) -> Event:
    """Channel 1 (`node_input`): Parse region and window from the raw user request."""
    upper = str(node_input).upper()
    region = "US" if "US" in upper else ("EU" if "EU" in upper else "GLOBAL")
    window = "7d" if "7D" in upper else "30d"
    normalized = f"region={region};window={window}"
    return Event(
        output=normalized,
        state={"target_region": region, "metric_window": window},
    )


draft_region_summary = LlmAgent(
    name="draft_region_summary",
    model=MODEL_ID,
    description="Channel 2 (output_key + {key} templating): Drafts a regional TheLook summary.",
    instruction=(
        "ROLE:REGION_DRAFTER Draft a 2-sentence TheLook KPI summary for region "
        "{target_region} over window {metric_window}, highlighting Outerwear & Coats."
    ),
    output_key="kpi_draft",
)


@node(parameter_binding="state")
def compose_region_brief(target_region: str, metric_window: str, kpi_draft: str) -> Event:
    """Channel 3 (`@node(parameter_binding='state')`): Bind arguments directly from ctx.state."""
    brief = f"[{target_region} | {metric_window}] {kpi_draft}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
        output=brief,
        state={"final_brief": brief},
    )


root_agent = Workflow(
    name="thelook_data_passing_workflow",
    description="Demonstrates node_input, output_key templating, and state parameter_binding.",
    edges=[("START", normalize_request, draft_region_summary, compose_region_brief)],
)
