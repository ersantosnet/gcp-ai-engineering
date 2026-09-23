#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 04.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
