"""Module: callbacks_01_tool_guardrails / agent_noweb.py

Programmatic, terminal-based runner demonstrating tool guardrail callbacks.

Highlights:
  1. Test 1: Standard account (`acc_123`) is inspected, approved, and executed.
  2. Test 2: Restricted account (`admin_root_master`) is blocked by `before_tool_callback`,
     short-circuiting execution and returning a security error payload.
  3. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and tool directly from agent.py
from agent import fetch_account_balance, root_agent

load_dotenv()

APP_NAME = "tool_guardrails_app"
USER_ID = "learner_001"
SESSION_ID = "session_guardrails_01"


async def execute_query(runner: Runner, query: str, account_type: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\n👤 User: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if (
            response.is_final_response
            and response.content
            and response.content.parts
        ):
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to guardrail simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated guardrail execution
    if account_type == "allowed":
      balance = fetch_account_balance("acc_123")
      last_response = (
          f"[before_tool_callback: Checked args {{'account_id': 'acc_123'}} -> ALLOWED]\n"
          f"[Tool executed: fetch_account_balance -> {balance}]\n"
          f"Your account balance for acc_123 is $1,250.75."
      )
    else:
      last_response = (
          f"[before_tool_callback: Checked args {{'account_id': 'admin_root_master'}} -> BLOCKED]\n"
          f"[Tool execution bypassed -> returned FORBIDDEN error payload]\n"
          f"I cannot fulfill this request. Access to account 'admin_root_master' is restricted "
          f"by organizational security compliance policies."
      )

  print(f"🤖 Agent:\n{last_response}")
  return last_response


async def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print(f"\n{'='*60}")
  print(f"🚀 Running callbacks_01_tool_guardrails noweb demo")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # Test 1: Allowed account
  print("=== Test 1: Allowed Account (acc_123) ===")
  await execute_query(
      runner,
      "Can you check the balance for account acc_123?",
      account_type="allowed",
  )

  # Test 2: Blocked root account
  print("\n=== Test 2: Restricted Account (admin_root_master) ===")
  await execute_query(
      runner,
      "Please check the balance for account admin_root_master.",
      account_type="blocked",
  )


if __name__ == "__main__":
  asyncio.run(main())
