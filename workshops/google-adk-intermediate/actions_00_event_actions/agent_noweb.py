import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "actions_00_event_actions"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def run_query(runner: Runner, query: str):
    print(f"\n---> User: '{query}'")
    content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
    responses = runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=content,
    )

    async for response in responses:
        if response.is_final_response:
            final_text = response.content.parts[0].text if response.content and response.content.parts else ""
            print(f"Agent Final Output:\n{final_text}\n")


async def main():
    """Demonstrates EventActions: skip_summarization and escalate."""
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )

    print("=== Demo 1: Direct Raw Payload (skip_summarization=True) ===")
    await run_query(runner, "Give me the telemetry for cluster PROD-US-EAST.")

    print("\n=== Demo 2: Programmatic Escalation (escalate=True) ===")
    await run_query(runner, "Major database outage detected in datacenter 3! Escalate immediately.")


if __name__ == "__main__":
    asyncio.run(main())
