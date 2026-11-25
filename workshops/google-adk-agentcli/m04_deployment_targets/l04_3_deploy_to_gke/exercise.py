# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 4.3: Validate GKE Autopilot Workload Identity and Preview GKE Agent Gateway manifests."""

from __future__ import annotations

from typing import Any


def validate_gke_agent_gateway_manifests(
    documents: list[dict[str, Any]],
    *,
    region: str = "us-central1",
) -> list[str]:
    """Validate GKE Deployment + Preview `networking.gke.io/v1` Agent Gateway manifests.

    Return a list of violation strings (empty list = compliant).

    Invariants to enforce:
      1. Presence of `GCPAgentGateway`, `GCPAuthzPolicy`, and `GCPExtensionBinding` under
         `apiVersion: networking.gke.io/v1`.
      2. At most 1 ingress `CONTENT_AUTHZ` `GCPExtensionBinding` (Model Armor XOR Semantic Governance).
      3. At most 4 egress policies on `GCPAgentGateway` (`egressPolicies`).
      4. Every Model Armor `producerExtension` uses the regional endpoint
         `modelarmor.{region}.rep.googleapis.com` (never global `modelarmor.googleapis.com`).
      5. `ServiceAccount` declares `iam.gke.io/gcp-service-account`, and `Deployment` sets
         `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and uses `/health` probes (never reserved paths).
    """
    raise NotImplementedError(
        "Implement validate_gke_agent_gateway_manifests() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify Preview GKE Agent Gateway manifest validation contract."""
    violations = validate_gke_agent_gateway_manifests([], region="us-central1")
    assert len(violations) > 0


if __name__ == "__main__":
    run_checks()
