#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 06.4: Enterprise Capstone — End-to-End Multi-Service MLOps System on Gemini Enterprise Agent Platform."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Data & Feature Layer Choice: BigQuery-Native `FeatureGroup` + `FeatureOnlineStore` (Optimized `<2ms`) + `In-Container CPR`",
        "sdk_abstraction": "Zero-copy BQ + <2ms online scalar & embedding lookup",
        "latency_profile": "`1.8 ms` p99 feature + vector fetch",
        "cost_model": "$320/mo base",
        "recommended_when": "Selected for the Capstone Real-Time Fraud & Personalization Engine",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Vector & Semantic Retrieval Layer Choice: Agent Retrieval (`Vector Search 2.0`) `Collection` with Hybrid RRF + `VertexRanker`",
        "sdk_abstraction": "Unified DataObject payload + Dense/Sparse RRF",
        "latency_profile": "`8.5 ms` p99 hybrid retrieval",
        "cost_model": "Serverless pay-per-query",
        "recommended_when": "Selected for the Capstone Merchant Dispute & Policy Context Engine",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Training, HPO & Orchestration Choice: KFP v2 `PipelineJob` + `PersistentResource` + Vizier Multi-Objective Study",
        "sdk_abstraction": "Cached KFP DAG + Bayesian Pareto tuning (AUC vs Latency)",
        "latency_profile": "0s warm start on `PersistentResource`",
        "cost_model": "$0.03/pipeline + Spot/Warm compute",
        "recommended_when": "Selected for the Capstone Continuous Training (`CT`) Pipeline",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "Serving & Monitoring Choice: `DeploymentResourcePool` (Co-Hosting 15 Regional Models) + Skew/Drift/Shapley Monitoring",
        "sdk_abstraction": "Shared 2-node co-hosting pool + 6-hour JSD & Shapley monitor",
        "latency_profile": "`0 ms` cold start, `4.2 ms` inference",
        "cost_model": "$290/mo total across all 15 models (vs $2,175/mo on dedicated endpoints!)",
        "recommended_when": "Selected for the Capstone Serving & Closed-Loop Governance Layer",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 06.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
