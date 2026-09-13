"""Offline (no-web) runner for state_00_session_state.

Demonstrates how to initialize session.state with key-value data, observe dynamic
instruction templating ({user_name}, {preferred_language}), and inspect state
modifications applied by tools.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types

load_dotenv()

APP_NAME = "state_00_session_state_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


def update_language_preference(
    language: str, tool_context: ToolContext
) -> dict:
  """Updates the user's preferred language in the session state."""
  tool_context.state["preferred_language"] = language
  return {"status": "success", "new_language": language}


async def get_agent():
  return LlmAgent(
      name="personalized_agent",
      model="gemini-2.5-flash",
      description="A personalized assistant that adapts to user session state",
      instruction="""You are assisting {user_name}.
Current preferred language: {preferred_language}.
Always address the user by their name ({user_name}) and communicate in {preferred_language}.
If the user requests to change languages, invoke the update_language_preference tool.""",
      tools=[update_language_preference],
  )


async def main():
  # 1. Initialize session service and create session with initial state
  session_service = InMemorySessionService()
  initial_state = {
      "user_name": "Erisantos",
      "preferred_language": "English",
  }
  session = await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
      state=initial_state,
  )
  print(f"Initialized session.state: {session.state}")

  # 2. Setup agent and runner
  root_agent = await get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  # 3. Turn 1: Greeting (Agent should greet Erisantos in English)
  print("\n--- Turn 1: Initial Greeting ---")
  query_1 = "Hi there! What can you help me with?"
  content_1 = types.Content(role="user", parts=[types.Part(text=query_1)])
  print(f"User: {query_1}")

  async for response in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content_1
  ):
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      print(f"Agent: {response.content.parts[0].text}")

  # 4. Turn 2: State Update via Tool (Switch language to Spanish)
  print("\n--- Turn 2: Changing State via Tool ---")
  query_2 = "Please switch my preferred language to Spanish."
  content_2 = types.Content(role="user", parts=[types.Part(text=query_2)])
  print(f"User: {query_2}")

  async for response in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content_2
  ):
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      print(f"Agent: {response.content.parts[0].text}")

  # 5. Inspect updated session.state
  updated_session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\nUpdated session.state: {updated_session.state}")


if __name__ == "__main__":
  asyncio.run(main())
