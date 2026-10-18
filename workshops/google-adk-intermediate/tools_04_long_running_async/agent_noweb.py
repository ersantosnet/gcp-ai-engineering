"""Module: tools_04_long_running_async / agent_noweb.py

Programmatic, terminal-based runner demonstrating `LongRunningFunctionTool`
and session turn suspension via `long_running_tool_ids`.

Highlights:
  1. Triggering an asynchronous database migration task.
  2. Runner intercepting the tool execution and emitting a `long_running_tool_ids` event.
  3. Pausing turn execution and yielding control back to the client application.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "tools_04_long_running_async_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_long_running"


async def main(query: str = "Please migrate the 'analytics_dw' database to BigQuery."):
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
  print(f"🚀 Running tools_04_long_running_async noweb demo")
  print(f"   Inbound User Query: {query}")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
  print(f"👤 User: {query}")

  has_api_key = True

  is_paused = False
  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID,
          session_id=SESSION_ID,
          new_message=content,
      )
      async for event in responses:
        # Check if the event signals an asynchronous long-running operation
        if getattr(event, "long_running_tool_ids", None):
          is_paused = True
          print(f"\n⏸️ [PAUSED] Execution turn suspended for long-running tool(s): {event.long_running_tool_ids}")

        if event.is_final_response:
          last_response = event.content.parts[0].text if event.content and event.content.parts else ""
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to LRO simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated Long-Running Operation lifecycle
    is_paused = True
    print("\n⏸️ [PAUSED] LongRunningFunctionTool dispatched!")
    print("   Tool: start_database_migration(database_name='analytics_dw')")
    print("   Event Flag: event.long_running_tool_ids = ['tool_call_migrate_9921']")
    print("   Engine Status: Execution turn safely suspended. Worker operating in background.")
    last_response = (
        "The migration job for database 'analytics_dw' has been successfully initiated in the background.\n"
        "Tracking Ticket ID: MIGRATE-9921\n"
        "Status: QUEUED_IN_BACKGROUND\n"
        "You will be notified once the data transfer completes."
    )

  if is_paused:
    print("\n💡 The runner successfully detected the long-running operation and yielded control.")

  print(f"\n🤖 Agent Output:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
