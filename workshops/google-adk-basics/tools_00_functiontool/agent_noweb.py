"""Offline (no-web) runner for tools_00_functiontool.

Demonstrates how an agent autonomously calls a native Python function tool
during execution using ADK's Runner and InMemorySessionService.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
import requests

load_dotenv()

APP_NAME = "tools_00_functiontool_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


# Define Python function tool.
# ADK inspects type hints and docstrings to generate function calling schemas.
def get_weather(city: str) -> str:
  """Fetches the current weather summary for a given city in Celsius.

  Args:
      city (str): Name of the city to get weather for (e.g. London, Tokyo)

  Returns:
      str: Weather information with temperature in Celsius
  """
  endpoint = "https://wttr.in"
  response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
  return response.text.strip()


async def get_agent():
  """Creates root agent equipped with native function tool."""
  return LlmAgent(
      name="weather_agent",
      model="gemini-2.5-flash",
      description="An agent capable of fetching weather information for cities",
      instruction=(
          "You are a weather assistant. When the user asks about the weather"
          " in a city, use the get_weather tool to look up current conditions."
      ),
      tools=[get_weather],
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
  asyncio.run(main("What is the current weather in Paris?"))
