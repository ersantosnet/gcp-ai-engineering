"""Module: loop_agent_00_deprecated / agent_noweb.py

Programmatic, terminal-based runner demonstrating iterative refinement using `LoopAgent`.

Highlights:
  1. Setting up InMemorySessionService and Runner.
  2. Initial baseline generation via `BasicArchAgent`.
  3. Iterative cycle execution through `critique_agent` and `refine_agent`.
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

APP_NAME = "loop_agent_00_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_loop_00"


async def main(query: str = "Propose a system design for a high-traffic URL shortening service."):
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
  print(f"🚀 Running loop_agent_00_deprecated noweb demo")
  print(f"   Architecture Request: {query}")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
  print(f"👤 User: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID,
          session_id=SESSION_ID,
          new_message=content,
      )
      async for response in responses:
        if response.is_final_response and response.content and response.content.parts:
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to loop simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated iterative refinement cycles
    last_response = (
        "[Step 1: BasicArchAgent generates baseline design]\n"
        "  - Components: Web Tier, Python Flask API, PostgreSQL DB.\n\n"
        "[Loop Iteration 1 - critique_agent]:\n"
        "  - Scalability Risk: Direct database writes for every redirect will bottleneck under 100k QPS.\n"
        "  - Suggestion: Introduce Redis distributed caching and write-behind caching.\n\n"
        "[Loop Iteration 1 - refine_agent]:\n"
        "  - Updated Architecture: Cloud Load Balancer -> Cloud Run instances -> Memorystore Redis -> Spanner.\n"
        "  - Base62 ID generator with pre-allocated sequence ranges.\n"
        "  - The design is complete and robust."
    )

  print(f"\n🤖 Final Refined Architecture:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\n📦 Final session.state keys: {list(session.state.keys()) if session else []}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
