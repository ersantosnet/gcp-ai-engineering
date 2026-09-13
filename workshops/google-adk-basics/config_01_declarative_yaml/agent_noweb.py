import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "config_01_declarative_yaml"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def main(query: str = "My laptop is not connecting to Wi-Fi. How do I troubleshoot it?"):
    """Run declarative YAML-configured agent offline."""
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

    async for response in responses:
        if response.is_final_response:
            final_text = response.content.parts[0].text
            print(f"Agent Response (from YAML configuration):\n{final_text}\n")


if __name__ == "__main__":
    asyncio.run(main())
