"""Offline (no-web) runner for custom_agent_00_base_agent.

Demonstrates executing CustomFallbackAgent with Runner and InMemorySessionService,
showing automatic fallback activation when the primary agent cannot handle a query.
"""

import asyncio
from typing import AsyncGenerator
from dotenv import load_dotenv
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

APP_NAME = "custom_base_agent_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


class CustomFallbackAgent(BaseAgent):
  primary: LlmAgent
  backup: LlmAgent

  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    last_text = ""
    yielded_events: list[Event] = []

    async for event in self.primary.run_async(ctx):
      yielded_events.append(event)
      if event.content and event.content.parts:
        last_text = event.content.parts[0].text

    if "CANNOT_ANSWER_CONFIDENTLY" in last_text:
      print("\n[Custom Agent Logic] ⚠️ Primary agent failed. Switching to BackupSpecialist...")
      async for event in self.backup.run_async(ctx):
        yield event
    else:
      for event in yielded_events:
        yield event


def get_agent():
  primary_worker = LlmAgent(
      name="PrimaryAssistant",
      model="gemini-2.5-flash",
      instruction=(
          "You are a concise assistant. If you cannot answer a complex query with high confidence, "
          "reply strictly with the exact phrase: 'CANNOT_ANSWER_CONFIDENTLY'."
      ),
  )

  backup_worker = LlmAgent(
      name="BackupSpecialist",
      model="gemini-2.5-flash",
      instruction="You are a senior specialist called when the primary assistant cannot answer. Provide an in-depth answer.",
  )

  return CustomFallbackAgent(
      name="fallback_orchestrator",
      primary=primary_worker,
      backup=backup_worker,
      sub_agents=[primary_worker, backup_worker],
  )


async def execute_query(runner: Runner, query: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser Query: {query}")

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

  print(f"Final Agent Response:\n{last_response}")
  return last_response


async def main():
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  # Run standard query
  await execute_query(runner, "Explain the difference between a process and a thread.")


if __name__ == "__main__":
  asyncio.run(main())
