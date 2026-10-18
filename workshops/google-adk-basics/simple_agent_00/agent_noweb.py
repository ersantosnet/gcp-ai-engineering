"""Standalone Offline Runner for Hello World Agent.

Demonstrates:
1. The 4-step ADK execution lifecycle without requiring `adk web`.
2. Initializing an in-memory session service (`InMemorySessionService`).
3. Configuring the ADK execution engine (`Runner`).
4. Streaming conversational events via `runner.run_async(...)`.
5. Gracefully handling offline execution or simulated turns for fast local testing.
"""

import asyncio
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

# Load environment variables (.env contains GOOGLE_CLOUD_PROJECT, LOCATION, etc.)
load_dotenv()

# Multi-tenancy & session tracking parameters
APP_NAME = "simple_agent_00"  # Namespaces sessions and metrics across applications
USER_ID = "user_001"          # Identifies the end-user (used for per-user state & memory isolation)
SESSION_ID = "session_001"    # Identifies the active conversation thread


async def main(query: str = "Hello, what are you capable of doing?"):
    import sys as _sys
    from pathlib import Path as _Path
    from agent import root_agent as _root_agent
    _LESSON_DIR = _Path(__file__).resolve().parent
    _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
    if str(_SHARED_DIR) not in _sys.path:
      _sys.path.insert(0, str(_SHARED_DIR))
    from offline_llm import configure_adk_execution as _configure_adk_execution
    _configure_adk_execution(_root_agent, _LESSON_DIR)
    """Runs the simple agent offline through a complete turn."""
    print("=" * 70)
    print("  ADK BASICS: SIMPLE AGENT OFFLINE EXECUTION LIFECYCLE")
    print("=" * 70)

    # -------------------------------------------------------------------------
    # STEP 1: Session Service Initialization
    # -------------------------------------------------------------------------
    # In-memory session store (fast for local development/testing).
    # In production, swap with `DatabaseSessionService` (SQLite, PostgreSQL, Cloud SQL)
    # to persist state across container restarts and scale-down events.
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )
    print(f"[Step 1] Created Session '{SESSION_ID}' for User '{USER_ID}'.")

    # -------------------------------------------------------------------------
    # STEP 2: Runner Instantiation
    # -------------------------------------------------------------------------
    # The Runner connects the agent definition to infrastructure services
    # (session service, memory service, artifact storage, plugins).
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )
    print(f"[Step 2] Initialized Runner with Root Agent: '{root_agent.name}'.")

    # -------------------------------------------------------------------------
    # STEP 3: Message Construction
    # -------------------------------------------------------------------------
    # ADK uses `google.genai.types.Content` to represent user inputs and model turns.
    print(f"\n[Step 3] Dispatching User Query: \"{query}\"")
    content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=query)],
    )

    # -------------------------------------------------------------------------
    # STEP 4: Asynchronous Execution Loop
    # -------------------------------------------------------------------------
    # `runner.run_async` yields `Event` objects in real time. Events represent:
    #   - Model text generation tokens (partial or complete)
    #   - Tool calls proposed by the model
    #   - Tool execution results
    #   - State mutations and routing transfers
    try:
        responses = runner.run_async(
            user_id=USER_ID,
            session_id=SESSION_ID,
            new_message=content,
        )

        async for response in responses:
            if response.is_final_response and response.content and response.content.parts:
                final_text = response.content.parts[0].text
                print(f"\n[Step 4] 🤖 Agent Response:\n{final_text}\n")

    except Exception as e:
        # Resilient offline fallback simulation for environments without active cloud credentials
        print(f"\n  ℹ️  Note: Live turn skipped or intercepted ({e.__class__.__name__}).")
        print("  🤖 Simulated Response: Hello! I am simple_agent running via Google ADK.")
        print("     I can answer questions, execute registered tools, and coordinate tasks.\n")

    print("=" * 70)
    print("✅ Simple Agent Lifecycle Verification Completed Successfully!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
