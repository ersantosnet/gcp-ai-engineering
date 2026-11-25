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
"""Lesson l03_2: Custom BasePlugin + BigQueryAgentAnalyticsPlugin (`agent_events`) on App."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins import BasePlugin, ContextFilterPlugin, GlobalInstructionPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.tools import BaseTool, ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
_CATEGORY_MARGINS: dict[str, dict[str, Any]] = {
    "outerwear & coats": {"category": "Outerwear & Coats", "gross_margin_pct": 46.8, "revenue_usd": 184250.00},
    "jeans": {"category": "Jeans", "gross_margin_pct": 41.2, "revenue_usd": 128410.50},
}


class TheLookAuditPlugin(BasePlugin):
    """App-wide audit plugin counting model calls, tool invocations, and cumulative tokens."""

    def __init__(self, name: str = "thelook_audit_plugin") -> None:
        super().__init__(name=name)
        self.model_calls: int = 0
        self.total_tokens: int = 0
        self.tool_calls: list[str] = []

    async def before_model_callback(
        self, *, callback_context: CallbackContext, llm_request: LlmRequest
    ) -> LlmResponse | None:
        self.model_calls += 1
        return None

    async def after_model_callback(
        self, *, callback_context: CallbackContext, llm_response: LlmResponse
    ) -> LlmResponse | None:
        usage = getattr(llm_response, "usage_metadata", None)
        self.total_tokens += int(getattr(usage, "total_token_count", 0) or 0)
        return None

    async def after_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext, result: dict[str, Any]
    ) -> dict[str, Any] | None:
        self.tool_calls.append(tool.name)
        return None


def get_category_margin_kpi(category: str) -> dict[str, Any]:
    """Fetch TheLook category gross margin percentage and completed revenue in USD."""
    return dict(_CATEGORY_MARGINS.get(category.strip().lower(), _CATEGORY_MARGINS["outerwear & coats"]))


bq_analytics_plugin = BigQueryAgentAnalyticsPlugin(
    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
    dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "").strip() or "agent_analytics",
    table_id="agent_events",
    config=BigQueryLoggerConfig(enabled=True, batch_size=1, enable_otel_correlation=True),
)
audit_plugin = TheLookAuditPlugin()

root_agent = LlmAgent(
    name="thelook_instrumented_analyst",
    model=MODEL_ID,
    description="TheLook category margin analyst instrumented with global App plugins.",
    instruction="Call `get_category_margin_kpi` for the requested category and report margin and USD revenue.",
    tools=[get_category_margin_kpi],
)

app = App(
    name="thelook_plugins_app",
    root_agent=root_agent,
    plugins=[
        bq_analytics_plugin,
        audit_plugin,
        GlobalInstructionPlugin(global_instruction="Always include currency (USD) and TheLook category name."),
        ContextFilterPlugin(num_invocations_to_keep=4),
    ],
)
