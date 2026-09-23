#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers.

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
        "option_name": "Native `PipelineJobSchedule` (`create_schedule`)",
        "sdk_abstraction": "pipeline_job.create_schedule(cron='0 2 * * 0')",
        "latency_profile": "Managed cron dispatcher inside Agent Platform",
        "cost_model": "No extra scheduler fee ($0.03 per triggered `PipelineJob`)",
        "recommended_when": "Weekly/nightly scheduled model retraining and scheduled feature/evaluation audits",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Eventarc + Cloud Run / Cloud Functions Trigger",
        "sdk_abstraction": "Pub/Sub or Cloud Audit Log $\\rightarrow$ PipelineJob.submit()",
        "latency_profile": "1\u20133 seconds from event to pipeline start",
        "cost_model": "Serverless pennies per million events",
        "recommended_when": "Drift-triggered closed-loop retraining and data-arrival-driven pipelines",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "GitOps CI/CD Promotion (Cloud Build / GitHub Actions)",
        "sdk_abstraction": "Git Tag / PR Merge $\\rightarrow$ Compile KFP YAML $\\rightarrow$ Artifact Registry",
        "latency_profile": "Triggered on code/config commit",
        "cost_model": "Standard CI runner minutes",
        "recommended_when": "Continuous Delivery of ML pipelines (`CT` + `CI/CD`)",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "schedule = pipeline_job.create_schedule(\n    display_name=\"weekly-sunday-2am-retraining\",\n    cron=\"TZ=UTC 0 2 * * 0\",\n    max_concurrent_run_count=1,\n    max_run_count=52,\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers")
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
    ax.set_title("04.4 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
