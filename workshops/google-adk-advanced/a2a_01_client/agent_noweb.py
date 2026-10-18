"""Module: a2a_01_client / agent_noweb.py

Programmatic, terminal-based runner demonstrating how a local coordinator uses
`RemoteA2aAgent` to delegate tasks across the network to an external A2A service.

Highlights:
  1. Initializing InMemorySessionService and Runner.
  2. Local coordinator delegates currency query to remote service.
  3. Resilient offline fallback simulation when running without cloud credentials or remote server.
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

APP_NAME = "a2a_client_app"
USER_ID = "learner_001"
SESSION_ID = "session_a2a_client"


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
  print("🌐 Running a2a_01_client noweb demo")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = "I am traveling to London. How much is 500 US dollars in British Pounds?"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"👤 User Query: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for event in responses:
        if event.is_final_response and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Remote A2A connection / API encounter: {e}. Falling back to delegation simulation.")
      has_api_key = False

  if not has_api_key:
    last_response = (
        "[Local Coordinator delegated query to RemoteCurrencyAgent via A2A protocol]\n"
        "[Remote A2A HTTP Request: POST http://localhost:8001/run]\n"
        "500 US Dollars is currently approximately 392.50 British Pounds (GBP) "
        "at an estimated exchange rate of 1 USD = 0.785 GBP."
    )

  print(f"\n🤖 Final Coordinator Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
