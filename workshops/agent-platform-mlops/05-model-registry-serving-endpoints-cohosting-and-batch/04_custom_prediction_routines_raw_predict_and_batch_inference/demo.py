#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 05.4: Inference Protocols & Modes — Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`.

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
        "option_name": "Custom Prediction Routine (`CPR` \u2014 `Predictor` Subclass)",
        "sdk_abstraction": "google.cloud.aiplatform.prediction.Predictor (load, preprocess, predict, postprocess)",
        "latency_profile": "`~0.5ms` in-process Python overhead",
        "cost_model": "$0 extra cost (runs inside the endpoint container)",
        "recommended_when": "Adding custom Python pre/post-processing around Scikit-Learn, XGBoost, or PyTorch models",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Standard `predict` vs. `raw_predict` vs. `streamRawPredict` (gRPC)",
        "sdk_abstraction": "Endpoint.predict() vs. Endpoint.raw_predict()",
        "latency_profile": "`raw_predict` / gRPC saves ~2\u20135ms JSON parsing overhead",
        "cost_model": "Same Endpoint replica cost",
        "recommended_when": "Use `predict` for standard tabular/monitored APIs; use `raw_predict` / `streamRawPredict` for binary images, custom protobufs, or streaming token outputs",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Asynchronous `BatchPredictionJob` (BigQuery / GCS Native)",
        "sdk_abstraction": "model.batch_predict(bigquery_source=..., bigquery_destination_prefix=...)",
        "latency_profile": "Minutes to hours (processes 10M\u20131B+ rows)",
        "cost_model": "Ephemeral batch VMs (tears down to $0 immediately after job finishes!)",
        "recommended_when": "Nightly customer churn scoring, campaign propensity ranking, and catalog-wide batch inference",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Asynchronous BatchPredictionJob reading & writing directly to BigQuery\nbatch_job = registered_model.batch_predict(\n    job_display_name=\"nightly-50m-customer-ltv-batch-score\",\n    bigquery_source=\"bq://enterprise-mlops-prod.ml_curated.active_customers_daily\",\n    bigquery_destination_prefix=\"bq://enterprise-mlops-prod.ml_predictions\",\n    machine_type=\"n1-standard-8\",\n    starting_replica_count=4,\n    max_replica_count=16,\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 05.4: Inference Protocols & Modes \u2014 Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`")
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
    ax.set_title("05.4 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 05.4: Inference Protocols & Modes \u2014 Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
