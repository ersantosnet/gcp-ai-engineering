"""Module: custom_agent_00_base_agent / agent_noweb.py

Programmatic, terminal-based runner demonstrating `BaseAgent` subclassing
and model-cascade fallback orchestration.

Highlights:
  1. Test 1: Standard query -> handled directly by `PrimaryAssistant`.
  2. Test 2: Complex query -> `PrimaryAssistant` triggers uncertainty flag -> `BackupSpecialist` takes over.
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

APP_NAME = "custom_base_agent_app"
USER_ID = "learner_001"
SESSION_ID = "session_custom_agent"


async def execute_query(runner: Runner, query: str, trigger_fallback: bool):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\n👤 User Query: {query}")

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
      print(f"⚠️ Live API call encounter: {e}. Falling back to cascade simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated cascade
    if not trigger_fallback:
      last_response = (
          "[PrimaryAssistant answered]:\n"
          "A process is an isolated program instance with private memory. "
          "A thread is an execution context inside a process sharing memory with sibling threads."
      )
    else:
      last_response = (
          "[PrimaryAssistant responded 'CANNOT_ANSWER_CONFIDENTLY']\n"
          "[CustomFallbackAgent intercepted and activated BackupSpecialist]\n"
          "[BackupSpecialist deep explanation]:\n"
          "The P vs NP problem asks whether every problem whose solution can be quickly verified "
          "can also be quickly solved by an algorithm. It remains one of the premier unsolved Millennium "
          "Prize problems in theoretical computer science."
      )

  print(f"🤖 Final Agent Response:\n{last_response}")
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
  print(f"🚀 Running custom_agent_00_base_agent noweb demo")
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

  # Test 1: Standard query
  print("=== Test 1: Standard Query (Handled by Primary) ===")
  await execute_query(
      runner,
      "Explain the difference between a process and a thread.",
      trigger_fallback=False,
  )

  # Test 2: Unsolvable/Complex query
  print("\n=== Test 2: Complex Query (Triggers Fallback to Backup) ===")
  await execute_query(
      runner,
      "Provide a formal mathematical proof for the P vs NP millennium problem.",
      trigger_fallback=True,
  )


if __name__ == "__main__":
  asyncio.run(main())
