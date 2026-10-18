"""Module: parallel_agent_01_workflow / agent_noweb.py

Programmatic runner demonstrating ADK 2.0 `Workflow` fan-out across 3 concurrent
research branches and barrier synchronization via `JoinNode`.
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
from agent import root_agent

load_dotenv()

APP_NAME = "parallel_workflow_app"
USER_ID = "learner_001"
SESSION_ID = "session_parallel_workflow_01"


async def main(query: str = "Generate our Q4 sustainability and clean-tech briefing."):
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("⚡ Running parallel_agent_01_workflow (Workflow Fan-Out + JoinNode)")
  print(f"   Inbound Query: {query}")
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
  joined_branches = {}
  final_text = ""

  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  ):
    if isinstance(getattr(event, "output", None), dict) and len(event.output) == 3:
      joined_branches = event.output
      print(f"  🔗 [JoinNode Barrier] Joined {len(joined_branches)} parallel branches: {sorted(joined_branches.keys())}")
    elif event.content and event.content.parts and event.content.parts[0].text:
      final_text = event.content.parts[0].text
      print(f"  📤 [{event.author}]: {final_text.splitlines()[0]}")

  assert len(joined_branches) == 3, f"Expected 3 joined branches, got {joined_branches}"
  print(f"\n🤖 Final Synthesized Briefing:\n{final_text}")
  return final_text


if __name__ == "__main__":
  asyncio.run(main())
