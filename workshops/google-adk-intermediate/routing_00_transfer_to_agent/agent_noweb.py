"""Offline (no-web) runner for routing_00_transfer_to_agent.

Demonstrates autonomous routing where the coordinator inspects sub-agent
descriptions and invokes `transfer_to_agent` under the hood.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

APP_NAME = "routing_transfer_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_agent():
  billing_agent = LlmAgent(
      name="BillingSpecialist",
      model="gemini-2.5-flash",
      description="Handles questions regarding payments, invoices, refunds, and subscription plans.",
      instruction="You are a billing specialist. Help the user with invoices and refunds.",
  )

  tech_agent = LlmAgent(
      name="TechSupportSpecialist",
      model="gemini-2.5-flash",
      description="Handles technical software issues, bug reports, system errors, and API integration questions.",
      instruction="You are a technical support engineer. Help the user diagnose errors and debug API calls.",
  )

  root_agent = LlmAgent(
      name="CustomerSupportCoordinator",
      model="gemini-2.5-flash",
      description="Main triage desk that routes customers to the appropriate department.",
      instruction=(
          "You are the front-desk coordinator for customer support. "
          "Route billing questions to BillingSpecialist, and technical problems "
          "to TechSupportSpecialist."
      ),
      sub_agents=[billing_agent, tech_agent],
  )
  return root_agent


async def execute_query(runner: Runner, query: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser: {query}")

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

  print(f"Agent: {last_response}")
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

  # Test 1: Billing query -> should route to BillingSpecialist
  print("--- Turn 1: Billing Query ---")
  await execute_query(
      runner, "I noticed an unexpected $50 charge on my invoice this month."
  )

  # Test 2: Tech query -> should route to TechSupportSpecialist
  print("\n--- Turn 2: Technical Query ---")
  await execute_query(
      runner,
      "My API requests are returning HTTP 500 Internal Server Error when"
      " calling /v1/checkout.",
  )


if __name__ == "__main__":
  asyncio.run(main())
