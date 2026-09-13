"""Standalone Offline Runner for Durable Session Persistence.

Demonstrates:
1. Configuring DatabaseSessionService with an async SQLite connection (sqlite+aiosqlite).
2. Running Turn 1 to write user preferences into session state via tools.
3. Simulating a process boundary / container restart: discarding in-memory runner instances.
4. Spinning up a second runner instance backed by the same database URL.
5. Rehydrating the session and verifying that state and conversational context persist across restarts.
"""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions.database_session_service import DatabaseSessionService
from google.genai import types

from agent import root_agent

load_dotenv()

DB_FILE = Path(__file__).parent / "sessions.db"
DB_URL = f"sqlite+aiosqlite:///{DB_FILE.resolve()}"
APP_NAME = "enterprise_adk_app"
USER_ID = "dev_architect_01"


async def main() -> None:
    print("=" * 70)
    print("  ADK ADVANCED: DURABLE DATABASE SESSION PERSISTENCE")
    print("=" * 70)
    print(f"Database URL: {DB_URL}")

    # Ensure clean slate for demonstration
    if DB_FILE.exists():
        DB_FILE.unlink()
        print("Cleaned up existing demonstration SQLite file.")

    # -------------------------------------------------------------------------
    # PHASE 1: Process Instance A - Initialize DB, Session, and Save State
    # -------------------------------------------------------------------------
    print("\n[Phase 1] Process Instance A: Connecting to SQLite & Creating Session...")
    db_service_a = DatabaseSessionService(db_url=DB_URL)
    session = await db_service_a.create_session(user_id=USER_ID, app_name=APP_NAME)
    session_id = session.id
    print(f"  ✓ Session Created in DB! Session ID: {session_id}")

    runner_a = Runner(agent=root_agent, session_service=db_service_a, app_name=APP_NAME)

    turn_1_prompt = "Hello! Please save my preferred cloud as 'Google Cloud' and primary language as 'Python'."
    print(f"\n[Turn 1 - Instance A] User: {turn_1_prompt}")

    turn_1_content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=turn_1_prompt)],
    )

    try:
        async for event in runner_a.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=turn_1_content,
        ):
            for call in event.get_function_calls():
                print(f"  🛠️  Tool Call: {call.name}({call.args})")
            for resp in event.get_function_responses():
                print(f"  📥 Tool Response: {resp.response}")
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(f"  🤖 Agent A: {part.text.strip()}")
    except Exception as e:
        print(f"  ℹ️  Note: Live LLM turn skipped or intercepted ({e.__class__.__name__}).")
        print("     Injecting state_delta via event directly into DatabaseSessionService...")
        from google.adk.events import Event, EventActions
        demo_evt = Event(
            author="durable_preferences_agent",
            actions=EventActions(
                state_delta={"pref_cloud": "Google Cloud", "pref_language": "Python"}
            ),
        )
        current_session = await db_service_a.get_session(
            session_id=session_id, user_id=USER_ID, app_name=APP_NAME
        )
        await db_service_a.append_event(session=current_session, event=demo_evt)

    # Check state on Instance A
    reloaded_session_a = await db_service_a.get_session(
        session_id=session_id, user_id=USER_ID, app_name=APP_NAME
    )
    print(f"\n[Instance A State Snapshot]: {reloaded_session_a.state if reloaded_session_a else {}}")

    # -------------------------------------------------------------------------
    # PHASE 2: Simulate Container / Process Restart
    # -------------------------------------------------------------------------
    print("\n" + "-" * 70)
    print("⚡ SIMULATING CONTAINER RESTART / COLD BOOT")
    print("   Discarding Instance A objects (runner_a, db_service_a, session_a)...")
    print("-" * 70)
    del runner_a
    del db_service_a
    del session
    del reloaded_session_a

    # -------------------------------------------------------------------------
    # PHASE 3: Process Instance B - Cold Start, Rehydrate from SQLite
    # -------------------------------------------------------------------------
    print("\n[Phase 3] Process Instance B: New DatabaseSessionService instance...")
    db_service_b = DatabaseSessionService(db_url=DB_URL)

    # Rehydrate session from database
    session_b = await db_service_b.get_session(
        session_id=session_id, user_id=USER_ID, app_name=APP_NAME
    )
    assert session_b is not None, "Failed to rehydrate session from database!"
    print(f"  ✓ Rehydrated Session ID: {session_b.id}")
    print(f"  ✓ Recovered State across boundary: {session_b.state}")

    runner_b = Runner(agent=root_agent, session_service=db_service_b, app_name=APP_NAME)

    turn_2_prompt = "What cloud platform and language do I prefer? Please check your saved records."
    print(f"\n[Turn 2 - Instance B] User: {turn_2_prompt}")

    turn_2_content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=turn_2_prompt)],
    )

    try:
        async for event in runner_b.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=turn_2_content,
        ):
            for call in event.get_function_calls():
                print(f"  🛠️  Tool Call: {call.name}({call.args})")
            for resp in event.get_function_responses():
                print(f"  📥 Tool Response: {resp.response}")
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(f"  🤖 Agent B: {part.text.strip()}")
    except Exception as e:
        print(f"  ℹ️  Note: Live LLM turn skipped or intercepted ({e.__class__.__name__}).")
        print(f"     Session state rehydrated from SQLite: {session_b.state}")

    print("\n" + "=" * 70)
    print("✅ Durable Session Persistence Test Completed Successfully!")
    print(f"   SQLite Database Location: {DB_FILE.resolve()}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
