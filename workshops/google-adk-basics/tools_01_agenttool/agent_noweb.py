"""Module: tools_01_agenttool / agent_noweb.py

Programmatic, terminal-based runner demonstrating hierarchical agent-as-a-tool execution
with `AgentTool(agent=summary_agent)`.

Highlights:
  1. InMemorySessionService and Runner lifecycle.
  2. Nested Agent Execution: The Root Agent delegates to the Specialist AgentTool,
     which in turn executes the Python weather function.
  3. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import get_weather, root_agent

load_dotenv()

APP_NAME = "tools_01_agenttool_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_agenttool_01"


async def main(query: str):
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
  print(f"🚀 Running tools_01_agenttool noweb demo")
  print(f"   Inbound User Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize session service
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Build Runner with the root orchestrator agent
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # 3. Construct Message Content
  content = types.Content(role="user", parts=[types.Part(text=query)])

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
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to agent delegation simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulate hierarchical delegation
    raw_weather = get_weather("Tokyo")
    simulated_subagent_output = f"Tokyo weather summary: {raw_weather}"
    last_response = (
        f"[Root Agent delegated to weather_summary_agent via AgentTool]\n"
        f"[weather_summary_agent called get_weather(city='Tokyo')]\n"
        f"Forecast Summary: {simulated_subagent_output}"
    )

  print(f"\n🤖 Final Orchestrator Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("What is the forecast for Tokyo right now?"))
