"""Module 00: Skills Onboarding - Standalone Terminal Runner.

Demonstrates running the onboarding verification agent in a standalone
terminal script with resilient offline simulation fallback.

Usage:
------
    uv run python agent_noweb.py
"""

import asyncio
try:
  from dotenv import load_dotenv
  load_dotenv()
except ImportError:
  pass

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent, inspect_skills_environment


async def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print("=" * 70)
  print("🚀 Google Agents CLI Workshop: Module 00 - Skills Onboarding")
  print("=" * 70)

  session_id = "skills-onboarding-session"
  user_id = "workshop-engineer"
  app_name = "onboarding_app"

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name=app_name
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=app_name,
  )

  prompt = "Please verify my system setup and check which Google Agent Skills are installed."
  print(f"\n👤 User Prompt: '{prompt}'\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=prompt)]
  )

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      calls = event.get_function_calls()
      if calls:
        for call in calls:
          print(f"  🛠️ [Tool Call] {call.name}()")

      responses = event.get_function_responses()
      if responses:
        for resp in responses:
          print(f"  📥 [Diagnostics Captured]: {resp.response}")

      is_final = getattr(event, "is_final_response", False)
      if callable(is_final):
        is_final = is_final()

      if is_final and event.content and event.content.parts:
        print(f"\n🤖 Onboarding Assistant Report:\n{event.content.parts[0].text}")

    print("\n" + "=" * 70)
    print("✅ Environment Verification Completed Successfully.")
    print("=" * 70)

  except Exception as e:
    print(f"\nℹ️ Live model turn skipped or offline: {e}")
    print("  Executing tool directly to demonstrate diagnostic output:")
    
    # Offline pedagogical fallback:
    diag_res = inspect_skills_environment()
    print(f"\n  📥 [Direct Diagnostic Result]:\n     Skills Found : {diag_res['total_skills_installed']}")
    print(f"     Directory    : {diag_res['skills_directory']}")
    print("     Skills List  :")
    for s in diag_res["skills"]:
      print(f"       • {s}")
    print(f"\n🤖 [Simulated Report]:\n  Your system is verified. Status: {diag_res['recommended_action']}")
    print("=" * 70)


if __name__ == "__main__":
  asyncio.run(main())
