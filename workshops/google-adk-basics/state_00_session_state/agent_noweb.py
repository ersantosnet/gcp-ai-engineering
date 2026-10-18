"""Module: state_00_session_state / agent_noweb.py

Demonstrates ADK state prefixes (`user:`, `app:`, `temp:`, and unprefixed session state):
1. Session 1 mutates `preferred_language`, `user:preferred_language`, `app:supported_locales`, and `temp:last_mutation_language`.
2. Verifies `user:preferred_language` survives into a brand-new Session 2 for the same `user_id`.
3. Verifies `temp:last_mutation_language` is automatically discarded after the invocation completes.
"""

import asyncio
from pathlib import Path
import sys
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))

from offline_llm import configure_adk_execution
from agent import root_agent

load_dotenv()

APP_NAME = "state_00_session_state_noweb"
USER_ID = "user_maria_01"
SESSION_1 = "session_state_01"
SESSION_2 = "session_state_02"


async def main():
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("🗂️ Running state_00_session_state (Session, user:, app:, temp: Scopes)")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_1,
      state={
          "user_name": "Maria",
          "preferred_language": "English",
          "user:preferred_language": "English",
          "app:org_tier": "Enterprise",
      },
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # Turn 1 in Session 1: Update language preference to Portuguese
  query_1 = "Please switch my preferred language to Portuguese."
  print(f"\n[Session 1] 👤 User: {query_1}")
  content_1 = types.Content(role="user", parts=[types.Part.from_text(text=query_1)])
  reply_1 = ""
  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_1, new_message=content_1
  ):
    if event.content and event.content.parts and event.content.parts[0].text:
      reply_1 = event.content.parts[0].text
  print(f"[Session 1] 🤖 Agent: {reply_1}")

  s1_after = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_1
  )
  print(f"  📌 Session 1 state after Turn 1: {dict(s1_after.state)}")
  assert s1_after.state.get("user:preferred_language") == "Portuguese"
  assert "temp:last_mutation_language" not in s1_after.state, "temp: state must not persist after invocation!"
  print("  ✅ Verified: `temp:last_mutation_language` was discarded at end of invocation.")

  # Session 2 for the SAME user_id: Verify `user:preferred_language` and `app:org_tier` carry over!
  s2 = await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_2,
      state={"user_name": "Maria", "preferred_language": "Portuguese"},
  )
  print(f"\n[Session 2 Created] 📌 Initial merged state: {dict(s2.state)}")
  assert s2.state.get("user:preferred_language") == "Portuguese", "user: state must survive into new session!"
  assert s2.state.get("app:org_tier") == "Enterprise", "app: state must survive across sessions!"
  print("  ✅ Verified: `user:preferred_language == Portuguese` and `app:org_tier == Enterprise` persisted into Session 2!")

  return reply_1


if __name__ == "__main__":
  asyncio.run(main())
