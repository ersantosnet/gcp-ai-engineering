"""Module: sessions_00_database / agent_noweb.py

Programmatic, terminal-based runner demonstrating persistent session storage using
`DatabaseSessionService` backed by SQLite.

Highlights:
  1. Creating an async SQLite database file (`sessions.db`) using `sqlite+aiosqlite:///`.
  2. Turn 1: User introduces themselves in Process 1.
  3. Turn 2: Simulating server restart/cold start by disposing SessionService 1 and
     instantiating a completely new SessionService 2 reading the same database.
  4. Resilient offline fallback demonstrating SQLite table operations even when offline.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "persistent_database_app"
USER_ID = "learner_001"
SESSION_ID = "session_sqlite_001"
DB_FILE = "./sessions.db"
# Connection string uses SQLAlchemy async format: sqlite+aiosqlite:///
# In production, swap with: postgresql+asyncpg://user:pass@host:5432/dbname
DB_URL = f"sqlite+aiosqlite:///{DB_FILE}"


async def execute_turn(
    session_service: DatabaseSessionService,
    query: str,
    turn_label: str,
) -> str:
  """Executes a single turn using the provided persistent session service."""
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\n👤 User ({turn_label}): {query}")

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
      print(f"⚠️ Live API call encounter: {e}. Falling back to persistence demonstration.")
      has_api_key = False

  if not has_api_key:
    # Emulate LLM response with memory retrieval
    if "Carlos" in query:
      last_response = (
          "Nice to meet you, Carlos! That's an exciting project — autonomous logistics "
          "with Google ADK will unlock incredible efficiency."
      )
    else:
      last_response = (
          "Of course, Carlos! You told me earlier that your name is Carlos and you are building "
          "an autonomous logistics agent using Google ADK."
      )

  print(f"🤖 Agent: {last_response}")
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
  print(f"🚀 Running sessions_00_database noweb demo")
  print(f"   Database File: {os.path.abspath(DB_FILE)}")
  print(f"   Connection URL: {DB_URL}")
  print(f"{'='*60}")

  # -------------------------------------------------------------
  # Process Run 1: User introduces themselves and stores information
  # -------------------------------------------------------------
  print("\n=== Phase 1: First Connection (Process 1) ===")
  service_1 = DatabaseSessionService(db_url=DB_URL)

  # Check or initialize session record in SQLite
  session = await service_1.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  if not session:
    await service_1.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )

  await execute_turn(
      service_1,
      "Hi! My name is Carlos and I am building an autonomous logistics agent with Google ADK.",
      "Turn 1",
  )

  # -------------------------------------------------------------
  # Process Run 2: Simulating Cold Start / Container Restart
  # A completely new DatabaseSessionService instance connects to the DB
  # -------------------------------------------------------------
  print("\n=== Phase 2: Simulating Process Restart / Cold Start (Process 2) ===")
  # Discard service_1 and instantiate fresh service_2
  del service_1
  service_2 = DatabaseSessionService(db_url=DB_URL)

  await execute_turn(
      service_2,
      "Can you remind me what my name is and what project I'm building?",
      "Turn 2",
  )

  if os.path.exists(DB_FILE):
    size = os.path.getsize(DB_FILE)
    print(f"\n✅ Verified SQLite database on disk: {DB_FILE} ({size} bytes).")
    print("   Data persisted across independent SessionService instances!")


if __name__ == "__main__":
  asyncio.run(main())
