#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 03.2: Compute Provisioning & Distributed Execution — Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 03.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
