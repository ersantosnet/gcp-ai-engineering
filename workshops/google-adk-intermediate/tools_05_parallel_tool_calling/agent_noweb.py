"""Module: tools_05_parallel_tool_calling / agent_noweb.py

Programmatic, terminal-based runner demonstrating single-turn parallel tool calling
and latency benchmarking.

Highlights:
  1. Compound query asking for weather, stock price, and flight status.
  2. Model triggers 3 tool calls concurrently.
  3. All 3 tools execute in parallel via `asyncio.gather`, completing in ~0.5s instead of ~1.5s.
  4. Resilient offline fallback simulation with real concurrency benchmarking.
"""

import asyncio
import os
import time
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and tools directly from agent.py
from agent import get_flight_status, get_stock_price, get_weather, root_agent

load_dotenv()

APP_NAME = "tools_05_parallel_tool_calling_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_parallel_tools"


async def main(
    query: str = (
        "Good morning! Can you give me the weather in New York, "
        "the stock price of GOOGL, and the status of flight AA100?"
    )
):
  import sys as _sys
  from pathlib import Path as _Path
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(root_agent, _LESSON_DIR)

  print(f"\n{'='*60}")
  print(f"🚀 Running tools_05_parallel_tool_calling noweb demo")
  print(f"   Compound User Query: {query}")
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

  start_time = time.time()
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
      print(f"⚠️ Live API call encounter: {e}. Falling back to parallel simulation.")
      has_api_key = False

  if not has_api_key:
    # Benchmark actual concurrent execution of the 3 async functions
    t0 = time.time()
    w_res, s_res, f_res = await asyncio.gather(
        get_weather("New York"),
        get_stock_price("GOOGL"),
        get_flight_status("AA100"),
    )
    sim_elapsed = time.time() - t0

    last_response = (
        f"[Single-Turn Parallel Calling: 3 tools executed concurrently via asyncio.gather in {sim_elapsed:.2f}s]\n\n"
        f"☀️ **Weather in New York**: {w_res['temp']}, {w_res['condition']}\n"
        f"📈 **GOOGL Stock**: ${w_res and s_res['price']} ({s_res['change']})\n"
        f"✈️ **Flight {f_res['flight']}**: {f_res['status']} at Gate {f_res['departure_gate']} (Est: {f_res['estimated_departure']})"
    )

  elapsed = time.time() - start_time
  print(f"\n🤖 Agent Final Response:\n{last_response}\n")
  print(f"⏱️ Total Execution Time: {elapsed:.2f}s")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
