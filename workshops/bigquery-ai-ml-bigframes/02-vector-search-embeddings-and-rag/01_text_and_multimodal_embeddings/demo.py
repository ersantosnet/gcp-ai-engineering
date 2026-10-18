#!/usr/bin/env python3
"""Executable Python & Dry-Run Validator for Sub-Module 02.1: Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)."""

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
SYNTHETIC_DOCS = WORKSHOP_ROOT / "data/synthetic/product_catalog_docs.json"
DEMO_SQL = CURRENT_DIR / "demo.sql"
EXERCISE_SQL = CURRENT_DIR / "solution.sql" if (CURRENT_DIR / "solution.sql").exists() else CURRENT_DIR / "solution.sql"


def run_dry_run_validation() -> None:
    sql_text = DEMO_SQL.read_text(encoding="utf-8")
    _errs = _validate_sql_text(sql_text, str(DEMO_SQL.name))
    assert not _errs, "SQL validation failed: " + "; ".join(_errs)
    ex_text = EXERCISE_SQL.read_text(encoding="utf-8")
    docs = json.loads(SYNTHETIC_DOCS.read_text(encoding="utf-8"))

    print("=" * 78)
    print("[Sub-Module 02.1] Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING) — Dry-Run Validation")
    print("=" * 78)
    print(f"  ✓ Loaded demo.sql ({len(sql_text.splitlines())} lines) and solution.sql ({len(ex_text.splitlines())} lines)")
    print(f"  ✓ Loaded {len(docs)} knowledge-base documents from {SYNTHETIC_DOCS.name}")
    print("-" * 78)
    for d in docs:
        print(f"  [{d['doc_id']}] Category={d['category']:<14} | Title={d['title']}")
    print("=" * 78)
    print("[PASS] Sub-Module 02.1 Vector & RAG SQL/Python dry-run checks succeeded!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sub-Module 02.1 Demo Runner")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--project", default="")
    args = parser.parse_args()
    run_dry_run_validation()


if __name__ == "__main__":
    main()
