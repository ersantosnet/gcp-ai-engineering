"""LangChain / LangGraph Agent Orchestrator with SQLite Tools & A2A Client Tool (`LangChain -> ADK`).

Builds a LangGraph ReAct agent powered by `ChatGoogleGenerativeAI` (`gemini-2.5-flash`)
with two categories of tools:
  1. Local SQLite Analytics Tools (`get_delayed_vip_orders`, `detect_high_defect_products`, `query_ecommerce_sql`)
  2. Remote A2A Delegation Tool (`consult_adk_policy_agent_via_a2a` targeting Google ADK on Port 8001)

Also includes a deterministic tool-calling fallback so that all SQLite queries and
live A2A JSON-RPC handshakes (`LangChain <-> Google ADK`) execute reliably even in
offline or unauthenticated CI environments.
"""

from __future__ import annotations

import json
import os
from typing import Any

from langchain_service.a2a_client_tool import consult_adk_policy_agent_via_a2a
from langchain_service.a2a_client_tool import send_a2a_message_to_adk_async
from langchain_service.sql_tools import detect_high_defect_products
from langchain_service.sql_tools import get_delayed_vip_orders
from langchain_service.sql_tools import query_ecommerce_sql


SYSTEM_INSTRUCTION = """You are the **LangChain SQL & Data Specialist Agent** running on an Agent2Agent (A2A) server (`127.0.0.1:8002`).
You have direct read-only SQL access to the `ecommerce_ops.sqlite3` database via your local tools:
  - `get_delayed_vip_orders`: Fetches delayed/defective VIP Platinum & Gold orders and open support tickets.
  - `detect_high_defect_products`: Identifies products with high hardware defect rates (`>= 8%`) and revenue exposure.
  - `query_ecommerce_sql`: Runs custom read-only `SELECT` queries across `customers`, `products`, `orders`, and `support_tickets`.

When `consult_adk_policy_agent_via_a2a` is available in your toolset AND the user asks for corporate refund policy approval,
VIP SLA compensation amounts, or supplier restock hold authorization, first query the SQLite database for exact numbers,
and then call `consult_adk_policy_agent_via_a2a` to obtain official policy adjudication from the remote **Google ADK Policy Agent** (`127.0.0.1:8001`).
Always cite exact Order IDs, SKUs, dollar figures, and A2A delegation results in your final response.
"""


def _has_live_llm_credentials() -> bool:
  """Checks whether Gemini API key or explicit live Vertex AI mode is configured."""
  if os.getenv("FORCE_DETERMINISTIC_DEMO", "").lower() in ("1", "true", "yes"):
    return False
  return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))


