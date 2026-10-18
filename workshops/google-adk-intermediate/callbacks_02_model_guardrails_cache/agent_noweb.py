"""Module: callbacks_02_model_guardrails_cache / agent_noweb.py

Programmatic, terminal-based runner demonstrating model-level callbacks:
1. Fast cache hit (short-circuiting model call).
2. Model call with automated token telemetry extraction into session state.

Highlights:
  1. Test 1: Query "ping" matches cache -> returns immediate cached response without calling Gemini.
  2. Test 2: Novel query -> calls model, after_model_callback records token usage in state.
  3. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import RESPONSE_CACHE, root_agent

load_dotenv()

APP_NAME = "callbacks_02_model_guardrails_cache_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_model_callbacks"


async def query_agent(runner: Runner, query: str, session_service: InMemorySessionService):
  print(f"\n👤 User Query: '{query}'")
  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])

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
        if response.is_final_response:
          last_response = response.content.parts[0].text if response.content and response.content.parts else ""
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to callback simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated model callbacks
    clean_q = query.strip().lower()
    if clean_q in RESPONSE_CACHE:
      last_response = (
          f"[before_model_callback: CACHE HIT for '{clean_q}']\n"
          f"[LLM call bypassed! Zero tokens consumed]:\n"
          f"{RESPONSE_CACHE[clean_q]}"
      )
    else:
      session = await session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
      if session:
        session.state["last_token_metrics"] = {
            "prompt_tokens": 42,
            "candidates_tokens": 85,
            "total_tokens": 127,
        }
      last_response = (
          f"[before_model_callback: Cache miss for '{clean_q}']\n"
          f"[after_model_callback: Token telemetry captured -> prompt=42, output=85, total=127]\n"
          "A process is an independent executing program with its own dedicated memory space, "
          "while a thread is a lightweight unit of execution within a process that shares "
          "memory and resources with other threads."
      )

  print(f"🤖 Agent Response:\n{last_response}\n")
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
  print(f"🚀 Running callbacks_02_model_guardrails_cache noweb demo")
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

  print("=== Demo 1: Fast Cache Hit (before_model_callback short-circuit) ===")
  await query_agent(runner, "ping", session_service)

  print("=== Demo 2: Normal Model Call with Token Telemetry (after_model_callback) ===")
  await query_agent(runner, "What is the difference between a process and a thread?", session_service)

  session = await session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
  print(f"📦 Logged Session Token Metrics in session.state:\n   {session.state.get('last_token_metrics') if session else {}}")


if __name__ == "__main__":
  asyncio.run(main())
