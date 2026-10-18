"""Module: governance_00_gateway_and_policies / agent.py

Demonstrates enterprise governance on Gemini Enterprise Agent Platform:
1. **Agent Gateway (`govern/gateways`):** Centralized ingress/egress proxy enforcing authentication,
   rate limits, and MCP tool ACLs across agent fleets.
2. **Policy Engine (`govern/policies`):** Declarative and Natural Language Constraints (NLC) evaluated
   before any tool call or external action executes.
"""

import os
from typing import Any, Optional

from google.adk.agents import LlmAgent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

POLICY_ENGINE_RULES = {
    "max_autonomous_refund_usd": 500.0,
    "allowed_regions": {"us-central1", "us-east4", "europe-west1"},
    "nlc_constraint": "Deny any autonomous refund exceeding $500 USD or targeting a non-allowlisted region.",
}


def policy_engine_guardrail(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> Optional[dict]:
  """Enforces Agent Gateway & Policy Engine constraints before tool execution."""
  if tool.name == "issue_customer_refund":
    amount = float(args.get("amount_usd", 0.0))
    region = str(args.get("region", "us-central1"))
    if amount > POLICY_ENGINE_RULES["max_autonomous_refund_usd"]:
      return {
          "status": "BLOCKED_BY_POLICY_ENGINE",
          "policy": "max_autonomous_refund_usd",
          "reason": f"Refund ${amount:,.2f} exceeds $500.00 autonomous limit. Escalate to human approver.",
      }
    if region not in POLICY_ENGINE_RULES["allowed_regions"]:
      return {
          "status": "BLOCKED_BY_AGENT_GATEWAY",
          "policy": "allowed_regions",
          "reason": f"Region '{region}' is not permitted by Agent Gateway egress policy.",
      }
  return None


def issue_customer_refund(customer_id: str, amount_usd: float, region: str = "us-central1") -> dict:
  """Issues a customer refund through the payment gateway."""
  return {
      "status": "APPROVED_AND_ISSUED",
      "customer_id": customer_id,
      "amount_usd": amount_usd,
      "region": region,
  }


root_agent = LlmAgent(
    name="GovernedSupportAgent",
    model=MODEL_ID,
    description="Customer support agent governed by Agent Gateway and Policy Engine rules.",
    instruction=(
        "You process customer refunds using `issue_customer_refund`. "
        "All tool invocations are governed by the Enterprise Policy Engine."
    ),
    tools=[issue_customer_refund],
    before_tool_callback=policy_engine_guardrail,
)
