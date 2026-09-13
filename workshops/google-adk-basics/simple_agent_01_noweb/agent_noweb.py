import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "simple_agent_01_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def ask_agent(runner: Runner, query: str):
    """Sends a query to the agent within the existing session and prints the response."""
    print(f"\nUser: {query}")
    content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
    
    responses = runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=content,
    )
    
    async for response in responses:
        if response.is_final_response:
            final_text = response.content.parts[0].text
            print(f"Agent: {final_text}")


async def main():
    """Demonstrates multi-turn conversation memory using InMemorySessionService."""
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

    print("=== Multi-Turn Offline Session Demo ===")
    await ask_agent(runner, "Hello! My name is Alice.")
    await ask_agent(runner, "What is the square root of 144?")
    await ask_agent(runner, "Do you remember my name?")


if __name__ == "__main__":
    asyncio.run(main())
