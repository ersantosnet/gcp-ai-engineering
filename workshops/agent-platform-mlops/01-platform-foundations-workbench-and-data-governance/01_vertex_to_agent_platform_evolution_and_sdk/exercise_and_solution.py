#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 01.1: Vertex AI to Gemini Enterprise Agent Platform Evolution & SDK Architecture."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "High-Level Python SDK (`google.cloud.aiplatform`)",
        "sdk_abstraction": "aiplatform.init() + Resource Classes",
        "latency_profile": "~50ms client overhead",
        "cost_model": "$0 SDK (Pay for Cloud resources)",
        "recommended_when": "Standard Python MLOps engineering, training scripts & CI/CD automation",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Low-Level GAPIC / gRPC Client (`aiplatform_v1`)",
        "sdk_abstraction": "JobServiceClient, EndpointServiceClient",
        "latency_profile": "~15ms gRPC unary/stream",
        "cost_model": "$0 SDK",
        "recommended_when": "High-throughput microservice control planes & custom platform tooling",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Declarative Infrastructure-as-Code (`Terraform`)",
        "sdk_abstraction": "google_vertex_ai_* resources",
        "latency_profile": "Declarative state sync",
        "cost_model": "$0 OSS",
        "recommended_when": "Provisioning persistent infrastructure (`FeatureOnlineStore`, `PersistentResource`, `Endpoint`)",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "REST API (`v1` / `v1beta1`) & `gcloud ai` CLI",
        "sdk_abstraction": "HTTP JSON / Shell CLI",
        "latency_profile": "~30ms HTTP",
        "cost_model": "$0 CLI",
        "recommended_when": "Ad-hoc shell troubleshooting, language-agnostic webhooks & CI health checks",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 01.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
