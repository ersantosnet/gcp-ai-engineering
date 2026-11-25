# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_2: Agent Registry URN bindings and lazy MCP toolset resolution."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.agent_registry import AgentRegistry

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
URN_RE = re.compile(r"^urn:(agent|mcp|endpoint|skill):[a-z0-9][a-z0-9._:-]+$")


def inspect_registry_binding(source_urn: str, target_urn: str) -> dict[str, Any]:
    """Validate Agent Registry URN syntax for a source-agent to target-MCP binding."""
    src, tgt = source_urn.strip(), target_urn.strip()
    valid_src = bool(URN_RE.fullmatch(src)) and src.startswith("urn:agent:")
    valid_tgt = bool(URN_RE.fullmatch(tgt)) and tgt.startswith(("urn:mcp:", "urn:agent:", "urn:endpoint:"))
    return {
        "source_urn": src,
        "target_urn": tgt,
        "valid": valid_src and valid_tgt,
        "cloud_run_flag": "--functional-type=mcp-server",
        "gke_annotation": {"registry.gke.io/functional-type": "MCP_SERVER"},
    }


def resolve_registered_mcp_server(mcp_server_name: str) -> dict[str, Any]:
    """Lazily resolve a registered MCP toolset via AgentRegistry (zero import-time ADC calls)."""
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
    registry = AgentRegistry(project_id=project_id, location=REGION)
    toolset = registry.get_mcp_toolset(mcp_server_name)
    return {
        "mcp_server_name": mcp_server_name,
        "location": REGION,
        "toolset_type": type(toolset).__name__,
        "resolved": toolset is not None,
    }


root_agent = LlmAgent(
    name="thelook_registry_agent",
    model=MODEL_ID,
    description="TheLook service-discovery advisor inspecting Agent Registry URN bindings and MCP targets.",
    instruction=(
        "ROLE:THELOOK_REGISTRY_AGENT Validate source-to-target Agent Registry URN bindings with "
        "inspect_registry_binding and resolve registered MCP servers lazily via resolve_registered_mcp_server."
    ),
    tools=[inspect_registry_binding, resolve_registered_mcp_server],
)
