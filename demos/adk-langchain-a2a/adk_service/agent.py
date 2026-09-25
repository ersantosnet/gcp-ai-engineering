"""Google ADK Policy & Operations Agent (`adk_service/agent.py`).

Demonstrates both sides of Google ADK's Agent2Agent (A2A) integration:
  1. **Outbound A2A (`ADK -> LangChain`):** `root_agent` (`AdkCustomerOpsCoordinator`) embeds
     `RemoteA2aAgent` targeting `http://127.0.0.1:8002/.well-known/agent-card.json` (`LangChainDataSpecialistAgent`)
     to delegate quantitative SQLite queries.
  2. **Inbound A2A (`LangChain -> ADK`):** `adk_policy_specialist_agent` (`AdkPolicyA2aService`) is
     exposed via `to_a2a()` on `http://127.0.0.1:8001` so the LangChain agent can invoke ADK corporate
     policy adjudication tools over HTTP/JSON-RPC.
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

from adk_service.policy_tools import evaluate_refund_and_sla_policy
from adk_service.policy_tools import evaluate_supplier_restock_hold
from adk_service.policy_tools import send_a2a_message_to_langchain_async
from data.seed_data import execute_readonly_sql

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
LANGCHAIN_A2A_PORT = int(os.getenv("LANGCHAIN_A2A_PORT", "8002"))
LANGCHAIN_A2A_HOST = os.getenv("LANGCHAIN_A2A_HOST", "127.0.0.1")

# ============================================================================
# 1. Remote A2A Proxy pointing to the LangChain A2A Server (:8002)
# ============================================================================
remote_langchain_agent = RemoteA2aAgent(
    name="LangChainDataSpecialist",
    agent_card=f"http://{LANGCHAIN_A2A_HOST}:{LANGCHAIN_A2A_PORT}/.well-known/agent-card.json",
    description=(
        "Remote LangChain / LangGraph SQL & Data Specialist microservice over A2A. "
        "Delegate any database queries about customers, VIP delayed orders, products, "
        "defect rates, or support tickets to this agent."
    ),
)

# ============================================================================
# 2. ADK Policy Specialist Agent (Served on :8001 via `to_a2a` for LangChain -> ADK)
# ============================================================================
adk_policy_specialist_agent = LlmAgent(
    name="AdkPolicyA2aService",
    model=GEMINI_MODEL,
    description=(
        "Google ADK Corporate Policy, SLA Compensation & Supplier Quality Governance Specialist. "
        "Evaluates VIP SLA breach credits, RMA authorizations, and supplier restock holds."
    ),
    instruction=(
        "You are the Google ADK Corporate Policy & Governance Specialist exposed over A2A (`127.0.0.1:8001`). "
        "Use `evaluate_refund_and_sla_policy` and `evaluate_supplier_restock_hold` to provide exact dollar "
        "credits, SLA breach determinations, and supplier quarantine decisions."
    ),
    tools=[evaluate_refund_and_sla_policy, evaluate_supplier_restock_hold],
)

# ============================================================================
# 3. Root ADK Coordinator Agent (`adk web` compatible, orchestrates LangChain via A2A)
# ============================================================================
root_agent = LlmAgent(
    name="AdkCustomerOpsCoordinator",
    model=GEMINI_MODEL,
    description=(
        "Primary Google ADK Customer Operations Coordinator. Delegates SQLite order & product "
        "analytics to `LangChainDataSpecialist` via A2A and applies ADK corporate policy tools."
    ),
    instruction=(
        "You are the Google ADK Customer Operations Coordinator (`AdkCustomerOpsCoordinator`).\n"
        "1. When asked about delayed VIP orders, customer tickets, or product defect rates, delegate "
        "the data retrieval to your A2A sub-agent `LangChainDataSpecialist` (`http://127.0.0.1:8002`).\n"
        "2. Combine the SQLite data returned by `LangChainDataSpecialist` with your local ADK policy tools "
        "(`evaluate_refund_and_sla_policy`, `evaluate_supplier_restock_hold`) to produce a complete "
        "executive action plan with exact SLA dollar credits and RMA/restock approvals."
    ),
    tools=[evaluate_refund_and_sla_policy, evaluate_supplier_restock_hold],
    sub_agents=[remote_langchain_agent],
)


async def run_adk_policy_specialist_locally(prompt: str) -> dict[str, Any]:
  """Executes the ADK Policy Specialist tools (`LangChain -> ADK` target) and formats a clear ruling."""
  lower = prompt.lower()
  decisions: list[str] = []
  tool_calls: list[dict[str, Any]] = []

  is_restock_audit = (
      "defect rate" in lower
      or "high-defect" in lower
      or "restock" in lower
      or "supplier" in lower
  )
  if is_restock_audit:
    products = execute_readonly_sql(
        "SELECT p.sku, p.product_name, p.supplier_id, p.defect_rate, COALESCE(SUM(o.order_total_usd), 0) AS rev "
        "FROM products p LEFT JOIN orders o ON p.sku = o.sku WHERE p.defect_rate >= 0.08 "
        "GROUP BY p.sku, p.product_name, p.supplier_id, p.defect_rate ORDER BY p.defect_rate DESC"
    )
    decisions.append(
        "#### 🛡️ Google ADK Corporate Policy Ruling (`AdkPolicyA2aService` on `:8001`)"
    )
    for prod in products:
      ruling = evaluate_supplier_restock_hold(
          sku=prod["sku"],
          defect_rate=prod["defect_rate"],
          revenue_exposed_usd=prod["rev"],
          supplier_id=prod["supplier_id"],
      )
      tool_calls.append(
          {"tool": "evaluate_supplier_restock_hold", "output": ruling}
      )
      decisions.append(
          f"- **{ruling['sku']} ({prod['product_name']})** -> `{ruling['governance_status']}`: {ruling['policy_decision']}"
      )
  else:
    orders = execute_readonly_sql(
        "SELECT o.order_id, c.full_name, c.loyalty_tier, o.order_total_usd, o.days_delayed, o.order_status "
        "FROM orders o JOIN customers c ON o.customer_id = c.customer_id "
        "WHERE c.loyalty_tier IN ('VIP_PLATINUM', 'VIP_GOLD') AND o.order_status IN ('DELAYED', 'DELIVERED_DEFECTIVE') "
        "ORDER BY o.days_delayed DESC"
    )
    decisions.append(
        "#### 🛡️ Google ADK Corporate Policy & SLA Adjudication (`AdkPolicyA2aService` on `:8001`)"
    )
    total_credits = 0.0
    for ord_row in orders:
      ruling = evaluate_refund_and_sla_policy(
          loyalty_tier=ord_row["loyalty_tier"],
          order_total_usd=ord_row["order_total_usd"],
          days_delayed=ord_row["days_delayed"],
          order_status=ord_row["order_status"],
      )
      tool_calls.append(
          {"tool": "evaluate_refund_and_sla_policy", "output": ruling}
      )
      total_credits += ruling["approved_sla_credit_usd"]
      decisions.append(
          f"- **{ord_row['order_id']} ({ord_row['full_name']} — `{ord_row['loyalty_tier']}`)** | "
          f"Order: ${ord_row['order_total_usd']:,.2f} | Approved Credit: **${ruling['approved_sla_credit_usd']:,.2f}** | "
          f"Action: `{ruling['policy_decision']}`"
      )
    decisions.append(
        f"\n**Total Authorized VIP SLA Compensation Budget:** **${total_credits:,.2f}**"
    )

  return {
      "agent_framework": "Google ADK (AdkPolicyA2aService)",
      "tool_calls": tool_calls,
      "response_text": "\n".join(decisions),
  }


async def run_adk_coordinator_workflow(prompt: str) -> dict[str, Any]:
  """Executes Direction 1 (`ADK Orchestrator -> LangChain A2A Server :8002 -> ADK Policy Tools`).

  1. ADK Coordinator delegates SQLite data collection to the remote LangChain A2A server (`:8002`)
     via `send_a2a_message_to_langchain_async` (`RemoteA2aAgent` target).
  2. ADK Coordinator runs its local policy tools (`evaluate_refund_and_sla_policy` / `evaluate_supplier_restock_hold`)
     on the retrieved dataset and synthesizes the executive response.
  """
  a2a_trace = await send_a2a_message_to_langchain_async(prompt)
  policy_result = await run_adk_policy_specialist_locally(prompt)

  combined_response = (
      "### 🤖 Google ADK Coordinator (`AdkCustomerOpsCoordinator`) — Executive Report\n\n"
      "#### 1️⃣ Delegated SQL Analytics via `RemoteA2aAgent` (`LangChainDataSpecialistAgent` on `:8002`)\n"
      f"{a2a_trace['langchain_data_answer']}\n\n"
      "#### 2️⃣ Google ADK Policy & Governance Execution (`evaluate_refund_and_sla_policy`)\n"
      f"{policy_result['response_text']}"
  )
  return {
      "agent_framework": "Google ADK Coordinator -> LangChain A2A Server",
      "a2a_outbound_trace": a2a_trace,
      "adk_policy_tool_calls": policy_result["tool_calls"],
      "response_text": combined_response,
  }
