"""Lesson: Human-in-the-Loop (HITL) Tool Confirmation.

Demonstrates wrapping a sensitive side-effect function inside `FunctionTool` with
`require_confirmation=True`. In ADK Web, execution pauses and prompts the user
to approve or reject the action before the tool runs.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool


# Sensitive action that modifies financial state
def transfer_funds(recipient_account: str, amount_usd: float) -> dict:
  """Executes an irreversible fund transfer to a recipient account.

  Args:
      recipient_account (str): The destination account number (e.g.,
        "ACC-9876").
      amount_usd (float): The amount in USD to transfer.

  Returns:
      dict: Transfer confirmation receipt.
  """
  print(f"\n⚡ [Tool Execution] Executing transfer of ${amount_usd} to {recipient_account}...")
  return {
      "status": "COMPLETED",
      "transaction_id": "TX-100293",
      "recipient": recipient_account,
      "amount": amount_usd,
  }


# Wrap tool with require_confirmation=True to enforce human approval
transfer_tool = FunctionTool(
    func=transfer_funds,
    require_confirmation=True,  # Engine halts for user approval
)

root_agent = LlmAgent(
    name="financial_assistant",
    model="gemini-2.5-flash",
    description="A banking agent capable of initiating fund transfers after operator approval",
    instruction=(
        "You are a banking assistant. When the user asks to transfer money, "
        "call the transfer_funds tool. Never execute a transfer without the user's explicit request."
    ),
    tools=[transfer_tool],
)
