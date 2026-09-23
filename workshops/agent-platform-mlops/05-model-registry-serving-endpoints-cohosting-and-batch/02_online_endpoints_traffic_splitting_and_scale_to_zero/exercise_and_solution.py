#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 05.2: Online Endpoints — Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Dedicated Online `Endpoint` (`min_replica_count >= 1`)",
        "sdk_abstraction": "endpoint.deploy(min_replica_count=2, max_replica_count=10)",
        "latency_profile": "0 ms cold start (`~5\u201315ms` p99 inference)",
        "cost_model": "Continuous hourly VM/GPU rate ($140\u2013$900+/mo minimum)",
        "recommended_when": "Customer-facing tier-1 production APIs with strict p99 latency SLAs (`<25ms`)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Online `Endpoint` with `ScaleToZeroSpec` (`min_replica_count = 0`)",
        "sdk_abstraction": "ScaleToZeroSpec(idle_scaledown_period='600s', min_scaleup_period='300s')",
        "latency_profile": "10 \u2013 30s cold start on first request after idle; `~8ms` when warm",
        "cost_model": "$0 compute cost while scaled to zero!",
        "recommended_when": "Spiky traffic workloads, internal enterprise applications, `dev`/`staging` endpoints, and regional low-QPS models",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Canary / Blue-Green `traffic_split` on a Single `Endpoint`",
        "sdk_abstraction": "traffic_split={'deployed_model_a': 90, 'deployed_model_b': 10}",
        "latency_profile": "0 ms routing overhead",
        "cost_model": "Sum of active replica pools for `A` and `B`",
        "recommended_when": "Safe production rollouts and live shadow/canary validation",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 05.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
