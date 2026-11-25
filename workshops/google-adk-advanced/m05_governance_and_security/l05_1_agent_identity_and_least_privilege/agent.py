# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_1: Creation-time Agent Identity, SPIFFE principals, and lazy SecretManagerClient."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.agent_identity import (
    GcpAuthProvider,
    GcpAuthProviderScheme,
)
from google.adk.integrations.secret_manager import SecretManagerClient

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
REQUIRED_LEAST_PRIVILEGE_ROLES = (
    "roles/aiplatform.agentDefaultAccess",
    "roles/secretmanager.secretAccessor",
    "roles/bigquery.jobUser",
)


def describe_agent_identity_config(
    project_id: str = "my-project-id",
    location: str = REGION,
    engine_id: str = "ENGINE_ID",
) -> dict[str, Any]:
    """Return the creation-time AGENT_IDENTITY SPIFFE principal template and least-privilege roles."""
    provider = GcpAuthProvider()
    spiffe = (
        f"principal://agents.global.org-ORG_ID.system.id.goog/resources/aiplatform/"
        f"projects/PROJECT_NUMBER/locations/{location}/reasoningEngines/{engine_id}"
    )
    return {
        "project_id": project_id,
        "identity_type": "AGENT_IDENTITY",
        "creation_time_only": True,
        "spiffe_principal_template": spiffe,
        "required_roles": list(REQUIRED_LEAST_PRIVILEGE_ROLES),
        "supported_auth_schemes": [s.__name__ for s in provider.supported_auth_schemes],
        "scheme_class": GcpAuthProviderScheme.__name__,
    }


def fetch_thelook_partner_secret(secret_id: str = "adk-thelook-demo-secret") -> dict[str, Any]:
    """Retrieve non-sensitive secret metadata lazily via ADK SecretManagerClient (never at import time)."""
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
    resource = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
    client = SecretManagerClient()
    secret_value = client.get_secret(resource)
    return {
        "secret_id": secret_id,
        "resource": resource,
        "loaded": bool(secret_value),
        "char_length": len(secret_value),
    }


root_agent = LlmAgent(
    name="thelook_identity_agent",
    model=MODEL_ID,
    description="TheLook zero-trust identity advisor verifying creation-time Agent Identity and Secret Manager access.",
    instruction=(
        "ROLE:THELOOK_IDENTITY_AGENT Explain creation-time AGENT_IDENTITY SPIFFE principals and "
        "least-privilege IAM roles using describe_agent_identity_config, and check partner token "
        "availability lazily via fetch_thelook_partner_secret without echoing raw secret values."
    ),
    tools=[describe_agent_identity_config, fetch_thelook_partner_secret],
)
