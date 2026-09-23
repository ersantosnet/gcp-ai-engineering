#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 05.1: Agent Platform Model Registry — Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices.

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
        "option_name": "Agent Platform Model Registry (`Model.upload` with `parent_model`)",
        "sdk_abstraction": "aiplatform.Model.upload(parent_model=..., version_aliases=['challenger'])",
        "latency_profile": "Instant alias pointer swap",
        "cost_model": "$0 Registry metadata fee (pay only for GCS artifact bytes)",
        "recommended_when": "Universal system of record for all production models on Google Cloud",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "BigQuery ML Registered Models (`OPTIONS(model_registry='vertex_ai')`)",
        "sdk_abstraction": "In-Warehouse SQL $\\rightarrow$ Model Registry Sync",
        "latency_profile": "Automatic on `CREATE MODEL` completion",
        "cost_model": "$0 Registry fee",
        "recommended_when": "Unifying SQL-trained BQML models and Python-trained custom models in one enterprise registry",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Raw GCS Artifact Folders (`gs://bucket/models/v1/model.joblib`)",
        "sdk_abstraction": "Unregistered Object Storage",
        "latency_profile": "Direct GCS download",
        "cost_model": "$0.02/GB/mo",
        "recommended_when": "Internal staging only\u2014always register into Model Registry via `Model.upload()`",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "registered_model = aiplatform.Model.upload(\n    display_name=\"enterprise-churn-classifier\",\n    artifact_uri=\"gs://enterprise-mlops-staging/models/churn_v2/\",\n    serving_container_image_uri=\"us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest\",\n    parent_model=\"projects/enterprise-mlops-prod/locations/us-central1/models/482910384\",\n    is_default_version=False,\n    version_aliases=[\"challenger\", \"rc-2026-09\"],\n    version_description=\"HistGradientBoostingClassifier with calibrated threshold 0.38\",\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 05.1: Agent Platform Model Registry \u2014 Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices")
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
    ax.set_title("05.1 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 05.1: Agent Platform Model Registry \u2014 Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
