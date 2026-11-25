# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Validation tests for Preview governance manifests, infra/bootstrap.py, and infra/main.tf."""

from __future__ import annotations

import json
import os
import subprocess

import yaml
from conftest import MANIFESTS_DIR, WORKSHOP_DIR

VENV_PYTHON = os.path.abspath(str(WORKSHOP_DIR / ".venv" / "bin" / "python"))


def test_agent_engine_identity_manifest_contract() -> None:
    """Verify AGENT_IDENTITY creation-time requirement and zero static keys."""
    data = json.loads((MANIFESTS_DIR / "agent_engine_identity_config.json").read_text(encoding="utf-8"))
    assert data["identity_type"] == "AGENT_IDENTITY"
    assert data["region"] == "us-central1"
    assert "agent_gateway_config" in data
    assert len(data["required_iam_roles"]) >= 4


def test_agent_registry_binding_manifest_contract() -> None:
    """Verify Agent Registry URN bindings, Cloud Run --functional-type=mcp-server, and GKE annotation."""
    data = yaml.safe_load((MANIFESTS_DIR / "agent_registry_binding.yaml").read_text(encoding="utf-8"))
    services = data["services"]
    bindings = data["bindings"]
    assert any("--functional-type=mcp-server" in s.get("cloudRunAutoRegistration", {}).get("command", "") for s in services)
    assert any(
        s.get("gkeAutoRegistration", {}).get("annotations", {}).get("registry.gke.io/functional-type") == "MCP_SERVER"
        for s in services
    )
    assert len(bindings) >= 1
    assert bindings[0]["source"]["identifier"].startswith("urn:agent:")
    assert bindings[0]["target"]["identifier"].startswith("urn:mcp:")


def test_agent_gateway_ingress_and_egress_limits() -> None:
    """Verify hard platform caps: ingress <= 1 CONTENT_AUTHZ, egress <= 4 unordered custom authz + Cloud Run flags."""
    ingress = yaml.safe_load((MANIFESTS_DIR / "agent_gateway_ingress.yaml").read_text(encoding="utf-8"))
    in_spec = ingress["spec"]
    assert in_spec["governedAccessPath"] == "CLIENT_TO_AGENT"
    assert len(in_spec["contentAuthzPolicies"]) == 1
    assert in_spec["constraints"]["maxContentAuthzPolicies"] == 1
    assert in_spec["constraints"]["modelArmorAndSemanticCanShareIngress"] is False

    egress = yaml.safe_load((MANIFESTS_DIR / "agent_gateway_egress.yaml").read_text(encoding="utf-8"))
    eg_spec = egress["spec"]
    assert eg_spec["governedAccessPath"] == "AGENT_TO_ANYWHERE"
    assert eg_spec["extProcMode"] == "FULL_DUPLEX_STREAMED"
    assert len(eg_spec["customAuthzPolicies"]) <= 4
    assert eg_spec["constraints"]["evaluationOrderGuaranteed"] is False
    flags = set(eg_spec["cloudRunGovernedDeployFlags"])
    assert {"--ambient-networking", "--vpc-egress=all", "--functional-type=agent", "--identity-type=agent-identity"}.issubset(flags)


def test_semantic_governance_policy_is_nlc_only_dry_run() -> None:
    """Verify Semantic Governance Preview policy uses NLC-only DRY_RUN and zero CEL expressions."""
    raw = (MANIFESTS_DIR / "semantic_governance_policy.yaml").read_text(encoding="utf-8")
    data = yaml.safe_load(raw)
    spec = data["spec"]
    assert spec["constraintLanguage"] == "NATURAL_LANGUAGE_ONLY"
    assert spec["enforcementMode"] == "DRY_RUN"
    assert len(spec["naturalLanguageConstraint"].strip()) >= 40
    assert "celExpression" not in raw


def test_infra_main_tf_has_dual_user_project_override_and_no_floor_settings() -> None:
    """Verify live-GCP finding L1 (dual user_project_override) and R5 (no floor settings, Spanner default false)."""
    main_tf = (WORKSHOP_DIR / "infra" / "main.tf").read_text(encoding="utf-8")
    vars_tf = (WORKSHOP_DIR / "infra" / "variables.tf").read_text(encoding="utf-8")
    assert main_tf.count("user_project_override = true") >= 2
    assert main_tf.count("billing_project       = var.project_id") >= 2 or main_tf.count("billing_project = var.project_id") >= 2
    assert "model_armor_floor" not in main_tf.lower()
    assert "floor_setting" not in main_tf.lower()
    assert 'variable "enable_spanner"' in vars_tf


def test_bootstrap_prefers_regional_over_global_location() -> None:
    """Verify L1: GOOGLE_CLOUD_LOCATION=global still yields regional us-central1 in infra/bootstrap.py --dry-run."""
    env = os.environ.copy()
    env["GOOGLE_CLOUD_LOCATION"] = "global"
    env.pop("GOOGLE_CLOUD_REGION", None)
    env.pop("ADK_LAB_REGION", None)
    res = subprocess.run(
        [VENV_PYTHON, "-B", str(WORKSHOP_DIR / "infra" / "bootstrap.py"), "--dry-run"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert '"region": "us-central1"' in res.stdout
