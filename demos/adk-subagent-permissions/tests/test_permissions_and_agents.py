"""Automated Unit & Security Policy Tests for `demos/adk-subagent-permissions`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

from subagent_permissions_agent.agent import (
    admin_subagent,
    analyst_subagent,
    root_agent,
)
from subagent_permissions_agent.permissions import (
    AGENT_PERMISSION_MATRIX,
    enforce_subagent_permissions_callback,
    get_credentials_for_agent,
    verify_permission,
)
from subagent_permissions_agent.tools import (
    attempt_unauthorized_write_as_analyst,
    inspect_active_identity,
    read_customer_records,
    write_customer_tier_update,
)


@dataclass
class MockTool:
    name: str


@dataclass
class MockToolContext:
    agent_name: str
    state: Dict[str, Any] = field(default_factory=dict)


def test_agent_hierarchy_and_zero_root_data_access() -> None:
    """Verify Root Agent has two sub-agents and holds 0 direct data permissions."""
    assert root_agent.name == "root_router_agent"
    subagent_names = [sa.name for sa in root_agent.sub_agents]
    assert subagent_names == ["analyst_subagent", "admin_subagent"]

    # Root agent must NOT have READ or WRITE permissions
    assert not verify_permission("root_router_agent", "READ")["allowed"]
    assert not verify_permission("root_router_agent", "WRITE")["allowed"]


def test_distinct_service_accounts_per_agent() -> None:
    """Verify each agent resolves to a distinct Google Cloud Service Account & SPIFFE ID."""
    root_creds = get_credentials_for_agent("root_router_agent")
    analyst_creds = get_credentials_for_agent("analyst_subagent")
    admin_creds = get_credentials_for_agent("admin_subagent")

    assert "sa-root-router@" in root_creds.service_account
    assert "sa-analyst-readonly@" in analyst_creds.service_account
    assert "sa-admin-readwrite@" in admin_creds.service_account

    assert (
        len(
            {
                root_creds.service_account,
                analyst_creds.service_account,
                admin_creds.service_account,
            }
        )
        == 3
    )


def test_analyst_subagent_read_allowed_and_write_blocked() -> None:
    """Verify analyst_subagent succeeds on READ and fails with 403 on WRITE."""
    analyst_ctx = MockToolContext(agent_name="analyst_subagent")

    # 1. Read should succeed as sa-analyst-readonly
    read_res = read_customer_records("CUST-1001", tool_context=analyst_ctx)
    assert read_res["status"] == "SUCCESS_200_READ_AUTHORIZED"
    assert "sa-analyst-readonly@" in read_res["authenticated_service_account"]
    assert read_res["row_count"] == 1

    # 2. Unauthorized write via analyst tool should fail with 403
    write_attempt = attempt_unauthorized_write_as_analyst(
        "CUST-1001", "PLATINUM", tool_context=analyst_ctx
    )
    assert write_attempt["http_status"] == 403
    assert write_attempt["status"] == "ERROR_403_IAM_PERMISSION_DENIED"

    # 3. ADK before_tool_callback must block analyst_subagent from calling write_customer_tier_update
    callback_block = enforce_subagent_permissions_callback(
        MockTool(name="write_customer_tier_update"),
        {"customer_id": "CUST-1001", "new_tier": "PLATINUM"},
        analyst_ctx,
    )
    assert callback_block is not None
    assert callback_block["http_status"] == 403
    assert callback_block["executing_agent"] == "analyst_subagent"


def test_admin_subagent_write_authorized_with_justification() -> None:
    """Verify admin_subagent succeeds on WRITE with justification as sa-admin-readwrite."""
    admin_ctx = MockToolContext(agent_name="admin_subagent")

    # Callback allows admin_subagent
    callback_res = enforce_subagent_permissions_callback(
        MockTool(name="write_customer_tier_update"),
        {
            "customer_id": "CUST-1001",
            "new_tier": "PLATINUM",
            "business_justification": "Approved enterprise renewal upgrade Q4",
        },
        admin_ctx,
    )
    assert callback_res is None

    # Execute write tool
    write_res = write_customer_tier_update(
        customer_id="CUST-1001",
        new_tier="PLATINUM",
        business_justification="Approved enterprise renewal upgrade Q4",
        tool_context=admin_ctx,
    )
    assert write_res["status"] == "SUCCESS_200_WRITE_COMMITTED"
    assert "sa-admin-readwrite@" in write_res["authenticated_service_account"]
    assert write_res["new_tier"] == "PLATINUM"

    # Identity inspection confirms active identity
    id_info = inspect_active_identity(tool_context=admin_ctx)
    assert id_info["executing_agent"] == "admin_subagent"
    assert "roles/bigquery.dataEditor" in id_info["active_gcp_iam_roles"]
    assert len(AGENT_PERMISSION_MATRIX) == 3
