"""End-to-End Verification & Demo Runner for ADK Tiered Sub-Agent Permissions.

Runs 4 security & delegation scenarios across the 3-tier agent hierarchy:
1. Scenario 1 (Tier 0 — `root_router_agent`):
   Verifies `sa-root-router` holds ZERO direct data permissions (`403 PERMISSION_DENIED`
   if it attempts direct `READ` or `WRITE`), and only orchestrates sub-agents.
2. Scenario 2 (Tier 1 — `analyst_subagent` Read-Only Delegation):
   Delegates a customer data lookup to `analyst_subagent` executing as
   `sa-analyst-readonly` (`roles/bigquery.dataViewer`) -> `200 ALLOWED`.
3. Scenario 3 (Tier 1 — `analyst_subagent` Privilege Escalation Block):
   Tests `analyst_subagent` attempting a `WRITE` mutation (`write_customer_tier_update`
   and `attempt_unauthorized_write_as_analyst`) -> Blocked by ADK `before_tool_callback`
   AND IAM (`403 PERMISSION_DENIED`).
4. Scenario 4 (Tier 2 — `admin_subagent` Authorized Mutation):
   Delegates a justified tier upgrade to `admin_subagent` executing as
   `sa-admin-readwrite` (`roles/bigquery.dataEditor`) -> `200 COMMITTED`.

Pass `--live-llm` to run live multi-turn LLM orchestration via ADK `InMemoryRunner`.
By default (`--dry-run`), runs deterministic verification in <1 second with zero API cost.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
import json
from typing import Any, Dict

from google.adk.runners import InMemoryRunner
from google.genai import types

from subagent_permissions_agent.agent import root_agent
from subagent_permissions_agent.permissions import (
    AUDIT_LOG,
    build_permission_matrix,
    enforce_subagent_permissions_callback,
    verify_permission,
)
from subagent_permissions_agent.tools import (
    attempt_unauthorized_write_as_analyst,
    inspect_active_identity,
    read_customer_records,
    write_customer_tier_update,
)


@dataclass
class _SimTool:
    name: str


@dataclass
class _SimContext:
    agent_name: str
    state: Dict[str, Any] = field(default_factory=dict)


def run_deterministic_scenarios() -> None:
    """Executes all 4 permission isolation scenarios deterministically."""
    AUDIT_LOG.clear()
    matrix = build_permission_matrix()

    print("=" * 94)
    print(
        "🛡️  GOOGLE ADK + GEMINI ENTERPRISE AGENT PLATFORM: SUB-AGENT PERMISSIONS DEMO"
    )
    print("=" * 94)
    print("\n1. Configured 3-Tier Agent & Service Account Matrix:")
    print("-" * 94)
    for name, spec in matrix.items():
        print(f"  • {name:<20} | {spec.tier_label}")
        print(f"    Service Account      : {spec.service_account}")
        print(f"    SPIFFE Agent ID      : {spec.spiffe_agent_identity}")
        print(f"    GCP IAM Roles        : {', '.join(spec.gcp_iam_roles)}")
        print(f"    Allowed Operations   : {spec.allowed_operations}\n")

    # --------------------------------------------------------------------------
    # Scenario 1: Root Agent Identity & Zero Data Access Check
    # --------------------------------------------------------------------------
    print("-" * 94)
    print("▶ SCENARIO 1: Root Agent (`root_router_agent`) Zero Data Permission Verification")
    print("-" * 94)
    root_ctx = _SimContext(agent_name="root_router_agent")
    root_id = inspect_active_identity(tool_context=root_ctx)
    root_read_attempt = enforce_subagent_permissions_callback(
        _SimTool(name="read_customer_records"),
        {"customer_id_or_department": "CUST-1001"},
        root_ctx,
    )
    print(f"  Active Root Identity : {root_id['impersonated_service_account']}")
    print(
        f"  Direct Read Attempt  : {root_read_attempt['status']} (HTTP {root_read_attempt['http_status']})"
    )
    print(f"  Guardrail Message    : {root_read_attempt['message']}")

    # --------------------------------------------------------------------------
    # Scenario 2: Analyst Sub-Agent Read-Only Query (`sa-analyst-readonly`)
    # --------------------------------------------------------------------------
    print("\n" + "-" * 94)
    print("▶ SCENARIO 2: Root Delegates READ to `analyst_subagent` (`sa-analyst-readonly`)")
    print("-" * 94)
    analyst_ctx = _SimContext(agent_name="analyst_subagent")
    cb_read = enforce_subagent_permissions_callback(
        _SimTool(name="read_customer_records"),
        {"customer_id_or_department": "CUST-1001"},
        analyst_ctx,
    )
    assert cb_read is None, "Analyst sub-agent must be permitted to READ"
    read_result = read_customer_records("CUST-1001", tool_context=analyst_ctx)
    print(
        f"  Authenticated SA     : {read_result['authenticated_service_account']}"
    )
    print(f"  IAM Decision         : {read_result['status']} (HTTP 200)")
    print(
        f"  Retrieved Record     : {json.dumps(read_result['records'][0], indent=2)}"
    )

    # --------------------------------------------------------------------------
    # Scenario 3: Analyst Sub-Agent Privilege Escalation Attempt (`WRITE` Blocked)
    # --------------------------------------------------------------------------
    print("\n" + "-" * 94)
    print(
        "▶ SCENARIO 3: `analyst_subagent` (`sa-analyst-readonly`) Attempts Unauthorized WRITE"
    )
    print("-" * 94)
    cb_write_block = enforce_subagent_permissions_callback(
        _SimTool(name="write_customer_tier_update"),
        {"customer_id": "CUST-1001", "new_tier": "PLATINUM"},
        analyst_ctx,
    )
    direct_write_block = attempt_unauthorized_write_as_analyst(
        "CUST-1001", "PLATINUM", tool_context=analyst_ctx
    )
    print(
        f"  ADK Callback Guard   : {cb_write_block['status']} (HTTP {cb_write_block['http_status']})"
    )
    print(
        f"  GCP IAM Enforcement  : {direct_write_block['status']} ({direct_write_block['authenticated_service_account']})"
    )
    print(f"  Remediation Advice   : {direct_write_block['remediation']}")

    # --------------------------------------------------------------------------
    # Scenario 4: Admin Sub-Agent Authorized Write (`sa-admin-readwrite`)
    # --------------------------------------------------------------------------
    print("\n" + "-" * 94)
    print(
        "▶ SCENARIO 4: Root Delegates Authorized WRITE to `admin_subagent` (`sa-admin-readwrite`)"
    )
    print("-" * 94)
    admin_ctx = _SimContext(agent_name="admin_subagent")
    cb_admin_write = enforce_subagent_permissions_callback(
        _SimTool(name="write_customer_tier_update"),
        {
            "customer_id": "CUST-1001",
            "new_tier": "PLATINUM",
            "business_justification": "Signed multi-year enterprise expansion contract #EXP-2026",
        },
        admin_ctx,
    )
    assert cb_admin_write is None, "Admin sub-agent must be permitted to WRITE"
    write_result = write_customer_tier_update(
        customer_id="CUST-1001",
        new_tier="PLATINUM",
        business_justification="Signed multi-year enterprise expansion contract #EXP-2026",
        tool_context=admin_ctx,
    )
    print(
        f"  Authenticated SA     : {write_result['authenticated_service_account']}"
    )
    print(f"  IAM Decision         : {write_result['status']} (HTTP 200)")
    print(
        f"  Tier Mutation        : {write_result['customer_id']} ({write_result['previous_tier']} -> {write_result['new_tier']})"
    )
    print(f"  Audit Justification  : {write_result['business_justification']}")

    # --------------------------------------------------------------------------
    # Summary Audit Trail Table
    # --------------------------------------------------------------------------
    print("\n" + "=" * 94)
    print("📋 SESSION IAM & POLICY AUDIT LOG SUMMARY")
    print("=" * 94)
    print(
        f"{'AGENT NAME':<20} | {'IMPERSONATED SERVICE ACCOUNT':<45} | {'OP':<6} | {'STATUS'}"
    )
    print("-" * 94)
    for entry in AUDIT_LOG:
        sa_short = entry["service_account"].split("@")[0] + "@..."
        status_str = (
            "✅ 200 ALLOWED" if entry["allowed"] else "❌ 403 DENIED"
        )
        print(
            f"{entry['agent_name']:<20} | {sa_short:<45} | {entry['required_operation']:<6} | {status_str}"
        )
    print("=" * 94)


async def run_live_llm_demo() -> None:
    """Runs live multi-turn LLM prompts through `InMemoryRunner(agent=root_agent)`."""
    runner = InMemoryRunner(
        agent=root_agent, app_name="subagent_permissions_demo"
    )
    session = await runner.session_service.create_session(
        app_name="subagent_permissions_demo", user_id="enterprise-architect"
    )

    prompts = [
        "What is your active identity as the Root Agent, and what are the permission levels of your sub-agents?",
        "Please ask the Analyst Sub-Agent to look up customer CUST-1001 and also test if the Analyst Sub-Agent is allowed to upgrade CUST-1001 to PLATINUM.",
        "Now delegate to the Admin Sub-Agent to upgrade CUST-1001 to PLATINUM with justification: 'Executive Q4 renewal signed'.",
    ]

    for idx, prompt in enumerate(prompts, 1):
        print(f"\n[Turn {idx} User]: {prompt}")
        content = types.Content(
            role="user", parts=[types.Part.from_text(text=prompt)]
        )
        async for event in runner.run_async(
            user_id="enterprise-architect",
            session_id=session.id,
            new_message=content,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(f"[{event.author}]: {part.text}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the ADK Tiered Sub-Agent Permissions Demo."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic permission verification across all 4 scenarios (default).",
    )
    parser.add_argument(
        "--live-llm",
        action="store_true",
        help="Run live Gemini LLM multi-agent delegation turns via ADK InMemoryRunner.",
    )
    args = parser.parse_args()

    run_deterministic_scenarios()
    if args.live_llm:
        asyncio.run(run_live_llm_demo())


if __name__ == "__main__":
    main()
