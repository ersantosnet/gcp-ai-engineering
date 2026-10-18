"""Module: hitl_00_tool_confirmation / agent_noweb.py

Programmatic, terminal-based runner demonstrating the Human-in-the-Loop (HITL) approval lifecycle.

Highlights:
  1. User asks to transfer money.
  2. Model invokes `transfer_funds`.
  3. ADK pauses execution and raises a tool confirmation event.
  4. Operator reviews parameters and simulates approval/confirmation.
  5. Execution completes and the confirmation receipt is output.
  6. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and function directly from agent.py
from agent import root_agent, transfer_funds

load_dotenv()

APP_NAME = "hitl_tool_confirmation_app"
USER_ID = "learner_001"
SESSION_ID = "session_hitl_00"


async def main(query: str = "Please transfer $250.00 to account ACC-9988."):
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
  print(f"🚀 Running hitl_00_tool_confirmation noweb demo")
  print(f"   Inbound User Query: {query}")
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

  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"👤 User: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for event in responses:
        # Check if a tool confirmation was requested by the runner
        if hasattr(event, "tool_confirmation") and event.tool_confirmation:
          print("\n🚨 [HITL Intercept] Human Confirmation Requested!")
          print(f"   Payload: {event.tool_confirmation}")
          print("   Operator Decision: [APPROVED / CONFIRMED]")
        elif event.is_final_response and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to HITL simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated HITL approval lifecycle
    print("\n🚨 [HITL Intercept] FunctionTool 'require_confirmation=True' triggered!")
    print("   Target Tool: transfer_funds(recipient_account='ACC-9988', amount_usd=250.0)")
    print("   Status: Execution Paused. Waiting for operator confirmation...")
    print("   [Human Operator clicked 'Approve' in UI]")
    receipt = transfer_funds("ACC-9988", 250.0)
    last_response = (
        f"Fund transfer successfully authorized and processed.\n"
        f"Receipt: {receipt}"
    )

  print(f"\n🤖 Final Agent Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
