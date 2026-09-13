import asyncio
import time
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "tools_05_parallel_tool_calling"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def main(
    query: str = (
        "Good morning! Can you give me the weather in New York, "
        "the stock price of GOOGL, and the status of flight AA100?"
    )
):
    """Demonstrates single-turn parallel tool calling with latency benchmarking."""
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

    print(f"Compound User Query:\n'{query}'\n")

    start_time = time.time()
    content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
    responses = runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=content,
    )

    async for response in responses:
        if response.is_final_response:
            final_text = response.content.parts[0].text if response.content and response.content.parts else ""
            print(f"\nAgent Final Response:\n{final_text}\n")

    elapsed = time.time() - start_time
    print(f"⏱️ Total Wall-Clock Time: {elapsed:.2f}s (All 3 tools executed concurrently!)")


if __name__ == "__main__":
    asyncio.run(main())
