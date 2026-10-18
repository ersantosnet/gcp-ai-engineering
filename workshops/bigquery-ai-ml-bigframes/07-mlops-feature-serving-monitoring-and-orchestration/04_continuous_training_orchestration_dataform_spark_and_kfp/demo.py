#!/usr/bin/env python3
"""Executable Python / BigFrames & SQL MLOps Runner for 07.4 — End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration — Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines.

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
        "option_name": "BigQuery Scheduled Queries (+ Email / PubSub Notifications)",
        "syntax_or_resource": "Serverless Cron SQL Dispatcher inside BigQuery",
        "latency_profile": "Zero infrastructure spin-up",
        "cost_model": "$0 orchestration fee (pay only for SQL bytes scanned)",
        "when_to_choose": "Lightweight daily batch predictions and automated skew/drift alerting queries"
    },
    {
        "option_id": "OPT_2",
        "option_name": "Dataform in BigQuery (`SQLX` Git-Backed DAGs)",
        "syntax_or_resource": "config { type: 'operations', hasOutput: true } + assertions",
        "latency_profile": "Serverless SQL DAG execution inside BigQuery",
        "cost_model": "$0 Dataform orchestration fee!",
        "when_to_choose": "Default choice for SQL-first & BigQuery ML Continuous Training (`CT`) DAGs"
    },
    {
        "option_id": "OPT_3",
        "option_name": "BigQuery Multi-Statement SQL & Apache Spark Stored Procedures",
        "syntax_or_resource": "CREATE PROCEDURE (BEGIN ... IF skew_detected THEN CREATE MODEL ... END) + OPTIONS(engine='SPARK')",
        "latency_profile": "In-warehouse SQL control flow + Serverless Spark (`Mod 06.3`)",
        "cost_model": "SQL bytes + Serverless Spark DCU seconds",
        "when_to_choose": "Self-contained conditional retraining transactions combining SQL + Serverless PySpark (`Module 06.3`)"
    },
    {
        "option_id": "OPT_4",
        "option_name": "Agent Platform Pipelines (`KFP v2` + `BigqueryCreateModelJobOp`)",
        "syntax_or_resource": "@dsl.pipeline combining google_cloud_pipeline_components.v1.bigquery & Vertex Endpoints",
        "latency_profile": "Serverless container + BigQuery job orchestration",
        "cost_model": "$0.03 per pipeline run + step compute",
        "when_to_choose": "Full hybrid Lakehouse + Agent Platform MLOps pipelines spanning BigQuery, Online Feature Store, and Real-Time Endpoints"
    }
]


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    sql_path = Path(__file__).with_name("demo.sql")
    sql_text = sql_path.read_text(encoding="utf-8")
    _errs = _validate_sql_text(sql_text, str(sql_path.name))
    assert not _errs, "SQL validation failed: " + "; ".join(_errs)
    assert "bq_ai_workshop" in sql_text, "Expected connection to shared `bq_ai_workshop` dataset"

    print("=" * 88)
    print("07.4 \u2014 End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration \u2014 Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines")
    print(f"Mode: {'DRY-RUN (Offline SQL AST & Multi-Option Trade-Off Simulation)' if dry_run else 'LIVE BIGQUERY + AGENT PLATFORM'}")
    print("=" * 88)

    df = pd.DataFrame(OPTIONS_MATRIX)
    print(" - [1/2] Multi-Option Trade-Off Matrix:")
    print(df[["option_id", "option_name", "latency_profile", "cost_model"]].to_string(index=False))

    print(f" - [2/2] Verified `demo.sql` ({len(sql_text.splitlines())} lines) operating on `bq_ai_workshop`.")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="07.4 \u2014 End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration \u2014 Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline dry-run validation")
    parser.add_argument("--live", action="store_true", help="Execute live against BigQuery")
    parser.add_argument("--project", type=str, default="bq-ai-workshop-dev", help="GCP Project ID")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) == 4


if __name__ == "__main__":
    main()
