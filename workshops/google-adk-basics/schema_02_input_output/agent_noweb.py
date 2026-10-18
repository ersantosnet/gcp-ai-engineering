"""Module: schema_02_input_output / agent_noweb.py

Programmatic, terminal-based runner demonstrating typed input validation and
typed output serialization using Pydantic schemas with `LlmAgent`.

Highlights:
  1. InMemorySessionService creation and state tracking.
  2. Passing JSON strings matching `Country` input_schema to the agent.
  3. Reading the resulting `Capital` object from `session.state[output_key]`.
  4. Resilient offline fallback simulation if Google API credentials are unset.
"""

import asyncio
import json
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import the root agent and schema models directly from agent.py
from agent import Capital, Country, root_agent

load_dotenv()

APP_NAME = "schema_02_input_output_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_schema_io"


async def main(query: str):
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
  print(f"🚀 Running schema_02_input_output noweb demo")
  print(f"   Inbound Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize In-Memory Session Storage
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Build the ADK Runner linking agent and session service
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # 3. Construct Message Content
  content = types.Content(role="user", parts=[types.Part(text=query)])

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      # 4. Stream responses from Runner
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if response.is_final_response and response.content and response.content.parts:
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to schema emulation.")
      has_api_key = False

  if not has_api_key:
    # Offline pedagogical fallback: parse input schema and synthesize output schema
    try:
      parsed_input = Country.model_validate_json(query)
      capitals = {"Italy": "Rome", "Canada": "Ottawa", "France": "Paris", "Brazil": "Brasília"}
      cap_name = capitals.get(parsed_input.country, f"Capital of {parsed_input.country}")
      mock_capital = Capital(capital=cap_name)
      last_response = mock_capital.model_dump_json()

      # Simulate what ADK does: write output to session state
      session = await session_service.get_session(
          app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
      )
      if session:
        session.state[root_agent.output_key] = mock_capital.model_dump()
    except Exception as err:
      last_response = f'{{"error": "Invalid input format: {err}"}}'

  print(f"🤖 Agent Response (Structured JSON):\n   {last_response}")

  # 5. Inspect Session State for the persisted output_key
  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  current_state = session.state if session else {}
  persisted_output = current_state.get(root_agent.output_key)
  print(f"\n📦 Session State ['{root_agent.output_key}']:\n   {persisted_output}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main('{"country": "Italy"}'))
  asyncio.run(main('{"country": "Canada"}'))
