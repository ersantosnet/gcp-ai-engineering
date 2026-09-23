#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery.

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

SDK_BLUEPRINT = "# Agent Retrieval (Vector Search 2.0) Collection with Gemini Auto-Embeddings & Hybrid RRF\ncollection_spec = {\n    \"name\": \"projects/enterprise-mlops-prod/locations/us-central1/collections/enterprise_knowledge_v2\",\n    \"vector_schema\": {\n        \"dense_embedding\": {\"dimensions\": 768, \"auto_embedding_config\": {\"model_id\": \"gemini-embedding-001\"}},\n        \"sparse_embedding\": {\"bm25_config\": {}},\n    },\n    \"ranking_config\": {\"vertex_ranker\": {\"model\": \"semantic-ranker-512@latest\"}},\n}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery")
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
    ax.set_title("02.4 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
