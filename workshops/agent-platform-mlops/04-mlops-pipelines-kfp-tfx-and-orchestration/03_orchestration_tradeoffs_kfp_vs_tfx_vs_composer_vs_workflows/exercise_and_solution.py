#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 04.3: Pipeline Orchestration Trade-Offs — Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Pipelines (`KFP v2` SDK)",
        "sdk_abstraction": "Serverless Managed ML Orchestrator (PipelineJob)",
        "latency_profile": "Serverless per-run (0 idle cost)",
        "cost_model": "$0.03 per pipeline run + step compute",
        "recommended_when": "Core ML training, HPO, evaluation, and model deployment DAGs",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "TensorFlow Extended (`TFX`) on Agent Platform Pipelines",
        "sdk_abstraction": "tfx.orchestration.experimental.KubeflowV2DagRunner",
        "latency_profile": "Compiles to the same serverless `PipelineJob` engine",
        "cost_model": "$0.03 per pipeline run + Dataflow/Beam & Trainer compute",
        "recommended_when": "Massive-scale TensorFlow/Keras pipelines requiring distributed Apache Beam `tft` preprocessing",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Cloud Composer (Managed Apache Airflow)",
        "sdk_abstraction": "VertexAiCreatePipelineJobOperator on GKE Airflow",
        "latency_profile": "Always-on Airflow Scheduler + Workers",
        "cost_model": "~$300\u2013$800+/mo base environment cost",
        "recommended_when": "Top-level macro orchestrator that runs upstream ELT (Dataform/Spark) and then triggers an Agent Platform `PipelineJob`",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "Cloud Workflows + Eventarc",
        "sdk_abstraction": "Serverless YAML/JSON HTTP State Machine",
        "latency_profile": "Sub-100ms step transition",
        "cost_model": "$0.01 per 1,000 internal steps ($0 idle)",
        "recommended_when": "Lightweight event-driven glue (e.g., GCS file arrival $\\rightarrow$ trigger `PipelineJob` $\\rightarrow$ notify Slack)",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 04.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
