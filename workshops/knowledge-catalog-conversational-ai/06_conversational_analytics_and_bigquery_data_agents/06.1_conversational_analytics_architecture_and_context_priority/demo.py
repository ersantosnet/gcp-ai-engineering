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
"""Lesson 06.1 demo: 3-Tier Context Priority, source budgets, and billing-floor enforcement."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import geminidataanalytics  # noqa: E402
from google.protobuf import wrappers_pb2  # noqa: E402
from kc_ai_lab.ca_client import (  # noqa: E402
    HARD_MAX_SOURCES,
    RECOMMENDED_MAX_SOURCES,
    build_example_query,
    validate_agent_source_count,
)
from kc_ai_lab.config import MIN_BYTES_BILLED, KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    TRAP_TABLES,
    load_glossary_seed,
)
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402
from kc_ai_lab.pricing import estimate_bq_scan_cost_usd  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

LESSON_DIR = Path(__file__).resolve().parent
P1_SQL_PATH = LESSON_DIR / "demo.sql"

SYSTEM_INSTRUCTION_P3 = (
    "You are a governed enterprise analytics assistant for kc_ai_workshop.\n"
    "1. Prefer verified P1 parameterized KPI queries whenever the user asks for an approved metric.\n"
    "2. Format USD totals to 2 decimal places and percentages to 2 decimal places.\n"
    "3. Refuse requests targeting uncertified dumps (tmp_retail_revenue_dump_v2) or PII tables.\n"
)


def split_sql_statements(sql_text: str) -> list[str]:
    """Split `demo.sql` into non-empty GoogleSQL statements without splitting inside `--` comments."""
    no_comments = "\n".join(
        ln for ln in sql_text.splitlines() if not ln.lstrip().startswith("--")
    )
    return [stmt.strip() for stmt in no_comments.split(";") if stmt.strip()]


def build_p1_verified_queries(sql_path: Path = P1_SQL_PATH) -> list[dict[str, Any]]:
    """Load `demo.sql` statements and pair them with `ExampleQuery` (`v1`) protos."""
    stmts = split_sql_statements(sql_path.read_text(encoding="utf-8"))
    specs = [
        (
            "What is the Net Realized Margin by category for a region since a given date?",
            [
                {"name": "region", "description": "Sales region (e.g., North America, EMEA)", "data_type": "STRING"},
                {"name": "start_date", "description": "Inclusive ISO start date", "data_type": "DATE"},
            ],
            ("net realized margin", "realized margin", "margin by category"),
        ),
        (
            "Compare Regulatory Default vs 30+ DPD delinquency and average interest rate for a loan segment.",
            [
                {"name": "prod_seg_cd", "description": "Loan product segment (SME, AUTO, MORTGAGE, PERSONAL)", "data_type": "STRING"},
            ],
            ("regulatory default", "30+ dpd", "delinquency", "interest rate"),
        ),
        (
            "What is the 30-day unplanned readmission rate by department for a network region?",
            [
                {"name": "network_region", "description": "Hospital region (Metro-North, Valley-Central, Coastal-East)", "data_type": "STRING"},
            ],
            ("readmission", "unplanned readmission"),
        ),
    ]
    records: list[dict[str, Any]] = []
    for sql_stmt, (question, params, triggers) in zip(stmts, specs, strict=True):
        guard = validate_sql_guardrails(
            sql_stmt,
            readonly_only=True,
            max_bytes_billed=MIN_BYTES_BILLED,
            blocked_tables=TRAP_TABLES | RESTRICTED_TABLES,
        )
        if not guard.ok:
            raise ValueError(f"P1 SQL failed guardrails: {guard.errors}")
        proto = build_example_query(question, sql_stmt, parameters=params)
        records.append(
            {
                "question": question,
                "parameters": params,
                "triggers": triggers,
                "sql": sql_stmt,
                "proto_type": type(proto).__name__,
                "param_count": len(proto.parameters),
            }
        )
    return records


def build_conversation_options(max_bytes_billed: int) -> geminidataanalytics.ConversationOptions:
    """Build `ConversationOptions` enforcing the `>= 50 MiB` BigQuery billing floor."""
    if isinstance(max_bytes_billed, bool) or max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"max_bytes_billed ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB)."
        )
    return geminidataanalytics.ConversationOptions(
        datasource=geminidataanalytics.DatasourceOptions(
            big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
        )
    )


def resolve_tier_for_question(
    question: str,
    p1_records: Sequence[dict[str, Any]],
    p2_terms: Sequence[dict[str, Any]],
) -> dict[str, str]:
    """Deterministically report which context tier (`P1`, `P2`, or `P3`) governs `question`."""
    lowered = question.lower()
    for rec in p1_records:
        if any(tok in lowered for tok in rec["triggers"]):
            return {
                "tier": "P1_VERIFIED_EXAMPLE_QUERY",
                "matched": rec["question"],
                "reason": "Matched steward-verified parameterized ExampleQuery template.",
            }
    for term in p2_terms:
        candidates = [str(term.get("display_name", "")), *(str(s) for s in term.get("synonyms", []))]
        if any(c and c.lower() in lowered for c in candidates):
            return {
                "tier": "P2_GLOSSARY_AND_ASPECTS",
                "matched": str(term["display_name"]),
                "reason": "No exact P1 SQL match; grounded via Knowledge Catalog glossary term.",
            }
    return {
        "tier": "P3_SYSTEM_INSTRUCTION",
        "matched": "SYSTEM_INSTRUCTION_P3",
        "reason": "Fallback to behavioral formatting and refusal instructions.",
    }


def build_plan(cfg: KcAiConfig) -> dict[str, Any]:
    """Assemble the offline-inspectable 3-Tier Context Priority execution plan."""
    p1_records = build_p1_verified_queries()
    glossary = load_glossary_seed()
    p2_terms = list(glossary.get("terms", []))
    certified = sorted(CERTIFIED_TABLES)
    source_warnings = validate_agent_source_count(len(certified))
    conv_opts = build_conversation_options(cfg.max_bytes_billed)

    sample_questions = [
        "Show Net Realized Margin by category for EMEA since 2026-01-01.",
        "Explain our actuarial loss ratio formula for AUTO policies.",
        "Format all dollar figures cleanly in a short executive summary.",
    ]
    resolutions = [
        {"question": q, **resolve_tier_for_question(q, p1_records, p2_terms)}
        for q in sample_questions
    ]
    return {
        "lesson": "06.1_conversational_analytics_architecture_and_context_priority",
        "project": cfg.masked_project_id or "<unset-dry-run>",
        "bq_dataset": cfg.bq_dataset,
        "source_budget": {
            "certified_table_count": len(certified),
            "recommended_max": RECOMMENDED_MAX_SOURCES,
            "hard_max": HARD_MAX_SOURCES,
            "candidate_join_pairs": len(certified) * (len(certified) - 1) // 2,
            "warnings": source_warnings,
            "excluded_trap_tables": sorted(TRAP_TABLES),
            "excluded_restricted_tables": sorted(RESTRICTED_TABLES),
        },
        "billing_guard": {
            "min_bytes_billed_floor": MIN_BYTES_BILLED,
            "configured_max_bytes_billed": int(conv_opts.datasource.big_query_max_billed_bytes),
            "worst_case_scan_cost_usd": estimate_bq_scan_cost_usd(cfg.max_bytes_billed),
        },
        "context_tiers": {
            "P1_example_queries": len(p1_records),
            "P2_glossary_terms": len(p2_terms),
            "P3_instruction_chars": len(SYSTEM_INSTRUCTION_P3),
        },
        "sample_resolutions": resolutions,
    }


def run_live_bq_dry_runs(cfg: KcAiConfig, p1_records: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run zero-cost BigQuery dry-run estimation against live `kc_ai_workshop` tables."""
    from google.cloud import bigquery

    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    sample_params = [
        [
            bigquery.ScalarQueryParameter("region", "STRING", "North America"),
            bigquery.ScalarQueryParameter("start_date", "DATE", "2026-01-01"),
        ],
        [bigquery.ScalarQueryParameter("prod_seg_cd", "STRING", "SME")],
        [bigquery.ScalarQueryParameter("network_region", "STRING", "Metro-North")],
    ]
    results: list[dict[str, Any]] = []
    for rec, qparams in zip(p1_records, sample_params, strict=True):
        job_cfg = bigquery.QueryJobConfig(
            dry_run=True,
            use_query_cache=False,
            query_parameters=qparams,
            maximum_bytes_billed=cfg.max_bytes_billed,
            default_dataset=f"{cfg.project_id}.{cfg.bq_dataset}",
        )
        job = client.query(rec["sql"], job_config=job_cfg)
        est_bytes = int(job.total_bytes_processed or 0)
        results.append(
            {
                "question": rec["question"],
                "estimated_bytes_processed": est_bytes,
                "within_cap": est_bytes <= cfg.max_bytes_billed,
                "estimated_cost_usd": estimate_bq_scan_cost_usd(est_bytes),
            }
        )
    return results


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print JSON plan and exit 0.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate SQL guardrails, source counts, and ConversationOptions offline and exit 0.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan or args.dry_run:
        cfg = load_config()
        plan = build_plan(cfg)
        if args.dry_run:
            # Verify negative guardrails deterministically without mutating any cloud state.
            warn_35 = validate_agent_source_count(35)
            assert warn_35, "Expected warning for 35 sources (> 20 recommended)."
            plan["dry_run_checks"] = {
                "p1_sql_guardrails": "PASS",
                "warn_at_35_sources": warn_35[0],
                "trap_table_blocked": not validate_sql_guardrails(
                    "SELECT * FROM kc_ai_workshop.tmp_retail_revenue_dump_v2",
                    blocked_tables=TRAP_TABLES | RESTRICTED_TABLES,
                ).ok,
            }
        print(json.dumps(plan, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("bigquery.googleapis.com", "geminidataanalytics.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    p1_records = build_p1_verified_queries()
    dry_runs = run_live_bq_dry_runs(cfg, p1_records)
    print(json.dumps({"project": cfg.masked_project_id, "live_bq_dry_runs": dry_runs}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
