# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Stage 2 Capstone (l06_1): TheLook Daily KPI Workflow uniting M01-M05 pillars.

Repository Rule: Cloud DLP de-identification runs BEFORE Regional Model Armor
prompt/response screening and before LLM synthesis or audit logging. This ordering
is a repository engineering standard, not a Model Armor vendor requirement.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Mapping
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event
from google.adk.tools import FunctionTool
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.adk.workflow import Workflow, node
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
FORBIDDEN_SQL_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create|export|load|call|execute|grant|revoke|begin|declare|set)\b",
    re.IGNORECASE,
)
TABLE_REF_RE = re.compile(
    r"\b(?:from|join)(?:[\s\x08(]+(?![\s\x08(])|(?=`))(?!select\b|with\b)"
    r"((?:`[^`]*`|[^\s\x08,;().`]+)(?:[\s\x08]*\.[\s\x08]*(?:`[^`]*`|[^\s\x08,;().`]+))*(?:[\s\x08]*\()?)",
    re.IGNORECASE,
)
TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
DLP_INFO_TYPES = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
_CLIENTS: dict[str, Any] = {}
PUBLISHED_BRIEFS: list[dict[str, Any]] = []


def configure_clients(
    *,
    bq_client: Any = None,
    dlp_client: Any = None,
    catalog_client: Any = None,
    log_sink: Any = None,
) -> None:
    """Inject optional clients for demos and unit tests (cleared to None for live GCP)."""
    _CLIENTS.update(
        bq_client=bq_client,
        dlp_client=dlp_client,
        catalog_client=catalog_client,
        log_sink=log_sink,
    )


def _emit_log(payload: dict[str, Any]) -> None:
    """Write structured lifecycle audit entry to injected sink or Google Cloud Logging."""
    sink = _CLIENTS.get("log_sink")
    if sink is not None:
        sink(payload)
        return
    from google.cloud import logging as cloud_logging

    client = cloud_logging.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    client.logger("adk_thelook_capstone").log_struct(
        payload, severity=str(payload.get("severity", "INFO"))
    )


def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
    """Record turn start timestamp and emit structured agent_start audit entry."""
    callback_context.state["turn_start_time"] = time.time()
    _emit_log(
        {
            "event": "agent_start",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
        }
    )
    return None


