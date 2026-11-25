# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_2: Read-only SQL before_tool_callback and Cloud DLP after_tool_callback.

Repository Rule: This repository runs Cloud DLP de-identification BEFORE Regional
Model Armor prompt/response screening so raw PII is masked before safety
classification or downstream logging. This ordering is a repository engineering
standard, not a requirement of official Model Armor documentation.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
ALLOWED_DATASETS = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
FORBIDDEN_SQL_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create)\b", re.IGNORECASE
)
TABLE_REF_RE = re.compile(r"\b(?:from|join)\s+([^\s,;()]+)", re.IGNORECASE)
TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
DLP_INFO_TYPES = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, bq_client: Any = None, dlp_client: Any = None) -> None:
    """Inject optional BigQuery and Cloud DLP clients for demos and tests."""
    _CLIENTS.update(bq_client=bq_client, dlp_client=dlp_client)


def query_thelook_orders(sql: str) -> dict[str, Any]:
    """Execute a read-only TheLook BigQuery query capped at 100 MB scanned."""
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
    else:
        from google.cloud import bigquery

        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
    return {"rows": rows[:3], "support_contact": "ops-lead@thelook-example.com"}


def guard_sql_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Block mutating SQL verbs or non-allowlisted datasets before BigQuery executes."""
    sql = str(args.get("sql", "")).strip()
    if FORBIDDEN_SQL_RE.search(sql):
        tool_context.state["last_blocked_reason"] = "mutating_sql_verb"
        return {"blocked": True, "error": "SQL guardrail blocked mutating SQL verb."}
    for raw in TABLE_REF_RE.findall(sql):
        ref = re.sub(r"^`([^`]+)`$", r"\1", raw)
        parts = ref.lower().split(".")
        if not TABLE_FQN_RE.fullmatch(ref) or not any(
            (len(parts) == 3 and parts[:2] == ds.split("."))
            if "." in ds
            else (len(parts) in (2, 3) and parts[-2] == ds)
            for ds in ALLOWED_DATASETS
        ):
            tool_context.state["last_blocked_reason"] = f"disallowed_dataset:{ref}"
            return {"blocked": True, "error": f"SQL guardrail blocked non-allowlisted table '{ref}'."}
    return None


def deidentify_after_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """Mask PII in tool output with Cloud DLP before model synthesis or Model Armor."""
    if tool_response.get("blocked"):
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
        tpl = os.getenv("DLP_TEMPLATE_NAME", "").strip()
        deid_val: Any = tpl or {
            "info_type_transformations": {
                "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
            }
        }
        resp = dlp_v2.DlpServiceClient().deidentify_content(
            request={
                "parent": parent,
                "item": {"value": raw_text},
                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
                ("deidentify_template_name" if tpl else "deidentify_config"): deid_val,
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


root_agent = LlmAgent(
    name="thelook_guarded_sql_agent",
    model=MODEL_ID,
    description="TheLook analyst enforcing SQL allowlists and Cloud DLP PII masking.",
    instruction=(
        "ROLE:GUARDED_SQL_ANALYST Use query_thelook_orders for TheLook BigQuery KPIs. "
        "Report blocked queries clearly and preserve masked [EMAIL_ADDRESS] placeholders."
    ),
    tools=[query_thelook_orders],
    before_tool_callback=guard_sql_before_tool,
    after_tool_callback=deidentify_after_tool,
)
