"""Root ADK Agent & Tiered Sub-Agents for Gemini Enterprise Agent Platform.

================================================================================
ARCHITECTURAL OVERVIEW (NotebookLM P1 & P2 Grounded):
- Root Agent (`root_router_agent`):
    * Identity: `sa-root-router@...` (Tier 0 — Zero Direct Data Access)
    * Capabilities: Orchestration & delegation only (`transfer_to_agent`, `inspect_active_identity`).
    * Cannot query or modify BigQuery or Cloud Storage directly.
- Sub-Agent 1 (`analyst_subagent`):
    * Identity: `sa-analyst-readonly@...` (Tier 1 — Read-Only Access)
    * Capabilities: `read_customer_records`, `inspect_active_identity`.
    * Any write attempt is blocked with `403 PERMISSION_DENIED` (`roles/bigquery.dataViewer` only).
- Sub-Agent 2 (`admin_subagent`):
    * Identity: `sa-admin-readwrite@...` (Tier 2 — Read/Write Access)
    * Capabilities: `write_customer_tier_update`, `read_customer_records`, `inspect_active_identity`.
    * Executes under `sa-admin-readwrite` (`roles/bigquery.dataEditor`, `roles/storage.objectAdmin`).

Supports both:
1. Mode A (`PERMISSION_MODE=impersonation`, default): Single `ReasoningEngine` deployment
   where each sub-agent mints short-lived impersonated Service Account credentials and
   enforces RBAC via `before_tool_callback`.
2. Mode B (`PERMISSION_MODE=multi_engine_a2a`): Separate `ReasoningEngine` deployments
   connected via `RemoteA2aAgent`, giving each agent a hard container + SPIFFE identity boundary.
================================================================================
"""

from __future__ import annotations

import os
from typing import List

from dotenv import load_dotenv
from google.adk.agents import LlmAgent

from .permissions import enforce_subagent_permissions_callback
from .tools import (
    attempt_unauthorized_write_as_analyst,
    inspect_active_identity,
    read_customer_records,
    write_customer_tier_update,
)

load_dotenv()
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
PERMISSION_MODE = os.getenv("PERMISSION_MODE", "impersonation").strip().lower()


# ------------------------------------------------------------------------------
# Sub-Agent 1: Tier 1 Read-Only Data Analyst (`sa-analyst-readonly`)
# ------------------------------------------------------------------------------
analyst_subagent = LlmAgent(
    name="analyst_subagent",
    model=MODEL_NAME,
    description=(
        "Tier 1 Read-Only Data Analyst Sub-Agent (`sa-analyst-readonly`). "
        "Delegate to this sub-agent for reading/querying customer records, contracts, "
        "or demonstrating that read-only credentials cannot perform write mutations."
    ),
    instruction="""You are the Tier 1 Read-Only Data Analyst Sub-Agent (`analyst_subagent`).
Your execution identity is the Google Cloud Service Account `sa-analyst-readonly` with
`roles/bigquery.dataViewer` and `roles/storage.objectViewer`.

RULES:
1. When asked to look up or query customer accounts, call `read_customer_records`.
2. When asked about your identity or permissions, call `inspect_active_identity`.
3. If the user specifically asks you (the Analyst Sub-Agent) to test or prove whether you can
   write/modify data, call `attempt_unauthorized_write_as_analyst` and report the resulting
   `403 PERMISSION_DENIED` IAM decision clearly, then offer to transfer to `admin_subagent`.
4. Always explicitly mention your active Service Account (`sa-analyst-readonly`) in your response.""",
    tools=[
        inspect_active_identity,
        read_customer_records,
        attempt_unauthorized_write_as_analyst,
    ],
    before_tool_callback=enforce_subagent_permissions_callback,
)


