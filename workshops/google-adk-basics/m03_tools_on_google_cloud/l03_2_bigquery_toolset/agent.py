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
"""TheLook analyst powered by ADK 2.15 BigQueryToolset with read-only and byte guardrails."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

bq_tool_config = BigQueryToolConfig(
    write_mode=WriteMode.BLOCKED,
    maximum_bytes_billed=52_428_800,  # 50 MiB (>= 10_485_760 10 MiB minimum)
    max_query_result_rows=20,
    application_name="thelook_analyst_basics",
    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
    location="US",
    job_labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_2"},
)

bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=bq_tool_config,
    tool_filter=[
        "list_table_ids",
        "get_table_info",
        "execute_sql",
        "search_catalog",
    ],
)

root_agent = LlmAgent(
    name="thelook_bigquery_toolset_agent",
    model=DEFAULT_MODEL,
    description="Read-only TheLook analyst using ADK's built-in BigQueryToolset and Knowledge Catalog search.",
    instruction=(
        "You are the TheLook e-commerce analyst with read-only BigQueryToolset access. "
        "Inspect table schemas or catalog entries before writing SELECT queries against "
        "`bigquery-public-data.thelook_ecommerce`, keep queries concise with LIMIT, and "
        "never attempt DML or DDL writes."
    ),
    tools=[bigquery_toolset],
)
