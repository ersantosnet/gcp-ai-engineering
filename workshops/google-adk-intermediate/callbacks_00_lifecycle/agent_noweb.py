"""Offline (no-web) runner for callbacks_00_lifecycle.

Demonstrates execution of before_agent_callback and after_agent_callback,
observing timing metrics recorded directly to session.state.
"""

import asyncio
import time
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

APP_NAME = "callbacks_lifecycle_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def on_agent_start(callback_context: CallbackContext):
  print(f"\n[Callback: before_agent] Starting agent: {callback_context.agent_name}")
  callback_context.state["turn_start_time"] = time.time()
  return None


def on_agent_end(callback_context: CallbackContext):
  start_time = callback_context.state.get("turn_start_time", time.time())
  duration = time.time() - start_time
  print(f"[Callback: after_agent] Completed in {duration:.3f}s")
  callback_context.state["last_run_duration_sec"] = round(duration, 3)
  return None


def get_agent():
  return LlmAgent(
      name="lifecycle_demo_agent",
      model="gemini-2.5-flash",
      instruction="You are a helpful assistant. Give a concise one-sentence answer.",
      before_agent_callback=on_agent_start,
      after_agent_callback=on_agent_end,
  )


async def main(query: str):
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Query: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      last_response = response.content.parts[0].text

  print(f"Agent Response: {last_response}")

  # Inspect metrics saved to state by the callbacks
  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\nRecorded in session.state: {session.state}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("What is the principle of least privilege in cybersecurity?"))
