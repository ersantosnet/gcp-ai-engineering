"""Module: hitl_01_payload_confirmation / agent.py

Demonstrates advanced Human-in-the-Loop (HITL) with interactive payload confirmation
using `tool_context.request_confirmation(hint=..., payload=...)`.

Concepts Covered:
  - Dynamic Runtime HITL: Unlike static `require_confirmation=True`, the tool function itself
    decides at runtime whether an operation exceeds a threshold requiring human approval.
  - Interactive Payload Collection: The tool specifies a structured payload dictionary (e.g. `{"pin": ""}`),
    causing the UI to render an input form for user entry (2FA PIN, reason code, manager override).
  - Two-Stage Resumption:
      1. Stage 1 (Initial Run): `tool_context.tool_confirmation` is None. Tool calls `request_confirmation(...)`.
      2. Stage 2 (Resumed Run): User submits payload in UI. Tool reads `tool_context.tool_confirmation.payload["pin"]`,
         validates credentials, and completes the action.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  2FA-gated treasury transactions, step-up authentication, IT change management approval codes.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


# =====================================================================
# 1. High-Value Action Tool with Interactive Payload Confirmation
# =====================================================================
def execute_wire_transfer(
    amount: float,
    recipient: str,
    tool_context: ToolContext,
) -> dict:
  """Executes a corporate wire transfer requiring a security PIN from the user.

  Args:
      amount: Amount in USD to transfer.
      recipient: Destination account identifier.
      tool_context: Runtime context managing interactive confirmation.

  Returns:
      dict: Transaction status or pending notification.
  """
  confirmation = tool_context.tool_confirmation

  # Stage 1: Initial call — no confirmation provided yet
  if not confirmation:
    print(f"\n🛡️ [HITL] Transfer of ${amount:,.2f} requires security authorization.")
    # Request interactive confirmation modal with expected input fields
    tool_context.request_confirmation(
        hint=f"High-value transfer of ${amount:,.2f} to {recipient} requires your 4-digit security PIN.",
        payload={"pin": ""},  # Tells UI to render an input field for 'pin'
    )
    return {"status": "PENDING_CONFIRMATION", "detail": "Waiting for user PIN in UI"}

  # Stage 2: Resumed call — operator entered payload in modal
  user_payload = confirmation.payload or {}
  entered_pin = str(user_payload.get("pin", "")).strip()

  if entered_pin == "1234":
    print(f"\n✅ [Wire Transfer] PIN verified! Successfully transferred ${amount:,.2f} to {recipient}.")
    return {
        "status": "SUCCESS",
        "reference_id": "WIRE-99281",
        "amount": amount,
        "recipient": recipient,
    }
  else:
    print(f"\n❌ [Wire Transfer] Invalid PIN '{entered_pin}'. Transaction rejected.")
    return {"status": "REJECTED", "reason": "Invalid security PIN"}


# =====================================================================
# 2. Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="treasury_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Corporate treasury assistant that processes wire transfers with 2FA confirmation.",
    instruction=(
        "You are a corporate treasury assistant. Help the user initiate wire transfers "
        "using `execute_wire_transfer`. Report transaction progress and outcomes clearly."
    ),
    tools=[execute_wire_transfer],
)
