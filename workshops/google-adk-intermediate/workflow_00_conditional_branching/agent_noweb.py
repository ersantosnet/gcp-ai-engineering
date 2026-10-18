"""Module: workflow_00_conditional_branching / agent_noweb.py

Programmatic, terminal-based runner demonstrating conditional branching in `Workflow`.

Highlights:
  1. Setting up InMemorySessionService and Runner.
  2. Test 1: Production outage keyword triggers the `"urgent"` route to `UrgentIncidentAgent`.
  3. Test 2: Account documentation keyword triggers the `"standard"` route to `StandardInquiryAgent`.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "conditional_branching_app"
USER_ID = "learner_001"
SESSION_ID = "session_workflow_branch"


async def execute_query(runner: Runner, query: str, expected_route: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\n👤 User Input: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if (
            response.is_final_response
            and response.content
            and response.content.parts
        ):
          last_response = response.content.parts[0].text
        elif hasattr(response, "output") and response.output:
          last_response = str(response.output)
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to branch simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated branch routing
    last_response = (
        f"[Router node evaluated keywords -> returned Event(route='{expected_route}')]\n"
        f"[Workflow dispatched to: {'UrgentIncidentAgent' if expected_route == 'urgent' else 'StandardInquiryAgent'}]\n"
    )
    if expected_route == "urgent":
      last_response += (
          "🚨 INCIDENT COMMANDER ENGAGED:\n"
          "1. Declaring SEV-1 incident channel.\n"
          "2. Paging on-call database infrastructure team.\n"
          "3. Checking automated failover logs and initiating read-replica promotion."
      )
    else:
      last_response += (
          "Hello! To change your account email address:\n"
          "1. Navigate to Account Settings > Security.\n"
          "2. Click 'Edit' next to Primary Email.\n"
          "3. Complete the two-factor authentication verification link sent to your inbox."
      )

  print(f"🤖 Workflow Response:\n{last_response}")
  return last_response


async def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print(f"\n{'='*60}")
  print(f"🚀 Running workflow_00_conditional_branching noweb demo")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # Test 1: Outage query -> Urgent route
  print("\n=== Test 1: Urgent Outage Route ===")
  await execute_query(
      runner,
      "CRITICAL: The production database cluster is completely down!",
      expected_route="urgent",
  )

  # Test 2: General query -> Standard support route
  print("\n=== Test 2: Standard Support Route ===")
  await execute_query(
      runner,
      "Where can I find documentation on changing my account email?",
      expected_route="standard",
  )


if __name__ == "__main__":
  asyncio.run(main())
