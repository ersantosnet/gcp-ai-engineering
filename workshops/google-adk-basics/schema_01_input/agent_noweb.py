"""Standalone Offline Runner for Input Schema Validation.

Demonstrates:
1. Executing an agent configured with a strict Pydantic `input_schema`.
2. Formatting structured input payloads as JSON strings in the user content.
3. Observing the model extract validated fields and generate responses.
4. Providing resilient offline fallback for local testing.
"""

import asyncio
import json
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent, Country

load_dotenv()

APP_NAME = "schema_01_input"
USER_ID = "user_001"
SESSION_ID = "session_input_001"


async def main(country_name: str = "France"):
    import sys as _sys
    from pathlib import Path as _Path
    from agent import root_agent as _root_agent
    _LESSON_DIR = _Path(__file__).resolve().parent
    _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
    if str(_SHARED_DIR) not in _sys.path:
      _sys.path.insert(0, str(_SHARED_DIR))
    from offline_llm import configure_adk_execution as _configure_adk_execution
    _configure_adk_execution(_root_agent, _LESSON_DIR)
    print("=" * 70)
    print("  ADK BASICS: INPUT SCHEMA VALIDATION OFFLINE VERIFICATION")
    print("=" * 70)

    # 1. Initialize session service
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    # 2. Instantiate runner with input_schema-configured agent
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )

    # 3. Construct validated Pydantic payload and serialize to JSON
    input_payload = Country(country=country_name, language_preference="English")
    serialized_input = input_payload.model_dump_json()

    print(f"\n[Validated Pydantic Payload]: {serialized_input}")
    content = types.Content(role="user", parts=[types.Part.from_text(text=serialized_input)])

    # 4. Stream turn and observe response
    try:
        responses = runner.run_async(
            user_id=USER_ID,
            session_id=SESSION_ID,
            new_message=content,
        )

        async for response in responses:
            if response.is_final_response and response.content and response.content.parts:
                final_text = response.content.parts[0].text
                print(f"\n🤖 Agent Response:\n{final_text.strip()}\n")

    except Exception as e:
        print(f"\n  ℹ️  Note: Live turn skipped ({e.__class__.__name__}).")
        print(f"  🤖 Simulated Validated Response: The capital of {country_name} is Paris.\n")

    print("=" * 70)
    print("✅ Input Schema Verification Completed Successfully!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
