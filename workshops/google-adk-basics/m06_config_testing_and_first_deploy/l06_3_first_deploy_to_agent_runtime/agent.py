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
"""Standalone TheLook runtime analyst packaged for `adk deploy agent_engine`."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.models import Gemini

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "global").strip().lower() or "global"

THELOOK_SLAS: dict[str, dict[str, str]] = {
    "margin": {
        "metric": "gross_margin",
        "target": "42.5%",
        "policy": "Minimum blended Q4 gross margin across core TheLook apparel categories.",
    },
    "returns": {
        "metric": "return_rate",
        "target": "<= 11.0%",
        "policy": "30-day return window for unworn items; refunds above $500 require supervisor approval.",
    },
    "bigquery": {
        "metric": "maximum_bytes_billed",
        "target": "<= 100 MB",
        "policy": "Read-only analyst queries cap scanned bytes per query with WriteMode.BLOCKED.",
    },
}


def summarize_thelook_sla(metric: str = "margin") -> dict[str, str]:
    """Return the official Stage 1 TheLook SLA rule for `margin`, `returns`, or `bigquery`."""
    key = metric.strip().lower()
    if key in THELOOK_SLAS:
        return dict(THELOOK_SLAS[key])
    return {
        "metric": key,
        "error": f"Unknown SLA metric {metric!r}",
        "supported": ", ".join(sorted(THELOOK_SLAS)),
    }


root_agent = LlmAgent(
    name="thelook_runtime_analyst",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    description="Standalone TheLook SLA analyst deployable directly to Vertex AI Agent Runtime.",
    instruction=(
        "You are the deployed TheLook SLA analyst running on Vertex AI Agent Runtime.\n"
        "Call `summarize_thelook_sla` for margin, returns, or BigQuery cost questions and "
        "cite the exact target concisely."
    ),
    tools=[summarize_thelook_sla],
)
