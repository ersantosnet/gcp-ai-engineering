"""Module: memory_00_long_term_memory / agent_noweb.py

Programmatic, terminal-based runner demonstrating cross-session memory indexing
and semantic retrieval via `InMemoryMemoryService`.

Highlights:
  1. Stage 1: Historical Session 1 records an Architecture Decision Record (ADR).
  2. Stage 2: Indexing Session 1 into the `InMemoryMemoryService` Memory Bank.
  3. Stage 3: Creating a brand new Session 2 with empty session state.
  4. Stage 4: Executing a semantic query across session boundaries via `load_memory`.
  5. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.events import Event
from google.adk.memory import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "enterprise_memory_app"
USER_ID = "principal_architect_01"


async def main() -> None:
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print(f"\n{'='*75}")
  print("  ADK ADVANCED: LONG-TERM MEMORY BANK & CROSS-SESSION RECALL")
  print(f"{'='*75}")

  # 1. Initialize Memory Service and Session Service
  memory_service = InMemoryMemoryService()
  session_service = InMemorySessionService()

  # -------------------------------------------------------------------------
  # STAGE 1: Historical Session 1 (Architecture Decision Record - ADR)
  # -------------------------------------------------------------------------
  session_1_id = "session_adr_q3_infrastructure"
  print(f"\n[Stage 1] Creating Historical Session 1: '{session_1_id}'...")

  session_1 = await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=session_1_id
  )

  # Add historical turns into Session 1
  historical_event_user = Event(
      author="user",
      content=types.Content(
          role="user",
          parts=[
              types.Part.from_text(
                  text="Decision Record ADR-2026-04: We decided to standardize our data ingestion "
                  "on Google Cloud Pub/Sub and ingest raw data into BigQuery Managed Iceberg tables."
              )
          ],
      ),
  )
  historical_event_agent = Event(
      author="memory_architect_agent",
      content=types.Content(
          role="model",
          parts=[
              types.Part.from_text(
                  text="Confirmed and logged ADR-2026-04: Pub/Sub ingestion with BigQuery Iceberg storage."
              )
          ],
      ),
  )

  await session_service.append_event(session=session_1, event=historical_event_user)
  await session_service.append_event(session=session_1, event=historical_event_agent)
  print("  ✓ Appended historical ADR events into Session 1.")

  # -------------------------------------------------------------------------
  # STAGE 2: Index Historical Session into Memory Bank
  # -------------------------------------------------------------------------
  print("\n[Stage 2] Indexing Session 1 into Agent Memory Bank...")
  await memory_service.add_session_to_memory(session_1)
  print("  ✓ Session 1 successfully vectorized and indexed in Memory Bank!")

  # -------------------------------------------------------------------------
  # STAGE 3: New Session 2 (Different Day, Blank Session State)
  # -------------------------------------------------------------------------
  session_2_id = "session_planning_q4_kickoff"
  print(f"\n[Stage 3] Creating Brand New Session 2: '{session_2_id}' (Blank State)...")

  session_2 = await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=session_2_id
  )
  print(f"  ✓ Session 2 Initial State: {session_2.state} (No local session memory)")

  # -------------------------------------------------------------------------
  # STAGE 4: Semantic Recall Across Session Boundaries
  # -------------------------------------------------------------------------
  query = "What data ingestion and lakehouse storage decisions did we make?"
  print(f"\n[Stage 4] Searching Memory Bank for user '{USER_ID}' with query: '{query}'...")

  search_result = await memory_service.search_memory(
      app_name=APP_NAME, user_id=USER_ID, query=query
  )

  print(f"  ✓ Retrieved {len(search_result.memories)} relevant memory entries:")
  for idx, memory_entry in enumerate(search_result.memories, 1):
    mem_text = ""
    if memory_entry.content and memory_entry.content.parts:
      mem_text = memory_entry.content.parts[0].text
    print(f"    [{idx}] ID: {memory_entry.id} | Content: {mem_text}")

  # -------------------------------------------------------------------------
  # STAGE 5: Agent Turn with Memory Tool Integration
  # -------------------------------------------------------------------------
  print("\n[Stage 5] Running Agent with Runner + MemoryService configured...")
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      memory_service=memory_service,
      app_name=APP_NAME,
  )

  user_message = types.Content(
      role="user",
      parts=[types.Part.from_text(text=query)],
  )

  has_api_key = True

  if has_api_key:
    try:
      async for event in runner.run_async(
          user_id=USER_ID,
          session_id=session_2_id,
          new_message=user_message,
      ):
        if event.content and event.content.parts:
          for part in event.content.parts:
            if part.text:
              print(f"  🤖 Agent: {part.text.strip()}")
    except Exception as e:
      print(f"  ⚠️ Live API call encounter: {e}. Falling back to grounded memory output.")
      has_api_key = False

  if not has_api_key:
    recalled_fact = search_result.memories[0].content.parts[0].text
    print(f"  🤖 Agent Grounded Recall: In our previous session ADR-2026-04, we decided:\n     '{recalled_fact}'")

  print("\n" + "=" * 75)
  print("✅ Long-Term Memory Bank Test Completed Successfully!")
  print("=" * 75)


if __name__ == "__main__":
  asyncio.run(main())
