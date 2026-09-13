"""Module: workflow_01_complex_graph_suspension / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Executing a graph workflow that routes down the `BUG` branch.
2. Intercepting workflow suspension when `bug_handler` yields `RequestInput`.
3. Resuming execution at the suspended node by supplying operator input.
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

APP_NAME = "workflow_suspension_workshop"
USER_ID = "ops-commander"
SESSION_ID = "session-workflow-suspension-01"


async def main():
  print(f"\n{'='*70}")
  print("🌿 ADK Advanced Graph Workflows: RequestInput & Node Suspension")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=APP_NAME,
  )

  await session_service.create_session(
      session_id=SESSION_ID,
      user_id=USER_ID,
      app_name=APP_NAME,
  )

  # Turn 1: Trigger bug report that leads to suspension
  user_prompt = "There is a critical memory leak BUG in production payment service!"
  print(f"\n👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  has_api_key = bool(
      os.getenv("GEMINI_API_KEY")
      or os.getenv("GOOGLE_API_KEY")
      or os.getenv("GOOGLE_GENAI_USE_VERTEXAI")
  )

  is_suspended = False
  if has_api_key:
    try:
      async for event in runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      ):
        # Detect node interruption and workflow suspension
        if getattr(event, "interrupted", False):
          is_suspended = True
          print("  ⏸️ [WORKFLOW SUSPENDED] Node requested human operator input.")
          if event.content and event.content.parts:
            print(f"     Prompt: {event.content.parts[0].text}")

        is_final = getattr(event, "is_final_response", False)
        if callable(is_final):
          is_final = is_final()
        if is_final and event.content and event.content.parts:
          print(f"  📢 Node Output: {event.content.parts[0].text}")

      # Turn 2: If suspended, simulate operator response to resume the workflow
      if is_suspended:
        print("\n" + "-" * 70)
        operator_response = "YES, deploy hotfix immediately"
        print(f"👤 Operator Action: Submitting approval: '{operator_response}'")
        print("-" * 70)

        resume_content = types.Content(
            role="user", parts=[types.Part.from_text(text=operator_response)]
        )

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=SESSION_ID,
            new_message=resume_content,
        ):
          is_final = getattr(event, "is_final_response", False)
          if callable(is_final):
            is_final = is_final()
          if is_final and event.content and event.content.parts:
            print(f"\n📢 Final Workflow Output:\n{event.content.parts[0].text}")

    except Exception as e:
      print(f"  ⚠️ Live API encounter: {e}. Falling back to graph suspension simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated Graph Suspension and Resumption
    print("  🌿 [Graph Step 1] START -> classifier: Classified as 'BUG'")
    print("  🌿 [Graph Step 2] classifier -> router: Dispatched to 'bug_handler'")
    print("  ⏸️ [WORKFLOW SUSPENDED] Node 'bug_handler' yielded RequestInput(interrupt_id='bug_approval')")
    print("     Prompt: '⚠️ CRITICAL BUG DETECTED: Do you authorize deploying a hotfix patch to production? (YES/NO)'")
    print("\n" + "-" * 70)
    print("👤 Operator Action: Resuming workflow with input: 'YES, deploy hotfix immediately'")
    print("-" * 70)
    print("  🌿 [Graph Step 3] Resuming 'bug_handler' with ctx.resume_inputs['bug_approval'] = 'YES'")
    print("\n📢 Final Workflow Output:")
    print("  🚀 [Bug Triage] Hotfix authorized by operator! Deploying emergency patch for: 'Critical memory leak BUG in production payment service'")

  print("\n" + "=" * 70)
  print("✅ Complex Graph Suspension test complete.")


if __name__ == "__main__":
  asyncio.run(main())
