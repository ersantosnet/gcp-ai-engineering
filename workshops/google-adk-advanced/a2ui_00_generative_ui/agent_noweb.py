"""Lesson: A2UI (Agent-to-User Interface) Generative UI - Standalone Runner.

Demonstrates:
1. Emitting structured `UiWidget` instances via `tool_context.actions.render_ui_widgets`.
2. Inspecting emitted UI blueprints in headless/offline execution.
3. Simulating frontend client rendering (mapping component JSON to UI widgets).
"""

import asyncio
import json
from unittest.mock import MagicMock
from dotenv import load_dotenv
from google.adk.events import EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import get_flight_status, root_agent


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
      app_name="a2ui_workshop",
  )

  user_id = "frequent-flyer"
  session_id = "session-a2ui-01"

  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name="a2ui_workshop"
  )

  user_prompt = "What is the status of flight UA-482?"
  print(f"👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  async for event in runner.run_async(
      user_id=user_id, session_id=session_id, new_message=content
  ):
    # Check if event contains emitted UI widgets
    if event.actions and event.actions.render_ui_widgets:
      for widget in event.actions.render_ui_widgets:
        print(
            f"  🖥️ [Client UI Render Event] Received '{widget.payload.get('component')}'"
            f" (ID: {widget.id})"
        )

    if event.is_final_response() and event.content and event.content.parts:
      print(f"\n🤖 Travel Assistant:\n{event.content.parts[0].text}")

  print("\n" + "=" * 70)
  print("✅ A2UI Generative UI test complete.")


async def main():
  test_direct_tool_widget_emission()
  try:
    await test_agent_turn()
  except Exception as e:
    print(f"\nℹ️ Note: Live LLM turn requires active credentials: {e}")


if __name__ == "__main__":
  asyncio.run(main())