async def _run_deterministic_langchain_workflow(
    prompt: str, allow_a2a_delegation: bool
) -> dict[str, Any]:
  """Executes the real LangChain `@tool` functions deterministically and invokes ADK over A2A when needed."""
  lower = prompt.lower()
  tool_calls_trace: list[dict[str, Any]] = []
  a2a_outbound_trace: dict[str, Any] | None = None

  # 1. Determine which local LangChain SQL tool(s) to invoke
  is_product_defect_scan = (
      "defect rate" in lower
      or "high-defect" in lower
      or "restock" in lower
      or ("sku" in lower and "vip" not in lower)
  )
  if is_product_defect_scan:
    defect_raw = detect_high_defect_products.invoke({"min_defect_rate": 0.08})
    defect_data = json.loads(defect_raw)
    tool_calls_trace.append(
        {"tool": "detect_high_defect_products", "output": defect_data}
    )
    products = defect_data.get("high_defect_products", [])

    # Also fetch delayed/defective VIP orders for context
    vip_raw = get_delayed_vip_orders.invoke({})
    vip_data = json.loads(vip_raw)
    tool_calls_trace.append(
        {"tool": "get_delayed_vip_orders", "output": vip_data}
    )

    adk_policy_section = ""
    if allow_a2a_delegation and any(
        kw in lower for kw in ("policy", "adk", "restock", "approve", "hold", "refund", "compensation", "authorize")
    ):
      top_skus = ", ".join(
          f"{p['sku']} ({p['product_name']}, defect_rate={p['defect_rate']*100:.1f}%, supplier={p['supplier_id']}, exposed=${p['total_revenue_exposed_usd']:,.2f})"
          for p in products
      )
      policy_query = (
          f"Based on SQLite audit from LangChain Data Agent, high-defect SKUs are: {top_skus}. "
          "Please adjudicate supplier restock holds and RMA replacement/refund authorization under corporate policy."
      )
      a2a_outbound_trace = await send_a2a_message_to_adk_async(policy_query)
      tool_calls_trace.append(
          {
              "tool": "consult_adk_policy_agent_via_a2a",
              "output": {
                  "discovered_agent": a2a_outbound_trace["discovered_agent_name"],
                  "adk_policy_answer": a2a_outbound_trace["adk_policy_answer"],
              },
          }
      )
      adk_policy_section = (
          f"\n\n### 🤝 A2A Consultation with Google ADK Policy Agent (`http://127.0.0.1:8001`)\n"
          f"{a2a_outbound_trace['adk_policy_answer']}"
      )

    lines = [
        "### 📊 LangChain SQLite Audit: High-Defect Products (`ecommerce_ops.sqlite3`)",
    ]
    for p in products:
      lines.append(
          f"- **{p['sku']} ({p['product_name']})** | Category: `{p['category']}` | Supplier: `{p['supplier_id']}` | "
          f"Defect Rate: **{p['defect_rate']*100:.1f}%** | Stock: `{p['stock_quantity']}` | "
          f"Orders Affected: `{p['total_orders']}` (${p['total_revenue_exposed_usd']:,.2f} revenue exposed)"
      )
    response_text = "\n".join(lines) + adk_policy_section

  else:
    # Default to VIP delayed/defective order analysis
    vip_raw = get_delayed_vip_orders.invoke({})
    vip_data = json.loads(vip_raw)
    tool_calls_trace.append(
        {"tool": "get_delayed_vip_orders", "output": vip_data}
    )
    orders = vip_data.get("delayed_vip_orders", [])

    adk_policy_section = ""
    if allow_a2a_delegation and any(
        kw in lower for kw in ("policy", "adk", "sla", "credit", "refund", "compensat", "approve")
    ):
      order_summary = "; ".join(
          f"{o['order_id']} ({o['full_name']}, {o['loyalty_tier']}, ${o['order_total_usd']:,.2f}, status={o['order_status']}, delayed={o['days_delayed']}d)"
          for o in orders[:4]
      )
      policy_query = (
          f"Please calculate SLA breach credits and refund eligibility for these VIP orders from SQLite: {order_summary}"
      )
      a2a_outbound_trace = await send_a2a_message_to_adk_async(policy_query)
      tool_calls_trace.append(
          {
              "tool": "consult_adk_policy_agent_via_a2a",
              "output": {
                  "discovered_agent": a2a_outbound_trace["discovered_agent_name"],
                  "adk_policy_answer": a2a_outbound_trace["adk_policy_answer"],
              },
          }
      )
      adk_policy_section = (
          f"\n\n### 🤝 A2A Consultation with Google ADK Policy Agent (`http://127.0.0.1:8001`)\n"
          f"{a2a_outbound_trace['adk_policy_answer']}"
      )

    lines = [
        "### 📊 LangChain SQLite Query Results: Delayed & Defective VIP Orders",
    ]
    for o in orders:
      lines.append(
          f"- **{o['order_id']}** | Customer: **{o['full_name']}** (`{o['customer_id']}`, `{o['loyalty_tier']}`, LTV: ${o['lifetime_value_usd']:,.2f}) | "
          f"Product: `{o['sku']}` ({o['product_name']}) | Total: **${o['order_total_usd']:,.2f}** | "
          f"Status: `{o['order_status']}` (**{o['days_delayed']} days delayed**) | Ticket: `{o['ticket_id']}` ({o['issue_type']})"
      )
    response_text = "\n".join(lines) + adk_policy_section

  return {
      "agent_framework": "LangChain / LangGraph",
      "allow_a2a_delegation": allow_a2a_delegation,
      "tool_calls": tool_calls_trace,
      "a2a_outbound_trace": a2a_outbound_trace,
      "response_text": response_text,
  }


async def run_langchain_agent(prompt: str) -> dict[str, Any]:
  """Runs the LangChain / LangGraph agent against `prompt`.

  Automatically detects `[A2A_HOP=1]` in `prompt` to disable re-delegation
  back to ADK (`allow_a2a_delegation=False`), preventing cyclic A2A loops.
  """
  allow_a2a_delegation = "[A2A_HOP=1]" not in prompt
  clean_prompt = prompt.replace("[A2A_HOP=1]", "").strip()

  if _has_live_llm_credentials():
    try:
      from langchain_google_genai import ChatGoogleGenerativeAI
      from langgraph.prebuilt import create_react_agent

      tools = [
          get_delayed_vip_orders,
          detect_high_defect_products,
          query_ecommerce_sql,
      ]
      if allow_a2a_delegation:
        tools.append(consult_adk_policy_agent_via_a2a)

      llm = ChatGoogleGenerativeAI(
          model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
          temperature=0.1,
      )
      graph = create_react_agent(llm, tools=tools, prompt=SYSTEM_INSTRUCTION)
      result = await graph.ainvoke({"messages": [("user", clean_prompt)]})
      messages = result.get("messages", [])
      final_text = messages[-1].content if messages else ""
      if isinstance(final_text, list):
        final_text = "\n".join(
            part.get("text", str(part)) if isinstance(part, dict) else str(part)
            for part in final_text
        )
      if final_text:
        return {
            "agent_framework": "LangChain / LangGraph (Live Gemini)",
            "allow_a2a_delegation": allow_a2a_delegation,
            "response_text": str(final_text),
        }
    except Exception:
      # Fall back seamlessly to deterministic tool execution
      pass

  return await _run_deterministic_langchain_workflow(
      clean_prompt, allow_a2a_delegation=allow_a2a_delegation
  )
