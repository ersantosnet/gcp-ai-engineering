"""Offline (no-web) runner for tools_01_agenttool.

Demonstrates multi-agent collaboration by wrapping a specialized sub-agent
as a callable tool using AgentTool(agent=...).
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import AgentTool
from google.genai import types
import requests

load_dotenv()

APP_NAME = "tools_01_agenttool_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_weather(city: str) -> str:
  """Fetches the weather information for a given city in Celsius."""
  endpoint = "https://wttr.in"
  response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
  return response.text.strip()


async def get_agent():
  # 1. Specialized sub-agent that fetches and summarizes weather
  summary_agent = LlmAgent(
      name="weather_summary_agent",
      model="gemini-2.5-flash",
      description=(
          "Specialist agent that fetches and summarizes weather in concise"
          " terms."
      ),
      instruction=(
          "You are an assistant that summarizes the weather forecast in min and"
          " max temperatures."
      ),
      tools=[get_weather],
  )

  # 2. Root agent that uses the specialist sub-agent as an AgentTool
  root_agent = LlmAgent(
      name="root_agent",
      model="gemini-2.5-flash",
      description="Main assistant that delegates weather lookups to the specialist",
      instruction=(
          "You are a general helpful assistant. When the user asks about"
          " weather, invoke the weather_summary_agent tool."
      ),
      tools=[AgentTool(agent=summary_agent)],
  )
  return root_agent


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
  asyncio.run(main("What is the forecast for Tokyo right now?"))
