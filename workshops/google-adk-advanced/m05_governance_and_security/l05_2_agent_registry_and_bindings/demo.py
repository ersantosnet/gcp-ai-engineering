# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l05_2: Agent Registry URN bindings and auto-registration."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.integrations.agent_registry import AgentRegistry

if __package__:
    from .agent import inspect_registry_binding, root_agent
else:
    from agent import inspect_registry_binding, root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
MANIFEST_PATH = WORKSHOP_DIR / "infra" / "manifests" / "agent_registry_binding.yaml"
OWNER_TAG = "l05_2_agent_registry"
PROMPTS = (
    (
        "Validate the URN binding from urn:agent:my-project-id:us-central1:thelook-governed-agent "
        "to urn:mcp:my-project-id:us-central1:thelook-kpi-mcp and resolve the MCP target."
    ),
)


def authorize_via_bindings(bindings: list[dict[str, Any]], source_urn: str, target_urn: str) -> bool:
    """Fail-closed binding authorization check: removing a binding revokes access."""
    return any(
        b.get("source", {}).get("identifier") == source_urn
        and b.get("target", {}).get("identifier") == target_urn
        for b in bindings
    )


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Validate Agent Registry binding manifest and return offline or live agent."""
    doc = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
    services = doc.get("services") or []
    bindings = doc.get("bindings") or []
    assert any(s.get("urn", "").startswith("urn:mcp:") for s in services), "Manifest missing urn:mcp: service"
    assert any(
        s.get("gkeAutoRegistration", {}).get("annotations", {}).get("registry.gke.io/functional-type") == "MCP_SERVER"
        for s in services
    ), "Manifest missing GKE MCP_SERVER auto-registration annotation"
    assert any("--functional-type=mcp-server" in s.get("cloudRunAutoRegistration", {}).get("command", "") for s in services)

    if not offline:
        return root_agent.model_copy(deep=True)

    def resolve_registered_mcp_server(mcp_server_name: str) -> dict[str, Any]:
        """Offline manifest-backed inspection of registered Agent Registry MCP service and binding."""
        binding = bindings[0]
        return {
            "mode": "[offline]",
            "mcp_server_name": mcp_server_name,
            "source_urn": binding["source"]["identifier"],
            "target_urn": binding["target"]["identifier"],
            "auth_provider": binding["authProviderBinding"]["authProvider"],
            "resolved": True,
        }

    return root_agent.model_copy(
        update={"tools": [inspect_registry_binding, resolve_registered_mcp_server]},
        deep=True,
    )


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify AgentRegistry empty-arg ValueError and fail-closed binding revocation."""
    prefix = "[offline] " if offline else "[live] "
    empty_err = ""
    try:
        AgentRegistry(project_id="", location="")
    except ValueError as exc:
        empty_err = str(exc)
    assert "project_id and location must be provided" in empty_err

    doc = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
    bindings = list(doc.get("bindings") or [])
    src = bindings[0]["source"]["identifier"]
    tgt = bindings[0]["target"]["identifier"]
    assert authorize_via_bindings(bindings, src, tgt) is True
    # Deleting the binding must immediately revoke access (zero silent fallback)
    assert authorize_via_bindings([], src, tgt) is False
    return (
        f"{prefix}Break-It PASS: AgentRegistry('', '') raised ValueError({empty_err!r}); "
        "revoking auth binding immediately denied access (fail-closed)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_2_agent_registry_and_bindings",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "agentregistry.googleapis.com"),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
