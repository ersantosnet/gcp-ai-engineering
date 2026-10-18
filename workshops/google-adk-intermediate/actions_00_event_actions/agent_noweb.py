"""Module: actions_00_event_actions / agent_noweb.py

Programmatic, terminal-based runner demonstrating `tool_context.actions`
(`skip_summarization` and `escalate`).

Highlights:
  1. Demo 1: `skip_summarization=True` returns raw telemetry directly without an LLM summarization turn.
  2. Demo 2: `escalate=True` emits an escalation signal out of the agent workflow.
  3. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and tools directly from agent.py
from agent import get_raw_telemetry, root_agent, trigger_emergency_escalation

load_dotenv()

APP_NAME = "actions_00_event_actions_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_actions_00"


async def run_query(runner: Runner, query: str, demo_type: str):
  print(f"\n👤 User: '{query}'")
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
      print(f"⚠️ Live API call encounter: {e}. Falling back to action simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated EventActions
    if demo_type == "telemetry":
      last_response = (
          "[tool_context.actions.skip_summarization = True activated]\n"
          "[LLM summarization round bypassed — raw structured dict emitted directly]:\n"
          "{\n"
          "  'cluster_id': 'PROD-US-EAST',\n"
          "  'active_nodes': 64,\n"
          "  'cpu_load_pct': 28.4,\n"
          "  'memory_free_gib': 512.0,\n"
          "  'network_io_mbps': 1250.0,\n"
          "  'health_status': 'OPTIMAL'\n"
          "}"
      )
    else:
      last_response = (
          "[tool_context.actions.escalate = True activated]\n"
          "[Immediate escalation event dispatched to SRE on-call]:\n"
          "{\n"
          "  'status': 'ESCALATED',\n"
          "  'ticket': 'INCIDENT-991',\n"
          "  'message': 'Incident escalated to Site Reliability Engineering (SRE).'\n"
          "}"
      )

  print(f"🤖 Agent Output:\n{last_response}\n")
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
  print(f"🚀 Running actions_00_event_actions noweb demo")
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

  print("=== Demo 1: Direct Raw Payload (skip_summarization=True) ===")
  await run_query(runner, "Give me the telemetry for cluster PROD-US-EAST.", demo_type="telemetry")

  print("\n=== Demo 2: Programmatic Escalation (escalate=True) ===")
  await run_query(runner, "Major database outage detected in datacenter 3! Escalate immediately.", demo_type="escalate")


if __name__ == "__main__":
  asyncio.run(main())
