# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l05_3 (Preview): Agent Gateway ingress/egress and NLC dry-run."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from .agent import root_agent, validate_gateway_policy_set
else:
    from agent import root_agent, validate_gateway_policy_set

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
MANIFESTS_DIR = WORKSHOP_DIR / "infra" / "manifests"
OWNER_TAG = "l05_3_agent_gateway"
PROMPTS = (
    (
        "Validate our TheLook egress Agent Gateway policies (Model Armor + Semantic Governance) "
        "and audit a read-only BigQuery KPI call under our DRY_RUN natural-language constraint."
    ),
)


def load_and_validate_gateway_manifests() -> dict[str, Any]:
    """Parse and assert every Preview invariant across the 3 Agent Gateway manifests."""
    ingress = yaml.safe_load((MANIFESTS_DIR / "agent_gateway_ingress.yaml").read_text(encoding="utf-8"))
    egress = yaml.safe_load((MANIFESTS_DIR / "agent_gateway_egress.yaml").read_text(encoding="utf-8"))
    nlc = yaml.safe_load((MANIFESTS_DIR / "semantic_governance_policy.yaml").read_text(encoding="utf-8"))

    in_spec = ingress["spec"]
    eg_spec = egress["spec"]
    nlc_spec = nlc["spec"]

    assert in_spec["governedAccessPath"] == "CLIENT_TO_AGENT"
    assert len(in_spec["contentAuthzPolicies"]) <= 1
    assert in_spec["identityTypeRequirement"] == "AGENT_IDENTITY"

    assert eg_spec["governedAccessPath"] == "AGENT_TO_ANYWHERE"
    assert len(eg_spec["customAuthzPolicies"]) <= 4
    assert eg_spec["extProcMode"] == "FULL_DUPLEX_STREAMED"
    assert eg_spec["constraints"]["evaluationOrderGuaranteed"] is False
    required_flags = {
        "--ambient-networking",
        "--vpc-egress=all",
        "--functional-type=agent",
        "--identity-type=agent-identity",
    }
    assert required_flags.issubset(set(eg_spec["cloudRunGovernedDeployFlags"]))

    assert nlc_spec["constraintLanguage"] == "NATURAL_LANGUAGE_ONLY"
    assert nlc_spec["enforcementMode"] == "DRY_RUN"
    return {"ingress": ingress, "egress": egress, "semantic_governance": nlc}


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Validate manifests and print labeled Preview dry-run gcloud commands."""
    load_and_validate_gateway_manifests()
    region = cfg.region
    tag = "[offline][preview-dry-run]" if offline else "[preview-dry-run]"
    print(f"{tag} Validated ingress (<=1 CONTENT_AUTHZ), egress (<=4 unordered ext_proc), and NLC (DRY_RUN) manifests.")
    print(f"{tag} Planned Preview gcloud sequence (run when project is allowlisted):")
    print(f"  gcloud network-services agent-gateways import thelook-ingress-gw --location={region} --source=infra/manifests/agent_gateway_ingress.yaml")
    print(f"  gcloud network-services agent-gateways import thelook-egress-gw --location={region} --source=infra/manifests/agent_gateway_egress.yaml")
    print(f"  gcloud beta ai semantic-governance-policies create thelook-readonly-nlc --location={region} --enforcement-mode=DRY_RUN")
    print(
        f"  gcloud beta run deploy thelook-governed-agent --region={region} "
        "--ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity"
    )
    return root_agent.model_copy(deep=True)


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify ingress >1 CONTENT_AUTHZ rejection, egress >4 policy rejection, and DEFAULT_SA rejection."""
    prefix = "[offline] " if offline else "[preview-dry-run] "
    res_ingress = validate_gateway_policy_set(
        "CLIENT_TO_AGENT", ["model_armor", "semantic_governance"], identity_type="AGENT_IDENTITY"
    )
    assert res_ingress["valid"] is False, f"Expected ingress 2-policy rejection: {res_ingress}"

    res_egress = validate_gateway_policy_set(
        "AGENT_TO_ANYWHERE", ["p1", "p2", "p3", "p4", "p5"], identity_type="AGENT_IDENTITY"
    )
    assert res_egress["valid"] is False, f"Expected egress 5-policy rejection: {res_egress}"

    res_sa = validate_gateway_policy_set(
        "AGENT_TO_ANYWHERE", ["model_armor"], identity_type="DEFAULT_SA"
    )
    assert res_sa["valid"] is False, f"Expected DEFAULT_SA rejection: {res_sa}"

    return (
        f"{prefix}Break-It PASS: rejected 2 ingress CONTENT_AUTHZ policies, 5 egress custom authz policies, "
        "and identity_type=DEFAULT_SA (AGENT_IDENTITY required)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_3_agent_gateway_ingress_and_egress",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
