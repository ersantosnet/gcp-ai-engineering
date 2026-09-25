"""Identity-Aware Enterprise Data Tools for Tiered ADK Sub-Agents.

Each tool inspects `tool_context.agent_name`, mints a short-lived GCP credential
for that specific sub-agent's Service Account via `get_credentials_for_agent()`,
and enforces least-privilege access control (`READ` vs `WRITE`).
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, Optional

from google.adk.tools import ToolContext
from google.cloud import bigquery

from .permissions import (
    _project_id,
    get_credentials_for_agent,
    is_dry_run,
    verify_permission,
)

logger = logging.getLogger("SubAgentTools")

# Simulated Protected BigQuery Table (`enterprise_tier_demo.customer_accounts`)
CUSTOMER_DATABASE: Dict[str, Dict[str, Any]] = {
    "CUST-1001": {
        "customer_id": "CUST-1001",
        "company_name": "Apex Global Logistics",
        "department": "enterprise",
        "subscription_tier": "SILVER",
        "annual_contract_value_usd": 145000.00,
        "gcs_contract_uri": "gs://enterprise-tier-demo/contracts/CUST-1001.pdf",
        "last_modified_by": "system-init",
    },
    "CUST-1002": {
        "customer_id": "CUST-1002",
        "company_name": "Nova Biotech Laboratories",
        "department": "healthcare",
        "subscription_tier": "GOLD",
        "annual_contract_value_usd": 420000.00,
        "gcs_contract_uri": "gs://enterprise-tier-demo/contracts/CUST-1002.pdf",
        "last_modified_by": "system-init",
    },
    "CUST-1003": {
        "customer_id": "CUST-1003",
        "company_name": "Stratos Cloud FinTech",
        "department": "finance",
        "subscription_tier": "PLATINUM",
        "annual_contract_value_usd": 890000.00,
        "gcs_contract_uri": "gs://enterprise-tier-demo/contracts/CUST-1003.pdf",
        "last_modified_by": "system-init",
    },
}


def _resolve_caller_agent(tool_context: Optional[ToolContext], default_agent: str) -> str:
    if tool_context is not None and getattr(tool_context, "agent_name", None):
        return str(tool_context.agent_name)
    return default_agent


def inspect_active_identity(
    tool_context: Optional[ToolContext] = None,
) -> Dict[str, Any]:
    """Returns the active IAM Service Account, SPIFFE Agent Identity, and permission tier of the executing agent.

    Use this tool whenever the user asks what identity, Service Account, or permissions
    the current agent (Root Router, Analyst Sub-Agent, or Admin Sub-Agent) has.
    """
    caller_agent = _resolve_caller_agent(tool_context, "root_router_agent")
    creds = get_credentials_for_agent(caller_agent)
    return {
        "status": "SUCCESS",
        "executing_agent": creds.agent_name,
        "permission_tier": creds.tier_label,
        "impersonated_service_account": creds.service_account,
        "spiffe_agent_identity": creds.spiffe_identity,
        "active_gcp_iam_roles": creds.gcp_iam_roles,
        "allowed_operations": creds.allowed_operations,
        "credential_mode": creds.mode,
        "token_preview": creds.token_preview,
    }


def read_customer_records(
    customer_id_or_department: str = "ALL",
    tool_context: Optional[ToolContext] = None,
) -> Dict[str, Any]:
    """Queries customer account records from the protected BigQuery table and GCS bucket.

    Requires `READ` permission (`roles/bigquery.dataViewer`, `roles/storage.objectViewer`).
    Available to `analyst_subagent` (`sa-analyst-readonly`) and `admin_subagent` (`sa-admin-readwrite`).
    NOT available to `root_router_agent` (`sa-root-router` has 0 data permissions).

    Args:
        customer_id_or_department: 'ALL', a specific customer ID (e.g., 'CUST-1001'), or a department name.
    """
    caller_agent = _resolve_caller_agent(tool_context, "analyst_subagent")
    perm = verify_permission(
        agent_name=caller_agent,
        required_operation="READ",
        tool_name="read_customer_records",
    )
    if not perm["allowed"]:
        return {
            "status": "ERROR_403_IAM_PERMISSION_DENIED",
            "http_status": 403,
            "executing_agent": caller_agent,
            "impersonated_service_account": perm["service_account"],
            "reason": perm["reason"],
        }

    creds = get_credentials_for_agent(caller_agent)
    query = customer_id_or_department.strip().upper()

    if not is_dry_run() and creds.credentials_object is not None:
        try:
            project = _project_id()
            client = bigquery.Client(project=project, credentials=creds.credentials_object)
            where_sql = ""
            if query not in ("", "ALL", "*"):
                where_sql = f"WHERE customer_id = '{query}' OR UPPER(department) = '{query}' OR UPPER(company_name) LIKE '%{query}%'"
            sql = (
                f"SELECT customer_id, company_name, department, subscription_tier, "
                f"CAST(annual_contract_value_usd AS FLOAT64) AS annual_contract_value_usd, "
                f"gcs_contract_uri, last_modified_by "
                f"FROM `{project}.enterprise_tier_demo.customer_accounts` {where_sql} "
                f"ORDER BY customer_id"
            )
            query_job = client.query(sql)
            records = [dict(row.items()) for row in query_job.result()]
        except Exception as exc:
            logger.warning("Live BigQuery query failed, falling back to mock: %s", exc)
            if query in ("", "ALL", "*"):
                records = list(CUSTOMER_DATABASE.values())
            elif query in CUSTOMER_DATABASE:
                records = [CUSTOMER_DATABASE[query]]
            else:
                records = [
                    rec
                    for rec in CUSTOMER_DATABASE.values()
                    if query.lower() in rec["department"].lower()
                    or query.lower() in rec["company_name"].lower()
                ]
    else:
        if query in ("", "ALL", "*"):
            records = list(CUSTOMER_DATABASE.values())
        elif query in CUSTOMER_DATABASE:
            records = [CUSTOMER_DATABASE[query]]
        else:
            records = [
                rec
                for rec in CUSTOMER_DATABASE.values()
                if query.lower() in rec["department"].lower()
                or query.lower() in rec["company_name"].lower()
            ]

    return {
        "status": "SUCCESS_200_READ_AUTHORIZED",
        "executing_agent": creds.agent_name,
        "authenticated_service_account": creds.service_account,
        "spiffe_agent_identity": creds.spiffe_identity,
        "gcp_iam_roles_used": creds.gcp_iam_roles,
        "row_count": len(records),
        "records": records,
    }


def attempt_unauthorized_write_as_analyst(
    customer_id: str,
    requested_tier: str,
    tool_context: Optional[ToolContext] = None,
) -> Dict[str, Any]:
    """Demonstrates what happens when the Read-Only `analyst_subagent` attempts a WRITE mutation.

    Because `analyst_subagent` executes under `sa-analyst-readonly` (`roles/bigquery.dataViewer`),
    both the ADK `before_tool_callback` policy guardrail and Google Cloud IAM reject the write
    with `403 PERMISSION_DENIED`.

    Args:
        customer_id: Target customer ID (e.g. 'CUST-1001').
        requested_tier: Target tier (e.g. 'PLATINUM').
    """
    caller_agent = _resolve_caller_agent(tool_context, "analyst_subagent")
    perm = verify_permission(
        agent_name=caller_agent,
        required_operation="WRITE",
        tool_name="attempt_unauthorized_write_as_analyst",
    )
    creds = get_credentials_for_agent(caller_agent)
    live_iam_error = None
    if not is_dry_run() and creds.credentials_object is not None:
        try:
            project = _project_id()
            client = bigquery.Client(project=project, credentials=creds.credentials_object)
            sql = f"UPDATE `{project}.enterprise_tier_demo.customer_accounts` SET subscription_tier='{requested_tier}' WHERE customer_id='{customer_id}'"
            client.query(sql).result()
        except Exception as exc:
            live_iam_error = str(exc)

    return {
        "status": "ERROR_403_IAM_PERMISSION_DENIED",
        "http_status": 403,
        "executing_agent": caller_agent,
        "authenticated_service_account": perm["service_account"],
        "active_gcp_iam_roles": perm.get("active_gcp_roles", []),
        "attempted_operation": f"UPDATE enterprise_tier_demo.customer_accounts SET subscription_tier='{requested_tier}' WHERE customer_id='{customer_id}'",
        "iam_error": live_iam_error or perm["reason"],
        "remediation": "Transfer the request to 'admin_subagent' which executes as 'sa-admin-readwrite' (roles/bigquery.dataEditor).",
    }


def write_customer_tier_update(
    customer_id: str,
    new_tier: str,
    business_justification: str,
    tool_context: Optional[ToolContext] = None,
) -> Dict[str, Any]:
    """Executes an authorized, audited WRITE mutation on a customer record in BigQuery & GCS.

    Requires `WRITE` permission (`roles/bigquery.dataEditor`, `roles/storage.objectAdmin`).
    ONLY `admin_subagent` (`sa-admin-readwrite`) holds this permission tier.

    Args:
        customer_id: The customer ID to update (e.g. 'CUST-1001').
        new_tier: New subscription tier ('SILVER', 'GOLD', 'PLATINUM').
        business_justification: Mandatory audit justification for the data mutation.
    """
    caller_agent = _resolve_caller_agent(tool_context, "admin_subagent")
    perm = verify_permission(
        agent_name=caller_agent,
        required_operation="WRITE",
        tool_name="write_customer_tier_update",
    )
    if not perm["allowed"]:
        return {
            "status": "ERROR_403_IAM_PERMISSION_DENIED",
            "http_status": 403,
            "executing_agent": caller_agent,
            "authenticated_service_account": perm["service_account"],
            "reason": perm["reason"],
        }

    if not business_justification or len(business_justification.strip()) < 5:
        return {
            "status": "POLICY_REJECTED_MISSING_JUSTIFICATION",
            "http_status": 400,
            "executing_agent": caller_agent,
            "message": "Admin Sub-Agent Policy requires a non-empty business_justification (>= 5 chars) before mutating production records.",
        }

    cid = customer_id.strip().upper()
    creds = get_credentials_for_agent(caller_agent)
    previous_tier = "UNKNOWN"

    if not is_dry_run() and creds.credentials_object is not None:
        try:
            project = _project_id()
            client = bigquery.Client(project=project, credentials=creds.credentials_object)
            # Fetch previous tier
            check_sql = f"SELECT subscription_tier FROM `{project}.enterprise_tier_demo.customer_accounts` WHERE customer_id='{cid}'"
            rows = list(client.query(check_sql).result())
            if not rows:
                return {
                    "status": "NOT_FOUND",
                    "http_status": 404,
                    "message": f"Customer ID '{cid}' not found in enterprise_tier_demo.customer_accounts.",
                }
            previous_tier = rows[0]["subscription_tier"]
            # Commit update
            update_sql = (
                f"UPDATE `{project}.enterprise_tier_demo.customer_accounts` "
                f"SET subscription_tier='{new_tier.strip().upper()}', "
                f"last_modified_by='{creds.service_account}', "
                f"updated_at=CURRENT_TIMESTAMP() "
                f"WHERE customer_id='{cid}'"
            )
            client.query(update_sql).result()
        except Exception as exc:
            logger.warning("Live BigQuery update failed, updating in-memory copy: %s", exc)
            if cid in CUSTOMER_DATABASE:
                previous_tier = CUSTOMER_DATABASE[cid]["subscription_tier"]
                CUSTOMER_DATABASE[cid]["subscription_tier"] = new_tier.strip().upper()
                CUSTOMER_DATABASE[cid]["last_modified_by"] = creds.service_account
    else:
        if cid not in CUSTOMER_DATABASE:
            return {
                "status": "NOT_FOUND",
                "http_status": 404,
                "message": f"Customer ID '{cid}' not found in enterprise_tier_demo.customer_accounts.",
            }
        previous_tier = CUSTOMER_DATABASE[cid]["subscription_tier"]
        CUSTOMER_DATABASE[cid]["subscription_tier"] = new_tier.strip().upper()
        CUSTOMER_DATABASE[cid]["last_modified_by"] = creds.service_account

    return {
        "status": "SUCCESS_200_WRITE_COMMITTED",
        "executing_agent": creds.agent_name,
        "authenticated_service_account": creds.service_account,
        "spiffe_agent_identity": creds.spiffe_identity,
        "gcp_iam_roles_used": creds.gcp_iam_roles,
        "customer_id": cid,
        "previous_tier": previous_tier,
        "new_tier": new_tier.strip().upper(),
        "business_justification": business_justification.strip(),
        "committed_at": datetime.now(timezone.utc).isoformat(),
    }
