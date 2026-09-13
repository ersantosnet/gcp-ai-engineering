"""Offline (no-web) runner for a2a_01_client.

Demonstrates how a local coordinator uses `RemoteA2aAgent` to delegate tasks
to an external A2A service.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

APP_NAME = "a2a_client_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_agent():
  remote_agent = RemoteA2aAgent(
      name="RemoteCurrencyAgent",
      agent_card="http://localhost:8001/.well-known/agent-card.json",
      description="Remote currency exchange and conversion microservice.",
  )

  coordinator = LlmAgent(
      name="TravelPlanningCoordinator",
      model="gemini-2.5-flash",
      description="Assists with travel logistics and delegates financial questions to specialists.",
      instruction="Help users with travel plans and route currency questions to RemoteCurrencyAgent.",
      sub_agents=[remote_agent],
  )
  return coordinator


async def main():
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = "I am traveling to London. How much is 500 US dollars in British Pounds?"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Query: {query}")

  print("\n(Note: In a full distributed environment, the remote A2A server from lesson a2a_00_server is listening on port 8001)")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )
  async for event in responses:
    if event.is_final_response and event.content and event.content.parts:
      print(f"\nFinal Coordinator Response:\n{event.content.parts[0].text}")


if __name__ == "__main__":
  asyncio.run(main())
