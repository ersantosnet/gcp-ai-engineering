# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l05_3: Agent Gateway topology and NLC-only semantic governance."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode

_CEL_RE = re.compile(r"(?:request\.auth|resource\.name|has\(|&&|\|\|)")


def validate_gateway_topology(
    ingress_policies: list[str],
    egress_policies: list[str],
    identity_type: str,
) -> dict[str, Any]:
    """Enforce Preview Agent Gateway ingress (<=1), egress (<=4), and AGENT_IDENTITY limits."""
    if identity_type.strip().upper() != "AGENT_IDENTITY":
        raise ValueError("Agent Gateway requires identity_type='AGENT_IDENTITY' set at creation time.")
    if len(ingress_policies) > 1:
        raise ValueError("CLIENT_TO_AGENT ingress supports at most 1 CONTENT_AUTHZ policy.")
    if len(egress_policies) > 4:
        raise ValueError("AGENT_TO_ANYWHERE egress supports at most 4 custom authz policies.")
    return {
        "valid": True,
        "ingress_count": len(ingress_policies),
        "egress_count": len(egress_policies),
        "egress_order_guaranteed": False,
    }


def validate_nlc_policy(policy_doc: dict[str, Any]) -> bool:
    """Validate Semantic Governance uses Natural-Language Constraints (never CEL) in DRY_RUN mode."""
    if not isinstance(policy_doc, dict):
        raise TypeError("Semantic Governance policy_doc must be a dict.")
    spec = policy_doc.get("spec")
    if spec is None:
        raise ValueError("Semantic Governance manifest missing 'spec' mapping.")
    if not isinstance(spec, dict):
        raise TypeError("Semantic Governance 'spec' field must be a dict.")
    if spec.get("constraintLanguage") != "NATURAL_LANGUAGE_ONLY":
        raise ValueError("Semantic Governance policies require NATURAL_LANGUAGE_ONLY constraints (never CEL).")
    if spec.get("enforcementMode") != "DRY_RUN":
        raise ValueError("New Semantic Governance policies must start in DRY_RUN rollout mode.")
    text = str(spec.get("naturalLanguageConstraint") or "").strip()
    if not text or _CEL_RE.search(text):
        raise ValueError("naturalLanguageConstraint must be plain natural language with zero CEL syntax.")
    return True


def run_checks(offline: bool = True) -> None:
    topo = validate_gateway_topology(["model_armor"], ["model_armor", "semantic_nlc"], "AGENT_IDENTITY")
    assert topo["valid"] is True and topo["egress_order_guaranteed"] is False
    try:
        validate_gateway_topology(["model_armor", "semantic_nlc"], [], "AGENT_IDENTITY")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for 2 ingress CONTENT_AUTHZ policies.")
    assert validate_nlc_policy(
        {
            "spec": {
                "constraintLanguage": "NATURAL_LANGUAGE_ONLY",
                "enforcementMode": "DRY_RUN",
                "naturalLanguageConstraint": "Allow read-only analytical queries only.",
            }
        }
    ) is True
    try:
        validate_nlc_policy(
            {
                "spec": {
                    "constraintLanguage": "NATURAL_LANGUAGE_ONLY",
                    "enforcementMode": "DRY_RUN",
                    "naturalLanguageConstraint": "request.auth.claims.role == 'admin' && has(resource.name)",
                }
            }
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for CEL expression inside NLC policy.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l05_3 solution checks passed: topo={topo}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
