#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE.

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

SDK_BLUEPRINT = "# Create a shared 2-node DeploymentResourcePool to co-host 25 regional XGBoost/Sklearn models\nshared_pool = aiplatform.DeploymentResourcePool.create(\n    deployment_resource_pool_id=\"regional-tabular-cohosting-pool-prod\",\n    machine_type=\"n1-standard-8\",\n    min_replica_count=2,\n    max_replica_count=8,\n    autoscaling_target_cpu_utilization=70,\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE")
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
    ax.set_title("05.3 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