def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
    """Record per-turn latency in session state and emit structured agent_end entry."""
    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
    duration_sec = round(max(0.0, time.time() - start_ts), 4)
    callback_context.state["last_run_duration_sec"] = duration_sec
    _emit_log(
        {
            "event": "agent_end",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "duration_sec": duration_sec,
        }
    )
    return None


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Return True when Knowledge Catalog aspects mark a table restricted or PII-bearing."""
    return (
        not isinstance(aspects, Mapping)
        or any(
            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
            for v in (aspects.get("data_governance.allowed_for_llm"),)
            if v is not None
        )
        or bool(aspects.get("data_governance.pii_present"))
        or not any(
            v is not None
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
        )
        or any(
            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
            if v is not None
        )
        or bool(str(aspects.get("pii_columns") or "").strip())
    )


def _clean_table_fqn(raw: str) -> str | None:
    """Strip optional outer backticks only and validate strict BigQuery table FQN syntax."""
    cleaned = re.sub(r"^`([^`]+)`$", r"\1", raw.strip())
    return cleaned if TABLE_FQN_RE.fullmatch(cleaned) else None


def _fetch_catalog_aspects(table_fqn: str) -> dict[str, Any]:
    """Fetch Knowledge Catalog aspects via injected fake or live Dataplex Catalog API."""
    cleaned = _clean_table_fqn(table_fqn)
    if cleaned is None or "information_schema" in cleaned.lower().split("."):
        return {"classification": "UNKNOWN", "pii_columns": ""}
    catalog = _CLIENTS.get("catalog_client")
    if catalog is not None:
        return dict(catalog.get_entry_aspects(cleaned))
    from google.cloud import dataplex_v1

    parts = cleaned.split(".")
    proj = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    if len(parts) == 3 and parts[0] != proj:
        return {"classification": "UNKNOWN", "pii_columns": ""}
    bq_loc = os.getenv("BQ_LOCATION", "us").lower()
    entry_name = (
        f"projects/{proj}/locations/{bq_loc}/entryGroups/@bigquery/entries/"
        f"bigquery.googleapis.com/projects/{proj}/datasets/{parts[-2]}/tables/{parts[-1]}"
    )
    entry = dataplex_v1.CatalogServiceClient().get_entry(
        request=dataplex_v1.GetEntryRequest(name=entry_name, view=dataplex_v1.EntryView.ALL)
    )
    aspect_id = os.getenv("ASPECT_TYPE_ID", "adk-data-sensitivity")
    for key, aspect in (entry.aspects or {}).items():
        if aspect_id in key:
            return {k: v for k, v in dict(aspect.data).items()}
    return {"classification": "UNKNOWN", "pii_columns": ""}


def _has_from_comma(cleaned: str) -> bool:
    """Return True when any FROM clause contains a top-level comma join or unbalanced delimiters."""
    cur, parts, depth = (
        re.sub(
            r"(?<![A-Za-z0-9_.])\d+\.(?!\d)|(?:[.<@]\s*|\bas\s+)[a-zA-Z_][a-zA-Z0-9_]*",
            " _ ",
            re.sub(r"`[^`]*`", " _ ", cleaned),
            flags=re.IGNORECASE,
        ),
        [],
        0,
    )
    while ("(" in cur or "[" in cur) and depth < 64 and (
        nxt := re.sub(
            r"(\b(?:from|join)[\s(]*)?\(([^()\[\]]*)\)|\[([^\[\]()]*)\]",
            lambda m: (
                f"{m.group(1)} {m.group(2)} "
                if m.group(2) is not None
                and m.group(1)
                and not re.search(r"^\s*(?:select|with)\b|\b(?:union|intersect|except)\b", m.group(2), re.IGNORECASE)
                else (parts.append(m.group(2) if m.group(2) is not None else m.group(3)), f"{m.group(1) or ''} _ ")[1]
            ),
            cur,
            flags=re.IGNORECASE,
        )
    ) != cur:
        cur, depth = nxt, depth + 1
    return any(ch in cur for ch in ("`", "(", ")", "[", "]")) or any(
        "," in m.group(1)
        for p in (*parts, cur)
        for m in re.finditer(
            r"\bfrom\b([\s\S]*?)(?=\b(?:where|group\s+by|having|qualify|window|order\s+by|limit|union|intersect|except)\b|$)",
            p,
            re.IGNORECASE,
        )
    )


def guard_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Enforce read-only SQL and Knowledge Catalog sensitivity on table_fqn and all SQL refs."""
    if tool.name != "run_governed_kpi_query":
        return None
    cleaned = re.sub(
        r";\s*$",
        "",
        re.sub(
            r"`[^`\r\n]*`|/\*[\s\S]*?(?:\*/|$)|--[^\r\n]*|#[^\r\n]*"
            r"|(?i:\b(?:rb|br|r))(?:"
            r"'''(?:(?!''')[\s\S])*(?:(''')|$)|"
            r'"""(?:(?!""")[\s\S])*(?:(""")|$)|'
            r"'(?!'')[^'\r\n]*(?:(')|[\r\n]|$)|"
            r'"(?!"")[^"\r\n]*(?:(")|[\r\n]|$)'
            r")|"
            r"'''(?:\\[\s\S]|'(?!'')|[^'\\])*(?:(''')|\\|$)|"
            r'"""(?:\\[\s\S]|"(?!"")|[^"\\])*(?:(""")|\\|$)|'
            r"'(?!'')(?:\\[^\r\n]|[^'\\\r\n])*(?:(')|\\|[\r\n]|$)|"
            r'"(?!"")(?:\\[^\r\n]|[^"\\\r\n])*(?:(")|\\|[\r\n]|$)|\x08',
            lambda m: (
                ";;"
                if (m.group(0)[0] == "`" and "\\" in m.group(0))
                or (m.group(0).startswith("/*") and not (m.group(0).endswith("*/") and len(m.group(0)) >= 4))
                or (
                    m.group(0)[0] not in ("`", "/", "-", "#", "\x08")
                    and (not any(m.groups()) or (m.group(0)[0] in "rRbB" and ("\\'" in m.group(0) or '\\"' in m.group(0))))
                )
                else (m.group(0) if m.group(0)[0] == "`" else " ")
            ),
            str(args.get("sql", "")),
        ).strip(),
    ).strip()
    if (
        not cleaned
        or FORBIDDEN_SQL_RE.search(cleaned)
        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
    ):
        tool_context.state["sql_blocked"] = True
        return {"blocked": True, "error": "SQL guardrail blocked empty, non-SELECT, multi-statement, or mutating SQL."}
    clean_fqn = _clean_table_fqn(str(args.get("table_fqn", "")))
    ctes = {
        c.lower()
        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
    }
    raw_refs = [
        r for r in TABLE_REF_RE.findall(cleaned) if re.sub(r"^`([^`]+)`$", r"\1", r).lower() not in ctes
    ]
    if clean_fqn is None or not raw_refs or _has_from_comma(cleaned):
        tool_context.state["catalog_blocked"] = True
        return {"blocked": True, "error": "Guardrail blocked malformed, comma-join, or missing SQL table reference."}
    targets: list[str] = [clean_fqn]
    for raw_ref in raw_refs:
        cleaned_ref = _clean_table_fqn(raw_ref)
        if cleaned_ref is None:
            tool_context.state["catalog_blocked"] = True
            return {"blocked": True, "error": f"Guardrail blocked malformed SQL table '{raw_ref}'."}
        if cleaned_ref not in targets:
            targets.append(cleaned_ref)
    for target_tbl in targets:
        aspects = _fetch_catalog_aspects(target_tbl)
        tool_context.state["last_catalog_aspects"] = aspects
        if is_table_sensitive(aspects):
            tool_context.state["catalog_blocked"] = True
            return {"blocked": True, "error": f"Knowledge Catalog blocked sensitive table '{target_tbl}'."}
    return None


