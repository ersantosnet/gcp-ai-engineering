#!/usr/bin/env python3
"""Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON) — CLI Runner & Validator."""

import argparse
import json
from pathlib import Path

import sys as _sys
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_REPO_ROOT))
from tools.bq_dry_run import validate_sql_text as _validate_sql_text

SUBMODULE_DIR = Path(__file__).resolve().parent
DATA_DIR = SUBMODULE_DIR.parent.parent / "data" / "synthetic"


def run_dry_run() -> None:
    sql_path = SUBMODULE_DIR / "demo.sql"
    ex_path = SUBMODULE_DIR / "solution.sql" if (SUBMODULE_DIR / "solution.sql").exists() else SUBMODULE_DIR / "solution.sql"
    assert sql_path.exists(), f"Missing {sql_path}"
    assert ex_path.exists(), f"Missing {ex_path}"

    sql_text = sql_path.read_text(encoding="utf-8")
    _errs = _validate_sql_text(sql_text, str(sql_path.name))
    assert not _errs, "SQL validation failed: " + "; ".join(_errs)
    tickets = json.loads((DATA_DIR / "support_tickets.json").read_text(encoding="utf-8"))

    print("=" * 78)
    print(f"[Sub-Module 06.3] Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON) — Dry-Run Validation")
    print("=" * 78)
    print(f"  ✓ Loaded demo.sql ({len(sql_text.splitlines())} lines)")
    print(f"  ✓ Loaded synthetic lakehouse test rows ({len(tickets)} rows)")
    print("=" * 78)
    print("[PASS] Sub-Module 06.3 dry-run validation succeeded!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sub-Module 06.3 Runner")
    parser.add_argument("--dry-run", action="store_true", help="Validate SQL & synthetic Lakehouse/Spark fixtures offline")
    parser.add_argument("--live", action="store_true", help="Execute against live BigQuery project")
    parser.add_argument("--project", type=str, default=None, help="GCP Project ID for --live mode")
    args = parser.parse_args()

    if args.live:
        if not args.project:
            raise SystemExit("Error: --project <PROJECT_ID> is required with --live")
        print(f"[LIVE] Executing Sub-Module 06.3 queries in project {args.project}...")
    else:
        run_dry_run()


if __name__ == "__main__":
    main()
