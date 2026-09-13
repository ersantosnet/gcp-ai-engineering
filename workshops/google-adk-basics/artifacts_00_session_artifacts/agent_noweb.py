import asyncio
import os
from dotenv import load_dotenv
from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

load_dotenv()

APP_NAME = "artifacts_00_session_artifacts"
USER_ID = "user_001"
SESSION_ID = "session_001"
SAMPLE_FILE = os.path.join(os.path.dirname(__file__), "sample_contract.txt")


async def main(query: str = "According to the SLA contract, what is the penalty if uptime drops below 95%?"):
    """Demonstrates session-scoped file artifacts and dynamic loading offline."""
    # 1. Initialize session and artifact services
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    artifact_service = InMemoryArtifactService()

    # 2. Pre-load sample document into the session artifact store
    with open(SAMPLE_FILE, "r", encoding="utf-8") as f:
        contract_text = f.read()

    await artifact_service.save_artifact(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
        filename="sample_contract.txt",
        artifact=types.Part.from_text(text=contract_text),
    )
    print("✓ Successfully saved 'sample_contract.txt' to session artifact storage.")

    # 3. Create Runner wired to both session and artifact services
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
        artifact_service=artifact_service,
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
            print(f"Agent Response:\n{final_text}\n")


if __name__ == "__main__":
    asyncio.run(main())
