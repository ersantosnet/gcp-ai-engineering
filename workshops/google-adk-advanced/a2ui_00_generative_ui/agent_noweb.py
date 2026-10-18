"""Module: a2ui_00_generative_ui / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Emitting declarative `UiWidget` blueprints via `tool_context.actions.render_ui_widgets`.
2. Inspecting component payloads in headless execution.
3. Simulating how frontends consume the UI event stream.
4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import json
import os
from unittest.mock import MagicMock
from dotenv import load_dotenv

from google.adk.events import EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and tool function directly from agent.py
from agent import get_flight_status, root_agent

load_dotenv()

APP_NAME = "a2ui_workshop"
USER_ID = "frequent-flyer"
SESSION_ID = "session-a2ui-01"


def test_direct_tool_widget_emission():
  print("=" * 70)
  print("🎨 STEP 1: Direct Tool Invocation & A2UI Widget Generation")
  print("=" * 70)

  # Create mock tool context with EventActions
  mock_context = MagicMock()
  mock_context.actions = EventActions()

  result = get_flight_status("UA-482", mock_context)
  print(f"  📦 Tool Function Return: {result}\n")

  widgets = mock_context.actions.render_ui_widgets or []
  print(f"  ✨ Emitted A2UI Widgets Count: {len(widgets)}")
  for idx, w in enumerate(widgets, 1):
    print(f"\n  --- Widget #{idx} (Provider: {w.provider}, ID: {w.id}) ---")
    print(json.dumps(w.payload, indent=4))


async def test_agent_turn():
  print("\n" + "=" * 70)
  print("🤖 STEP 2: Agent Execution with Real-Time Generative UI Emission")
  print("=" * 70)

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=APP_NAME,
  )

  await session_service.create_session(
      session_id=SESSION_ID, user_id=USER_ID, app_name=APP_NAME
  )

  user_prompt = "What is the status of flight UA-482?"
  print(f"👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      async for event in runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      ):
        # Check if event contains emitted UI widgets
        if event.actions and event.actions.render_ui_widgets:
          for widget in event.actions.render_ui_widgets:
            print(
                f"  🖥️ [Client UI Render Event] Received '{widget.payload.get('component')}'"
                f" (ID: {widget.id})"
            )

        is_final = getattr(event, "is_final_response", False)
        if callable(is_final):
          is_final = is_final()
        if is_final and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"  ⚠️ Live API encounter: {e}. Falling back to simulation.")
      has_api_key = False

  if not has_api_key:
    print("  🖥️ [Client UI Render Event] Received 'FlightStatusCard' (ID: widget-flight-ua-482)")
    last_response = (
        "Flight UA-482 is currently ON TIME!\n"
        "It departs SFO (San Francisco) at 14:30 PST from Gate B24 and is scheduled to arrive at JFK (New York) at 22:50 EST.\n"
        "An interactive flight card has been delivered to your screen."
    )

  print(f"\n🤖 Travel Assistant:\n{last_response}")
  print("\n" + "=" * 70)
  print("✅ A2UI Generative UI test complete.")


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
  test_direct_tool_widget_emission()
  await test_agent_turn()


if __name__ == "__main__":
  asyncio.run(main())
