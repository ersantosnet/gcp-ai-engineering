#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 01.4: Managed Datasets (`TabularDataset`) vs. Direct BigQuery/GCS & Enterprise Security Controls (VPC-SC, PSC, CMEK)."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Managed Dataset (`TabularDataset` / `ImageDataset`)",
        "sdk_abstraction": "aiplatform.TabularDataset.create(bq_source=...)",
        "latency_profile": "Metadata pointer (0-copy over BQ/GCS)",
        "cost_model": "$0 metadata wrapper",
        "recommended_when": "AutoML workflows, managed data labeling, and strict KFP dataset artifact lineage",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Direct BigQuery Storage Read API (`BigQueryReadClient`)",
        "sdk_abstraction": "High-throughput Arrow/Avro gRPC streams",
        "latency_profile": "Up to GB/s parallel stream throughput",
        "cost_model": "BigQuery Storage Read API bytes scanned",
        "recommended_when": "Large-scale tabular custom training in Scikit-Learn, XGBoost, LightGBM & Ray",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Direct Cloud Storage Sharded Parquet / TFRecord",
        "sdk_abstraction": "gs:// URI shards",
        "latency_profile": "Multi-GB/s sequential read",
        "cost_model": "$0.02/GB/mo GCS standard storage",
        "recommended_when": "Deep learning (PyTorch/JAX/TF) multi-epoch training over millions of media/tensor shards",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "Security Perimeter: VPC-SC + Private Service Connect (PSC) + CMEK",
        "sdk_abstraction": "Network & KMS Perimeter",
        "latency_profile": "0ms encryption overhead",
        "cost_model": "KMS key version cost + PSC forwarding rule",
        "recommended_when": "Mandatory for HIPAA, PCI-DSS, FedRAMP, and tier-1 enterprise production",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 01.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
