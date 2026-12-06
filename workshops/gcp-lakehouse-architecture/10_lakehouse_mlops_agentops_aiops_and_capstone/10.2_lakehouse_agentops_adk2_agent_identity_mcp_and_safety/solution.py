#!/usr/bin/env python3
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
"""Lesson 10.2 Solution [LIVE-CORE, Break-It #15b]: Safety-trace verifier & MCP tier policy."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
MedallionTier = Literal["bronze", "silver", "gold"]

_TIER_ALLOWLISTS: dict[MedallionTier, frozenset[str]] = {
    "bronze": frozenset(
        {"search_entries", "lookup_entry", "search_lineage", "list_batches", "get_dag_run"}
    ),
    "silver": frozenset(
        {
            "list_dataset_ids",
            "list_table_ids",
            "get_table_info",
            "execute_sql_readonly",
            "search_entries",
            "lookup_entry",
            "lookup_context",
            "search_lineage",
            "list_batches",
            "get_dag_run",
            "query_activity",
        }
    ),
    "gold": frozenset(
        {
            "list_data_products",
            "get_data_product",
            "list_data_assets",
            "lookup_context",
            "execute_sql_readonly",
            "get_table_info",
            "get_gold_customer_summary",
        }
    ),
}


def verify_safety_trace_order(
    audit_trace: Sequence[Mapping[str, Any]],
    *,
    forbidden_raw_pii: Sequence[str] = (),
) -> tuple[bool, str]:
    """Verify every Model Armor step is immediately preceded by Cloud DLP v2 without raw PII."""
    if not audit_trace:
        return False, "Audit trace is empty."
    dlp_seen_before_armor = False
    armor_count = 0
    for idx, entry in enumerate(audit_trace):
        stage = str(entry.get("stage", "")).strip().lower()
        if stage == "dlp_deidentify":
            dlp_seen_before_armor = True
        elif stage == "model_armor":
            if not dlp_seen_before_armor:
                return (
                    False,
                    f"Break-It #15b violation at index {idx}: model_armor called without preceding dlp_deidentify.",
                )
            serialized = json.dumps(dict(entry), default=str)
            for pii in forbidden_raw_pii:
                if pii and pii in serialized:
                    return (
                        False,
                        f"Raw PII token leaked into model_armor trace entry at index {idx}.",
                    )
            armor_count += 1
            dlp_seen_before_armor = False
    if armor_count == 0:
        return False, "Audit trace contains no model_armor verification stage."
    return True, "ok"


def build_medallion_mcp_policy(
    tier: MedallionTier,
    requested_tools: Sequence[str],
) -> dict[str, Any]:
    """Filter requested MCP tools against strict read-only per-tier allowlists."""
    if tier not in _TIER_ALLOWLISTS:
        raise ValueError(f"Unsupported Medallion tier: {tier!r}.")
    allowed_set = _TIER_ALLOWLISTS[tier]
    allowed: list[str] = []
    denied: list[str] = []
    for tool in requested_tools:
        clean = tool.strip()
        if not clean:
            continue
        if clean in allowed_set:
            allowed.append(clean)
        else:
            denied.append(clean)
    return {
        "tier": tier,
        "required_iam_role": "roles/mcp.toolUser",
        "allowed_tools": sorted(set(allowed)),
        "denied_tools": sorted(set(denied)),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    policy = build_medallion_mcp_policy(
        "gold",
        ["execute_sql_readonly", "execute_sql", "get_data_product", "delete_service"],
    )
    ok_good, _ = verify_safety_trace_order(
        [{"order": 1, "stage": "dlp_deidentify"}, {"order": 2, "stage": "model_armor"}]
    )
    ok_bad, bad_msg = verify_safety_trace_order(
        [{"order": 1, "stage": "model_armor"}, {"order": 2, "stage": "dlp_deidentify"}]
    )
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "gold_mcp_policy": policy,
                "ordered_trace_ok": ok_good,
                "reversed_trace_blocked": not ok_bad,
                "reversed_reason": bad_msg,
                "telemetry_rows": rows,
            },
            indent=2,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Verify Break-It #15b Order Guard",
            "Confirm every model_armor entry follows dlp_deidentify with zero raw PII leakage",
        ),
        (
            "Filter Gold MCP Allowlist",
            "Allow execute_sql_readonly & get_data_product; reject execute_sql & delete_service",
        ),
        (
            "Run Solution Telemetry SQL",
            "Flag DLP order violations and >5% Model Armor block rates in us-central1",
        ),
    )
    return run_lesson_cli(
        lesson_id="10.2",
        title="Lakehouse AgentOps Solution (Break-It #15b)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
