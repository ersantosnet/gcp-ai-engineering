#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 09.3 Capstone Reference Solution: Multimodal Enterprise Intelligence Agent.

Compiled exclusively on Google ADK 2.15.0 graph-based `Workflow` (`Edge`, `START`,
`FunctionNode`, `InMemoryRunner`, `FunctionTool`, `McpToolset`,
`BigQueryAgentAnalyticsPlugin`) uniting:
  - GCS ObjectRef + `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT`
  - Two-stage RAG (`VECTOR_SEARCH` `top_k => 50` -> positional `AI.RANK` `top_n => 5`)
  - `TabFM 1.1` (`AI.PREDICT`) & `TimesFM 3.0` multivariate (`AI.FORECAST`)
  - Mandatory Cloud DLP v2 strictly BEFORE Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`)
  - Managed BigQuery MCP read-only `tool_filter` (`execute_sql_readonly`, excluding `execute_sql`)
  - `BigQueryAgentAnalyticsPlugin` (`agent_events`) & Showcase Studio (`127.0.0.1:8091`) hook
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.adk.workflow import START, Edge, FunctionNode, Workflow
from google.genai import types
from pydantic import BaseModel

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import (  # noqa: E402
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
    BqAiConfig,
    mask_identifier,
)
from bq_ai_lab.ledger import mark_resource_status, record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.safety import SafetyVerdict, screen_text_dlp_then_model_armor  # noqa: E402
from bq_ai_lab.sanitizer import sanitize_dict  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)
from bq_ai_lab.teardown import teardown_owner  # noqa: E402

HOSTED_BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
READONLY_MCP_TOOLS: tuple[str, ...] = (
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
    "get_query_results",
    "get_job",
)
CAPSTONE_STUDIO_URL = f"http://127.0.0.1:{DEFAULT_STUDIO_PORT}"

CAPSTONE_SQL_TEMPLATES: dict[str, str] = {
    "multimodal_parse_and_chunk": """
SELECT
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 240) AS chunk_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      claim_id,
      object_ref AS ref,
      AI.PARSE_DOCUMENT(
        object_ref,
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        options => JSON '{"schema": "raw-docai"}'
      ) AS parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects`
    WHERE mime_type = 'application/pdf'
    LIMIT 2
  ),
  chunk_size => 600
)
LIMIT 10
""".strip(),
    "two_stage_rag_rank": """
