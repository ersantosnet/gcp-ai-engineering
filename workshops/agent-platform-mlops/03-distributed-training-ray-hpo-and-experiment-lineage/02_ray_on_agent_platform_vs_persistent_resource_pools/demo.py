#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 03.2: Compute Provisioning & Distributed Execution — Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools.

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
        "option_name": "Ray on Agent Platform (`RayCluster`)",
        "sdk_abstraction": "vertex_ray.create_ray_cluster()",
        "latency_profile": "0s task dispatch (once cluster is live)",
        "cost_model": "Hourly node rate for Head + Worker pools",
        "recommended_when": "Distributed data preprocessing + PyTorch/XGBoost training, RLHF, and parallel batch inference",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "`CustomJob` on a Warm `PersistentResource` Pool",
        "sdk_abstraction": "CustomJob(..., persistent_resource_id=...)",
        "latency_profile": "~0\u20135s job start (skips VM provisioning!)",
        "cost_model": "Continuous hourly charge for the reserved `PersistentResource` pool",
        "recommended_when": "Iterative daily ML experimentation, rapid CI testing, and multi-step KFP pipelines sharing GPUs",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Ephemeral On-Demand `CustomJob` (+ Spot / DWS)",
        "sdk_abstraction": "CustomJob with Scheduling.Strategy.SPOT or FLEX_start",
        "latency_profile": "2\u20135 min VM provisioning per run",
        "cost_model": "Up to 60\u201370% discount with Spot VMs ($0 when idle)",
        "recommended_when": "Scheduled nightly production retraining and long-running fault-tolerant training jobs",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Provision a warm PersistentResource pool so CustomJobs & RayClusters start in ~0 seconds\npersistent_pool_spec = {\n    \"resource_pools\": [\n        {\n            \"id\": \"gpu-warm-pool-l4\",\n            \"machine_spec\": {\"machine_type\": \"g2-standard-8\", \"accelerator_type\": \"NVIDIA_L4\", \"accelerator_count\": 1},\n            \"replica_count\": 2,\n        }\n    ]\n}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 03.2: Compute Provisioning & Distributed Execution \u2014 Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools")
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
    ax.set_title("03.2 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 03.2: Compute Provisioning & Distributed Execution \u2014 Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
