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
"""Capstone Stage 1: Standalone deployable TheLook Analyst on ADK 2.15."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.models import Gemini
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.tools import ToolContext, load_artifacts
from google.genai import types

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "global").strip().lower() or "global"

BQ_TOOL_CONFIG = BigQueryToolConfig(
    write_mode=WriteMode.BLOCKED,
    maximum_bytes_billed=100_000_000,
    max_query_result_rows=20,
    application_name="thelook_analyst_stage1",
    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
    location="US",
    job_labels={"workshop": "google-adk", "module": "m06", "lesson": "l06_4"},
)

bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=BQ_TOOL_CONFIG,
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
)


def record_analyst_focus(
    category: str,
    metric: str,
    tool_context: ToolContext,
) -> dict[str, str]:
    """Persist analyst focus across session, user:, app:, and temp: state scopes."""
    tool_context.state["active_metric"] = metric
    tool_context.state["user:favorite_category"] = category
    tool_context.state["app:scenario_stage"] = "stage_1_basics"
    tool_context.state["temp:last_focus_turn"] = f"{category}:{metric}"
    return {
        "status": "recorded",
        "category": category,
        "metric": metric,
        "stage": "stage_1_basics",
    }


root_agent = LlmAgent(
    name="thelook_capstone_stage1_analyst",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    description=(
        "Stage 1 Capstone TheLook analyst combining read-only BigQueryToolset, scoped "
        "state templating, and versioned GCS artifacts."
    ),
    instruction=(
        "You are the Stage 1 Capstone TheLook e-commerce analyst.\n"
        "Favorite category: {user:favorite_category?} | Active metric: {active_metric?}.\n"
        "1. Call `record_analyst_focus` to save the analyst's category and metric focus.\n"
        "2. Query `bigquery-public-data.thelook_ecommerce` strictly read-only via BigQuery tools.\n"
        "3. Call `load_artifacts` to cross-check staged executive briefs before answering.\n"
        "Report exact figures concisely without exposing customer PII."
    ),
    tools=[record_analyst_focus, bigquery_toolset, load_artifacts],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=512,
        labels={"workshop": "google-adk", "module": "m06", "lesson": "l06_4"},
    ),
)

app = App(
    name="l06_4_capstone_thelook_analyst",
    root_agent=root_agent,
    plugins=[SaveFilesAsArtifactsPlugin()],
)
