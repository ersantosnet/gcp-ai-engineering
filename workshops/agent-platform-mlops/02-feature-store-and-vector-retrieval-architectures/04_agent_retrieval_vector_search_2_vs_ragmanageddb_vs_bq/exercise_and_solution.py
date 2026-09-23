#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Retrieval (`Vector Search 2.0`)",
        "sdk_abstraction": "Collection + DataObject (vectorsearch_v1beta)",
        "latency_profile": "~5 \u2013 12 ms p99",
        "cost_model": "Serverless Collection storage + query ops",
        "recommended_when": "Modern semantic search, RAG, multimodal retrieval, and agentic memory requiring rich JSON filtering & reranking",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 600
    },
    {
        "option_id": "OPT_2",
        "option_name": "Vector Search 1.0 (`ScaNN`)",
        "sdk_abstraction": "MatchingEngineIndex + IndexEndpoint",
        "latency_profile": "~2 \u2013 6 ms p99",
        "cost_model": "Dedicated `IndexEndpoint` VM replica hourly rate",
        "recommended_when": "Ultra-high-QPS recommendation candidate generation (`Retrieval Stage 1`)",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_3",
        "option_name": "`FeatureOnlineStore` (Optimized Embedding Search)",
        "sdk_abstraction": "FeatureView with index_config",
        "latency_profile": "~2 \u2013 4 ms p99",
        "cost_model": "Included in `FeatureOnlineStore` node cost",
        "recommended_when": "Two-tower recommendation systems & fraud models needing both user features and item ANN in one call",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_4",
        "option_name": "`RagManagedDb` (Cloud Spanner-Backed RAG)",
        "sdk_abstraction": "RagCorpus with RagManagedDbConfig",
        "latency_profile": "~10 \u2013 20 ms p99",
        "cost_model": "Managed Spanner edition tier (`Basic` / `Enterprise`)",
        "recommended_when": "Regulated enterprise RAG knowledge bases requiring Spanner HA & CMEK compliance",
        "relative_latency_score": 6.6,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_5",
        "option_name": "BigQuery `VECTOR_SEARCH` (`TreeAH` / `IVF`)",
        "sdk_abstraction": "In-Warehouse SQL Function",
        "latency_profile": "300 \u2013 900 ms",
        "cost_model": "BigQuery SQL slot/bytes scanned ($0 idle cost)",
        "recommended_when": "Batch semantic enrichment, entity deduplication, and analytical SQL RAG",
        "relative_latency_score": 8.0,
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 02.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
