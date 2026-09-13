"""Offline (no-web) runner for sessions_00_database.

Demonstrates DatabaseSessionService with an SQLite backend.
Simulates an application restart: Turn 1 stores conversation history to disk;
Turn 2 initializes a fresh runner/session service and successfully recalls facts
from the persistent SQLite database.
"""

import asyncio
import os
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

load_dotenv()

APP_NAME = "persistent_database_app"
USER_ID = "user_001"
SESSION_ID = "persistent_session_001"
DB_FILE = "./sessions.db"
DB_URL = f"sqlite+aiosqlite:///{DB_FILE}"


def get_agent():
  return LlmAgent(
      name="persistent_companion_agent",
      model="gemini-2.5-flash",
      description="A helpful assistant that remembers details across persistent sessions",
      instruction=(
          "You are a helpful assistant. Remember details the user shares with you "
          "(such as their preferences, names, projects) and reference them naturally."
      ),
  )


async def execute_turn(
    session_service: DatabaseSessionService, query: str
) -> str:
  """Executes a single turn using the provided persistent session service."""
  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      last_response = response.content.parts[0].text

  print(f"Agent: {last_response}")
  return last_response


async def main():
  print(f"Using persistent SQLite database at: {DB_FILE}")

  # -------------------------------------------------------------
  # Process Run 1: User introduces themselves and stores information
  # -------------------------------------------------------------
  print("\n=== Process Run 1: First Conversation ===")
  service_1 = DatabaseSessionService(db_url=DB_URL)

  # Get or create session in the SQLite database
  session = await service_1.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  if not session:
    await service_1.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )

  await execute_turn(
      service_1,
      "Hi! My name is Carlos and I am building an autonomous logistics agent"
      " with Google ADK.",
  )

  # -------------------------------------------------------------
  # Process Run 2: Simulating cold start / application restart
  # A completely new DatabaseSessionService connection reads from sessions.db
  # -------------------------------------------------------------
  print("\n=== Process Run 2: Simulating Server Restart (New Process) ===")
  service_2 = DatabaseSessionService(db_url=DB_URL)

  await execute_turn(
      service_2,
      "Can you remind me what my name is and what project I'm building?",
  )

  # Cleanup local SQLite file after demonstration (comment out to inspect with sqlite3)
  if os.path.exists(DB_FILE):
    print(f"\nDatabase file verified on disk: {DB_FILE} (size: {os.path.getsize(DB_FILE)} bytes)")


if __name__ == "__main__":
  asyncio.run(main())
