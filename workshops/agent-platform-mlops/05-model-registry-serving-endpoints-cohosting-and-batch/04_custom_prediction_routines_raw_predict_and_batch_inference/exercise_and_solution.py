#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 05.4: Inference Protocols & Modes — Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Custom Prediction Routine (`CPR` \u2014 `Predictor` Subclass)",
        "sdk_abstraction": "google.cloud.aiplatform.prediction.Predictor (load, preprocess, predict, postprocess)",
        "latency_profile": "`~0.5ms` in-process Python overhead",
        "cost_model": "$0 extra cost (runs inside the endpoint container)",
        "recommended_when": "Adding custom Python pre/post-processing around Scikit-Learn, XGBoost, or PyTorch models",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Standard `predict` vs. `raw_predict` vs. `streamRawPredict` (gRPC)",
        "sdk_abstraction": "Endpoint.predict() vs. Endpoint.raw_predict()",
        "latency_profile": "`raw_predict` / gRPC saves ~2\u20135ms JSON parsing overhead",
        "cost_model": "Same Endpoint replica cost",
        "recommended_when": "Use `predict` for standard tabular/monitored APIs; use `raw_predict` / `streamRawPredict` for binary images, custom protobufs, or streaming token outputs",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Asynchronous `BatchPredictionJob` (BigQuery / GCS Native)",
        "sdk_abstraction": "model.batch_predict(bigquery_source=..., bigquery_destination_prefix=...)",
        "latency_profile": "Minutes to hours (processes 10M\u20131B+ rows)",
        "cost_model": "Ephemeral batch VMs (tears down to $0 immediately after job finishes!)",
        "recommended_when": "Nightly customer churn scoring, campaign propensity ranking, and catalog-wide batch inference",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 05.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
