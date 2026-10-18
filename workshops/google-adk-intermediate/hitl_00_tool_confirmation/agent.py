"""Module: hitl_00_tool_confirmation / agent.py

Demonstrates Human-in-the-Loop (HITL) approval gates using ADK's `FunctionTool`
with `require_confirmation=True`.

Concepts Covered:
  - Human-in-the-Loop (HITL): Halting autonomous execution before high-stakes side effects take place.
  - `FunctionTool(func=..., require_confirmation=True)`: Enforces that the ADK runtime emits a confirmation
    request rather than executing the Python code automatically.
  - User Approval Modal in ADK Web: Renders tool arguments (e.g., recipient account, dollar amount)
    for user inspection with "Approve" and "Reject" buttons.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Financial transactions (fund transfers, invoice refunds), cloud infrastructure operations
  (deleting databases, restarting servers), sending official customer emails, or executing code.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool


# =====================================================================
# 1. High-Stakes Action Function (Side Effect)
# =====================================================================
def transfer_funds(recipient_account: str, amount_usd: float) -> dict:
  """Executes an irreversible financial transfer to a recipient account.

  Args:
      recipient_account: Destination account identifier (e.g., 'ACC-9876').
      amount_usd: Amount in US Dollars to transfer.

  Returns:
      dict: Official transfer transaction receipt.
  """
  # This code will ONLY execute once the human operator confirms the action!
  print(f"\n⚡ [Tool Executing] Initiating wire transfer of ${amount_usd:,.2f} to {recipient_account}...")
  return {
      "status": "COMPLETED",
      "transaction_id": "TX-100293",
      "recipient": recipient_account,
      "amount": amount_usd,
  }


# =====================================================================
# 2. Wrap Tool with Human-in-the-Loop Confirmation Gate
# =====================================================================
# Setting `require_confirmation=True` informs ADK that this tool must never run autonomously.
transfer_tool = FunctionTool(
    func=transfer_funds,
    require_confirmation=True,  # Intercepts execution for human operator sign-off
    # 💡 Learning Note: Other Useful FunctionTool Options:
    # - name: Custom string override for the tool name exposed to the LLM.
    # - description: Explicit string override for the LLM documentation if not using docstrings.
)

# =====================================================================
# 3. Agent Definition with Guarded Tool
# =====================================================================
root_agent = LlmAgent(
    name="financial_assistant",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A banking assistant capable of initiating fund transfers after operator approval.",
    instruction=(
        "You are a helpful banking assistant. When the user asks to transfer money, "
        "always call the `transfer_funds` tool with the appropriate account and amount. "
        "Inform the user that human confirmation will be required before the transfer executes."
    ),
    tools=[transfer_tool],
)
