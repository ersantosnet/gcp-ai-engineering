"""Offline (no-web) runner for sequential_agent_00.

Demonstrates SequentialAgent: a deterministic multi-agent pipeline where agents
execute in strict order, passing data through session.state (output_key and {key} templating).
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

APP_NAME = "sequential_agent_00_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_agent():
  # Agent 1: Extracts or provides the capital city and writes to output_key="capital_city"
  capital_agent = LlmAgent(
      name="capital_agent",
      model="gemini-2.5-flash",
      instruction="You are an agent that provides only the capital city name for the requested country.",
      output_key="capital_city",
  )

  # Agent 2: Reads {capital_city} from shared session.state and gives population
  population_agent = LlmAgent(
      name="population_agent",
      model="gemini-2.5-flash",
      instruction=(
          "You are an agent that provides the approx. population of {capital_city}. "
          "Return the city name and its estimated population concisely."
      ),
  )

  # Sequential pipeline orchestrator
  pipeline_agent = SequentialAgent(
      name="pipeline_agent",
      sub_agents=[capital_agent, population_agent],  # Executed strictly in order
  )
  return pipeline_agent


async def main(country: str):
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = f"What is the capital and population for: {country}?"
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

  print(f"\nFinal Pipeline Output:\n{last_response}")

  # Inspect shared session state
  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\nShared session.state after execution: {session.state}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("France"))
