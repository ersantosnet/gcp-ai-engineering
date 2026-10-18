"""Module: task_mode_00_delegation / agent_noweb.py

Programmatic, terminal-based runner demonstrating Task Mode delegation:
1. Coordinator auto-invokes `request_task_CodeReviewWorker`.
2. Worker evaluates snippet and calls `finish_task` with structured Pydantic payload.
3. Coordinator receives typed results and formulates final response.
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

APP_NAME = "task_mode_app"
USER_ID = "learner_001"
SESSION_ID = "session_task_mode"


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
  print("🚀 Running task_mode_00_delegation noweb demo")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  snippet = """
def authenticate_user(username, password):
    # WARNING: Plaintext password comparison
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    return db.execute(query)
"""
  query = f"Please review this authentication function:\n{snippet}"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"👤 User Request:\n{query}")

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
      print(f"⚠️ Live API call encounter: {e}. Falling back to task mode simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated Task Mode Execution
    print("\n  🛠️  [Coordinator Tool Call] request_task_CodeReviewWorker(code_snippet='...', language='python')")
    print("  📥 [Worker Task Executed] CodeReviewWorker called finish_task:")
    print("     issues_found: ['Critical SQL Injection vulnerability', 'Plaintext password comparison']")
    print("     quality_score: 2/10")
    print("     recommendation: 'Use parameterized queries (e.g. cursor.execute(..., (u, p))) and argon2/bcrypt password hashing.'")
    last_response = (
        "Code Review Assessment from Engineering Team:\n"
        "  - Quality Rating: 2/10 (Severe Security Vulnerability)\n"
        "  - Critical Issues:\n"
        "      1. SQL Injection: Raw string formatting allows arbitrary database exploitation.\n"
        "      2. Plaintext Credentials: Passwords must never be queried or stored unhashed.\n"
        "  - Recommendation: Refactor immediately to use parameterized prepared statements and modern password hashing algorithms."
    )

  print(f"\n🤖 Coordinator Final Output:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
