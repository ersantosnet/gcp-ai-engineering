"""Least-Privilege Credential Broker & Sub-Agent RBAC Guardrail for ADK.

Grounded in Gemini Enterprise Agent Platform Architecture (NotebookLM P1 & P2):
- In-Process Sub-Agents inside a single ReasoningEngine share the container's default
  service account unless they explicitly mint scoped credentials per sub-agent
  (Mode A: Service Account Impersonation + ADK `before_tool_callback` policy guardrail)
  OR run as separate ReasoningEngine instances with distinct `spec.serviceAccount` /
  `AGENT_IDENTITY` principals connected over A2A (`RemoteA2aAgent`, Mode B).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import os
from typing import Any, Dict, List, Optional

import google.auth
from google.auth import impersonated_credentials

logger = logging.getLogger("SubAgentPermissions")


@dataclass(frozen=True)
class AgentPermissionSpec:
    """Defines the IAM identity, roles, and allowed tool operations for an ADK agent."""

    agent_name: str
    tier_label: str
    service_account: str
    spiffe_agent_identity: str
    gcp_iam_roles: List[str]
    allowed_operations: List[str]  # e.g., ["DELEGATE"], ["READ"], ["READ", "WRITE"]
    allowed_tools: List[str]
    description: str


def _project_id() -> str:
    return os.getenv("GOOGLE_CLOUD_PROJECT", "my-enterprise-gcp-project")


def _location() -> str:
    return os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")


def build_permission_matrix() -> Dict[str, AgentPermissionSpec]:
    """Builds the 3-tier permission matrix for Root Agent and Sub-Agents."""
    project = _project_id()
    location = _location()

    root_sa = os.getenv(
        "ROOT_AGENT_SA", f"sa-root-router@{project}.iam.gserviceaccount.com"
    )
    analyst_sa = os.getenv(
        "ANALYST_SUBAGENT_SA",
        f"sa-analyst-readonly@{project}.iam.gserviceaccount.com",
    )
    admin_sa = os.getenv(
        "ADMIN_SUBAGENT_SA",
        f"sa-admin-readwrite@{project}.iam.gserviceaccount.com",
    )

    return {
        "root_router_agent": AgentPermissionSpec(
            agent_name="root_router_agent",
            tier_label="Tier 0 — Root Orchestrator (Zero Direct Data Access)",
            service_account=root_sa,
            spiffe_agent_identity=(
                f"principal://agents.global.org-enterprise.system.id.goog/"
                f"resources/aiplatform/projects/{project}/locations/{location}/"
                f"reasoningEngines/root-router-engine"
            ),
            gcp_iam_roles=[
                "roles/aiplatform.user",
                "roles/agentregistry.viewer",
                "roles/iam.serviceAccountTokenCreator (on sub-agent SAs only)",
            ],
            allowed_operations=["DELEGATE", "INSPECT_IDENTITY"],
            allowed_tools=["inspect_active_identity", "transfer_to_agent"],
            description=(
                "Routes user requests to specialized sub-agents. Holds ZERO permissions "
                "on BigQuery datasets or Cloud Storage buckets."
            ),
        ),
        "analyst_subagent": AgentPermissionSpec(
            agent_name="analyst_subagent",
            tier_label="Tier 1 — Read-Only Data Analyst Sub-Agent",
            service_account=analyst_sa,
            spiffe_agent_identity=(
                f"principal://agents.global.org-enterprise.system.id.goog/"
                f"resources/aiplatform/projects/{project}/locations/{location}/"
                f"reasoningEngines/analyst-readonly-engine"
            ),
            gcp_iam_roles=[
                "roles/bigquery.dataViewer",
                "roles/storage.objectViewer",
            ],
            allowed_operations=["READ", "INSPECT_IDENTITY"],
            allowed_tools=[
                "inspect_active_identity",
                "read_customer_records",
                "attempt_unauthorized_write_as_analyst",
                "transfer_to_agent",
            ],
            description=(
                "Can query BigQuery tables and read Cloud Storage objects. "
                "Strictly blocked from INSERT/UPDATE/DELETE mutations (HTTP 403)."
            ),
        ),
        "admin_subagent": AgentPermissionSpec(
            agent_name="admin_subagent",
            tier_label="Tier 2 — Privileged Data Admin Sub-Agent (Read/Write)",
            service_account=admin_sa,
            spiffe_agent_identity=(
                f"principal://agents.global.org-enterprise.system.id.goog/"
                f"resources/aiplatform/projects/{project}/locations/{location}/"
                f"reasoningEngines/admin-readwrite-engine"
            ),
            gcp_iam_roles=[
                "roles/bigquery.dataEditor",
                "roles/storage.objectAdmin",
            ],
            allowed_operations=["READ", "WRITE", "INSPECT_IDENTITY"],
            allowed_tools=[
                "inspect_active_identity",
                "read_customer_records",
                "write_customer_tier_update",
                "transfer_to_agent",
            ],
            description=(
                "Can read and mutate customer records in BigQuery/GCS when a valid "
                "business justification is provided."
            ),
        ),
    }


AGENT_PERMISSION_MATRIX: Dict[str, AgentPermissionSpec] = build_permission_matrix()

# Mapping of tool names to the minimum operation tier required
TOOL_REQUIRED_OPERATION: Dict[str, str] = {
    "inspect_active_identity": "INSPECT_IDENTITY",
    "read_customer_records": "READ",
    "attempt_unauthorized_write_as_analyst": "WRITE",
    "write_customer_tier_update": "WRITE",
}

# In-memory cache of impersonated credentials keyed by target Service Account
_CREDENTIAL_CACHE: Dict[str, Any] = {}

# Audit log of every permission check performed during the session
AUDIT_LOG: List[Dict[str, Any]] = []


@dataclass
class ScopedCredentialResult:
    """Represents the active IAM credential minted for a specific sub-agent."""

    agent_name: str
    service_account: str
    spiffe_identity: str
    tier_label: str
    gcp_iam_roles: List[str]
    allowed_operations: List[str]
    mode: str  # "dry-run-simulation" or "live-gcp-impersonation"
    token_preview: str
    credentials_object: Optional[Any] = field(default=None, repr=False)


def is_dry_run() -> bool:
    """Returns True unless DRY_RUN=false is explicitly configured."""
    return os.getenv("DRY_RUN", "true").lower() not in ("false", "0", "no")


def get_credentials_for_agent(agent_name: str) -> ScopedCredentialResult:
    """Mints or retrieves least-privilege credentials scoped to `agent_name`.

    - In `--live` mode (`DRY_RUN=false`), uses `google.auth.impersonated_credentials`
      so the sub-agent authenticates to GCP APIs strictly as its assigned Service Account
      (`sa-analyst-readonly` or `sa-admin-readwrite`), NOT the root agent's identity.
    - In `--dry-run` mode (`DRY_RUN=true`), returns deterministic simulated credentials
      encoding the exact Service Account, SPIFFE Agent Identity, and IAM roles.
    """
    matrix = build_permission_matrix()
    if agent_name not in matrix:
        raise PermissionError(
            f"Unknown agent '{agent_name}'. Not registered in AGENT_PERMISSION_MATRIX."
        )

    spec = matrix[agent_name]
    if is_dry_run():
        return ScopedCredentialResult(
            agent_name=spec.agent_name,
            service_account=spec.service_account,
            spiffe_identity=spec.spiffe_agent_identity,
            tier_label=spec.tier_label,
            gcp_iam_roles=spec.gcp_iam_roles,
            allowed_operations=spec.allowed_operations,
            mode="dry-run-simulation",
            token_preview=f"oauth2_tok_preview.impersonated.{spec.agent_name}.ttl3600s",
            credentials_object=None,
        )

    # Live GCP Service Account Impersonation via iamcredentials.googleapis.com
    target_sa = spec.service_account
    if target_sa not in _CREDENTIAL_CACHE:
        project = _project_id()
        source_credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
            quota_project_id=project,
        )
        impersonated = impersonated_credentials.Credentials(
            source_credentials=source_credentials,
            target_principal=target_sa,
            target_scopes=["https://www.googleapis.com/auth/cloud-platform"],
            lifetime=3600,
            quota_project_id=project,
        )
        _CREDENTIAL_CACHE[target_sa] = impersonated

    return ScopedCredentialResult(
        agent_name=spec.agent_name,
        service_account=spec.service_account,
        spiffe_identity=spec.spiffe_agent_identity,
        tier_label=spec.tier_label,
        gcp_iam_roles=spec.gcp_iam_roles,
        allowed_operations=spec.allowed_operations,
        mode="live-gcp-impersonation",
        token_preview=f"oauth2_tok_preview.live-iam-impersonated.{spec.agent_name}",
        credentials_object=_CREDENTIAL_CACHE[target_sa],
    )


def verify_permission(
    agent_name: str, required_operation: str, tool_name: str = ""
) -> Dict[str, Any]:
    """Evaluates whether `agent_name` holds IAM & policy permission for `required_operation`."""
    matrix = build_permission_matrix()
    spec = matrix.get(agent_name)
    timestamp = datetime.now(timezone.utc).isoformat()

    if spec is None:
        decision = {
            "allowed": False,
            "http_status": 403,
            "error_code": "PERMISSION_DENIED",
            "agent_name": agent_name,
            "service_account": "unknown",
            "required_operation": required_operation,
            "tool_name": tool_name,
            "timestamp": timestamp,
            "reason": f"Agent '{agent_name}' is not registered in AGENT_PERMISSION_MATRIX.",
        }
        AUDIT_LOG.append(decision)
        return decision

    is_allowed = required_operation in spec.allowed_operations
    if not is_allowed:
        decision = {
            "allowed": False,
            "http_status": 403,
            "error_code": "PERMISSION_DENIED",
            "agent_name": spec.agent_name,
            "tier_label": spec.tier_label,
            "service_account": spec.service_account,
            "spiffe_identity": spec.spiffe_agent_identity,
            "active_gcp_roles": spec.gcp_iam_roles,
            "allowed_operations": spec.allowed_operations,
            "required_operation": required_operation,
            "tool_name": tool_name,
            "timestamp": timestamp,
            "reason": (
                f"IAM & Policy Guardrail Denied: Agent '{spec.agent_name}' running as "
                f"'{spec.service_account}' (roles: {spec.gcp_iam_roles}) only has "
                f"{spec.allowed_operations} access and cannot execute '{required_operation}' "
                f"operation via '{tool_name}'. Delegate to 'admin_subagent' instead."
            ),
        }
        AUDIT_LOG.append(decision)
        logger.warning("403 PERMISSION_DENIED: %s", decision["reason"])
        return decision

    decision = {
        "allowed": True,
        "http_status": 200,
        "error_code": "OK",
        "agent_name": spec.agent_name,
        "tier_label": spec.tier_label,
        "service_account": spec.service_account,
        "spiffe_identity": spec.spiffe_agent_identity,
        "active_gcp_roles": spec.gcp_iam_roles,
        "allowed_operations": spec.allowed_operations,
        "required_operation": required_operation,
        "tool_name": tool_name,
        "timestamp": timestamp,
        "reason": (
            f"Authorized: '{spec.agent_name}' authenticated as '{spec.service_account}' "
            f"for '{required_operation}' operation."
        ),
    }
    AUDIT_LOG.append(decision)
    logger.info("200 ALLOWED: %s", decision["reason"])
    return decision


def enforce_subagent_permissions_callback(
    tool: Any, args: Dict[str, Any], tool_context: Any
) -> Optional[Dict[str, Any]]:
    """ADK `before_tool_callback` that enforces per-sub-agent least-privilege permissions.

    When an ADK agent invokes any tool:
    1. Resolves the calling agent's identity (`tool_context.agent_name`).
    2. Checks if the tool requires `READ` or `WRITE` privileges.
    3. If the calling agent's Service Account / permission tier lacks that privilege
       (e.g., `root_router_agent` attempting data access, or `analyst_subagent`
       attempting a `WRITE`), blocks tool execution immediately and returns a
       structured `403 PERMISSION_DENIED` IAM payload to the LLM.
    """
    tool_name = getattr(tool, "name", str(tool))
    agent_name = getattr(tool_context, "agent_name", "unknown_agent")

    # Allow ADK's built-in agent transfer tool (`transfer_to_agent`)
    if tool_name == "transfer_to_agent":
        return None

    required_op = TOOL_REQUIRED_OPERATION.get(tool_name, "READ")
    check = verify_permission(
        agent_name=agent_name,
        required_operation=required_op,
        tool_name=tool_name,
    )

    # Store the latest permission audit check in session state for inspection
    if hasattr(tool_context, "state") and isinstance(tool_context.state, dict):
        history = tool_context.state.get("permission_audit_trail", [])
        history.append(check)
        tool_context.state["permission_audit_trail"] = history
        tool_context.state["last_active_service_account"] = check["service_account"]

    if not check["allowed"]:
        # Returning a dict from before_tool_callback short-circuits tool execution
        # and passes this structured 403 error directly back to the agent.
        return {
            "status": "ERROR_403_IAM_PERMISSION_DENIED",
            "http_status": 403,
            "executing_agent": check["agent_name"],
            "impersonated_service_account": check["service_account"],
            "active_gcp_iam_roles": check.get("active_gcp_roles", []),
            "required_operation": required_op,
            "message": check["reason"],
        }

    return None
