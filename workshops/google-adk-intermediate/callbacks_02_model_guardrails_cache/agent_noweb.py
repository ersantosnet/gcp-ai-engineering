import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "callbacks_02_model_guardrails_cache"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def query_agent(runner: Runner, query: str):
    print(f"\n---> User Query: '{query}'")
    content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
    responses = runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=content,
    )

    async for response in responses:
        if response.is_final_response:
            final_text = response.content.parts[0].text
            print(f"Agent Response:\n{final_text}\n")


async def main():
    """Demonstrates model callbacks: fast cache hits and token usage metrics."""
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

    print("=== Demo 1: Fast Cache Hit (before_model_callback short-circuit) ===")
    await query_agent(runner, "ping")

    print("\n=== Demo 2: Normal LLM Call with Token Telemetry (after_model_callback) ===")
    await query_agent(runner, "What is the difference between a process and a thread?")

    session = await session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
    print("Logged Session Token Metrics:", session.state.get("last_token_metrics"))


if __name__ == "__main__":
    asyncio.run(main())
