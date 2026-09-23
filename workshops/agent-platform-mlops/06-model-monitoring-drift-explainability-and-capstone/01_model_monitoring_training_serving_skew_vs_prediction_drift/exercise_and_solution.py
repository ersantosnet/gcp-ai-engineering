#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 06.1: Production Model Monitoring — Training-Serving Skew Detection vs. Serving Prediction Drift Detection."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Training-Serving Skew Detection (`TrainingDataset` Baseline)",
        "sdk_abstraction": "SkewDetectionConfig (Jensen-Shannon Divergence for numerical, $L_\\infty$ for categorical)",
        "latency_profile": "Scheduled window evaluation (e.g. every 1\u201324 hours)",
        "cost_model": "BigQuery request logging storage + scheduled analysis job",
        "recommended_when": "Primary line of defense for all supervised tabular & multimodal models with known training baselines",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Serving Feature & Prediction Drift Detection (No Baseline Required)",
        "sdk_abstraction": "DriftDetectionConfig (Sliding window $t$ vs. $t-1$)",
        "latency_profile": "Scheduled window evaluation",
        "cost_model": "BigQuery logging + analysis job",
        "recommended_when": "Third-party/pretrained models where the original training dataset is unavailable, or tracking output probability shift",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Custom BigQuery SQL Request/Response Log Auditing",
        "sdk_abstraction": "bigquery_request_response_logging_config + Scheduled SQL / Dataform",
        "latency_profile": "Near-real-time streaming into BigQuery `<project>.<dataset>.request_response_logging`",
        "cost_model": "BigQuery storage + SQL query bytes",
        "recommended_when": "Ground-truth delayed label accuracy monitoring (pairing statistical feature skew with actual business outcome accuracy)",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]


def select_optimal_option_exercise(require_lowest_latency: bool = True) -> dict:
    """Exercise: Select the optimal Gemini Enterprise Agent Platform option based on SLA priority."""
    df = pd.DataFrame(OPTIONS_CATALOG)
    if require_lowest_latency:
        chosen = df.sort_values("relative_latency_score", ascending=True).iloc[0]
    else:
        chosen = df.sort_values("relative_monthly_cost_usd", ascending=True).iloc[0]
    return chosen.to_dict()


def main() -> None:
    print("=" * 84)
    print(f"EXERCISE & SOLUTION VERIFICATION: 06.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
