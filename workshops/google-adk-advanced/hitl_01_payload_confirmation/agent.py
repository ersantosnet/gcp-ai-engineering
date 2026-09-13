"""Lesson: Advanced Human-in-the-Loop with Payload Confirmation.

Demonstrates `tool_context.request_confirmation(hint=..., payload=...)`.
Unlike simple boolean approval, payload confirmation allows the tool to request
structured input from the user (such as a 2FA PIN or justification code) before completing.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


def execute_wire_transfer(
    amount: float, recipient: str, tool_context: ToolContext
) -> dict:
  """Executes a high-value wire transfer requiring a security PIN from the user.

  Args:
      amount (float): Amount to transfer.
      recipient (str): Destination account number.
      tool_context (ToolContext): Injected execution context.

  Returns:
      dict: Transaction status.
  """
  confirmation = tool_context.tool_confirmation

  # Stage 1: If confirmation has not been provided yet, request it with an expected payload structure
  if not confirmation:
    tool_context.request_confirmation(
        hint=f"High-value transfer of ${amount:.2f} to {recipient} requires your 4-digit security PIN.",
        payload={"pin": ""},  # Expected structured field from user
    )
    return {"status": "PENDING_CONFIRMATION", "detail": "Waiting for user PIN"}

  # Stage 2: Resume with provided user payload
  user_payload = confirmation.payload or {}
  entered_pin = str(user_payload.get("pin", ""))

  if entered_pin == "1234":
    print(f"\n✅ [Wire Transfer] PIN verified! Successfully transferred ${amount} to {recipient}.")
    return {
        "status": "SUCCESS",
        "reference_id": "WIRE-99281",
        "amount": amount,
        "recipient": recipient,
    }
  else:
    print(f"\n❌ [Wire Transfer] Invalid PIN '{entered_pin}'. Transfer rejected.")
    return {"status": "REJECTED", "reason": "Invalid security PIN"}


root_agent = LlmAgent(
    name="treasury_agent",
    model="gemini-2.5-flash",
    description="Corporate treasury assistant that processes wire transfers with 2FA confirmation",
    instruction=(
        "You are a corporate treasury assistant. Help the user initiate wire transfers "
        "using execute_wire_transfer. Report the transaction status clearly."
    ),
    tools=[execute_wire_transfer],
)
