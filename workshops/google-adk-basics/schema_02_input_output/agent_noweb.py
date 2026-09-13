"""Offline (no-web) runner for schema_02_input_output.

Demonstrates how to run an agent configured with both Pydantic input_schema
and output_schema, saving results to session.state using output_key.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

APP_NAME = "schema_02_input_output_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


# 1. Input Schema
class Country(BaseModel):
  country: str = Field(
      ...,
      description=(
          "The name of the country for which to provide the capital (e.g."
          " France, Brazil)."
      ),
  )


# 2. Output Schema
class Capital(BaseModel):
  capital: str = Field(..., description="Capital of the country")


async def get_agent():
  """Creates the root agent with both input_schema and output_schema."""
  return LlmAgent(
      name="simple_agent",
      model="gemini-2.5-flash",
      description="An agent that provides capitals for countries given via input schema",
      instruction=(
          "You are a helpful assistant for providing country capitals. "
          "Extract the country from the input schema, and return the capital strictly "
          "using the output schema. Do not add conversational text."
      ),
      input_schema=Country,
      output_schema=Capital,
      output_key="found_capital",
  )


async def main(query: str):
  # 1. Initialize in-memory session service
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Get root agent and create runner
  root_agent = await get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  # 3. Format message content
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser query: {query}")

  # 4. Run agent asynchronously and stream responses
  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if response.is_final_response and response.content and response.content.parts:
      last_response = response.content.parts[0].text

  print(f"Agent response: {last_response}")

  # 5. Retrieve output stored in session state by output_key
  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  current_state = session.state if session else {}
  found_capital = current_state.get(root_agent.output_key)
  print(f"State output_key ['{root_agent.output_key}']: {found_capital}")

  return last_response


if __name__ == "__main__":
  asyncio.run(main('{"country": "Italy"}'))
  asyncio.run(main('{"country": "Canada"}'))
