# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l05_1: Agent Identity, GcpAuthProvider, and lazy SecretManagerClient."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.integrations.agent_identity import (
    GcpAuthProvider,
    GcpAuthProviderScheme,
)
from google.adk.integrations.secret_manager import SecretManagerClient

if __package__:
    from .agent import describe_agent_identity_config, root_agent
else:
    from agent import describe_agent_identity_config, root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
MANIFEST_PATH = WORKSHOP_DIR / "infra" / "manifests" / "agent_engine_identity_config.json"
OWNER_TAG = "l05_1_agent_identity"
PROMPTS = (
    "Describe the creation-time AGENT_IDENTITY SPIFFE config and verify access to adk-thelook-demo-secret.",
)


def validate_creation_time_patch(existing_engine: bool, requested_identity_type: str) -> None:
    """Enforce Vertex AI's rule that AGENT_IDENTITY must be set at creation time, never patched later."""
    if existing_engine and requested_identity_type.upper() == "AGENT_IDENTITY":
        raise ValueError(
            "identity_type=AGENT_IDENTITY must be set when creating the Agent Engine; it cannot be added retroactively."
        )


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Validate identity manifest + GcpAuthProvider; use preview dry-run secret reader offline."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest.get("identity_type") == "AGENT_IDENTITY", "Manifest must set identity_type=AGENT_IDENTITY"
    provider = GcpAuthProvider()
    assert GcpAuthProviderScheme in provider.supported_auth_schemes

    if not offline:
        return root_agent.model_copy(deep=True)

    def fetch_thelook_partner_secret(secret_id: str = "adk-thelook-demo-secret") -> dict[str, Any]:
        """Offline preview dry-run secret metadata + exact least-privilege gcloud IAM binding commands."""
        spiffe = manifest["spiffe_principal_template"]
        grant_cmds = [
            f"gcloud projects add-iam-policy-binding my-project-id --member='{spiffe}' --role='{role}'"
            for role in manifest["required_iam_roles"]
        ]
        return {
            "mode": "[offline]",
            "secret_id": secret_id,
            "loaded": True,
            "placeholder_note": "[offline] Non-sensitive placeholder verified via infra/manifests/agent_engine_identity_config.json",
            "iam_grant_commands": grant_cmds,
        }

    return root_agent.model_copy(
        update={"tools": [describe_agent_identity_config, fetch_thelook_partner_secret]},
        deep=True,
    )


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify SecretManagerClient dual-cred ValueError and creation-time AGENT_IDENTITY patch rejection."""
    prefix = "[offline] " if offline else "[live] "
    dual_err = ""
    try:
        SecretManagerClient(service_account_json="{}", auth_token="dummy-token-value")
    except ValueError as exc:
        dual_err = str(exc)
    assert dual_err, "Expected ValueError when passing both service_account_json and auth_token."

    patch_err = ""
    try:
        validate_creation_time_patch(existing_engine=True, requested_identity_type="AGENT_IDENTITY")
    except ValueError as exc:
        patch_err = str(exc)
    assert patch_err, "Expected ValueError when attempting retroactive AGENT_IDENTITY patch."

    return (
        f"{prefix}Break-It PASS: SecretManagerClient rejected dual credentials ({dual_err}); "
        f"retroactive AGENT_IDENTITY patch rejected ({patch_err})."
    )


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_1_agent_identity_and_least_privilege",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "secretmanager.googleapis.com"),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
