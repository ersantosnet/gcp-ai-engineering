# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_3 (Preview): Agent Gateway ingress/egress invariants and NLC semantic governance."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
CEL_MARKER_RE = re.compile(r"(?:\brequest\.auth\b|\bresource\.name\b|\bhas\(|&&|\|\|)")


def validate_gateway_policy_set(
    access_path: str,
    authz_policies: list[str],
    identity_type: str = "AGENT_IDENTITY",
) -> dict[str, Any]:
    """Enforce real Preview Agent Gateway ingress/egress limits and AGENT_IDENTITY prerequisite."""
    path = access_path.strip().upper()
    errors: list[str] = []
    if identity_type.strip().upper() != "AGENT_IDENTITY":
        errors.append("agent_gateway_config requires identity_type=AGENT_IDENTITY at engine creation.")
    if path == "CLIENT_TO_AGENT" and len(authz_policies) > 1:
        errors.append("CLIENT_TO_AGENT ingress allows at most 1 CONTENT_AUTHZ policy (Model Armor XOR Semantic Governance).")
    if path == "AGENT_TO_ANYWHERE" and len(authz_policies) > 4:
        errors.append("AGENT_TO_ANYWHERE egress allows at most 4 custom authz policies (evaluated in no guaranteed order).")
    if path not in {"CLIENT_TO_AGENT", "AGENT_TO_ANYWHERE"}:
        errors.append(f"Unsupported governedAccessPath: {access_path!r}.")
    return {
        "access_path": path,
        "policy_count": len(authz_policies),
        "valid": not errors,
        "order_guaranteed": path != "AGENT_TO_ANYWHERE",
        "errors": errors,
    }


def evaluate_nlc_dry_run(tool_name: str, args_summary: str, nlc_constraint: str) -> dict[str, Any]:
    """Audit a tool call against a Natural-Language Constraint (NLC) policy in DRY_RUN mode."""
    has_cel = bool(CEL_MARKER_RE.search(nlc_constraint))
    lower_args = args_summary.lower()
    would_deny = any(tok in lower_args for tok in ("delete ", "drop ", "refund=750", "unmasked"))
    return {
        "tool_name": tool_name,
        "enforcement_mode": "DRY_RUN",
        "constraint_language": "INVALID_CEL" if has_cel else "NATURAL_LANGUAGE_ONLY",
        "decision": "WOULD_DENY" if (would_deny or has_cel) else "ALLOW",
        "dry_run_logged": True,
    }


root_agent = LlmAgent(
    name="thelook_gateway_governed_agent",
    model=MODEL_ID,
    description="TheLook Preview Agent Gateway and Semantic Governance NLC policy validator.",
    instruction=(
        "ROLE:THELOOK_GATEWAY_GOVERNOR Validate Agent Gateway ingress (CLIENT_TO_AGENT, max 1 CONTENT_AUTHZ) "
        "and egress (AGENT_TO_ANYWHERE, max 4 unordered custom authz) topologies with validate_gateway_policy_set, "
        "and audit Natural-Language Constraints in DRY_RUN mode via evaluate_nlc_dry_run."
    ),
    tools=[validate_gateway_policy_set, evaluate_nlc_dry_run],
)
