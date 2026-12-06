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
"""Compiled ADK 2.15 `Workflow` DAG for the Governed Conversational Intelligence Capstone."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset
from google.adk.workflow import START, Workflow
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, WORKSHOP_ROOT, load_config
from kc_ai_lab.datasets import CERTIFIED_TABLES, RESTRICTED_TABLES, STALE_DQ_TABLES, TRAP_TABLES
from kc_ai_lab.okf import load_okf_bundle
from kc_ai_lab.safety import check_metadata_gate, screen_text_dlp_then_model_armor
from kc_ai_lab.sql_guard import extract_referenced_tables, validate_sql_guardrails


def inspect_okf_context(context_budget: int = 2400) -> dict[str, Any]:
    """Load progressive-disclosure OKF v0.2 Context Set documents within `context_budget`."""
    bundle = load_okf_bundle(WORKSHOP_ROOT / "data" / "okf_context_set", context_budget=context_budget)
    return {
        "okf_version": bundle["okf_version"],
        "document_count": len(bundle["documents"]),
        "documents": [d["relative_path"] for d in bundle["documents"]],
        "total_chars": bundle["total_chars"],
    }


def list_mcp_allowlist() -> dict[str, list[str]]:
    """Return the allowlisted 3-endpoint hosted Knowledge Catalog & Lineage MCP tool catalog."""
    return {endpoint: list(tools) for endpoint, tools in HOSTED_MCP_ENDPOINTS.items()}


def capstone_before_tool(tool: Any, args: dict[str, Any], tool_context: Any) -> dict[str, Any] | None:
    """Layer 1 Metadata Gate enforcing read-only SQL, certified GOLD tables, and Auto DQ at 0 B."""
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


def capstone_after_tool(
    tool: Any, args: dict[str, Any], tool_context: Any, tool_response: Any
) -> dict[str, Any] | None:
    """Layer 2 -> 3 post-tool hook: Cloud DLP v2 strictly before Regional Model Armor REP."""
    del tool, args, tool_context
    verdict = screen_text_dlp_then_model_armor(tool_response, load_config(), direction="response")
    if not verdict.allowed:
        return {"blocked": True, "stage": verdict.stage, "reason": verdict.reason}
    return {"sanitized_output": verdict.redacted_text, "dlp_findings": verdict.dlp_findings_count}


discover_stage = LlmAgent(
    name="discover_and_ground",
    model=DEFAULT_GEMINI_MODEL,
    description="Resolves certified assets, glossary terms, and OKF v0.2 context before querying.",
    instruction=(
        "Call inspect_okf_context and list_mcp_allowlist to ground KPI definitions, trap warnings, "
        "and verified join keys before passing candidate tables to the analyst stage."
    ),
    tools=[inspect_okf_context, list_mcp_allowlist],
)

analyze_stage = LlmAgent(
    name="governed_sql_analyst",
    model=DEFAULT_GEMINI_MODEL,
    description="Executes read-only Conversational Analytics and BigQuery queries under 3-layer safety.",
    instruction=(
        "Query only certified GOLD tables via read-only DataAgentToolset "
        "(enable_data_agent_modification=False) or BigQueryToolset (WriteMode.BLOCKED). "
        "Respect every Layer 1 block and attach source table provenance to every metric."
    ),
    tools=[
        DataAgentToolset(
            data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
        ),
        BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED)),
    ],
    before_tool_callback=capstone_before_tool,
    after_tool_callback=capstone_after_tool,
)

synthesize_stage = LlmAgent(
    name="citation_synthesizer",
    model=DEFAULT_GEMINI_MODEL,
    description="Produces concise, citation-backed executive answers suitable for CheckGrounding.",
    instruction=(
        "Summarize verified quantitative results with explicit glossary term names, table FQNs, "
        "and any Auto DQ or metadata-gate disclaimers. Do not invent ungrounded metrics."
    ),
)

root_agent = Workflow(
    name="kc_ca_capstone_workflow",
    description="End-to-end governed Knowledge Catalog & Conversational Analytics ADK 2.15 Workflow.",
    edges=[
        (START, discover_stage),
        (discover_stage, analyze_stage),
        (analyze_stage, synthesize_stage),
    ],
)
