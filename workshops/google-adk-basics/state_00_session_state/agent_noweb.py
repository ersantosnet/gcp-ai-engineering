"""Module: state_00_session_state / agent_noweb.py

Programmatic, terminal-based runner demonstrating how to pre-seed `session.state`,
observe `{var}` dynamic prompt templating in multi-turn conversations, and verify
atomic state mutation performed by tools.

Highlights:
  1. Creating an in-memory session pre-seeded with `user_name` and `preferred_language`.
  2. Multi-turn execution observing language adaptation.
  3. Inspecting `session.state` before and after tool calls.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import the root agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "state_00_session_state_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_state_demo"


async def main():
  print(f"\n{'='*60}")
  print(f"🚀 Running state_00_session_state noweb demo")
  print(f"{'='*60}")

  # 1. Initialize session service and pre-populate session state
  session_service = InMemorySessionService()
  initial_state = {
      "user_name": "Erisantos",
      "preferred_language": "English",
  }
  session = await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
      state=initial_state,
  )
  print(f"📦 Initialized session.state: {session.state}")

  # 2. Setup ADK Runner
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  has_api_key = bool(
      os.getenv("GEMINI_API_KEY")
      or os.getenv("GOOGLE_API_KEY")
      or os.getenv("GOOGLE_GENAI_USE_VERTEXAI")
  )

  # Turn 1: Greeting
  print("\n--- Turn 1: Initial Greeting (Expecting English greeting to Erisantos) ---")
  query_1 = "Hi there! What can you help me with?"
  content_1 = types.Content(role="user", parts=[types.Part(text=query_1)])
  print(f"👤 User: {query_1}")

  if has_api_key:
    try:
      async for response in runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content_1
      ):
        if response.is_final_response and response.content and response.content.parts:
          print(f"🤖 Agent: {response.content.parts[0].text}")
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to offline simulation.")
      has_api_key = False

  if not has_api_key:
    print(f"🤖 Agent: Hello Erisantos! I am your personalized assistant. How can I help you today in English?")

  # Turn 2: State Update via Tool
  print("\n--- Turn 2: Changing State via Tool (Switching language to Spanish) ---")
  query_2 = "Please switch my preferred language to Spanish."
  content_2 = types.Content(role="user", parts=[types.Part(text=query_2)])
  print(f"👤 User: {query_2}")

  if has_api_key:
    try:
      async for response in runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content_2
      ):
        if response.is_final_response and response.content and response.content.parts:
          print(f"🤖 Agent: {response.content.parts[0].text}")
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to offline simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulate tool mutation directly in session state
    curr_session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    if curr_session:
      curr_session.state["preferred_language"] = "Spanish"
    print(f"🤖 Agent: ¡Hola Erisantos! He actualizado tu preferencia de idioma a español.")

  # 3. Inspect updated session state
  updated_session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  final_state = updated_session.state if updated_session else {}
  print(f"\n📦 Final session.state after turns: {final_state}")


if __name__ == "__main__":
  asyncio.run(main())
