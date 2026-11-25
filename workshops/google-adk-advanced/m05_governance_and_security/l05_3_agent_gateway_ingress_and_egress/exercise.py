# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l05_3: Agent Gateway topology and NLC-only semantic governance validation."""

from __future__ import annotations

from typing import Any


def validate_gateway_topology(
    ingress_policies: list[str],
    egress_policies: list[str],
    identity_type: str,
) -> dict[str, Any]:
    """Validate combined ingress/egress Agent Gateway topology constraints.

    TODO:
      1. Require `identity_type == "AGENT_IDENTITY"` (raise `ValueError`).
      2. Require `len(ingress_policies) <= 1` (raise `ValueError`: Model Armor XOR Semantic Governance on ingress).
      3. Require `len(egress_policies) <= 4` (raise `ValueError`: max 4 unordered custom authz policies on egress).
      4. Return `{"valid": True, "ingress_count": ..., "egress_count": ..., "egress_order_guaranteed": False}`.
    """
    raise NotImplementedError("TODO: Implement validate_gateway_topology in l05_3/exercise.py")


def validate_nlc_policy(policy_doc: dict[str, Any]) -> bool:
    """Validate a Semantic Governance manifest enforces Natural-Language Constraints and DRY_RUN rollout.

    TODO:
      1. Read `spec = policy_doc.get("spec", {})`.
      2. Require `spec.get("constraintLanguage") == "NATURAL_LANGUAGE_ONLY"` and `spec.get("enforcementMode") == "DRY_RUN"`.
      3. Reject CEL syntax (`request.auth`, `&&`, `||`, `has(`) inside `spec.get("naturalLanguageConstraint", "")`.
      4. Return `True` when valid, raising `ValueError` otherwise.
    """
    raise NotImplementedError("TODO: Implement validate_nlc_policy in l05_3/exercise.py")


def run_checks() -> None:
    topo = validate_gateway_topology(["model_armor"], ["model_armor", "semantic_nlc"], "AGENT_IDENTITY")
    assert topo["valid"] is True and topo["egress_order_guaranteed"] is False
    assert validate_nlc_policy(
        {
            "spec": {
                "constraintLanguage": "NATURAL_LANGUAGE_ONLY",
                "enforcementMode": "DRY_RUN",
                "naturalLanguageConstraint": "Allow read-only analytical queries only.",
            }
        }
    ) is True


if __name__ == "__main__":
    run_checks()
