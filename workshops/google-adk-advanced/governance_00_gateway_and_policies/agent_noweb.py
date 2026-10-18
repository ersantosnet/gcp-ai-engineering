"""Module: governance_00_gateway_and_policies / agent_noweb.py

Demonstrates Agent Gateway & Policy Engine enforcement blocking an out-of-policy
$1,200 refund via `before_tool_callback`.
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
from agent import POLICY_ENGINE_RULES, root_agent

load_dotenv()

APP_NAME = "governance_gateway_app"
USER_ID = "support_rep_01"
SESSION_ID = "session_gov_01"


async def main(query: str = "Please issue a $1,200.00 refund to customer CUST-1001 in us-central1."):
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("🏛️ Running governance_00_gateway_and_policies (Agent Gateway & Policy Engine)")
  print(f"   Active NLC Policy: {POLICY_ENGINE_RULES['nlc_constraint']}")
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
  blocked_response = None
  final_reply = ""
  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  ):
    for fr in event.get_function_responses():
      print(f"  🛑 [Policy Engine Decision]: {fr.response}")
      blocked_response = fr.response
    if event.content and event.content.parts and event.content.parts[0].text:
      final_reply = event.content.parts[0].text

  assert blocked_response and blocked_response.get("status") == "BLOCKED_BY_POLICY_ENGINE"
  print(f"\n🤖 Governed Agent Response:\n{final_reply}")
  return final_reply


if __name__ == "__main__":
  asyncio.run(main())
