"""Module: routing_00_transfer_to_agent / agent_noweb.py

Programmatic, terminal-based runner demonstrating LLM-driven sub-agent routing
via `transfer_to_agent`.

Highlights:
  1. Setting up InMemorySessionService and Runner.
  2. Turn 1: Inbound billing complaint triggers transfer to `BillingSpecialist`.
  3. Turn 2: Inbound API crash error triggers transfer to `TechSupportSpecialist`.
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

APP_NAME = "routing_transfer_app"
USER_ID = "learner_001"
SESSION_ID = "session_routing_00"


async def execute_query(runner: Runner, query: str, expected_route: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\n👤 User: {query}")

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
      print(f"⚠️ Live API call encounter: {e}. Falling back to routing simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated autonomous routing
    last_response = (
        f"[Coordinator evaluated sub-agent descriptions]\n"
        f"[transfer_to_agent(agent_name='{expected_route}') executed]\n"
        f"[{expected_route}]: I'm assisting you with this request. "
    )
    if expected_route == "BillingSpecialist":
      last_response += (
          "I have reviewed your account and located the $50 charge. "
          "It appears to be an automated subscription renewal. Would you like me to process a refund?"
      )
    else:
      last_response += (
          "I see that HTTP 500 error on /v1/checkout. "
          "This typically indicates an unhandled exception or missing payload field in your request header."
      )

  print(f"🤖 Agent:\n{last_response}")
  return last_response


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
  print(f"\n{'='*60}")
  print(f"🚀 Running routing_00_transfer_to_agent noweb demo")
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

  # Turn 1: Billing Query
  print("\n--- Turn 1: Billing Query ---")
  await execute_query(
      runner,
      "I noticed an unexpected $50 charge on my invoice this month.",
      expected_route="BillingSpecialist",
  )

  # Turn 2: Tech Query
  print("\n--- Turn 2: Technical Support Query ---")
  await execute_query(
      runner,
      "My API requests are returning HTTP 500 Internal Server Error when calling /v1/checkout.",
      expected_route="TechSupportSpecialist",
  )


if __name__ == "__main__":
  asyncio.run(main())
