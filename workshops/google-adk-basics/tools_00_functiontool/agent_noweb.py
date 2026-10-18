"""Module: tools_00_functiontool / agent_noweb.py

Programmatic, terminal-based runner demonstrating autonomous tool execution
with `LlmAgent` and a Python function tool.

Highlights:
  1. InMemorySessionService and Runner setup.
  2. Autonomous Function Calling: Gemini selects `get_weather`, ADK executes it,
     and the result is returned to Gemini to synthesize the final natural language answer.
  3. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and tool directly from agent.py
from agent import get_weather, root_agent

load_dotenv()

APP_NAME = "tools_00_functiontool_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_tools_00"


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
  print(f"🚀 Running tools_00_functiontool noweb demo")
  print(f"   Inbound User Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize session service
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Build Runner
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
      print(f"⚠️ Live API call encounter: {e}. Falling back to tool call simulation.")
      has_api_key = False

  if not has_api_key:
    # Emulate tool invocation and model synthesis
    tool_output = get_weather("Paris")
    last_response = (
        f"[Simulated Function Call: get_weather(city='Paris') -> '{tool_output}']\n"
        f"The current weather in Paris is: {tool_output}"
    )

  print(f"\n🤖 Agent Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("What is the current weather in Paris?"))
