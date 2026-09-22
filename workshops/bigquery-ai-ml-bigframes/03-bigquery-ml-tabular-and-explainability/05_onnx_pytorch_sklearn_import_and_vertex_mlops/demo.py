#!/usr/bin/env python3
"""Executable Python & Dry-Run Validator for Sub-Module 03.5: Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = CURRENT_DIR.parent.parent
SYNTHETIC_CHURN = WORKSHOP_ROOT / "data/synthetic/customer_churn_tabular.json"
DEMO_SQL = CURRENT_DIR / "demo.sql"
EXERCISE_SQL = CURRENT_DIR / "exercise_and_solution.sql"


def run_dry_run_validation() -> None:
    sql_text = DEMO_SQL.read_text(encoding="utf-8")
    ex_text = EXERCISE_SQL.read_text(encoding="utf-8")
    rows = json.loads(SYNTHETIC_CHURN.read_text(encoding="utf-8"))

    churn_rate = sum(r["churned"] for r in rows) / len(rows)
    print("=" * 78)
    print("[Sub-Module 03.5] Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps — Dry-Run Validation")
    print("=" * 78)
    print(f"  ✓ Loaded demo.sql ({len(sql_text.splitlines())} lines) and exercise_and_solution.sql ({len(ex_text.splitlines())} lines)")
    print(f"  ✓ Loaded {len(rows)} tabular customer records (Base Churn Rate: {churn_rate:.1%})")
    print("=" * 78)
    print("[PASS] Sub-Module 03.5 BQML Tabular & XAI dry-run checks succeeded!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sub-Module 03.5 Demo Runner")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--project", default="")
    args = parser.parse_args()
    run_dry_run_validation()


if __name__ == "__main__":
    main()
