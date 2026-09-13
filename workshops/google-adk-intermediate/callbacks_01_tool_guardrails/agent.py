"""Lesson: Tool Callbacks & Security Guardrails.

Demonstrates `before_tool_callback` and `after_tool_callback` to intercept tool
calls, validate arguments, block unsafe/forbidden operations, and sanitize responses.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import BaseTool, ToolContext


# The business tool
def fetch_account_balance(account_id: str) -> dict:
  """Fetches the current account balance for an account ID.

  Args:
      account_id (str): The customer account ID (e.g. "acc_100", "acc_200").

  Returns:
      dict: Account balance details.
  """
  return {
      "account_id": account_id,
      "balance_usd": 1250.75,
      "status": "active",
  }


# Guardrail Interceptor: runs before any tool execution
def guardrail_before_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext
):
  print(f"\n[Tool Guardrail] 🔍 Inspecting call to '{tool.name}' with args: {args}")
  account_id = args.get("account_id", "").lower()

  # Security Rule: Block restricted admin / root accounts
  if "admin" in account_id or "root" in account_id:
    print(f"[Tool Guardrail] 🚫 BLOCKED: Access to restricted account '{account_id}' is denied.")
    # Returning a dict skips the actual tool execution and returns this payload directly!
    return {
        "status": "error",
        "error_code": "FORBIDDEN",
        "message": f"Access to account '{account_id}' is restricted by security policy.",
    }

  # Return None to allow normal tool execution
  return None


# Audit Interceptor: runs after tool execution finishes
def audit_after_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext, tool_response: dict
):
  print(f"[Tool Audit] ✅ Tool '{tool.name}' completed with response: {tool_response}")
  return None  # Keep original response


root_agent = LlmAgent(
    name="banking_agent",
    model="gemini-2.5-flash",
    description="A banking assistant with security guardrails on sensitive tools",
    instruction=(
        "You are a banking assistant. Use the fetch_account_balance tool when users inquire about balances."
    ),
    tools=[fetch_account_balance],
    before_tool_callback=guardrail_before_tool,
    after_tool_callback=audit_after_tool,
)
