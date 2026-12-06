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
"""Four-step HITL Metadata Enrichment Agent: download -> enrich -> diff -> publish changeRequest."""

from __future__ import annotations

import difflib
from typing import Any

from google.adk.agents import LlmAgent
from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    build_change_request_rest_request,
    get_catalog_client,
    invoke_dataplex_rest_v1,
    wait_for_bigquery_entry,
)
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, load_config


def download_entry_overview(dataset: str, table: str) -> dict[str, Any]:
    """Download the current `@bigquery` entry and existing overview aspect text."""
    cfg = load_config()
    entry_name = build_bigquery_entry_name(cfg.project_id, cfg.bq_location, dataset, table)
    entry = wait_for_bigquery_entry(get_catalog_client(cfg), entry_name)
    overview = entry.aspects.get("dataplex-types.global.overview")
    current = str(overview.data.get("content", "")) if overview is not None else ""
    return {"entry_name": entry_name, "current_overview": current}


def compute_metadata_diff(current_overview: str, proposed_overview: str) -> dict[str, Any]:
    """Generate a unified diff for human-in-the-loop (HITL) data steward review."""
    diff_lines = list(
        difflib.unified_diff(
            current_overview.splitlines(keepends=True),
            proposed_overview.splitlines(keepends=True),
            fromfile="current_overview.md",
            tofile="proposed_overview.md",
        )
    )
    return {"has_changes": bool(diff_lines), "unified_diff": "".join(diff_lines)}


def submit_overview_change_request(
    entry_name: str,
    proposed_overview: str,
    summary: str,
    approved: bool = False,
) -> dict[str, Any]:
    """Build or publish a Governance Workflow `changeRequest` only after explicit HITL approval."""
    cfg = load_config()
    spec = build_change_request_rest_request(
        cfg.project_id,
        cfg.dataplex_entry_location,
        entry_name,
        proposed_overview=proposed_overview,
        summary=summary,
    )
    if not approved:
        return {"status": "PENDING_HITL_APPROVAL", "request_preview": spec}
    return {"status": "SUBMITTED", "response": invoke_dataplex_rest_v1(spec, cfg)}


root_agent = LlmAgent(
    name="knowledge_catalog_enrichment_agent",
    model=DEFAULT_GEMINI_MODEL,
    description="Drafts, diffs, and submits HITL-gated overview aspect enrichments for Knowledge Catalog entries.",
    instruction=(
        "Follow the 4-step workflow strictly: (1) call download_entry_overview, (2) draft concise "
        "evidence-backed business descriptions including grain, canonical filters, and trap warnings, "
        "(3) produce a unified diff with compute_metadata_diff, and (4) never pass approved=True to "
        "submit_overview_change_request without explicit human steward confirmation."
    ),
    tools=[download_entry_overview, compute_metadata_diff, submit_overview_change_request],
)
