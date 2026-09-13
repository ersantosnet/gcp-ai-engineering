"""Offline (no-web) runner for a2a_00_server.

Demonstrates converting an ADK LlmAgent into an A2A server microservice,
inspecting the auto-generated `/.well-known/agent-card.json` manifest via HTTP,
and testing turn execution.
"""

import asyncio
import json
from dotenv import load_dotenv
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
import httpx

load_dotenv()

APP_NAME = "a2a_server_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_agent():
  return LlmAgent(
      name="CurrencyExchangeAgent",
      model="gemini-2.5-flash",
      description="Provides real-time currency conversion rates and foreign exchange estimates.",
      instruction="You are a currency exchange specialist. Calculate conversions accurately and concisely.",
  )


async def main():
  root_agent = get_agent()

  # 1. Test local agent execution via standard Runner
  print("=== Step 1: Running Agent Locally via ADK Runner ===")
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = "Convert 100 EUR to USD."
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Query: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )
  async for event in responses:
    if event.is_final_response and event.content and event.content.parts:
      print(f"Agent Response: {event.content.parts[0].text}")

  # 2. Test A2A Starlette app and retrieve /.well-known/agent-card.json
  print("\n=== Step 2: Testing A2A Service & Agent Card ===")
  app = to_a2a(root_agent, host="localhost", port=8001, protocol="http")

  async with app.router.lifespan_context(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8001"
    ) as client:
      response = await client.get("/.well-known/agent-card.json")
      print(f"HTTP GET /.well-known/agent-card.json: Status {response.status_code}")
      card_json = response.json()
      print(f"Agent Card Payload:\n{json.dumps(card_json, indent=2)}")


if __name__ == "__main__":
  asyncio.run(main())
