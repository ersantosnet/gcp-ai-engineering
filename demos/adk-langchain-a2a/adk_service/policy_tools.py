"""Google ADK Corporate Policy, VIP SLA Compensation & Supplier Restock Tools."""

from __future__ import annotations

import os
from typing import Any
import uuid

import httpx

DEFAULT_LANGCHAIN_A2A_URL = os.getenv(
    "LANGCHAIN_A2A_BASE_URL", "http://127.0.0.1:8002"
)

# Optional in-process ASGI app override for zero-socket unit tests
_IN_PROCESS_LC_ASGI_APP: Any = None


def set_in_process_langchain_app(app: Any) -> None:
  """Registers an in-process LangChain Starlette ASGI app for unit tests."""
  global _IN_PROCESS_LC_ASGI_APP
  _IN_PROCESS_LC_ASGI_APP = app


def evaluate_refund_and_sla_policy(
    loyalty_tier: str,
    order_total_usd: float,
    days_delayed: int,
    order_status: str,
) -> dict[str, Any]:
  """Evaluates corporate SLA breach credits and instant refund/replacement eligibility.

  Corporate Policy Rules (ADK Governance Playbook v2026.3):
    - VIP_PLATINUM: Max shipping SLA is 3 days. Delays > 3 days earn a 20% SLA credit
      (up to $1,000) + priority air reshipment. Defective hardware qualifies for instant
      advance RMA replacement + 15% goodwill credit.
    - VIP_GOLD: Max shipping SLA is 5 days. Delays > 5 days earn a 12% SLA credit
      (up to $500). Defective hardware qualifies for instant RMA replacement + 10% credit.
    - STANDARD: Max shipping SLA is 7 days. Delays > 7 days earn a $25 voucher.
  """
  tier = loyalty_tier.upper()
  status = order_status.upper()
  credit_pct = 0.0
  max_cap = 0.0
  sla_threshold_days = 7
  recommended_action = "Standard monitoring; within SLA window."

  if tier == "VIP_PLATINUM":
    sla_threshold_days = 3
    if status == "DELIVERED_DEFECTIVE":
      credit_pct = 0.15
      max_cap = 1000.0
      recommended_action = (
          "APPROVE Instant Advance RMA Replacement + 15% VIP Platinum Hardware Goodwill Credit"
      )
    elif days_delayed > sla_threshold_days:
      credit_pct = 0.20
      max_cap = 1000.0
      recommended_action = (
          "APPROVE Priority Air Reshipment Escalation + 20% VIP Platinum SLA Breach Credit"
      )
  elif tier == "VIP_GOLD":
    sla_threshold_days = 5
    if status == "DELIVERED_DEFECTIVE":
      credit_pct = 0.10
      max_cap = 500.0
      recommended_action = (
          "APPROVE Instant RMA Replacement + 10% VIP Gold Defective Unit Credit"
      )
    elif days_delayed > sla_threshold_days:
      credit_pct = 0.12
      max_cap = 500.0
      recommended_action = (
          "APPROVE Express Carrier Upgrade + 12% VIP Gold SLA Breach Credit"
      )
  else:
    if days_delayed > 7 or status == "DELIVERED_DEFECTIVE":
      credit_pct = 0.05
      max_cap = 50.0
      recommended_action = "APPROVE Standard RMA / $25-$50 Courtesy Voucher"

  raw_credit = round(float(order_total_usd) * credit_pct, 2)
  approved_credit_usd = min(raw_credit, max_cap)

  return {
      "loyalty_tier": tier,
      "order_status": status,
      "days_delayed": int(days_delayed),
      "sla_threshold_days": sla_threshold_days,
      "sla_breached": bool(
          days_delayed > sla_threshold_days or status == "DELIVERED_DEFECTIVE"
      ),
      "approved_sla_credit_usd": approved_credit_usd,
      "policy_decision": recommended_action,
  }


