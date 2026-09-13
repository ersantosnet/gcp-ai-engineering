"""Offline (no-web) runner for tools_02_builtin_search.

Demonstrates how an agent automatically invokes Google Search to ground
its responses with current information using ADK's Runner and InMemorySessionService.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import google_search
from google.genai import types

load_dotenv()

APP_NAME = "tools_02_builtin_search_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


async def get_agent():
  return LlmAgent(
      name="search_grounded_agent",
      model="gemini-2.5-flash",
      description="A research agent grounded with live Google Search results",
      instruction=(
          "You are a research assistant. Ground all your answers with up-to-date facts "
          "using the google_search tool. Provide concise answers."
      ),
      tools=[google_search],
  )


async def main(query: str):
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = await get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser query: {query}")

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

  print(f"Agent response: {last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(
      main("What were the top news headlines or discoveries announced today?")
  )
