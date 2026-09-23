#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "`DeploymentResourcePool` (Multi-Model Co-Hosting)",
        "sdk_abstraction": "aiplatform.DeploymentResourcePool.create() shared across many Endpoints",
        "latency_profile": "0 ms cold start (`~5\u201312ms` p99)",
        "cost_model": "Shared pool cost (~$7\u2013$15/model/month when packing 20\u201350 models!)",
        "recommended_when": "Multi-tenant SaaS models, per-region/per-store tabular models (Scikit-Learn, XGBoost, LightGBM, small TF/ONNX)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Dedicated `Endpoint` per Model (Isolated VMs)",
        "sdk_abstraction": "1 DeployedModel = 1 Dedicated VM Pool",
        "latency_profile": "0 ms cold start",
        "cost_model": "$145\u2013$900+/mo per model",
        "recommended_when": "High-QPS flagship models or heavy GPU models that saturate a full machine",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Google Cloud Run (Custom FastAPI + Model Container)",
        "sdk_abstraction": "Serverless Knative Container",
        "latency_profile": "0ms (warm) / 2\u20138s (cold start from 0)",
        "cost_model": "Pay-per-request-millisecond + CPU/RAM",
        "recommended_when": "Custom microservice APIs combining business logic, third-party APIs, and lightweight inference",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "Google Kubernetes Engine (GKE + Triton Inference Server)",
        "sdk_abstraction": "Self-Managed K8s + NVIDIA Triton",
        "latency_profile": "0 ms cold start (`<3ms` dynamic batching)",
        "cost_model": "Cluster node commitment ($500\u2013$5,000+/mo)",
        "recommended_when": "Mega-scale (>50,000 QPS) GPU fleet consolidation with dedicated Platform SRE teams",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 05.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
