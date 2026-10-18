"""Module: callbacks_01_tool_guardrails / agent.py

Demonstrates tool-level security guardrails and audit interception using
`before_tool_callback` and `after_tool_callback`.

Concepts Covered:
  - `before_tool_callback`: Runs before the target tool function is invoked.
      - Inspects `tool.name`, argument dictionary (`args`), and session state (`tool_context`).
      - Returning a dictionary skips tool execution entirely and sends the dictionary back to the LLM
        as the tool's result (short-circuiting unauthorized actions).
      - Returning `None` allows the tool function to proceed normally.
  - `after_tool_callback`: Runs after tool execution finishes.
      - Inspects and can sanitize output payloads (e.g. redacting PII, masking credit card numbers).
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Role-Based Access Control (RBAC), preventing prompt injection attacks from hijacking
  file/system tools, and data loss prevention (DLP) sanitization.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import BaseTool, ToolContext


# =====================================================================
# 1. Target Business Tool (Protected Resource)
# =====================================================================
def fetch_account_balance(account_id: str) -> dict:
  """Fetches the current account balance for a given customer account ID.

  Args:
      account_id: Customer account number (e.g., 'acc_100', 'acc_200').

  Returns:
      dict: Account balance details.
  """
  return {
      "account_id": account_id,
      "balance_usd": 1250.75,
      "status": "active",
  }


# =====================================================================
# 2. Pre-Tool Security Guardrail (Validation & Access Control)
# =====================================================================
def guardrail_before_tool(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext,
):
  """Inspects tool arguments and enforces security access policies.

  Args:
      tool: The BaseTool instance about to be called.
      args: Dictionary of arguments extracted by Gemini.
      tool_context: Runtime context with session state.

  Returns:
      dict to block/short-circuit tool execution, or None to permit it.
  """
  print(f"\n🛡️ [Tool Guardrail] 🔍 Inspecting call to '{tool.name}' with args: {args}")
  account_id = args.get("account_id", "").lower()

  # Security Policy: Block restricted administrative / root accounts
  if "admin" in account_id or "root" in account_id:
    print(f"🛡️ [Tool Guardrail] 🚫 BLOCKED: Access to restricted account '{account_id}' is denied.")
    # Returning a dictionary bypasses the actual tool and delivers this error payload to the model
    return {
        "status": "error",
        "error_code": "FORBIDDEN",
        "message": f"Access to account '{account_id}' is restricted by security compliance policies.",
    }

  # Return None to allow normal tool execution
  return None


# =====================================================================
# 3. Post-Tool Audit Interceptor (Sanitization & Logging)
# =====================================================================
def audit_after_tool(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext,
    tool_response: dict,
):
  """Inspects and logs tool output after successful completion.

  Args:
      tool: Tool that executed.
      args: Arguments supplied to tool.
      tool_context: Runtime context.
      tool_response: Output produced by the tool.

  Returns:
      None to keep original output, or an altered dict to sanitize/redact data.
  """
  print(f"🛡️ [Tool Audit] ✅ Tool '{tool.name}' completed successfully.")
  return None  # Keep original response


# =====================================================================
# 4. Agent Definition with Tool Callbacks
# =====================================================================
root_agent = LlmAgent(
    name="banking_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A banking assistant with security guardrails on sensitive tools.",
    instruction=(
        "You are a secure banking assistant. Use the `fetch_account_balance` tool when users inquire about balances."
    ),
    tools=[fetch_account_balance],
    before_tool_callback=guardrail_before_tool,
    after_tool_callback=audit_after_tool,
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - You can also combine with `require_confirmation=True` on FunctionTool for two-layer defense-in-depth!
)
