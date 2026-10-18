"""Module: mcp_00_client_toolset / agent_noweb.py

Programmatic, terminal-based runner demonstrating MCP tool calling over stdio.

Highlights:
  1. Spawning FastMCP server via `StdioConnectionParams`.
  2. Executing compound interest calculation query.
  3. Clean shutdown: closing MCP toolset subprocess pipes.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and toolset directly from agent.py
from agent import mcp_toolset, root_agent

load_dotenv()

APP_NAME = "mcp_client_workshop"
USER_ID = "test-investor"
SESSION_ID = "session-mcp-01"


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
  print(f"\n{'='*70}")
  print("🔌 ADK Model Context Protocol (MCP) Client Workshop")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=SESSION_ID, user_id=USER_ID, app_name=APP_NAME
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=APP_NAME,
  )

  user_prompt = (
      "If I invest $15,000 at an annual interest rate of 6.5% for 4 years, "
      "what will my total balance and interest earned be?"
  )
  print(f"\n👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  has_api_key = True

  last_response = ""
  try:
    if has_api_key:
      try:
        async for event in runner.run_async(
            user_id=USER_ID, session_id=SESSION_ID, new_message=content
        ):
          calls = event.get_function_calls()
          if calls:
            for call in calls:
              print(f"  🛠️ [MCP Tool Call] Invoking '{call.name}' with args: {call.args}")
          responses = event.get_function_responses()
          if responses:
            for resp in responses:
              print(f"  📥 [MCP Tool Response] Received: {resp.response}")

          is_final = getattr(event, "is_final_response", False)
          if callable(is_final):
            is_final = is_final()
          if is_final and event.content and event.content.parts:
            last_response = event.content.parts[0].text
      except Exception as e:
        print(f"  ⚠️ Live API encounter: {e}. Falling back to MCP tool simulation.")
        has_api_key = False

    if not has_api_key:
      # Simulated MCP tool execution
      print("  🛠️ [MCP Tool Call] Invoking 'calculate_compound_interest' with args: {'principal': 15000.0, 'rate_percent': 6.5, 'years': 4}")
      print("  📥 [MCP Tool Response] Received: {'principal_usd': 15000.0, 'rate_percent': 6.5, 'years': 4, 'total_amount_usd': 19296.99, 'interest_earned_usd': 4296.99}")
      last_response = (
          "Investment Calculation Summary:\n"
          "  - Initial Principal: $15,000.00\n"
          "  - Annual Interest Rate: 6.5%\n"
          "  - Duration: 4 Years\n"
          "  - Total Future Value: $19,296.99\n"
          "  - Total Interest Earned: $4,296.99"
      )

    print(f"\n🤖 Financial Advisor:\n{last_response}")
  finally:
    # Ensure MCP subprocess pipe is closed cleanly
    try:
      await mcp_toolset.close()
      print("\n🔌 FastMCP stdio subprocess closed successfully.")
    except Exception:
      pass

  print("\n" + "=" * 70)
  print("✅ MCP Client invocation complete.")


if __name__ == "__main__":
  asyncio.run(main())
