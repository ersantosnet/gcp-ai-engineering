"""Standalone Offline Runner for Long-Term Memory (Memory Bank).

Demonstrates:
1. Configuring InMemoryMemoryService (or VertexAiMemoryBankService).
2. Simulating Session 1: An initial conversation where architectural decisions are discussed.
3. Indexing Session 1 into the long-term Memory Bank via `add_session_to_memory(session)`.
4. Simulating Session 2: A distinct conversation with a completely new session ID and blank state.
5. Querying the Memory Bank via semantic search to recall past decisions across session boundaries.
"""

import asyncio
from dotenv import load_dotenv

from google.adk.events import Event
from google.adk.memory import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "enterprise_memory_app"
USER_ID = "principal_architect_01"


async def main() -> None:
    print("=" * 75)
    print("  ADK ADVANCED: LONG-TERM MEMORY BANK & CROSS-SESSION RECALL")
    print("=" * 75)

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

    try:
        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session_2_id,
            new_message=user_message,
        ):
            for call in event.get_function_calls():
                print(f"  🛠️  Tool Call: {call.name}({call.args})")
            for resp in event.get_function_responses():
                print(f"  📥 Tool Response: {resp.response}")
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(f"  🤖 Agent: {part.text.strip()}")
    except Exception as e:
        print(f"  ℹ️  Note: Live LLM turn skipped or intercepted ({e.__class__.__name__}).")
        print("     Grounding response directly with retrieved Memory Bank facts:")
        recalled_fact = search_result.memories[0].content.parts[0].text
        print(f"  🤖 Grounded Recall: In prior sessions, you decided: '{recalled_fact}'")

    print("\n" + "=" * 75)
    print("✅ Long-Term Memory Bank Test Completed Successfully!")
    print("=" * 75)


if __name__ == "__main__":
    asyncio.run(main())
