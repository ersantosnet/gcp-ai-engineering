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
"""Lesson 01.1 demo: Ungoverned NL2SQL failure baseline & Knowledge Catalog core model."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    get_catalog_client,
    wait_for_bigquery_entry,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    TRAP_TABLES,
)
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

DATA_CATALOG_DEPRECATION_DATE: str = "2026-06-01"
LEGACY_MIGRATION_MAP: dict[str, str] = {
    "TagTemplate": "AspectType (dataplex_v1)",
    "Tag": "Aspect attached to Entry or @Schema.<column>",
    "CustomEntry": "Entry inside custom EntryGroup with explicit EntryType",
    "datacatalog.search_catalog": "CatalogServiceClient.search_entries(semantic_search=True)",
    "BigQueryPolicyTags": "EXEMPT — keep BigQuery taxonomies & DataPolicy bindings active",
}
INSPECT_TABLES: tuple[str, ...] = (
    "retail_fct_orders_certified",
    "tmp_retail_revenue_dump_v2",
    "fintech_loan_ledger",
)


def compute_seed_trap_diagnostics() -> dict[str, Any]:
    """Compute exact row-count drift encoded in `data/seed_kc_mesh.sql` (deterministic math)."""
    base_orders = 500
    duplicate_extra = sum(1 for order_id in range(1, base_orders + 1) if order_id % 3 == 0)
    cancelled = sum(1 for order_id in range(1, base_orders + 1) if order_id % 10 == 0)
    returned = sum(1 for order_id in range(1, base_orders + 1) if order_id % 10 == 1)
    valid_active = base_orders - cancelled - returned
    dump_rows = base_orders + duplicate_extra
    return {
        "base_orders": base_orders,
        "dump_rows": dump_rows,
        "duplicate_extra_rows": duplicate_extra,
        "cancelled_rows": cancelled,
        "returned_rows": returned,
        "valid_active_rows": valid_active,
        "row_inflation_pct_vs_active": round(((dump_rows - valid_active) / valid_active) * 100.0, 2),
    }


def build_catalog_identifiers(
    project_id: str,
    bq_location: str,
    dataset: str,
    table: str,
) -> dict[str, str]:
    """Return canonical Dataplex entry name, FQN, EntryGroup, and BigQuery SQL identifier."""
    loc = bq_location.strip().lower()
    return {
        "table": table,
        "entry_group": f"projects/{project_id}/locations/{loc}/entryGroups/@bigquery",
        "entry_type": "projects/dataplex-types/locations/global/entryTypes/bigquery-table",
        "entry_name": build_bigquery_entry_name(project_id, bq_location, dataset, table),
        "fqn": f"bigquery:{project_id}.{dataset}.{table}",
        "sql_identifier": f"`{project_id}.{dataset}.{table}`",
    }


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return human-readable execution plan without invoking network APIs."""
    proj_label = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Inspect deterministic Retail & FinTech NL2SQL trap ratios for `{proj_label}.{cfg.bq_dataset}`.",
        f"2. Construct `@bigquery` Entry names & FQNs in lowercase location `{cfg.dataplex_entry_location}`.",
        "3. Validate `demo.sql` read-only statements with `kc_ai_lab.sql_guard.validate_sql_guardrails`.",
        "4. Review Data Catalog deprecation cutoff (`2026-06-01`; BigQuery policy tags exempt).",
        "5. [Live only] Execute trap-vs-certified BigQuery SQL with `maximum_bytes_billed` guardrail and poll `@bigquery` entries via `wait_for_bigquery_entry`.",
    ]


def validate_demo_sql(sql_path: Path) -> list[tuple[int, bool, list[str]]]:
    """Validate every semicolon-delimited query in `demo.sql` against read-only guardrails."""
    raw = sql_path.read_text(encoding="utf-8")
    results: list[tuple[int, bool, list[str]]] = []
    statements = [chunk.strip() for chunk in raw.split(";") if chunk.strip()]
    for idx, stmt in enumerate(statements, start=1):
        guard = validate_sql_guardrails(
            stmt,
            readonly_only=True,
            blocked_tables=RESTRICTED_TABLES,
        )
        results.append((idx, guard.ok, guard.errors))
    return results


def run_live(cfg: KcAiConfig) -> None:
    """Run live trap-vs-certified BigQuery queries and poll `@bigquery` Dataplex entries."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery

    bq_client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    job_cfg = bigquery.QueryJobConfig(
        maximum_bytes_billed=cfg.max_bytes_billed,
        labels={"workshop": "kc-ai", "lesson": "01-1"},
    )
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    rendered = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    statements = [chunk.strip() for chunk in rendered.split(";") if chunk.strip()]

    for idx, stmt in enumerate(statements, start=1):
        print(f"\n[live][bigquery] Running statement {idx}/{len(statements)}...")
        job = bq_client.query(stmt, job_config=job_cfg)
        rows = list(job.result(timeout=90))
        print(f"  rows={len(rows)} bytes_billed={job.total_bytes_billed or 0}")
        for row in rows:
            print(f"  {dict(row.items())}")

    cat_client = get_catalog_client(cfg)
    print("\n[live][catalog] Polling @bigquery entries with exponential backoff...")
    for table in INSPECT_TABLES:
        entry_name = build_bigquery_entry_name(cfg.project_id, cfg.bq_location, cfg.bq_dataset, table)
        try:
            entry = wait_for_bigquery_entry(cat_client, entry_name, max_attempts=4, base_delay_s=1.0)
            print(
                f"  OK {table} | entry_type={entry.entry_type.rsplit('/', 1)[-1]} "
                f"| aspects={len(entry.aspects)}"
            )
        except (TimeoutError, GoogleAPICallError) as exc:
            print(f"  WARN {table}: {type(exc).__name__}: {exc}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.1: Ungoverned NL2SQL baseline & Knowledge Catalog core model."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print steps and exit 0.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline SQL guardrail checks, trap math, and identifier formatting without network calls.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[01.1] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        diag = compute_seed_trap_diagnostics()
        print(f"\n[01.1][dry-run] Retail seed trap diagnostics: {diag}")
        print(
            f"[01.1][dry-run] Mesh classification: certified={len(CERTIFIED_TABLES)} "
            f"trap={len(TRAP_TABLES)} restricted={len(RESTRICTED_TABLES)}"
        )
        sample_project = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        for table in INSPECT_TABLES:
            ids = build_catalog_identifiers(sample_project, cfg.bq_location, cfg.bq_dataset, table)
            print(f"  FQN: {ids['fqn']}")
            print(f"  Entry: {ids['entry_name']}")

        sql_checks = validate_demo_sql(LESSON_DIR / "demo.sql")
        all_ok = all(ok for _, ok, _ in sql_checks)
        for idx, ok, errs in sql_checks:
            status = "PASS" if ok else f"FAIL ({errs})"
            print(f"  demo.sql stmt #{idx}: {status}")
        print(f"\n[01.1][dry-run] Data Catalog deprecation cutoff: {DATA_CATALOG_DEPRECATION_DATE}")
        for legacy, modern in LEGACY_MIGRATION_MAP.items():
            print(f"  {legacy} -> {modern}")
        return 0 if all_ok else 1

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
