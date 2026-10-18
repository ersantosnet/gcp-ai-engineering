#!/usr/bin/env python3
"""Executable Python & Dry-Run Validator for Sub-Module 01.5: Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import sys as _sys
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_REPO_ROOT))
from tools.bq_dry_run import validate_sql_text as _validate_sql_text

CURRENT_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = CURRENT_DIR.parent.parent
SYNTHETIC_TICKETS = WORKSHOP_ROOT / "data/synthetic/support_tickets.json"
DEMO_SQL = CURRENT_DIR / "demo.sql"
EXERCISE_SQL = CURRENT_DIR / "solution.sql" if (CURRENT_DIR / "solution.sql").exists() else CURRENT_DIR / "solution.sql"


def run_dry_run_validation() -> None:
    sql_text = DEMO_SQL.read_text(encoding="utf-8")
    _errs = _validate_sql_text(sql_text, str(DEMO_SQL.name))
    assert not _errs, "SQL validation failed: " + "; ".join(_errs)
    ex_text = EXERCISE_SQL.read_text(encoding="utf-8")
    tickets = json.loads(SYNTHETIC_TICKETS.read_text(encoding="utf-8"))

    print("=" * 78)
    print("[Sub-Module 01.5] Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization — Dry-Run Validation")
    print("=" * 78)
    print(f"  ✓ Loaded demo.sql ({len(sql_text.splitlines())} lines) and solution.sql ({len(ex_text.splitlines())} lines)")
    print(f"  ✓ Loaded {len(tickets)} synthetic support tickets from {SYNTHETIC_TICKETS.name}")
    print("-" * 78)
    for t in tickets[:3]:
        approx_tokens = max(1, len(t["ticket_text"]) // 4)
        print(f"  [{t['ticket_id']}] Tier={t['customer_tier']:<10} | ARR=${t['arr_usd']:>9,.2f} | ~{approx_tokens:>3} tokens | Area={t['product_area']}")
    print("=" * 78)
    print("[PASS] Sub-Module 01.5 SQL & Python dry-run checks succeeded!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sub-Module 01.5 Demo Runner")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline validation and preview")
    parser.add_argument("--live", action="store_true", help="Execute SQL against live BigQuery project")
    parser.add_argument("--project", default="", help="GCP Project ID for --live execution")
    args = parser.parse_args()

    if args.live and args.project:
        from google.cloud import bigquery
        client = bigquery.Client(project=args.project)
        print(f"[*] Executing live query check on project {args.project}...")
        job_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        first_stmt = [s.strip() for s in DEMO_SQL.read_text().split(";") if "SELECT" in s][0]
        job = client.query(first_stmt, job_config=job_config)
        print(f"[✓] BigQuery Dry-Run AST validated! Bytes processed estimate: {job.total_bytes_processed:,}")
    else:
        run_dry_run_validation()


if __name__ == "__main__":
    main()
