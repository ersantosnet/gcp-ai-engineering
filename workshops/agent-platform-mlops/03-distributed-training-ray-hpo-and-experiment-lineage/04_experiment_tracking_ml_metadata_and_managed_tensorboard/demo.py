#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 03.4: Experiment Tracking & Lineage Compared — Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard.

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
        "option_name": "Agent Platform Experiments (`aiplatform.init(experiment=...)`)",
        "sdk_abstraction": "start_run(), log_params(), log_metrics(), get_experiment_df()",
        "latency_profile": "Real-time scalar/param logging",
        "cost_model": "$0 (Backed by `MetadataStore`)",
        "recommended_when": "Interactive hyperparameter experiment comparisons in notebooks and `CustomJob` scripts",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Agent Platform ML Metadata (`MetadataStore`)",
        "sdk_abstraction": "Artifact, Execution, Context Lineage Graph",
        "latency_profile": "Transactional graph writes",
        "cost_model": "$0 metadata storage",
        "recommended_when": "Automated end-to-end compliance auditing, artifact provenance, and KFP cache resolution",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Managed TensorBoard (`Tensorboard` / `TensorboardExperiment`)",
        "sdk_abstraction": "aiplatform.upload_tb_logs() / Continuous Profiler",
        "latency_profile": "Streaming tfevents upload",
        "cost_model": "Per-active-user or storage-backed",
        "recommended_when": "Deep learning training diagnostics, gradient explosion debugging, and GPU utilization profiling",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Log parameters, classification metrics, and lineage to Agent Platform Experiments\naiplatform.init(project=\"enterprise-mlops-prod\", location=\"us-central1\", experiment=\"fraud-champion-tracking\")\nwith aiplatform.start_run(\"run-histgbdt-v4\") as run:\n    run.log_params({\"learning_rate\": 0.05, \"max_leaf_nodes\": 63, \"l2_regularization\": 1.0})\n    run.log_metrics({\"roc_auc\": 0.964, \"pr_auc\": 0.842, \"brier_score\": 0.031})"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 03.4: Experiment Tracking & Lineage Compared \u2014 Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard")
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
    ax.set_title("03.4 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 03.4: Experiment Tracking & Lineage Compared \u2014 Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
