import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "tools_04_long_running_async"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def main(query: str = "Please migrate the 'analytics_dw' database to BigQuery."):
    """Demonstrates LongRunningFunctionTool execution and turn suspension."""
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

    print(f"User Query: {query}\n")

    content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
    responses = runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=content,
    )

    is_paused = False
    async for event in responses:
        # Check if the event signals an asynchronous long-running operation
        if getattr(event, "long_running_tool_ids", None):
            is_paused = True
            print(f"⏸️ [PAUSED] Execution paused for asynchronous long-running tool(s): {event.long_running_tool_ids}")
        
        if event.is_final_response:
            final_text = event.content.parts[0].text if event.content and event.content.parts else ""
            print(f"Agent Final Output:\n{final_text}\n")

    if is_paused:
        print("💡 The runner successfully detected the long-running operation and yielded control.")


if __name__ == "__main__":
    asyncio.run(main())