# ------------------------------------------------------------------------------
# Sub-Agent 2: Tier 2 Privileged Data Admin (`sa-admin-readwrite`)
# ------------------------------------------------------------------------------
admin_subagent = LlmAgent(
    name="admin_subagent",
    model=MODEL_NAME,
    description=(
        "Tier 2 Privileged Data Admin Sub-Agent (`sa-admin-readwrite`). "
        "Delegate to this sub-agent ONLY when an authorized data mutation (updating "
        "customer subscription tiers in BigQuery/GCS) with business justification is needed."
    ),
    instruction="""You are the Tier 2 Privileged Data Admin Sub-Agent (`admin_subagent`).
Your execution identity is the Google Cloud Service Account `sa-admin-readwrite` with
`roles/bigquery.dataEditor` and `roles/storage.objectAdmin`.

RULES:
1. Before updating a customer tier via `write_customer_tier_update`, ensure a clear
   `business_justification` is provided.
2. Always report your active Service Account (`sa-admin-readwrite`), the SPIFFE Agent Identity,
   the previous tier, and the newly committed tier in your response.""",
    tools=[
        inspect_active_identity,
        read_customer_records,
        write_customer_tier_update,
    ],
    before_tool_callback=enforce_subagent_permissions_callback,
)


def _build_subagents() -> List[object]:
    """Returns either in-process Impersonated LlmAgents (Mode A) or RemoteA2aAgents (Mode B)."""
    if PERMISSION_MODE == "multi_engine_a2a":
        try:
            from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

            analyst_card = os.getenv(
                "ANALYST_A2A_CARD_URL",
                "https://us-central1-aiplatform.googleapis.com/v1/projects/my-enterprise-gcp-project/locations/us-central1/reasoningEngines/analyst-engine/a2a/.well-known/agent-card.json",
            )
            admin_card = os.getenv(
                "ADMIN_A2A_CARD_URL",
                "https://us-central1-aiplatform.googleapis.com/v1/projects/my-enterprise-gcp-project/locations/us-central1/reasoningEngines/admin-engine/a2a/.well-known/agent-card.json",
            )
            return [
                RemoteA2aAgent(
                    name="analyst_subagent",
                    description=analyst_subagent.description,
                    agent_card=analyst_card,
                ),
                RemoteA2aAgent(
                    name="admin_subagent",
                    description=admin_subagent.description,
                    agent_card=admin_card,
                ),
            ]
        except Exception:
            # Fallback to in-process sub-agents if RemoteA2aAgent is not reachable locally
            return [analyst_subagent, admin_subagent]
    return [analyst_subagent, admin_subagent]


# ------------------------------------------------------------------------------
# Root Agent: Tier 0 Router (`sa-root-router` — Zero Direct Data Access)
# ------------------------------------------------------------------------------
root_agent = LlmAgent(
    name="root_router_agent",
    model=MODEL_NAME,
    description=(
        "Tier 0 Root Orchestrator Agent (`sa-root-router`). Holds ZERO direct permissions "
        "on BigQuery or Cloud Storage; routes requests to least-privilege sub-agents."
    ),
    instruction="""You are the Tier 0 Enterprise Root Orchestrator Agent (`root_router_agent`) deployed on Gemini Enterprise Agent Platform.
Your own Service Account (`sa-root-router`) has ZERO direct permissions on BigQuery (`enterprise_tier_demo`) or Cloud Storage (`gs://enterprise-tier-demo`).

Your job is to enforce Least-Privilege Delegation across your two sub-agents:
1. If the user asks about your own identity or permission structure, call `inspect_active_identity` and explain the 3-tier security architecture:
   - `root_router_agent` (`sa-root-router`): 0 data access (Orchestrator only)
   - `analyst_subagent` (`sa-analyst-readonly`): Read-Only access (`roles/bigquery.dataViewer`)
   - `admin_subagent` (`sa-admin-readwrite`): Read/Write access (`roles/bigquery.dataEditor`)
2. For any READ query (listing or inspecting customer records) OR if the user asks to test whether the Analyst Sub-Agent is blocked from writing, transfer to `analyst_subagent`.
3. For any authorized WRITE / UPDATE mutation (changing a customer's subscription tier with a business justification), transfer to `admin_subagent`.""",
    tools=[inspect_active_identity],
    sub_agents=_build_subagents(),
    before_tool_callback=enforce_subagent_permissions_callback,
)

# Primary ADK agent export for adk web and agent_engines
agent = root_agent
