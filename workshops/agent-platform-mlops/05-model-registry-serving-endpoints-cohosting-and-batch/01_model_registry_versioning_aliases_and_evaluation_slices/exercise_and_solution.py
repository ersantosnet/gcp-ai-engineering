#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 05.1: Agent Platform Model Registry — Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Model Registry (`Model.upload` with `parent_model`)",
        "sdk_abstraction": "aiplatform.Model.upload(parent_model=..., version_aliases=['challenger'])",
        "latency_profile": "Instant alias pointer swap",
        "cost_model": "$0 Registry metadata fee (pay only for GCS artifact bytes)",
        "recommended_when": "Universal system of record for all production models on Google Cloud",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "BigQuery ML Registered Models (`OPTIONS(model_registry='vertex_ai')`)",
        "sdk_abstraction": "In-Warehouse SQL $\\rightarrow$ Model Registry Sync",
        "latency_profile": "Automatic on `CREATE MODEL` completion",
        "cost_model": "$0 Registry fee",
        "recommended_when": "Unifying SQL-trained BQML models and Python-trained custom models in one enterprise registry",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Raw GCS Artifact Folders (`gs://bucket/models/v1/model.joblib`)",
        "sdk_abstraction": "Unregistered Object Storage",
        "latency_profile": "Direct GCS download",
        "cost_model": "$0.02/GB/mo",
        "recommended_when": "Internal staging only\u2014always register into Model Registry via `Model.upload()`",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 05.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
