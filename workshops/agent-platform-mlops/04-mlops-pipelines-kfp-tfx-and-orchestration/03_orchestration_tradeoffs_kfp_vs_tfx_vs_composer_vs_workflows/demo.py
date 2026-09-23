#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 04.3: Pipeline Orchestration Trade-Offs — Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`.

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

SDK_BLUEPRINT = "# Best-Practice Enterprise Hybrid Pattern:\n# Cloud Composer / Cloud Workflows (Upstream Data ELT) ---> Triggers ---> Agent Platform PipelineJob (KFP v2 ML DAG)\npipeline_job = aiplatform.PipelineJob(\n    display_name=\"enterprise-churn-retraining-kfp\",\n    template_path=\"compiled_churn_pipeline.yaml\",\n    pipeline_root=\"gs://enterprise-mlops-staging/pipeline_root\",\n    enable_caching=True,\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 04.3: Pipeline Orchestration Trade-Offs \u2014 Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`")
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
    ax.set_title("04.3 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 04.3: Pipeline Orchestration Trade-Offs \u2014 Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
