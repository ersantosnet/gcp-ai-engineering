#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 02.3: Vector Search 1.0 (ScaNN) — `TreeAH` vs. `BruteForce` & Batch Indexes vs. Streaming Indexes."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Vector Search 1.0 \u2014 ScaNN `TreeAH` Batch Index",
        "sdk_abstraction": "MatchingEngineIndex (IndexUpdateMethod.BATCH_UPDATE)",
        "latency_profile": "2.5 \u2013 5.0 ms p99 at 95%+ recall",
        "cost_model": "Lowest per-replica serving cost (compressed quantization)",
        "recommended_when": "Large catalog embeddings updated nightly or hourly via batch pipelines",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Vector Search 1.0 \u2014 ScaNN `TreeAH` Streaming Index",
        "sdk_abstraction": "MatchingEngineIndex (IndexUpdateMethod.STREAM_UPDATE)",
        "latency_profile": "3.5 \u2013 6.5 ms p99",
        "cost_model": "Slightly higher memory overhead for uncompacted buffer + stream ingestion fee",
        "recommended_when": "Real-time news, fraud patterns, or user session embeddings requiring sub-second freshness",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Vector Search 1.0 \u2014 Exact `BruteForce` Index",
        "sdk_abstraction": "BruteForceConfig",
        "latency_profile": "15 \u2013 80 ms (scales $O(N)$)",
        "cost_model": "Small shard footprint for `<100k` vectors",
        "recommended_when": "Small high-precision datasets (`<100k` vectors) or ground-truth Recall@K evaluation benchmarking",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 02.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
