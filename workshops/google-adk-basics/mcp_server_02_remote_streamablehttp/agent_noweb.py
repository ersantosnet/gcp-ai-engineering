import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent, toolset

load_dotenv()

APP_NAME = "mcp_server_02_remote_streamablehttp"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def main(query: str = "How is the weather in London right now?"):
    """Run the remote MCP Streamable HTTP agent offline.
    Note: Ensure server.py is running first: python server.py
    """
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
    try:
        responses = runner.run_async(
            user_id=USER_ID,
            session_id=SESSION_ID,
            new_message=content,
        )

        async for response in responses:
            if response.is_final_response:
                final_text = response.content.parts[0].text
                print(f"Agent Response:\n{final_text}\n")
    finally:
        await toolset.close()


if __name__ == "__main__":
    asyncio.run(main())
