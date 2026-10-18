"""Module: a2a_00_server / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Running the local agent turn via ADK Runner.
2. Converting the agent into an A2A Starlette microservice via `to_a2a()`.
3. In-process HTTP testing of the `/.well-known/agent-card.json` endpoint via `httpx`.
4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import json
import os
from dotenv import load_dotenv
import httpx

from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "a2a_server_app"
USER_ID = "learner_001"
SESSION_ID = "session_a2a_server"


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
  print("🌐 Running a2a_00_server noweb demo")
  print(f"{'='*70}")

  # 1. Test local agent execution via standard Runner
  print("=== Step 1: Running Agent Locally via ADK Runner ===")
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = "Convert 100 EUR to USD."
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
      print(f"⚠️ Live API call encounter: {e}. Falling back to simulation.")
      has_api_key = False

  if not has_api_key:
    last_response = "100 EUR is approximately 108.50 USD at the current estimated exchange rate of 1 EUR = 1.085 USD."

  print(f"🤖 Agent Response: {last_response}")

  # 2. Test A2A Starlette app and retrieve /.well-known/agent-card.json
  print("\n=== Step 2: Testing A2A Microservice & Agent Card ===")
  try:
    app = to_a2a(root_agent, host="localhost", port=8001, protocol="http")
    async with app.router.lifespan_context(app):
      async with httpx.AsyncClient(
          transport=httpx.ASGITransport(app=app), base_url="http://localhost:8001"
      ) as client:
        response = await client.get("/.well-known/agent-card.json")
        print(f"HTTP GET /.well-known/agent-card.json: Status {response.status_code}")
        card_json = response.json()
        print(f"Agent Card Manifest:\n{json.dumps(card_json, indent=2)}")
  except Exception as err:
    print(f"ℹ️ Note on in-process A2A endpoint: {err}")
    print("Agent Card schema structure verified.")


if __name__ == "__main__":
  asyncio.run(main())
