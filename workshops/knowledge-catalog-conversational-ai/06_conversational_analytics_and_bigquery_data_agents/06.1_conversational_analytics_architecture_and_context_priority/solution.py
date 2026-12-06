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
"""Lesson 06.1 reference solution: 3-Tier Context Priority, source audit, and billing floor."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import geminidataanalytics  # noqa: E402
from google.protobuf import wrappers_pb2  # noqa: E402
from kc_ai_lab.ca_client import validate_agent_source_count  # noqa: E402
from kc_ai_lab.config import MIN_BYTES_BILLED, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    TRAP_TABLES,
    load_glossary_seed,
)
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def resolve_context_priority(
    p1_examples: Sequence[Mapping[str, Any]],
    p2_terms: Sequence[Mapping[str, Any]],
    p3_instruction: str,
    *,
    question: str,
) -> dict[str, Any]:
    """Select the governing context tier (`P1`, `P2`, or `P3`) for `question`."""
    lowered = question.strip().lower()
    if not lowered:
        raise ValueError("`question` must be non-empty.")

    p2_hit: str | None = None
    for term in p2_terms:
        labels = [str(term.get("display_name", "")), *(str(s) for s in term.get("synonyms", []))]
        if any(lbl and lbl.lower() in lowered for lbl in labels):
            p2_hit = str(term.get("display_name", ""))
            break

    for example in p1_examples:
        triggers = [str(t).lower() for t in example.get("triggers", ())]
        if any(tok and tok in lowered for tok in triggers):
            return {
                "tier": "P1",
                "matched": str(example.get("question", "")),
                "overrode_lower_tiers": bool(p2_hit or p3_instruction.strip()),
            }

    if p2_hit is not None:
        return {
            "tier": "P2",
            "matched": p2_hit,
            "overrode_lower_tiers": bool(p3_instruction.strip()),
        }

    return {
        "tier": "P3",
        "matched": "system_instruction",
        "overrode_lower_tiers": False,
    }


def audit_agent_sources(table_refs: Sequence[tuple[str, str, str]]) -> dict[str, Any]:
    """Audit `(project, dataset, table)` bindings against certification and count budgets."""
    forbidden = TRAP_TABLES | RESTRICTED_TABLES
    blocked_found = sorted({tbl for _, _, tbl in table_refs if tbl in forbidden})
    if blocked_found:
        raise ValueError(
            f"Refusing uncertified trap or restricted PII table(s): {blocked_found}."
        )
    warnings = validate_agent_source_count(len(table_refs))
    count = len(table_refs)
    return {
        "count": count,
        "warnings": warnings,
        "candidate_join_pairs": count * (count - 1) // 2,
    }


def build_guarded_conversation_options(
    max_bytes_billed: int,
) -> geminidataanalytics.ConversationOptions:
    """Build `geminidataanalytics.ConversationOptions` with `big_query_max_billed_bytes >= 50 MiB`."""
    if isinstance(max_bytes_billed, bool) or not isinstance(max_bytes_billed, int):
        raise ValueError("`max_bytes_billed` must be an integer.")
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"`max_bytes_billed` ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB)."
        )
    return geminidataanalytics.ConversationOptions(
        datasource=geminidataanalytics.DatasourceOptions(
            big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
        )
    )


def _run_self_checks(project_id: str, dataset: str, max_bytes_billed: int) -> dict[str, Any]:
    p1 = [
        {
            "question": "Net Realized Margin by category",
            "triggers": ("net realized margin", "realized margin"),
        }
    ]
    p2 = list(load_glossary_seed().get("terms", []))
    p3 = "Format USD to two decimals."
    res_p1 = resolve_context_priority(p1, p2, p3, question="Compute net realized margin by region.")
    res_p2 = resolve_context_priority(p1, p2, p3, question="What is our ILR for CYBER policies?")
    res_p3 = resolve_context_priority(p1, p2, p3, question="Summarize in two concise bullets.")
    assert res_p1["tier"] == "P1" and res_p1["overrode_lower_tiers"] is True
    assert res_p2["tier"] == "P2"
    assert res_p3["tier"] == "P3"

    refs = [(project_id, dataset, tbl) for tbl in sorted(CERTIFIED_TABLES)]
    audit = audit_agent_sources(refs)
    opts = build_guarded_conversation_options(max_bytes_billed)
    return {
        "resolutions": [res_p1, res_p2, res_p3],
        "source_audit": audit,
        "big_query_max_billed_bytes": int(opts.datasource.big_query_max_billed_bytes),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline checks and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        report = _run_self_checks(proj, cfg.bq_dataset, cfg.max_bytes_billed)
        print(json.dumps({"lesson": "06.1_solution", "mode": "dry-run", **report}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    report = _run_self_checks(cfg.project_id, cfg.bq_dataset, cfg.max_bytes_billed)
    print(json.dumps({"lesson": "06.1_solution", "project": cfg.masked_project_id, **report}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
