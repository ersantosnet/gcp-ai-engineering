"""Module: hitl_01_payload_confirmation / agent_noweb.py

Programmatic, terminal-based runner demonstrating the two-stage interactive
payload confirmation lifecycle.

Highlights:
  1. Stage 1: Tool requests confirmation with a structured payload schema (`{"pin": ""}`).
  2. Terminal simulation: User submits PIN `"1234"` into the confirmation payload.
  3. Stage 2: Tool resumes, validates PIN, and completes the transfer.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import execute_wire_transfer, root_agent

load_dotenv()

APP_NAME = "hitl_payload_app"
USER_ID = "learner_001"
SESSION_ID = "session_hitl_payload"


async def main(query: str = "Wire $5000 to account ACCT-CORP-4421."):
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
  print(f"🚀 Running hitl_01_payload_confirmation noweb demo")
  print(f"   Inbound User Request: {query}")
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
        if hasattr(event, "tool_confirmation") and event.tool_confirmation:
          print("\n🚨 [HITL Stage 1] Confirmation Intercept Triggered!")
          print(f"   Hint from tool: {event.tool_confirmation.hint}")
          print(f"   Payload schema requested: {event.tool_confirmation.payload}")
        elif event.is_final_response and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to HITL payload simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated two-stage payload confirmation
    print("\n🚨 [HITL Stage 1] Tool called tool_context.request_confirmation(...)")
    print("   Modal Prompt: 'High-value transfer of $5,000.00 to ACCT-CORP-4421 requires your 4-digit security PIN.'")
    print("   Input Fields: {'pin': ''}")
    print("\n✍️ [HITL Stage 2] User submits modal form with pin='1234'")
    print("   Status: Resuming execute_wire_transfer with entered PIN payload...")
    last_response = (
        "Wire Transfer Execution Report:\n"
        "  - Status: SUCCESS\n"
        "  - Reference ID: WIRE-99281\n"
        "  - Amount: $5,000.00 USD\n"
        "  - Recipient: ACCT-CORP-4421\n"
        "  - Security Verification: PIN '1234' confirmed by authorized operator."
    )

  print(f"\n🤖 Final Agent Output:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
