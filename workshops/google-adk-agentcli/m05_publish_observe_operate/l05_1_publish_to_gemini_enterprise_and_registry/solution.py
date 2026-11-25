# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 5.1: `agents-cli 1.15.0 publish gemini` & Agent Registry."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.config import is_placeholder_project
from adk_lab.offline import activate_offline_mode, is_offline_mode

_VALID_REG_TYPES = frozenset({"adk", "a2a"})
_VALID_TARGETS = frozenset({"agent_runtime", "cloud_run", "gke"})


def build_publish_command(
    *,
    app_id: str,
    project_id: str,
    registration_type: str,
    display_name: str,
    agent_runtime_id: str = "",
    agent_card_url: str = "",
    metadata_file: str = "deployment_metadata.json",
    deployment_target: str = "agent_runtime",
    use_legacy_alias: bool = False,
) -> list[str]:
    """Build a verified `agents-cli 1.15.0` Gemini publish command (ADK or A2A mode)."""
    clean_app = app_id.strip()
    clean_project = project_id.strip()
    clean_reg = registration_type.strip().lower()
    clean_display = display_name.strip()
    clean_target = deployment_target.strip().lower()

    if not clean_app:
        raise ValueError("app_id (GEMINI_APP_ID) must be non-empty.")
    if not clean_project or is_placeholder_project(clean_project):
        raise ValueError(f"Invalid or placeholder project_id: {project_id!r}")
    if clean_reg not in _VALID_REG_TYPES:
        raise ValueError(f"registration_type must be one of {sorted(_VALID_REG_TYPES)}, got {registration_type!r}")
    if not clean_display:
        raise ValueError("display_name must be non-empty.")
    if clean_target not in _VALID_TARGETS:
        raise ValueError(f"deployment_target must be one of {sorted(_VALID_TARGETS)}, got {deployment_target!r}")

    subcommand = "gemini-enterprise" if use_legacy_alias else "gemini"
    app_flag = "--gemini-enterprise-app-id" if use_legacy_alias else "--gemini-app-id"

    cmd: list[str] = [
        "agents-cli",
        "publish",
        subcommand,
        app_flag,
        clean_app,
        "--project-id",
        clean_project,
        "--deployment-target",
        clean_target,
        "--registration-type",
        clean_reg,
        "--display-name",
        clean_display,
    ]

    if clean_reg == "a2a":
        clean_card = agent_card_url.strip()
        if not clean_card.startswith("https://") or not clean_card.endswith("agent-card.json"):
            raise ValueError(
                "A2A registration requires an https:// --agent-card-url ending with 'agent-card.json'."
            )
        cmd.extend(["--agent-card-url", clean_card])
    else:
        clean_runtime = agent_runtime_id.strip()
        clean_meta = metadata_file.strip()
        if not clean_runtime and not clean_meta:
            raise ValueError("ADK registration requires --agent-runtime-id or --metadata-file.")
        if clean_runtime:
            cmd.extend(["--agent-runtime-id", clean_runtime])
        else:
            cmd.extend(["--metadata-file", clean_meta])

    return cmd


def validate_a2a_cloud_run_iam(iam_roles: Sequence[str]) -> list[str]:
    """Confirm A2A Cloud Run publishing grants `roles/run.invoker` to the Gemini service identity."""
    normalized = {r.strip() for r in iam_roles}
    if "roles/run.invoker" not in normalized:
        return ["Missing required IAM role 'roles/run.invoker' for A2A Cloud Run invocation."]
    return []


def build_agent_card_payload(
    *,
    service_url: str,
    display_name: str = "TheLook Production Analyst",
) -> dict[str, Any]:
    """Construct a valid A2A `/.well-known/agent-card.json` discovery descriptor."""
    clean_url = service_url.rstrip("/")
    return {
        "name": "thelook_analyst",
        "display_name": display_name,
        "url": clean_url,
        "agent_card_url": f"{clean_url}/.well-known/agent-card.json",
        "protocol_version": "0.3.0",
        "capabilities": {"streaming": True, "push_notifications": False},
        "skills": [
            {
                "id": "thelook-kpi-analyst",
                "name": "TheLook KPI & Return Policy Analyst",
                "description": "Read-only BigQuery revenue rankings and 30-day / 500 USD return policy checks.",
            }
        ],
    }


def run_checks(*, offline: bool = True) -> None:
    """Verify ADK, A2A, hidden legacy alias, and negative validation contracts."""
    if offline:
        activate_offline_mode(True)

    adk_cmd = build_publish_command(
        app_id="thelook-gemini-app",
        project_id="thelook-prod-demo",
        registration_type="adk",
        display_name="TheLook Production Analyst",
        agent_runtime_id="projects/thelook-prod-demo/locations/us-central1/reasoningEngines/re-01",
    )
    assert adk_cmd[:3] == ["agents-cli", "publish", "gemini"]
    assert "--gemini-app-id" in adk_cmd
    assert "--registration-type" in adk_cmd and "adk" in adk_cmd
    assert "--agent-runtime-id" in adk_cmd

    a2a_cmd = build_publish_command(
        app_id="thelook-gemini-app",
        project_id="thelook-prod-demo",
        registration_type="a2a",
        display_name="TheLook Production Analyst (A2A)",
        deployment_target="cloud_run",
        agent_card_url="https://thelook-analyst.us-central1.run.app/.well-known/agent-card.json",
    )
    assert "--agent-card-url" in a2a_cmd
    assert "--registration-type" in a2a_cmd and "a2a" in a2a_cmd

    legacy_cmd = build_publish_command(
        app_id="thelook-gemini-app",
        project_id="thelook-prod-demo",
        registration_type="adk",
        display_name="TheLook Legacy Alias Check",
        metadata_file="deployment_metadata.json",
        use_legacy_alias=True,
    )
    assert legacy_cmd[:3] == ["agents-cli", "publish", "gemini-enterprise"]
    assert "--gemini-enterprise-app-id" in legacy_cmd

    # Negative checks
    try:
        build_publish_command(
            app_id="thelook-gemini-app",
            project_id="thelook-prod-demo",
            registration_type="a2a",
            display_name="Missing Card URL",
            agent_card_url="",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for A2A without --agent-card-url")

    assert validate_a2a_cloud_run_iam(["roles/run.invoker"]) == []
    assert len(validate_a2a_cloud_run_iam(["roles/viewer"])) == 1

    print("[PASS] l05_1_publish_to_gemini_enterprise_and_registry solution checks verified.")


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
