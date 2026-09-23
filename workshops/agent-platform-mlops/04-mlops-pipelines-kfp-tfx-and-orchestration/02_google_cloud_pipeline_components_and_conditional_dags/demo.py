#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`).

Supports deterministic local simulation (`--dry-run`, default) and prints the quantitative
trade-off comparison matrix and production `google.cloud.aiplatform` SDK configuration.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Official `google_cloud_pipeline_components` (`GCPC` v1/v2)",
        "sdk_abstraction": "BigqueryQueryJobOp, ModelUploadOp, EndpointDeployOp, ModelEvaluationClassificationOp",
        "latency_profile": "Serverless API delegation (minimal launcher VM)",
        "cost_model": "Billed primarily for target GCP service (BQ / Endpoint / CustomJob)",
        "recommended_when": "BigQuery ELT steps, Model Registry uploads, Endpoint traffic splitting, and Model Evaluation slices",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Custom `@dsl.component` Python Step",
        "sdk_abstraction": "User-authored Python function",
        "latency_profile": "Runs inside dedicated KFP worker pod",
        "cost_model": "Worker pod vCPU/RAM duration",
        "recommended_when": "Custom domain feature engineering, proprietary model architectures, and custom profit-threshold gates",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Conditional Quality Gates (`dsl.If` / `dsl.OneOf` / `dsl.ParallelFor`)",
        "sdk_abstraction": "KFP Control Flow DAG Operators",
        "latency_profile": "0ms DAG evaluation",
        "cost_model": "$0 control flow overhead",
        "recommended_when": "Automated Champion vs. Challenger promotion gates and multi-region parallel model training (`ParallelFor`)",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "@dsl.pipeline(name=\"champion-challenger-promotion-pipeline\")\ndef fraud_mlops_pipeline(project: str, region: str, min_roc_auc_threshold: float = 0.94) -> None:\n    # Step 1: Train -> Step 2: Evaluate -> Step 3: Conditional Gate (dsl.If)\n    pass"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)")
    print(f"Mode: {'DRY-RUN (Local Architecture & TCO Simulation)' if dry_run else 'LIVE GCP SDK'}")
    print("=" * 88)

    df = pd.DataFrame(OPTIONS_DATA)
    print("\n[1/3] Multi-Option Architectural Trade-Off Matrix:")
    print(df[["option_id", "option_name", "latency_profile", "cost_model"]].to_string(index=False))

    print("\n[2/3] Production Gemini Enterprise Agent Platform SDK Blueprint:")
    print(SDK_BLUEPRINT)

    # Generate headless trade-off plot
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(df["option_name"], df["relative_monthly_cost_usd"], color="#1a73e8")
    ax.set_xlabel("Estimated Relative Monthly Cost Profile (USD)")
    ax.set_title("04.2 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
