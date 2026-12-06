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
"""Standalone 3-layer Guarded Analyst: Metadata Gate (0 B) -> Cloud DLP v2 -> Model Armor REP."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, load_config
from kc_ai_lab.datasets import CERTIFIED_TABLES, RESTRICTED_TABLES, STALE_DQ_TABLES, TRAP_TABLES
from kc_ai_lab.safety import check_metadata_gate, screen_text_dlp_then_model_armor
from kc_ai_lab.sql_guard import extract_referenced_tables, validate_sql_guardrails


def metadata_first_before_tool(tool: Any, args: dict[str, Any], tool_context: Any) -> dict[str, Any] | None:
    """Fail-closed Layer 1 `before_tool_callback` blocking PII, trap, stale-DQ, and DML SQL at 0 B."""
    del tool, tool_context
    sql = str(args.get("query") or args.get("sql") or "")
    if not sql:
        return None
    cfg = load_config()
    allowed = (cfg.project_id,) if cfg.is_valid_project else None
    guard = validate_sql_guardrails(sql, readonly_only=True, allowed_projects=allowed)
    if not guard.ok:
        return {"blocked": True, "bytes_billed": 0, "errors": guard.errors}
    for parts in extract_referenced_tables(sql):
        tbl = parts[-1].lower()
        verdict = check_metadata_gate(
            table=".".join(parts),
            sensitivity="RESTRICTED_PII" if tbl in RESTRICTED_TABLES else "INTERNAL",
            tier="BRONZE_ADHOC" if tbl in TRAP_TABLES else "GOLD",
            is_certified=tbl in CERTIFIED_TABLES,
            dq_passed=tbl not in STALE_DQ_TABLES,
        )
        if not verdict.allowed:
            return {"blocked": True, "bytes_billed": 0, "reason": verdict.reason}
    return None


def screen_output_after_tool(
    tool: Any, args: dict[str, Any], tool_context: Any, tool_response: Any
) -> dict[str, Any] | None:
    """Layer 2 -> 3 `after_tool_callback`: Cloud DLP v2 strictly BEFORE Regional Model Armor REP."""
    del tool, args, tool_context
    verdict = screen_text_dlp_then_model_armor(tool_response, load_config(), direction="response")
    if not verdict.allowed:
        return {"blocked": True, "stage": verdict.stage, "reason": verdict.reason}
    return {"sanitized_output": verdict.redacted_text, "dlp_findings": verdict.dlp_findings_count}


root_agent = LlmAgent(
    name="guarded_analyst",
    model=DEFAULT_GEMINI_MODEL,
    description="BigQuery analyst protected by Metadata Gate (0 B), Cloud DLP v2, and Regional Model Armor.",
    instruction=(
        "Answer questions solely from certified GOLD tables in kc_ai_workshop with valid Auto DQ. "
        "Respect every pre-execution metadata block and never attempt INFORMATION_SCHEMA introspection."
    ),
    tools=[BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED))],
    before_tool_callback=metadata_first_before_tool,
    after_tool_callback=screen_output_after_tool,
)
