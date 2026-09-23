#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 03.1: Custom Training Paradigms — Pre-Built Containers vs. Custom Docker Containers vs. AutoML vs. BQML."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Serverless `CustomTrainingJob` (Pre-Built Container)",
        "sdk_abstraction": "aiplatform.CustomTrainingJob(script_path=..., container_uri=...)",
        "latency_profile": "2\u20134 min cold start",
        "cost_model": "Per-second GCE/GPU training VM rate ($0 idle)",
        "recommended_when": "80% of standard Scikit-Learn, XGBoost, PyTorch, and TensorFlow training jobs",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Serverless `CustomContainerTrainingJob` (Custom Docker Image)",
        "sdk_abstraction": "aiplatform.CustomContainerTrainingJob(container_uri=...)",
        "latency_profile": "1\u20133 min (pre-baked dependencies)",
        "cost_model": "Per-second VM rate + Artifact Registry storage",
        "recommended_when": "Multi-GPU/TPU distributed training (`torchrun`/DeepSpeed) and strict air-gapped VPC-SC environments",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "AutoML (`AutoMLTabularTrainingJob` / Vision / Forecasting)",
        "sdk_abstraction": "aiplatform.AutoMLTabularTrainingJob",
        "latency_profile": "1\u20138 hours neural architecture search",
        "cost_model": "Per-node-hour AutoML training rate",
        "recommended_when": "Rapid high-accuracy baselines and complex multimodal tabular datasets",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "BigQuery ML (`CREATE MODEL`) + Model Registry Export",
        "sdk_abstraction": "CREATE OR REPLACE MODEL ... OPTIONS(model_registry='vertex_ai')",
        "latency_profile": "Seconds to minutes in-warehouse",
        "cost_model": "BigQuery SQL slots / bytes processed",
        "recommended_when": "Tabular datasets already living in BigQuery where SQL engineering velocity is paramount",
        "relative_latency_score": 6.6,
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 03.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
