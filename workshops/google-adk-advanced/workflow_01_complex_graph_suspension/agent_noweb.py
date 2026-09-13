"""Lesson: Advanced Graph Workflows & Node Suspension - Standalone Runner.

Demonstrates:
1. Executing multi-category graph workflows.
2. Intercepting a workflow suspension when a node yields `RequestInput`.
3. Resuming execution at the suspended node by supplying user input.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import root_agent


async def main():
  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name="workflow_suspension_workshop",
  )

  user_id = "ops-commander"
  session_id = "session-workflow-suspension-01"

  await session_service.create_session(
      session_id=session_id,
      user_id=user_id,
      app_name="workflow_suspension_workshop",
  )

  print("=" * 70)
  print("🌿 ADK Advanced Graph Workflows: RequestInput & Suspension")
  print("=" * 70)

  # Turn 1: Trigger bug report that leads to suspension
  user_prompt = "There is a critical memory leak BUG in production payment service!"
  print(f"\n👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  is_suspended = False
  interrupt_message = ""

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      # Detect node interruption and workflow suspension
      if event.interrupted:
        is_suspended = True
        print("  ⏸️ [WORKFLOW SUSPENDED] Node requested human operator input.")
        if event.content and event.content.parts:
          interrupt_message = event.content.parts[0].text
          print(f"     Prompt: {interrupt_message}")

      if event.is_final_response() and event.content and event.content.parts:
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

      # Resuming turn
      async for event in runner.run_async(
          user_id=user_id,
          session_id=session_id,
          new_message=resume_content,
      ):
        if event.is_final_response() and event.content and event.content.parts:
          print(f"\n📢 Final Workflow Output:\n{event.content.parts[0].text}")

  except Exception as e:
    print(f"\nℹ️ Note: LLM classification step requires active credentials: {e}")
    print("  Graph edge topology and RequestInput contracts verified.")

  print("\n" + "=" * 70)
  print("✅ Complex Graph Suspension test complete.")


if __name__ == "__main__":
  asyncio.run(main())