WITH candidates AS (
  SELECT
    base.chunk_id,
    base.ticker,
    base.section_name,
    base.start_page,
    base.end_page,
    base.content
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.sec_filings_embedded`,
    'content_embedding',
    (
      SELECT AI.EMBED(
        @search_query,
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
  WHERE base.ticker = 'ACME'
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 4) AS rerank_score,
  chunk_id,
  section_name,
  start_page,
  end_page,
  content
FROM AI.RANK(
  (SELECT chunk_id, ticker, section_name, start_page, end_page, content FROM candidates LIMIT 50),
  'content',
  @search_query,
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC
""".strip(),
    "tabfm_credit_risk": """
WITH train_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
),
eval_cohort AS (
  SELECT
    annual_income_usd,
    debt_to_income,
    credit_score,
    loan_amount_usd,
    delinquencies_2y,
    employment_years,
    loan_purpose,
    region
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  LIMIT 10
)
SELECT *
FROM AI.PREDICT(
  (SELECT * FROM train_cohort),
  (SELECT * FROM eval_cohort),
  label_col => 'default_label',
  n_ensembles => 8
)
LIMIT 10
""".strip(),
    "timesfm3_grid_forecast": """
WITH history_rows AS (
  SELECT
    ts,
    substation_id,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
),
future_rows AS (
  SELECT
    TIMESTAMP_ADD(max_ts, INTERVAL step_hr HOUR) AS ts,
    substation_id,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (MOD(step_hr, 24) - 8) / 24.0), 2) AS temp_c
  FROM (
    SELECT substation_id, MAX(ts) AS max_ts
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    GROUP BY substation_id
  )
  CROSS JOIN UNNEST(GENERATE_ARRAY(1, 6)) AS step_hr
),
unified_grid AS (
  SELECT * FROM history_rows
  UNION ALL
  SELECT * FROM future_rows
)
SELECT
  ts,
  substation_id,
  load_mw,
  solar_mw,
  time_series_type,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM unified_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c'],
  id_cols => ['substation_id'],
  horizon => 6,
  confidence_level => 0.90
)
LIMIT 12
""".strip(),
    "agent_events_telemetry": """
SELECT
  COALESCE(agent, 'bq_ai_multimodal_capstone_workflow') AS agent_name,
  COALESCE(event_type, 'INFO') AS event_type,
  COUNT(*) AS event_count
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name, event_type
ORDER BY event_count DESC
LIMIT 20
""".strip(),
}

# Live-only GA fallback queries (used strictly when bq_client is None and a Preview operator hits an org restriction)
_GA_FILINGS_RANK_FALLBACK_SQL = """
WITH candidates AS (
  SELECT
    chunk_id,
    ticker,
    section_name,
    start_page,
    end_page,
    content
  FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
  WHERE ticker = 'ACME'
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 4) AS rerank_score,
  chunk_id,
  section_name,
  start_page,
  end_page,
  content
FROM AI.RANK(
  (SELECT chunk_id, ticker, section_name, start_page, end_page, content FROM candidates LIMIT 50),
  'content',
  @search_query,
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC
""".strip()

_GA_GRID_SUMMARY_FALLBACK_SQL = """
SELECT
  substation_id,
  MAX(ts) AS latest_ts,
  ROUND(AVG(load_mw), 2) AS avg_load_mw,
  ROUND(MAX(load_mw), 2) AS peak_load_mw,
  ROUND(AVG(solar_mw), 2) AS avg_solar_mw,
  ROUND(AVG(wind_mw), 2) AS avg_wind_mw,
  ROUND(AVG(temp_c), 2) AS avg_temp_c
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
GROUP BY substation_id
ORDER BY peak_load_mw DESC
LIMIT 12
""".strip()

_GA_CREDIT_SUMMARY_FALLBACK_SQL = """
SELECT
  loan_purpose,
  region,
  COUNT(*) AS application_count,
  ROUND(AVG(credit_score), 1) AS avg_credit_score,
  ROUND(AVG(debt_to_income), 3) AS avg_dti,
  ROUND(AVG(CAST(default_flag AS FLOAT64)), 4) AS observed_default_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
GROUP BY loan_purpose, region
ORDER BY observed_default_rate DESC
LIMIT 12
""".strip()


class CapstoneTurnPayload(BaseModel):
    """Typed non-dict outbound payload screened via DLP v2 before Regional Model Armor."""

    sanitized_prompt: str
    rag_hits: list[dict[str, Any]]
    ml_rows: list[dict[str, Any]]
    analytics_rows: list[dict[str, Any]]
    mcp_endpoint: str
    studio_url: str


def _utc_now_iso() -> str:
    return datetime.now(tz=UTC).isoformat()


def _rows_to_dicts(result: Any) -> list[dict[str, Any]]:
    if result is None:
        return []
    out: list[dict[str, Any]] = []
    for row in result:
        if isinstance(row, dict):
            out.append(dict(row))
        elif hasattr(row, "items"):
            out.append(dict(row.items()))
        else:
            out.append({"value": str(row)})
    return out


def _run_async_coro(coro: Any) -> Any:
    """Run an async coroutine cleanly whether or not an event loop is already active."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def build_readonly_mcp_toolset(access_token: str | None = None) -> McpToolset:
    """Return an ADK 2.15.0 `McpToolset` scoped strictly to Hosted BigQuery MCP read-only tools."""
    headers = {"Authorization": f"Bearer {access_token}"} if access_token else {}
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=HOSTED_BIGQUERY_MCP_URL,
            headers=headers,
            timeout=30.0,
        ),
        tool_filter=list(READONLY_MCP_TOOLS),
    )


def build_analytics_plugin(cfg: BqAiConfig) -> BigQueryAgentAnalyticsPlugin:
    """Return a configured `BigQueryAgentAnalyticsPlugin` streaming to `agent_events`."""
    project_id = cfg.project_id if cfg.is_valid_project else "my-project-id"
    return BigQueryAgentAnalyticsPlugin(
        project_id=project_id,
        dataset_id=cfg.bq_dataset,
        table_id="agent_events",
        location=cfg.bq_location,
    )


def build_capstone_tools(
    cfg: BqAiConfig,
    *,
    bq_client: Any = None,
) -> list[FunctionTool]:
    """Return typed ADK `FunctionTool` instances preserving declaration names and JSON schemas."""
    if cfg.max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"Capstone max_bytes_billed ({cfg.max_bytes_billed}) must be >= {MIN_BYTES_BILLED}."
        )

    def search_and_rerank_filings(
        query: str,
        top_k: int = 50,
        rerank_top_n: int = 5,
    ) -> dict[str, Any]:
        """Run bounded two-stage RAG (`top_k <= 50` -> positional `AI.RANK`) over SEC filings."""
        safe_top_k = max(1, min(int(top_k), 50))
        safe_top_n = max(1, min(int(rerank_top_n), 10))
        sql = (
            CAPSTONE_SQL_TEMPLATES["two_stage_rag_rank"]
            .replace("top_k => 50", f"top_k => {safe_top_k}")
            .replace("LIMIT 50", f"LIMIT {safe_top_k}")
            .replace("top_n => 5", f"top_n => {safe_top_n}")
        )
        fallback_used = False
        if bq_client is None:
            try:
                result = execute_query_guarded(
                    sql,
                    cfg,
                    max_bytes_billed=cfg.max_bytes_billed,
                    params={"search_query": query},
                    client=None,
                    readonly_only=True,
                )
            except Exception:
                fallback_used = True
                fallback_sql = (
                    _GA_FILINGS_RANK_FALLBACK_SQL
                    .replace("LIMIT 50", f"LIMIT {safe_top_k}")
                    .replace("top_n => 5", f"top_n => {safe_top_n}")
                )
                result = execute_query_guarded(
                    fallback_sql,
                    cfg,
                    max_bytes_billed=cfg.max_bytes_billed,
                    params={"search_query": query},
                    client=None,
                    readonly_only=True,
                )
        else:
            result = execute_query_guarded(
                sql,
                cfg,
                max_bytes_billed=cfg.max_bytes_billed,
                params={"search_query": query},
                client=bq_client,
                readonly_only=True,
            )
        rows = _rows_to_dicts(result)
        return {
            "tool": "search_and_rerank_filings",
            "query": query,
            "top_k": safe_top_k,
            "rerank_top_n": safe_top_n,
            "fallback_used": fallback_used,
            "rows": rows[:safe_top_n],
        }

    def run_foundation_ml_insight(
        scenario: str = "timesfm3_multivariate",
        horizon: int = 6,
    ) -> dict[str, Any]:
        """Run governed `TimesFM 3.0` multivariate forecasting or `TabFM 1.1` credit risk SQL."""
        norm = (scenario or "timesfm3_multivariate").strip().lower()
        if norm == "tabfm_credit_risk":
            sql = CAPSTONE_SQL_TEMPLATES["tabfm_credit_risk"]
            fallback_sql = _GA_CREDIT_SUMMARY_FALLBACK_SQL
            model_name = "TabFM 1.1"
        else:
            safe_horizon = max(1, min(int(horizon), 30))
            sql = CAPSTONE_SQL_TEMPLATES["timesfm3_grid_forecast"].replace(
                "GENERATE_ARRAY(1, 6)", f"GENERATE_ARRAY(1, {safe_horizon})"
            ).replace("horizon => 6", f"horizon => {safe_horizon}")
            fallback_sql = _GA_GRID_SUMMARY_FALLBACK_SQL
            model_name = "TimesFM 3.0"
        fallback_used = False
        if bq_client is None:
            try:
                result = execute_query_guarded(
                    sql,
                    cfg,
                    max_bytes_billed=cfg.max_bytes_billed,
                    client=None,
                    readonly_only=True,
                )
            except Exception:
                fallback_used = True
                result = execute_query_guarded(
                    fallback_sql,
                    cfg,
                    max_bytes_billed=cfg.max_bytes_billed,
                    client=None,
                    readonly_only=True,
                )
        else:
            result = execute_query_guarded(
                sql,
                cfg,
                max_bytes_billed=cfg.max_bytes_billed,
                client=bq_client,
                readonly_only=True,
            )
        rows = _rows_to_dicts(result)
        return {
            "tool": "run_foundation_ml_insight",
            "scenario": norm,
            "model": model_name,
            "fallback_used": fallback_used,
            "rows": rows[:12],
        }

    def execute_readonly_analytics_sql(sql: str) -> dict[str, Any]:
        """Validate read-only SQL guardrails (`>= 50 MiB` cap) before querying BigQuery."""
        rendered = render_sql_template(sql, cfg)
        guard = validate_sql_guardrails(
            rendered,
            location=cfg.bq_location,
            readonly_only=True,
        )
        if not guard.ok:
            return {
                "tool": "execute_readonly_analytics_sql",
                "blocked": True,
                "errors": list(guard.errors),
                "rows": [],
            }
        result = execute_query_guarded(
            rendered,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            client=bq_client,
            check_guards=False,
            readonly_only=True,
            render_placeholders=False,
        )
        rows = _rows_to_dicts(result)
        return {
            "tool": "execute_readonly_analytics_sql",
            "blocked": False,
            "errors": [],
            "rows": rows[:25],
        }

    return [
        FunctionTool(func=search_and_rerank_filings),
        FunctionTool(func=run_foundation_ml_insight),
        FunctionTool(func=execute_readonly_analytics_sql),
    ]


def build_capstone_analyst_agent(
    cfg: BqAiConfig,
    tools: list[FunctionTool],
) -> LlmAgent:
    """Return the governed `LlmAgent` definition wired to capstone `FunctionTool`s."""
    return LlmAgent(
        name="multimodal_enterprise_analyst",
        model=cfg.gemini_model,
        description="Cross-industry BigQuery AI multimodal RAG, TabFM/TimesFM, and MCP analyst.",
        instruction=(
            "Ground every answer strictly in BigQuery AI tool outputs. Preserve all Cloud DLP "
            "de-identification tokens and enforce read-only SQL with >= 50 MiB byte caps."
        ),
        tools=list(tools),
    )


def screen_capstone_turn(
    prompt: str,
    tool_output: Any,
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
) -> SafetyVerdict:
    """Enforce Cloud DLP v2 strictly BEFORE Regional Model Armor on prompt and tool output."""
    prompt_verdict = screen_text_dlp_then_model_armor(
        prompt,
        cfg,
        direction="prompt",
        dlp_client=dlp_client,
        ma_client=ma_client,
    )
    if not prompt_verdict.allowed:
        return prompt_verdict

    response_verdict = screen_text_dlp_then_model_armor(
        tool_output,
        cfg,
        direction="response",
        dlp_client=dlp_client,
        ma_client=ma_client,
    )
    combined_trace = [*prompt_verdict.audit_trace, *response_verdict.audit_trace]
    total_dlp_findings = prompt_verdict.dlp_findings_count + response_verdict.dlp_findings_count
    final_stage = response_verdict.stage
    if response_verdict.allowed and total_dlp_findings > 0:
        final_stage = "dlp_deidentify"
    return SafetyVerdict(
        allowed=response_verdict.allowed,
        stage=final_stage,
        dlp_findings_count=total_dlp_findings,
        redacted_text=response_verdict.redacted_text,
        model_armor_verdict=response_verdict.model_armor_verdict,
        sanitized_payload=response_verdict.sanitized_payload,
        audit_trace=combined_trace,
    )


def build_capstone_workflow(
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
    bq_client: Any = None,
    tools: list[FunctionTool] | None = None,
    verdict_store: dict[str, SafetyVerdict] | None = None,
) -> Workflow:
    """Compile an ADK 2.15.0 graph-based `Workflow` with explicit `START`, `Edge`, and `FunctionNode`s."""
    active_tools = list(tools) if tools is not None else build_capstone_tools(cfg, bq_client=bq_client)
    tools_by_name = {t._get_declaration().name: t for t in active_tools}
    # Validate governed LlmAgent metadata construction alongside the deterministic graph nodes.
    _analyst_agent = build_capstone_analyst_agent(cfg, active_tools)
    studio_url = f"http://127.0.0.1:{cfg.studio_port}"

    def input_safety_gate(node_input: str, ctx: Context) -> Event:
        """Stage 1: Cloud DLP v2 de-identification strictly BEFORE Regional Model Armor."""
        verdict = screen_text_dlp_then_model_armor(
            node_input,
            cfg,
            direction="prompt",
            dlp_client=dlp_client,
            ma_client=ma_client,
        )
        if verdict_store is not None:
            verdict_store["prompt_verdict"] = verdict
        events: list[dict[str, Any]] = [
            {
                "timestamp": _utc_now_iso(),
                "event_type": "INPUT_SAFETY_SCREEN",
                "agent": "input_safety_gate",
                "attributes": {
                    "allowed": verdict.allowed,
                    "stage": verdict.stage,
                    "dlp_findings_count": verdict.dlp_findings_count,
                    "model_armor_verdict": verdict.model_armor_verdict,
                },
            }
        ]
        return Event(
            output=verdict.redacted_text,
            state={
                "prompt_allowed": verdict.allowed,
                "blocked": not verdict.allowed,
                "stage": verdict.stage,
                "sanitized_prompt": verdict.redacted_text,
                "audit_trace": list(verdict.audit_trace),
                "agent_events": events,
                "analyst_agent_name": _analyst_agent.name,
            },
        )

    def multimodal_intelligence_node(node_input: str, ctx: Context) -> Event:
        """Stage 2: Execute schema-preserving BigQuery AI `FunctionTool`s when prompt is allowed."""
        events = list(ctx.state.get("agent_events", []))
        if not ctx.state.get("prompt_allowed", False):
            events.append(
                {
                    "timestamp": _utc_now_iso(),
                    "event_type": "TOOL_EXECUTION_SKIPPED_BLOCKED",
                    "agent": "multimodal_intelligence_node",
                    "attributes": {"reason": "prompt_blocked_by_safety_gate"},
                }
            )
            return Event(
                output="BLOCKED_BY_SAFETY_GATE",
                state={
                    "tool_results": {},
                    "agent_events": events,
                },
            )

        sanitized_prompt = str(ctx.state.get("sanitized_prompt", node_input))
        rag_tool = tools_by_name.get("search_and_rerank_filings")
        ml_tool = tools_by_name.get("run_foundation_ml_insight")
        sql_tool = tools_by_name.get("execute_readonly_analytics_sql")

        rag_res = (
            rag_tool.func(query=sanitized_prompt, top_k=50, rerank_top_n=5)
            if rag_tool is not None
            else {"rows": []}
        )
        ml_res = (
            ml_tool.func(scenario="timesfm3_multivariate", horizon=6)
            if ml_tool is not None
            else {"rows": []}
        )
        telemetry_res = (
            sql_tool.func(sql=CAPSTONE_SQL_TEMPLATES["agent_events_telemetry"])
            if sql_tool is not None
            else {"rows": []}
        )

        tool_results = {
            "rag": rag_res,
            "foundation_ml": ml_res,
            "telemetry": telemetry_res,
        }
        for tool_name, res in (
            ("search_and_rerank_filings", rag_res),
            ("run_foundation_ml_insight", ml_res),
            ("execute_readonly_analytics_sql", telemetry_res),
        ):
            events.append(
                {
                    "timestamp": _utc_now_iso(),
                    "event_type": "TOOL_COMPLETED",
                    "agent": "multimodal_intelligence_node",
                    "attributes": {
                        "tool_name": tool_name,
                        "rows_returned": len(res.get("rows", [])),
                    },
                }
            )

        draft_model = CapstoneTurnPayload(
            sanitized_prompt=sanitized_prompt,
            rag_hits=list(rag_res.get("rows", [])),
            ml_rows=list(ml_res.get("rows", [])),
            analytics_rows=list(telemetry_res.get("rows", [])),
            mcp_endpoint=HOSTED_BIGQUERY_MCP_URL,
            studio_url=studio_url,
        )
        return Event(
            output=draft_model.model_dump_json(),
            state={
                "tool_results": tool_results,
                "draft_payload_json": draft_model.model_dump_json(),
                "agent_events": events,
            },
        )

    def output_safety_gate(node_input: str, ctx: Context) -> Event:
        """Stage 3: Screen outbound non-dict payload with Cloud DLP v2 BEFORE Regional Model Armor."""
        events = list(ctx.state.get("agent_events", []))
        audit_trace = list(ctx.state.get("audit_trace", []))
        if not ctx.state.get("prompt_allowed", False):
            blocked_msg = "Request blocked by Regional Model Armor safety policy after Cloud DLP v2 screening."
            return Event(
                content=types.Content(
                    role="model", parts=[types.Part.from_text(text=blocked_msg)]
                ),
                output=blocked_msg,
                state={
                    "allowed": False,
                    "blocked": True,
                    "final_answer": blocked_msg,
                    "audit_trace": audit_trace,
                    "agent_events": events,
                },
            )

        raw_json = str(ctx.state.get("draft_payload_json", node_input))
        draft_payload = CapstoneTurnPayload.model_validate_json(raw_json)
        resp_verdict = screen_text_dlp_then_model_armor(
            draft_payload,
            cfg,
            direction="response",
            dlp_client=dlp_client,
            ma_client=ma_client,
        )
        if verdict_store is not None:
            verdict_store["response_verdict"] = resp_verdict

        audit_trace.extend(resp_verdict.audit_trace)
        events.append(
            {
                "timestamp": _utc_now_iso(),
                "event_type": "OUTPUT_SAFETY_SCREEN",
                "agent": "output_safety_gate",
                "attributes": {
                    "allowed": resp_verdict.allowed,
                    "stage": resp_verdict.stage,
                    "dlp_findings_count": resp_verdict.dlp_findings_count,
                    "model_armor_verdict": resp_verdict.model_armor_verdict,
                },
            }
        )
        sanitized_tool_results: dict[str, Any] = {}
        if resp_verdict.allowed:
            screened_obj = resp_verdict.sanitized_payload
            if isinstance(screened_obj, dict):
                try:
                    safe_payload = CapstoneTurnPayload.model_validate(screened_obj)
                except ValueError:
                    safe_payload = draft_payload
            else:
                safe_payload = draft_payload
            sanitized_tool_results = sanitize_dict(
                {
                    "rag": {
                        "tool": "search_and_rerank_filings",
                        "query": safe_payload.sanitized_prompt,
                        "rows": list(safe_payload.rag_hits),
                    },
                    "foundation_ml": {
                        "tool": "run_foundation_ml_insight",
                        "rows": list(safe_payload.ml_rows),
                    },
                    "telemetry": {
                        "tool": "execute_readonly_analytics_sql",
                        "rows": list(safe_payload.analytics_rows),
                    },
                },
                project_id=cfg.project_id,
                mode="mask",
            )
            final_text = (
                f"Grounded Enterprise Intelligence Brief for '{safe_payload.sanitized_prompt}': "
                f"{len(safe_payload.rag_hits)} ranked filing passage(s), "
                f"{len(safe_payload.ml_rows)} foundation ML row(s), "
                f"{len(safe_payload.analytics_rows)} telemetry rollup row(s). "
                f"Explore interactively in Showcase Studio at {safe_payload.studio_url}."
            )
        else:
            final_text = "Response blocked by Regional Model Armor outbound safety gate."

        return Event(
            content=types.Content(role="model", parts=[types.Part.from_text(text=final_text)]),
            output=final_text,
            state={
                "allowed": resp_verdict.allowed,
                "blocked": not resp_verdict.allowed,
                "stage": resp_verdict.stage,
                "final_answer": final_text,
                "tool_results": sanitized_tool_results,
                "audit_trace": audit_trace,
                "agent_events": events,
            },
        )

    n_in = FunctionNode(name="input_safety_gate", func=input_safety_gate)
    n_mid = FunctionNode(name="multimodal_intelligence_node", func=multimodal_intelligence_node)
    n_out = FunctionNode(name="output_safety_gate", func=output_safety_gate)

    return Workflow(
        name="bq_ai_multimodal_capstone_workflow",
        description=(
            "ADK 2.15.0 graph-based Workflow uniting DLP-before-Model-Armor, "
            "multimodal RAG, TabFM 1.1 / TimesFM 3.0, and Managed BigQuery MCP."
        ),
        edges=[
            Edge(from_node=START, to_node=n_in),
            Edge(from_node=n_in, to_node=n_mid),
            Edge(from_node=n_mid, to_node=n_out),
        ],
    )


def run_capstone(
    prompt: str,
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
    bq_client: Any = None,
    tools: list[FunctionTool] | None = None,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Execute the compiled ADK 2.15.0 `Workflow` end-to-end via `InMemoryRunner` with clean teardown."""
    run_id = uuid.uuid4().hex[:8]
    run_owner = f"capstone_run_{run_id}"
    ephemeral_res_id = f"{cfg.project_id}.{cfg.bq_dataset}.ephemeral_capstone_session_{run_id}"
    record_resource(
        "capstone_session",
        ephemeral_res_id,
        owner_tag=run_owner,
        metadata={"lesson": "09.3", "run_id": run_id},
        ledger_path=ledger_path,
    )

    verdict_store: dict[str, SafetyVerdict] = {}
    active_tools = list(tools) if tools is not None else build_capstone_tools(cfg, bq_client=bq_client)
    workflow = build_capstone_workflow(
        cfg,
        dlp_client=dlp_client,
        ma_client=ma_client,
        bq_client=bq_client,
        tools=active_tools,
        verdict_store=verdict_store,
    )
    mcp_toolset = build_readonly_mcp_toolset()
    analytics_plugin = build_analytics_plugin(cfg)
    runner_plugins = (
        [analytics_plugin] if (bq_client is None and cfg.is_valid_project) else None
    )

    async def _drive_workflow() -> tuple[list[Any], dict[str, Any]]:
        async with InMemoryRunner(
            node=workflow,
            app_name="bq_ai_capstone",
            plugins=runner_plugins,
        ) as runner:
            session = await runner.session_service.create_session(
                app_name="bq_ai_capstone",
                user_id="capstone_operator",
            )
            emitted: list[Any] = []
            async for ev in runner.run_async(
                user_id="capstone_operator",
                session_id=session.id,
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=prompt)],
                ),
            ):
                emitted.append(ev)
            updated = await runner.session_service.get_session(
                app_name="bq_ai_capstone",
                user_id="capstone_operator",
                session_id=session.id,
            )
            return emitted, dict(getattr(updated, "state", None) or {})

    try:
        runner_events, state = _run_async_coro(_drive_workflow())
    finally:
        mark_resource_status(
            "capstone_session",
            ephemeral_res_id,
            "DELETED",
            expected_owner_tag=run_owner,
            ledger_path=ledger_path,
        )
        teardown_report = teardown_owner(
            run_owner,
            cfg,
            dry_run=True,
            ledger_path=ledger_path,
        )

    return {
        "workflow_name": workflow.name,
        "graph_nodes": [n.name for n in workflow.graph.nodes] if workflow.graph else [],
        "allowed": bool(state.get("allowed", False)),
        "blocked": bool(state.get("blocked", False)),
        "stage": str(state.get("stage", "")),
        "sanitized_prompt": str(state.get("sanitized_prompt", "")),
        "answer": str(state.get("final_answer", "")),
        "prompt_verdict": verdict_store.get("prompt_verdict"),
        "response_verdict": verdict_store.get("response_verdict"),
        "tool_results": sanitize_dict(
            state.get("tool_results", {}),
            project_id=cfg.project_id,
            mode="mask",
        ),
        "audit_trace": state.get("audit_trace", []),
        "agent_events": state.get("agent_events", []),
        "mcp_endpoint": HOSTED_BIGQUERY_MCP_URL,
        "mcp_tool_filter": list(mcp_toolset.tool_filter or ()),
        "analytics_table": f"{cfg.bq_dataset}.{analytics_plugin.table_id}",
        "studio_url": f"http://127.0.0.1:{cfg.studio_port}",
        "runner_events_count": len(runner_events),
        "teardown_remaining_active": teardown_report.remaining_active,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 09.3 Capstone Reference Solution (ADK 2.15.0 Graph Workflow)."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Inspect compiled Workflow graph, MCP tool_filter, and validated SQL offline.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free live BigQuery dry-run byte estimation on capstone SQL templates.",
    )
    parser.add_argument(
        "--prompt",
        default="Summarize ACME Q4 gross margin expansion and next-6h energy grid load forecast.",
        help="Executive intelligence prompt for live capstone execution.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        tools = build_capstone_tools(cfg)
        wf = build_capstone_workflow(cfg, tools=tools)
        mcp = build_readonly_mcp_toolset()
        summary = {
            "workflow_name": wf.name,
            "graph_nodes": [n.name for n in wf.graph.nodes] if wf.graph else [],
            "tool_declarations": [t._get_declaration().name for t in tools],
            "mcp_endpoint": HOSTED_BIGQUERY_MCP_URL,
            "mcp_tool_filter": list(mcp.tool_filter or ()),
            "studio_url": f"http://127.0.0.1:{cfg.studio_port}",
        }
        print("=== Lesson 09.3 Capstone Solution Plan (Offline) ===")
        print(json.dumps(summary, indent=2))
        for name, raw_sql in CAPSTONE_SQL_TEMPLATES.items():
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(
                rendered,
                location=cfg.bq_location,
                readonly_only=True,
            )
            assert guard.ok, f"Guardrail violation in {name}: {guard.errors}"
            print(f"\n--- Template: {name} [readonly=True, guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 09.3 Capstone Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for name, raw_sql in CAPSTONE_SQL_TEMPLATES.items():
            params = {"search_query": args.prompt} if "@search_query" in raw_sql else None
            est = dry_run_query(raw_sql, cfg, params=params, readonly_only=True)
            print(
                f"Template ({name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 09.3 Capstone Live Run · project={mask_identifier(cfg.project_id)} ===")
    outcome = run_capstone(args.prompt, cfg)
    assert outcome["teardown_remaining_active"] == 0
    print(json.dumps({k: v for k, v in outcome.items() if "verdict" not in k}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
