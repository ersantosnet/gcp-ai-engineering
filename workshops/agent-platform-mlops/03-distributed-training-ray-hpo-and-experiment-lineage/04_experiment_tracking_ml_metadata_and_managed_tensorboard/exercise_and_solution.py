#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 03.4: Experiment Tracking & Lineage Compared — Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Experiments (`aiplatform.init(experiment=...)`)",
        "sdk_abstraction": "start_run(), log_params(), log_metrics(), get_experiment_df()",
        "latency_profile": "Real-time scalar/param logging",
        "cost_model": "$0 (Backed by `MetadataStore`)",
        "recommended_when": "Interactive hyperparameter experiment comparisons in notebooks and `CustomJob` scripts",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Agent Platform ML Metadata (`MetadataStore`)",
        "sdk_abstraction": "Artifact, Execution, Context Lineage Graph",
        "latency_profile": "Transactional graph writes",
        "cost_model": "$0 metadata storage",
        "recommended_when": "Automated end-to-end compliance auditing, artifact provenance, and KFP cache resolution",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Managed TensorBoard (`Tensorboard` / `TensorboardExperiment`)",
        "sdk_abstraction": "aiplatform.upload_tb_logs() / Continuous Profiler",
        "latency_profile": "Streaming tfevents upload",
        "cost_model": "Per-active-user or storage-backed",
        "recommended_when": "Deep learning training diagnostics, gradient explosion debugging, and GPU utilization profiling",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 03.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