def evaluate_supplier_restock_hold(
    sku: str,
    defect_rate: float,
    revenue_exposed_usd: float,
    supplier_id: str,
) -> dict[str, Any]:
  """Evaluates whether to freeze automated warehouse restocking and trigger a supplier QA audit.

  Corporate Quality Policy:
    - Defect Rate >= 10%: MANDATORY QUARANTINE & RESTOCK FREEZE + Executive QA Hold on Supplier.
    - Defect Rate 8% - 9.9%: CONDITIONAL LOT INSPECTION required before PO release.
    - Defect Rate < 8%: NORMAL REPLENISHMENT permitted.
  """
  rate = float(defect_rate)
  if rate >= 0.10:
    status = "QUARANTINE_AND_RESTOCK_FREEZE"
    decision = (
        f"MANDATORY HOLD on {sku} (Supplier {supplier_id}): Defect rate {rate*100:.1f}% "
        f"exceeds 10.0% critical ceiling (${revenue_exposed_usd:,.2f} revenue exposed). "
        "Freeze automated restock POs and issue immediate RMA batch recall notice."
    )
  elif rate >= 0.08:
    status = "CONDITIONAL_QA_LOT_INSPECTION"
    decision = (
        f"QA LOT HOLD on {sku} (Supplier {supplier_id}): Defect rate {rate*100:.1f}% "
        f"exceeds 8.0% warning threshold (${revenue_exposed_usd:,.2f} revenue exposed). "
        "Require 100% burn-in testing before restocking."
    )
  else:
    status = "APPROVED_FOR_RESTOCK"
    decision = f"Restock approved for {sku}; defect rate {rate*100:.1f}% is within tolerance."

  return {
      "sku": sku,
      "supplier_id": supplier_id,
      "defect_rate_pct": round(rate * 100, 2),
      "revenue_exposed_usd": round(float(revenue_exposed_usd), 2),
      "governance_status": status,
      "policy_decision": decision,
  }


async def send_a2a_message_to_langchain_async(
    data_question: str,
    lc_base_url: str | None = None,
) -> dict[str, Any]:
  """Discovers the LangChain Agent Card on `:8002` and sends an A2A `message/send` JSON-RPC request."""
  base_url = (lc_base_url or DEFAULT_LANGCHAIN_A2A_URL).rstrip("/")
  guarded_prompt = (
      f"[A2A_HOP=1] {data_question}"
      if "[A2A_HOP=" not in data_question
      else data_question
  )

  rpc_request = {
      "jsonrpc": "2.0",
      "id": f"adk-to-lc-{uuid.uuid4().hex[:8]}",
      "method": "message/send",
      "params": {
          "message": {
              "messageId": f"msg-{uuid.uuid4().hex[:10]}",
              "role": "user",
              "parts": [{"kind": "text", "text": guarded_prompt}],
          }
      },
  }

  client_kwargs: dict[str, Any] = {"timeout": 30.0}
  if _IN_PROCESS_LC_ASGI_APP is not None:
    client_kwargs["transport"] = httpx.ASGITransport(app=_IN_PROCESS_LC_ASGI_APP)
    client_kwargs["base_url"] = base_url

  async with httpx.AsyncClient(**client_kwargs) as client:
    card_url = (
        "/.well-known/agent-card.json"
        if _IN_PROCESS_LC_ASGI_APP is not None
        else f"{base_url}/.well-known/agent-card.json"
    )
    rpc_url = "/" if _IN_PROCESS_LC_ASGI_APP is not None else f"{base_url}/"

    card_resp = await client.get(card_url)
    card_resp.raise_for_status()
    agent_card = card_resp.json()

    rpc_resp = await client.post(rpc_url, json=rpc_request)
    rpc_resp.raise_for_status()
    rpc_payload = rpc_resp.json()

  result = rpc_payload.get("result", {})
  parts = result.get("parts", [])
  text_reply = "\n".join(
      p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")
  )
  return {
      "direction": "Google ADK -> LangChain (A2A JSON-RPC)",
      "target_agent_card_url": f"{base_url}/.well-known/agent-card.json",
      "discovered_agent_name": agent_card.get(
          "name", "LangChainDataSpecialistAgent"
      ),
      "jsonrpc_request": rpc_request,
      "jsonrpc_response": rpc_payload,
      "langchain_data_answer": text_reply,
  }
