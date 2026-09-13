"""Offline (no-web) runner for workflow_00_conditional_branching.

Runs the branching Workflow via Runner and InMemorySessionService, testing both
the urgent branch and the standard inquiry branch.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import Workflow
from google.genai import types

load_dotenv()

APP_NAME = "conditional_branching_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_workflow():
  urgent_incident_agent = LlmAgent(
      name="UrgentIncidentAgent",
      model="gemini-2.5-flash",
      instruction="You are an incident commander for critical production outages. Provide urgent triage steps.",
  )

  standard_inquiry_agent = LlmAgent(
      name="StandardInquiryAgent",
      model="gemini-2.5-flash",
      instruction="You are a general support assistant. Provide friendly and helpful guidance.",
  )

  def triage_router(node_input: str, ctx: Context) -> Event:
    text = str(node_input).lower()
    urgent_keywords = [
        "outage",
        "production down",
        "urgent",
        "sev-1",
        "emergency",
        "critical",
    ]
    if any(kw in text for kw in urgent_keywords):
      return Event(output=node_input, route="urgent")
    return Event(output=node_input, route="standard")

  return Workflow(
      name="triage_workflow",
      edges=[
          ("START", triage_router),
          (
              triage_router,
              {
                  "urgent": urgent_incident_agent,
                  "standard": standard_inquiry_agent,
              },
          ),
      ],
  )


async def execute_query(runner: Runner, query: str):
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser Input: {query}")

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
    elif hasattr(response, "output") and response.output:
      last_response = str(response.output)

  print(f"Workflow Response:\n{last_response}")
  return last_response


async def main():
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  workflow = get_workflow()
  runner = Runner(
      app_name=APP_NAME, agent=workflow, session_service=session_service
  )

  # Test 1: Outage query -> Routed to UrgentIncidentAgent
  print("=== Branch 1: Urgent Outage Route ===")
  await execute_query(
      runner, "CRITICAL: The production database cluster is completely down!"
  )

  # Test 2: General query -> Routed to StandardInquiryAgent
  print("\n=== Branch 2: Standard Support Route ===")
  await execute_query(
      runner, "Where can I find documentation on changing my account email?"
  )


if __name__ == "__main__":
  asyncio.run(main())
