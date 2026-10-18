"""Module: skills_00_skill_toolset / agent_noweb.py

Demonstrates progressive skill discovery and loading via `SkillToolset` (`list_skills`, `load_skill`, `load_skill_resource`).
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
from agent import root_agent, skill_toolset

load_dotenv()

APP_NAME = "skills_toolset_app"
USER_ID = "sre_oncall"
SESSION_ID = "session_skills_01"


async def main(query: str = "Checkout payment error rate spiked to 3.5%. Load the SRE runbook skill and advise."):
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("📚 Running skills_00_skill_toolset (Progressive Skill Disclosure via SkillToolset)")
  print(f"{'='*70}")

  tools = await skill_toolset.get_tools()
  tool_names = [t.name for t in tools]
  print(f"  🛠️ SkillToolset Exposed Tools: {tool_names}")
  assert "list_skills" in tool_names and "load_skill" in tool_names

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
      print(f"  🔍 [Skill Tool Call] {fc.name}({fc.args})")
    if event.content and event.content.parts and event.content.parts[0].text:
      final_reply = event.content.parts[0].text

  print(f"\n🤖 SRE Commander Response:\n{final_reply}")
  return final_reply


if __name__ == "__main__":
  asyncio.run(main())
