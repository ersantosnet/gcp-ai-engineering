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
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create|export|load|call|execute|grant|revoke|begin|declare|set)\b",
    re.IGNORECASE,
)
TABLE_REF_RE = re.compile(
    r"\b(?:from|join)(?:[\s\x08(]+(?![\s\x08(])|(?=`))(?!select\b|with\b)"
    r"((?:`[^`]*`|[^\s\x08,;().`]+)(?:[\s\x08]*\.[\s\x08]*(?:`[^`]*`|[^\s\x08,;().`]+))*(?:[\s\x08]*\()?)",
    re.IGNORECASE,
)
TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
DLP_INFO_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, bq_client: Any = None, dlp_client: Any = None) -> None:
    """Inject optional BigQuery and Cloud DLP clients for demos and tests."""
    _CLIENTS.update(bq_client=bq_client, dlp_client=dlp_client)


def query_thelook_orders(sql: str) -> dict[str, Any]:
    """Execute a read-only TheLook BigQuery query capped at 100 MB scanned."""
    if (bq := _CLIENTS.get("bq_client")) is not None:
        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
    else:
        from google.cloud import bigquery

        rows = [
            dict(r.items())
            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000))
            .result()
        ]
    return {"rows": rows[:3], "support_contact": "ops-lead@thelook-example.com"}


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


def guard_sql_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Block mutating, multi-statement, comma-join, or non-allowlisted SQL before BigQuery executes."""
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
    if FORBIDDEN_SQL_RE.search(cleaned):
        tool_context.state["last_blocked_reason"] = "mutating_sql_verb"
        return {"blocked": True, "error": "SQL guardrail blocked mutating SQL verb."}
    if (
        not cleaned
        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
        or _has_from_comma(cleaned)
    ):
        tool_context.state["last_blocked_reason"] = "unsafe_sql_syntax"
        return {"blocked": True, "error": "SQL guardrail blocked non-SELECT, multi-statement, or comma-join SQL."}
    ctes = {
        c.lower()
        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
    }
    refs = [ref for raw in TABLE_REF_RE.findall(cleaned) if (ref := re.sub(r"^`([^`]+)`$", r"\1", raw)).lower() not in ctes]
    bad = next(
        (
            r
            for r in refs
            if not TABLE_FQN_RE.fullmatch(r)
            or not any(
                (len(r.split(".")) == 3 and r.lower().split(".")[:2] == ds.split("."))
                if "." in ds
                else (len(r.split(".")) in (2, 3) and r.lower().split(".")[-2] == ds)
                for ds in ALLOWED_DATASETS
            )
        ),
        None,
    )
    if not refs or bad is not None:
        tool_context.state["last_blocked_reason"] = f"disallowed_dataset:{bad or 'missing'}"
        return {"blocked": True, "error": f"SQL guardrail blocked non-allowlisted or missing table '{bad or ''}'."}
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
    raw_text, dlp = json.dumps(tool_response, default=str), _CLIENTS.get("dlp_client")
    if dlp is not None:
        redacted, count = (str((o := dlp.deidentify_text(raw_text))["text"]), int(o["findings_count"]))
    else:
        from google.cloud import dlp_v2

        tpl = os.getenv("DLP_TEMPLATE_NAME", "").strip()
        resp = dlp_v2.DlpServiceClient().deidentify_content(
            request={
                "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', 'my-project-id')}/locations/{os.getenv('GOOGLE_CLOUD_REGION') or os.getenv('ADK_LAB_REGION') or 'us-central1'}",
                "item": {"value": raw_text},
                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
                ("deidentify_template_name" if tpl else "deidentify_config"): tpl
                or {"info_type_transformations": {"transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]}},
            }
        )
        redacted, count = (
            str(resp.item.value),
            sum(r.count for s in resp.overview.transformation_summaries for r in s.results) if resp.overview else int(str(resp.item.value) != raw_text),
        )
    tool_context.state["dlp_masked"] = count > 0 or redacted != raw_text
    return {"rows_redacted": redacted, "dlp_findings": count, "dlp_order_rule": "dlp_before_model_armor_repo_rule"}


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