def deidentify_after_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """Run Cloud DLP PII de-identification on BigQuery tool output (DLP-first repo rule)."""
    if tool.name != "run_governed_kpi_query" or tool_response.get("blocked"):
        return None
    raw_text = json.dumps(tool_response, default=str)
    dlp = _CLIENTS.get("dlp_client")
    if dlp is not None:
        out = dlp.deidentify_text(raw_text)
        redacted, count = str(out["text"]), int(out["findings_count"])
    else:
        from google.cloud import dlp_v2

        reg = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
        parent = f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', 'my-project-id')}/locations/{reg}"
        resp = dlp_v2.DlpServiceClient().deidentify_content(
            request={
                "parent": parent,
                "item": {"value": raw_text},
                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
                "deidentify_config": {
                    "info_type_transformations": {
                        "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
                    }
                },
            }
        )
        redacted = str(resp.item.value)
        count = sum(r.count for s in resp.overview.transformation_summaries for r in s.results) if resp.overview else int(redacted != raw_text)
    tool_context.state["dlp_masked"] = count > 0 or redacted != raw_text
    return {
        "rows_redacted": redacted,
        "dlp_findings": count,
        "dlp_order_rule": "dlp_before_model_armor_repo_rule",
    }


def run_governed_kpi_query(table_fqn: str, sql: str) -> dict[str, Any]:
    """Execute a bounded read-only KPI query against an approved TheLook table."""
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
    else:
        from google.cloud import bigquery

        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
    return {"table_fqn": table_fqn, "rows": rows[:3], "owner_contact": "ops-lead@thelook-example.com"}


def publish_daily_kpi_brief(headline: str, summary: str) -> dict[str, Any]:
    """Publish the daily TheLook executive KPI brief after human-in-the-loop approval."""
    record = {"status": "PUBLISHED", "headline": headline, "summary": summary}
    PUBLISHED_BRIEFS.append(record)
    return record


@node
def prepare_kpi_scope(node_input: str, ctx: Context) -> Event:
    """Initialize daily KPI window and stage markers before LLM execution."""
    return Event(
        output=f"Prepared daily KPI workflow for request: {node_input}",
        state={"kpi_window": "last_7_days", "workflow_stage": "prepared"},
    )


kpi_analyst_node = LlmAgent(
    name="kpi_analyst_node",
    model=MODEL_ID,
    description="Governed TheLook KPI analyst enforcing Catalog, SQL, DLP, and HITL gates.",
    instruction=(
        "ROLE:CAPSTONE_KPI_ANALYST Inspect the requested TheLook tables using run_governed_kpi_query. "
        "Query `adk_workshop.thelook_orders_copy` directly using its columns (order_id, status, num_of_item, "
        "gender, created_at) without querying INFORMATION_SCHEMA. Respect Knowledge Catalog blocks, preserve "
        "Cloud DLP [EMAIL_ADDRESS] masks, and call publish_daily_kpi_brief once KPI metrics are gathered."
    ),
    tools=[
        run_governed_kpi_query,
        FunctionTool(func=publish_daily_kpi_brief, require_confirmation=True),
    ],
    output_key="analyst_brief",
    before_agent_callback=on_before_agent,
    after_agent_callback=on_after_agent,
    before_tool_callback=guard_before_tool,
    after_tool_callback=deidentify_after_tool,
)


@node
def compile_executive_brief(node_input: str, ctx: Context) -> Event:
    """Finalize the workflow, mark completion in session state, and emit executive summary."""
    brief_body = str(ctx.state.get("analyst_brief", node_input))
    final_text = f"[Stage 2 Daily KPI Brief | window={ctx.state.get('kpi_window', 'last_7_days')}] {brief_body}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=final_text)]),
        output=final_text,
        state={"workflow_stage": "completed", "executive_brief": final_text},
    )


root_agent = Workflow(
    name="thelook_daily_kpi_workflow",
    description="Stage 2 Capstone Workflow uniting graph orchestration, Catalog, SQL, DLP, HITL, and Cloud Logging.",
    edges=[
        ("START", prepare_kpi_scope),
        (prepare_kpi_scope, kpi_analyst_node),
        (kpi_analyst_node, compile_executive_brief),
    ],
)

app = App(
    name="l06_1_daily_kpi_workflow",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
