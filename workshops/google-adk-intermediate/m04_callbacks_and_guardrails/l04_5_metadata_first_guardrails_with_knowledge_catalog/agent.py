# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_5: Metadata-first before_tool_callback using Knowledge Catalog aspects."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, catalog_client: Any = None, bq_client: Any = None) -> None:
    """Inject optional Knowledge Catalog and BigQuery clients for demos and tests."""
    _CLIENTS.update(catalog_client=catalog_client, bq_client=bq_client)


def _clean_table_fqn(table_fqn: str) -> str | None:
    """Strip optional outer backticks only and validate strict BigQuery table FQN syntax."""
    cleaned = re.sub(r"^`([^`]+)`$", r"\1", table_fqn.strip())
    return cleaned if TABLE_FQN_RE.fullmatch(cleaned) else None


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Evaluate sensitivity fields across both offline fake aspects and live Dataplex aspects."""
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


def _fetch_table_aspects(table_fqn: str) -> dict[str, Any]:
    """Read Knowledge Catalog sensitivity aspects for `table_fqn`."""
    cleaned = _clean_table_fqn(table_fqn)
    if cleaned is None:
        return {"classification": "UNKNOWN", "pii_columns": ""}
    catalog = _CLIENTS.get("catalog_client")
    if catalog is not None:
        return dict(catalog.get_entry_aspects(cleaned))
    from google.cloud import dataplex_v1

    parts = cleaned.split(".")
    project = parts[0] if len(parts) == 3 else os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    entry_name = (
        f"projects/{project}/locations/{os.getenv('BQ_LOCATION', 'us').lower()}/entryGroups/@bigquery/"
        f"entries/bigquery.googleapis.com/projects/{project}/datasets/{parts[-2]}/tables/{parts[-1]}"
    )
    entry = dataplex_v1.CatalogServiceClient().get_entry(
        request=dataplex_v1.GetEntryRequest(name=entry_name, view=dataplex_v1.EntryView.ALL)
    )
    aspect_id = os.getenv("ASPECT_TYPE_ID", "adk-data-sensitivity")
    return next(
        (dict(aspect.data) for key, aspect in (entry.aspects or {}).items() if aspect_id in key),
        {"classification": "UNKNOWN", "pii_columns": ""},
    )


def enforce_catalog_sensitivity(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Block invalid or sensitive BigQuery tables via Knowledge Catalog before BigQuery runs."""
    table_fqn = str(args.get("table_fqn", "")).strip()
    cleaned = _clean_table_fqn(table_fqn)
    if cleaned is None:
        tool_context.state["catalog_blocked"] = True
        return {"blocked": True, "error": f"Knowledge Catalog blocked invalid table identifier '{table_fqn}'."}
    aspects = _fetch_table_aspects(cleaned)
    tool_context.state["last_catalog_aspects"] = aspects
    if is_table_sensitive(aspects):
        tool_context.state["catalog_blocked"] = True
        return {
            "blocked": True,
            "error": f"Knowledge Catalog blocked access to sensitive table '{cleaned}'.",
            "aspects": aspects,
        }
    return None


def preview_workshop_table(table_fqn: str, limit: int = 5) -> dict[str, Any]:
    """Read a bounded preview from a non-sensitive copied TheLook table in `adk_workshop`."""
    cleaned = _clean_table_fqn(table_fqn)
    if cleaned is None:
        return {"blocked": True, "error": f"Invalid table identifier '{table_fqn}'."}
    safe_limit = max(1, min(int(limit), 10))
    sql = f"SELECT * FROM `{cleaned}` LIMIT {safe_limit}"
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = bq.query(sql, maximum_bytes_billed=20_000_000)
    else:
        from google.cloud import bigquery

        rows = [
            dict(r.items())
            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=20_000_000))
            .result()
        ]
    return {"table_fqn": cleaned, "rows": rows[:safe_limit]}


root_agent = LlmAgent(
    name="thelook_catalog_guard_agent",
    model=MODEL_ID,
    description="TheLook analyst enforcing Knowledge Catalog sensitivity before BigQuery reads.",
    instruction=(
        "ROLE:CATALOG_GUARD_ANALYST Use preview_workshop_table to inspect tables in adk_workshop. "
        "Explain clearly when Knowledge Catalog blocks a sensitive table."
    ),
    tools=[preview_workshop_table],
    before_tool_callback=enforce_catalog_sensitivity,
)
