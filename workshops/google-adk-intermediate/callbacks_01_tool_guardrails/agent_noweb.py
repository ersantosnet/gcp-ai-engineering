"""Offline (no-web) runner for callbacks_01_tool_guardrails.

Tests tool callbacks:
1. Standard call (allowed): returns account details.
2. Restricted call (blocked): interceptor returns error dict without invoking the tool.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

load_dotenv()

APP_NAME = "tool_guardrails_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def fetch_account_balance(account_id: str) -> dict:
  """Fetches the current account balance for an account ID."""
  return {
      "account_id": account_id,
      "balance_usd": 1250.75,
      "status": "active",
  }


def guardrail_before_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext
):
  print(f"[Callback: before_tool] Checking '{tool.name}' with args: {args}")
  account_id = args.get("account_id", "").lower()
  if "admin" in account_id or "root" in account_id:
    print(f"[Callback: before_tool] 🛑 Blocked restricted account: {account_id}")
    return {
        "status": "error",
        "error_code": "FORBIDDEN",
        "message": f"Access to account '{account_id}' is restricted by security policy.",
    }
  return None


def audit_after_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext, tool_response: dict
):
  print(f"[Callback: after_tool] Tool returned: {tool_response}")
  return None


def get_agent():
  return LlmAgent(
      name="banking_agent",
      model="gemini-2.5-flash",
      instruction="You are a banking assistant. Help the user check their balance with fetch_account_balance.",
      tools=[fetch_account_balance],
      before_tool_callback=guardrail_before_tool,
      after_tool_callback=audit_after_tool,
  )


async def execute_query(runner: Runner, query: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      last_response = response.content.parts[0].text

  print(f"Agent: {last_response}")
  return last_response


async def main():
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  # Test 1: Allowed account
  print("=== Turn 1: Allowed Account (acc_123) ===")
  await execute_query(
      runner, "Can you check the balance for account acc_123?"
  )

  # Test 2: Blocked root account
  print("\n=== Turn 2: Restricted Account (admin_root_master) ===")
  await execute_query(
      runner, "Please check the balance for account admin_root_master."
  )


if __name__ == "__main__":
  asyncio.run(main())
