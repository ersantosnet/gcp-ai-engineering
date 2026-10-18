"""Module: sandbox_00_agent_sandbox / agent_noweb.py

Demonstrates Agent Platform Sandbox profiles (`PYTHON_DATA_SCIENCE`, `SHELL`, `COMPUTER_USE`)
and isolated tool execution.
"""

import asyncio
from pathlib import Path
import sys
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))

from offline_llm import configure_adk_execution
from agent import SANDBOX_PROFILES, root_agent

load_dotenv()

APP_NAME = "agent_sandbox_app"
USER_ID = "secops_engineer"
SESSION_ID = "session_sandbox_01"


async def main(query: str = "Compute latency percentiles in the PYTHON_DATA_SCIENCE sandbox."):
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("🛡️ Running sandbox_00_agent_sandbox (Agent Platform Sandbox Varieties)")
  print(f"   Available Profiles: {sorted(SANDBOX_PROFILES.keys())}")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
  final_reply = ""
  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  ):
    for fc in event.get_function_calls():
      print(f"  🔒 [Sandbox Dispatch] {fc.name}({fc.args})")
    if event.content and event.content.parts and event.content.parts[0].text:
      final_reply = event.content.parts[0].text

  print(f"\n🤖 Sandbox Agent Response:\n{final_reply}")
  return final_reply


if __name__ == "__main__":
  asyncio.run(main())
