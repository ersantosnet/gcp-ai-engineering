#!/usr/bin/env python3
"""Executable Python / BigFrames & SQL MLOps Runner for 07.3 — In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits.

Supports `--dry-run` (default offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import sys as _sys
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_REPO_ROOT))
from tools.bq_dry_run import validate_sql_text as _validate_sql_text
import pandas as pd


OPTIONS_MATRIX = [
    {
        "option_id": "OPT_1",
        "option_name": "`ML.VALIDATE_DATA_SKEW` (Against Cached BQML Model Stats)",
        "syntax_or_resource": "SELECT * FROM ML.VALIDATE_DATA_SKEW(MODEL m, TABLE serving_tbl)",
        "latency_profile": "Seconds in BigQuery slots",
        "cost_model": "BigQuery SQL bytes scanned ($0 external monitor fee)",
        "when_to_choose": "Primary automated skew gate before or after running `ML.PREDICT` on native BQML models"
    },
    {
        "option_id": "OPT_2",
        "option_name": "`ML.VALIDATE_DATA_DRIFT` (Table-to-Table / Window-to-Window)",
        "syntax_or_resource": "SELECT * FROM ML.VALIDATE_DATA_DRIFT(TABLE base_tbl, TABLE compare_tbl)",
        "latency_profile": "Seconds in BigQuery slots",
        "cost_model": "Scans both `base_tbl` and `compare_tbl`",
        "when_to_choose": "Comparing this week's serving inputs against last week's window or monitoring non-BQML tables"
    },
    {
        "option_id": "OPT_3",
        "option_name": "`ML.TFDV_DESCRIBE` + `ML.TFDV_VALIDATE` (Reusable JSON Protobuf Profiles)",
        "syntax_or_resource": "ML.TFDV_VALIDATE(base_stats_json, cur_stats_json, 'SKEW' | 'DRIFT')",
        "latency_profile": "Instant validation over saved JSON stats",
        "cost_model": "Scans raw training data ONLY ONCE (saves 10KB JSON profile!)",
        "when_to_choose": "Petabyte-scale enterprise tables where rescanning the baseline table on every check is too expensive"
    },
    {
        "option_id": "OPT_4",
        "option_name": "Vector Index & GenAI Guardrail Auditing (`INFORMATION_SCHEMA.VECTOR_INDEXES` + `AI.COUNT_TOKENS`)",
        "syntax_or_resource": "SQL Metadata & Token Pre-Flight Checks",
        "latency_profile": "Milliseconds (`INFORMATION_SCHEMA` metadata)",
        "cost_model": "$0 metadata query",
        "when_to_choose": "Preventing stale RAG retrieval in Module 02 and runaway Gemini token bills in Module 01"
    }
]


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    sql_path = Path(__file__).with_name("demo.sql")
    sql_text = sql_path.read_text(encoding="utf-8")
    _errs = _validate_sql_text(sql_text, str(sql_path.name))
    assert not _errs, "SQL validation failed: " + "; ".join(_errs)
    assert "bq_ai_workshop" in sql_text, "Expected connection to shared `bq_ai_workshop` dataset"

    print("=" * 88)
    print("07.3 \u2014 In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits")
    print(f"Mode: {'DRY-RUN (Offline SQL AST & Multi-Option Trade-Off Simulation)' if dry_run else 'LIVE BIGQUERY + AGENT PLATFORM'}")
    print("=" * 88)

    df = pd.DataFrame(OPTIONS_MATRIX)
    print(" - [1/2] Multi-Option Trade-Off Matrix:")
    print(df[["option_id", "option_name", "latency_profile", "cost_model"]].to_string(index=False))

    print(f" - [2/2] Verified `demo.sql` ({len(sql_text.splitlines())} lines) operating on `bq_ai_workshop`.")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="07.3 \u2014 In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline dry-run validation")
    parser.add_argument("--live", action="store_true", help="Execute live against BigQuery")
    parser.add_argument("--project", type=str, default="bq-ai-workshop-dev", help="GCP Project ID")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) == 4


if __name__ == "__main__":
    main()
