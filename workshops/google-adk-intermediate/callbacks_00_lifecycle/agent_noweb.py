"""Module: callbacks_00_lifecycle / agent_noweb.py

Programmatic, terminal-based runner demonstrating `before_agent_callback` and
`after_agent_callback` execution and state telemetry tracking.

Highlights:
  1. Setting up InMemorySessionService and Runner.
  2. Observing pre-run and post-run lifecycle callbacks firing automatically.
  3. Inspecting telemetry captured in `session.state["last_run_duration_sec"]`.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
import time
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "callbacks_lifecycle_app"
USER_ID = "learner_001"
SESSION_ID = "session_lifecycle_00"


async def main(query: str = "What is the principle of least privilege in cybersecurity?"):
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
  print(f"🚀 Running callbacks_00_lifecycle noweb demo")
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
      async for response in responses:
        if (
            response.is_final_response
            and response.content
            and response.content.parts
        ):
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to lifecycle simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated execution with lifecycle callback execution
    start = time.time()
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    if session:
      session.state["turn_start_time"] = start

    await asyncio.sleep(0.05)  # Simulate processing latency
    elapsed = time.time() - start
    if session:
      session.state["last_run_duration_sec"] = round(elapsed, 4)

    last_response = (
        "The Principle of Least Privilege (PoLP) requires that users and programs are granted "
        "only the minimum necessary permissions required to perform their explicit function, "
        "thereby minimizing the blast radius of any potential security breach."
    )

  print(f"\n🤖 Agent Response:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\n📦 Recorded telemetry in session.state:\n   {session.state if session else {}}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
