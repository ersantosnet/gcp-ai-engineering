# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 4.1: Build a validated `agents-cli 1.15.0` Agent Runtime deployment plan."""

from __future__ import annotations

from typing import Any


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
    """Build a hardened `agents-cli 1.15.0` Agent Runtime deploy plan and ledger record.

    Requirements:
      1. Reject empty or placeholder `project_id`, `"global"` `region`, and empty `service_account`
         (when `use_agent_identity=False`).
      2. Construct `argv` starting with:
         `["agents-cli", "deploy", "--deployment-target", "agent_runtime", "--project", project_id, "--region", region]`
         (never positional `agent-runtime`).
      3. Include `--agent-identity` when `use_agent_identity=True`, otherwise `--service-account`.
      4. Include `--no-wait`, `--dry-run`, `--key`, `--agent-gateway-egress`, `--agent-gateway-ingress`,
         and `--secrets` when specified.
      5. Include `--update-env-vars` setting `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`,
         `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, and
         `GEMINI_MODEL_LOCATION=global`.
      6. Return `{"argv": ..., "env_vars": ..., "ledger_record": {"kind": "agent_runtime_engine", ...}}`.
    """
    raise NotImplementedError(
        "Implement build_agent_runtime_deploy_plan() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify the Agent Runtime deployment plan contract."""
    plan = build_agent_runtime_deploy_plan(
        project_id="my-demo-project",
        region="us-central1",
        service_account="adk-agentcli-rt@my-demo-project.iam.gserviceaccount.com",
        dry_run=True,
        no_wait=True,
    )
    assert "--deployment-target" in plan["argv"]
    assert "agent_runtime" in plan["argv"]
    assert plan["env_vars"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"
    assert plan["ledger_record"]["kind"] == "agent_runtime_engine"


if __name__ == "__main__":
    run_checks()
