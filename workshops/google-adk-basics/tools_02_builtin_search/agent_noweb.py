"""Module: tools_02_builtin_search / agent_noweb.py

Programmatic, terminal-based runner demonstrating how `google_search` automatically
grounds model responses with real-time web knowledge.

Highlights:
  1. InMemorySessionService and Runner lifecycle.
  2. Grounded Web Retrieval: Model queries Google Search autonomously and incorporates live facts.
  3. Resilient offline fallback simulation when running without cloud credentials.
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

APP_NAME = "tools_02_builtin_search_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_search_02"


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
  print(f"🚀 Running tools_02_builtin_search noweb demo")
  print(f"   Research Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize session service
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Build Runner with the grounded search agent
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
      print(f"⚠️ Live API call encounter: {e}. Falling back to search simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated search response
    last_response = (
        "[Simulated Google Search tool call: 'top tech & AI engineering developments']\n"
        "Grounded Summary: Google Agent Development Kit (ADK) continues to evolve with native "
        "multi-agent orchestration, streaming multimodal live API support, and seamless deployment "
        "to Vertex AI Agent Platform."
    )

  print(f"\n🤖 Grounded Agent Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(
      main("What are the latest developments in Google Agent Development Kit (ADK)?")
  )
