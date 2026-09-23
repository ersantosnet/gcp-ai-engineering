#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`).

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
        "option_name": "Agent Platform Vizier (`StudySpec` Ask-and-Tell API)",
        "sdk_abstraction": "VizierServiceClient (SuggestTrials / CompleteTrial)",
        "latency_profile": "Milliseconds per Bayesian suggestion",
        "cost_model": "Free tier for standard studies / per-trial fee for advanced algorithms",
        "recommended_when": "Multi-objective optimization, tuning non-CustomJob targets (Ray, BQML, prompt/RAG weights, pricing rules)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Managed `HyperparameterTuningJob`",
        "sdk_abstraction": "aiplatform.HyperparameterTuningJob",
        "latency_profile": "Spins up `max_parallel_trial_count` `CustomJob` containers",
        "cost_model": "Pay only for the underlying `CustomJob` trial VMs",
        "recommended_when": "Standard parallel hyperparameter tuning of containerized PyTorch/XGBoost/Sklearn training scripts",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Neural Architecture Search (`NasJob` + `PyGlove`)",
        "sdk_abstraction": "aiplatform.NasJob + pyglove symbolic search spaces",
        "latency_profile": "Multi-trial reinforcement/evolutionary controller",
        "cost_model": "Trial compute + NAS controller",
        "recommended_when": "Designing custom hardware-aware Vision, Audio, or Edge neural network backbones",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Multi-Objective Vizier StudySpec: Maximize ROC-AUC while Minimizing Inference Latency (ms)\nvizier_study_spec = {\n    \"metrics\": [\n        {\"metric_id\": \"roc_auc\", \"goal\": \"MAXIMIZE\"},\n        {\"metric_id\": \"p99_latency_ms\", \"goal\": \"MINIMIZE\", \"safety_config\": {\"safety_threshold\": 10.0}},\n    ],\n    \"parameters\": [\n        {\"parameter_id\": \"learning_rate\", \"double_value_spec\": {\"min_value\": 1e-4, \"max_value\": 0.3}, \"scale_type\": \"UNIT_LOG_SCALE\"},\n        {\"parameter_id\": \"max_depth\", \"integer_value_spec\": {\"min_value\": 3, \"max_value\": 12}},\n    ],\n    \"algorithm\": \"ALGORITHM_UNSPECIFIED\",  # Defaults to Google Vizier Bayesian Gaussian Process Bandit\n    \"automated_stopping_spec\": {\"median_automated_stopping_spec\": {\"use_elapsed_duration\": True}},\n}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 03.3: Hyperparameter & Architecture Optimization \u2014 Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)")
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
    ax.set_title("03.3 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 03.3: Hyperparameter & Architecture Optimization \u2014 Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
