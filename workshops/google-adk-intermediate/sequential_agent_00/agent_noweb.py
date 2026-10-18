"""Module: sequential_agent_00 / agent_noweb.py

Programmatic, terminal-based runner demonstrating sequential pipeline execution
and session state data propagation across agents.

Highlights:
  1. Running `SequentialAgent` with `capital_agent` followed by `population_agent`.
  2. Inspecting intermediate state propagation: `session.state["capital_city"]`.
  3. Resilient offline fallback simulation when running without cloud credentials.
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

APP_NAME = "sequential_agent_00_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_seq_00"


async def main(country: str = "France"):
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
  print(f"🚀 Running sequential_agent_00 noweb demo")
  print(f"   Target Country: {country}")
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

  query = f"What is the capital and population for: {country}?"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"👤 User Query: {query}")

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
      print(f"⚠️ Live API call encounter: {e}. Falling back to pipeline simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated sequential execution
    capital = "Paris" if country.lower() == "france" else f"Capital of {country}"
    # Step 1: Capital agent writes to session state
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    if session:
      session.state["capital_city"] = capital

    # Step 2: Population agent consumes {capital_city}
    last_response = (
        f"[Step 1: capital_agent emitted '{capital}' -> saved to session.state['capital_city']]\n"
        f"[Step 2: population_agent rendered instruction template with '{capital}']\n"
        f"The capital of {country} is {capital}. The metropolitan area has an approximate "
        f"population of 2.1 million (12+ million in the greater metropolitan region)."
    )

  print(f"\n🤖 Final Pipeline Output:\n{last_response}")

  # Inspect shared session state
  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\n📦 Shared session.state after execution:\n   {session.state if session else {}}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("France"))
