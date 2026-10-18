"""Module: sequential_agent_00_workflow / agent_noweb.py

Programmatic, terminal-based runner demonstrating graph-based execution with `Workflow`
and edge traversals.

Highlights:
  1. Setting up InMemorySessionService and Runner with `Workflow`.
  2. Observing graph transition: START -> create_essay_agent -> review_essay_agent.
  3. Verifying output state key storage: `essay_output`.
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

APP_NAME = "sequential_workflow_app"
USER_ID = "learner_001"
SESSION_ID = "session_workflow_00"


async def main(topic: str = "The impact of autonomous agents on cloud engineering"):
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
  print(f"🚀 Running sequential_agent_00_workflow noweb demo")
  print(f"   Topic: {topic}")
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

  content = types.Content(role="user", parts=[types.Part(text=f"Write about: {topic}")])
  print(f"👤 User: Write about: {topic}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if response.is_final_response and response.content and response.content.parts:
          last_response = response.content.parts[0].text
        elif hasattr(response, "output") and response.output:
          last_response = str(response.output)
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to workflow simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated graph traversal
    draft_essay = (
        "Autonomous AI agents are transforming cloud engineering from manual infrastructure "
        "provisioning into goal-driven systems. By interacting with APIs, reasoning through "
        "failures, and deploying resources declaratively, agents reduce operational toil."
    )
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    if session:
      session.state["essay_output"] = draft_essay

    last_response = (
        f"[Graph Edge Traversal: START -> create_essay_agent]\n"
        f"[Agent 'create_essay_agent' output written to state['essay_output']]\n"
        f"[Graph Edge Traversal: create_essay_agent -> review_essay_agent]\n"
        f"Reviewer Critique for Essay:\n"
        f"1. Clear thesis statement emphasizing shift from manual to goal-driven systems.\n"
        f"2. Concise explanation of API interaction and error reasoning.\n"
        f"3. Recommendation: Add a concrete metric regarding developer productivity gains.\n"
        f"Score: 9/10"
    )

  print(f"\n🤖 Final Graph Workflow Output:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\n📦 Workflow session.state keys: {list(session.state.keys()) if session else []}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
