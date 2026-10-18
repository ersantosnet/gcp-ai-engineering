#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 02.4: Agent Retrieval (Vector Search 2.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_02_4_tradeoff.png`.
- `--live --yes-i-accept-costs`: Real `google.cloud.aiplatform` SDK initialization & resource verification
  guarded by `mlops_lab.cost_guard` and `mlops_lab.preflight`.
- `--teardown`: Removes any lesson resources recorded in `.mlops_lab_state.json`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import pandas as pd

_MLOPS_ROOT = Path(__file__).resolve().parents[2]
if str(_MLOPS_ROOT) not in sys.path:
    sys.path.insert(0, str(_MLOPS_ROOT))

from mlops_lab import (
    build_resource_labels,
    estimate_live_run_cost_usd,
    execute_live_sdk_verification,
    load_preflight_config,
    normalize_options_pricing,
    save_tradeoff_chart,
    teardown_lesson_resources,
)

LESSON_ID = '02.4'
LESSON_TITLE = 'Agent Retrieval (Vector Search 2'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Retrieval (`Vector Search 2.0`)",
        "sdk_abstraction": "Collection + DataObject (vectorsearch_v1beta)",
        "latency_profile": "~5 – 12 ms p99",
        "cost_model": "Serverless Collection storage + query ops",
        "recommended_when": "Modern semantic search, RAG, multimodal retrieval, and agentic memory requiring rich JSON filtering & reranking",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 462.24
    },
    {
        "option_id": "OPT_2",
        "option_name": "Vector Search 1.0 (`ScaNN`)",
        "sdk_abstraction": "MatchingEngineIndex + IndexEndpoint",
        "latency_profile": "~2 – 6 ms p99",
        "cost_model": "Dedicated `IndexEndpoint` VM replica hourly rate",
        "recommended_when": "Ultra-high-QPS recommendation candidate generation (`Retrieval Stage 1`)",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 462.24
    },
    {
        "option_id": "OPT_3",
        "option_name": "`FeatureOnlineStore` (Optimized Embedding Search)",
        "sdk_abstraction": "FeatureView with index_config",
        "latency_profile": "~2 – 4 ms p99",
        "cost_model": "Included in `FeatureOnlineStore` node cost",
        "recommended_when": "Two-tower recommendation systems & fraud models needing both user features and item ANN in one call",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 244.8
    },
    {
        "option_id": "OPT_4",
        "option_name": "`RagManagedDb` (Cloud Spanner-Backed RAG)",
        "sdk_abstraction": "RagCorpus with RagManagedDbConfig",
        "latency_profile": "~10 – 20 ms p99",
        "cost_model": "Managed Spanner edition tier (`Basic` / `Enterprise`)",
        "recommended_when": "Regulated enterprise RAG knowledge bases requiring Spanner HA & CMEK compliance",
        "relative_latency_score": 6.6,
        "relative_monthly_cost_usd": 244.8
    },
    {
        "option_id": "OPT_5",
        "option_name": "BigQuery `VECTOR_SEARCH` (`TreeAH` / `IVF`)",
        "sdk_abstraction": "In-Warehouse SQL Function",
        "latency_profile": "300 – 900 ms",
        "cost_model": "BigQuery SQL slot/bytes scanned ($0 idle cost)",
        "recommended_when": "Batch semantic enrichment, entity deduplication, and analytical SQL RAG",
        "relative_latency_score": 8.0,
        "relative_monthly_cost_usd": 12.5
    }
]

SDK_BLUEPRINT = '# Agent Retrieval (Vector Search 2.0) Collection with Gemini Auto-Embeddings & Hybrid RRF\ncollection_spec = {\n    "name": "projects/enterprise-mlops-prod/locations/us-central1/collections/enterprise_knowledge_v2",\n    "vector_schema": {\n        "dense_embedding": {"dimensions": 768, "auto_embedding_config": {"model_id": "gemini-embedding-001"}},\n        "sparse_embedding": {"bm25_config": {}},\n    },\n    "ranking_config": {"vertex_ranker": {"model": "semantic-ranker-512@latest"}},\n}'


def run_demo(
    live: bool = False,
    yes_i_accept_costs: bool = False,
    project: str | None = None,
    location: str | None = None,
) -> pd.DataFrame:
    config = load_preflight_config(project_override=project, location_override=location)
    labels = build_resource_labels(LESSON_ID, component="demo")
    run_est = estimate_live_run_cost_usd(LESSON_ID)

    print("=" * 88)
    print(f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    print(f"Mode: {'LIVE GCP SDK (--live --yes-i-accept-costs)' if live else 'OFFLINE PLAN & 2026 FINOPS SIMULATION (--plan)'}")
    print(f"Resource Labels: {labels} | Single-Run Estimate: ${run_est['estimated_single_run_usd']:.2f} USD")
    print("=" * 88)

    if live:
        execute_live_sdk_verification(LESSON_ID, config=config, yes_i_accept_costs=yes_i_accept_costs)

    normalized_options = normalize_options_pricing(OPTIONS_DATA)
    df = pd.DataFrame(normalized_options)
    print("\n[1/3] Multi-Option Architectural Trade-Off & 2026 GCP Pricing Matrix:")
    print(
        df[["option_id", "option_name", "latency_profile", "relative_monthly_cost_usd", "cost_model"]].to_string(
            index=False
        )
    )

    print("\n[2/3] Production Gemini Enterprise Agent Platform SDK Blueprint:")
    print(SDK_BLUEPRINT)

    chart_path = save_tradeoff_chart(df, LESSON_ID, LESSON_TITLE, __file__)
    best_row = df.iloc[0]
    print(f"\n[3/3] Saved Trade-Off Visualization: {chart_path.relative_to(Path(__file__).resolve().parent)}")
    print(f"      Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    parser.add_argument("--plan", action="store_true", default=True, help="Run offline resource & cost planner (default)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Alias for --plan")
    parser.add_argument("--live", action="store_true", help="Execute live against Google Cloud Vertex AI / Agent Platform")
    parser.add_argument(
        "--yes-i-accept-costs",
        action="store_true",
        help="Confirm cloud billing when running with --live",
    )
    parser.add_argument("--teardown", action="store_true", help="Tear down resources recorded for this lesson")
    parser.add_argument("--project", type=str, default=None, help="Override GOOGLE_CLOUD_PROJECT")
    parser.add_argument("--location", type=str, default=None, help="Override GOOGLE_CLOUD_LOCATION")
    args = parser.parse_args()

    if args.teardown:
        teardown_lesson_resources(LESSON_ID, live=args.live)
        return

    df = run_demo(
        live=args.live,
        yes_i_accept_costs=args.yes_i_accept_costs,
        project=args.project,
        location=args.location,
    )
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
