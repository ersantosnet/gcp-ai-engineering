# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 4.1: `agents-cli 1.15.0` Agent Runtime deployment plan."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.config import is_placeholder_project
from adk_lab.offline import activate_offline_mode, is_offline_mode


def build_agent_runtime_deploy_plan(
    project_id: str,
    region: str,
    service_account: str,
    *,
    dry_run: bool = False,
    no_wait: bool = True,
    use_agent_identity: bool = True,
    kms_key_name: str = "",
    agent_gateway_egress: str = "",
    agent_gateway_ingress: str = "",
    secrets: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Construct a verified `agents-cli 1.15.0` deploy plan and `adk_lab.ledger` record."""
    clean_project = project_id.strip()
    clean_region = region.strip().lower()
    clean_sa = service_account.strip()

    if not clean_project or is_placeholder_project(clean_project):
        raise ValueError(f"Invalid or placeholder project_id: {project_id!r}")
    if not clean_region or clean_region == "global":
        raise ValueError("Agent Runtime requires a concrete regional location (e.g., 'us-central1'), not 'global'.")
    if not use_agent_identity and not clean_sa:
        raise ValueError("service_account is required when use_agent_identity=False.")

    env_vars: dict[str, str] = {
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
        "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "NO_CONTENT",
        "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
        "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
        "GEMINI_MODEL_LOCATION": "global",
        "GOOGLE_CLOUD_REGION": clean_region,
    }
    env_csv = ",".join(f"{k}={v}" for k, v in env_vars.items())

    argv: list[str] = [
        "agents-cli",
        "deploy",
        "--deployment-target",
        "agent_runtime",
        "--project",
        clean_project,
        "--region",
        clean_region,
        "--update-env-vars",
        env_csv,
    ]
    if use_agent_identity:
        argv.append("--agent-identity")
    else:
        argv.extend(["--no-agent-identity", "--service-account", clean_sa])

    if kms_key_name.strip():
        argv.extend(["--key", kms_key_name.strip()])
    if agent_gateway_ingress.strip():
        argv.extend(["--agent-gateway-ingress", agent_gateway_ingress.strip()])
    if agent_gateway_egress.strip():
        argv.extend(["--agent-gateway-egress", agent_gateway_egress.strip()])
    if secrets:
        argv.extend(["--secrets", ",".join(s.strip() for s in secrets if s.strip())])
    if no_wait:
        argv.append("--no-wait")
    if dry_run:
        argv.append("--dry-run")

    resource_id = f"projects/{clean_project}/locations/{clean_region}/reasoningEngines/thelook-analyst"
    return {
        "argv": argv,
        "env_vars": env_vars,
        "status_argv": ["agents-cli", "deploy", "--deployment-target", "agent_runtime", "--status"],
        "list_argv": [
            "agents-cli",
            "deploy",
            "--deployment-target",
            "agent_runtime",
            "--project",
            clean_project,
            "--region",
            clean_region,
            "--list",
        ],
        "ledger_record": {
            "kind": "agent_runtime_engine",
            "resource_id": resource_id,
            "owner_tag": "l04_1_agent_runtime",
            "workshop": "google-adk-agentcli",
            "metadata": {
                "project_id": clean_project,
                "location": clean_region,
                "use_agent_identity": use_agent_identity,
                "dry_run": dry_run,
            },
        },
    }


def run_checks(*, offline: bool = True) -> None:
    """Validate Agent Runtime deploy command flags, privacy env vars, and negative guards."""
    if offline:
        activate_offline_mode(True)

    plan = build_agent_runtime_deploy_plan(
        project_id="thelook-prod-demo",
        region="us-central1",
        service_account="adk-agentcli-rt@thelook-prod-demo.iam.gserviceaccount.com",
        dry_run=True,
        no_wait=True,
        use_agent_identity=True,
        kms_key_name="projects/thelook-prod-demo/locations/us-central1/keyRings/adk/cryptoKeys/runtime",
        agent_gateway_egress="projects/thelook-prod-demo/locations/us-central1/agentGateways/thelook-egress",
        secrets=("THELOOK_PARTNER_KEY=thelook-partner-key:latest",),
    )
    argv = plan["argv"]
    assert argv[:4] == ["agents-cli", "deploy", "--deployment-target", "agent_runtime"]
    assert "--agent-identity" in argv
    assert "--key" in argv
    assert "--agent-gateway-egress" in argv
    assert "--secrets" in argv
    assert "--no-wait" in argv
    assert "--dry-run" in argv
    assert plan["env_vars"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"
    assert plan["env_vars"]["GEMINI_MODEL_LOCATION"] == "global"
    assert plan["ledger_record"]["kind"] == "agent_runtime_engine"

    # Negative checks: global region and placeholder project must raise ValueError
    for bad_proj, bad_reg in (("my-project-id", "us-central1"), ("thelook-prod-demo", "global")):
        try:
            build_agent_runtime_deploy_plan(bad_proj, bad_reg, "sa@example.com")
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for ({bad_proj!r}, {bad_reg!r})")

    print("[PASS] l04_1_deploy_to_agent_runtime solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
