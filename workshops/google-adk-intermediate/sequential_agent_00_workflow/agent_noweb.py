"""Offline (no-web) runner for sequential_agent_00_workflow.

Demonstrates graph-based Sequential Workflow using `google.adk.workflow.Workflow`.
Passes outputs along directed graph edges from START -> Creator -> Reviewer.
"""

import asyncio
from dotenv import load_dotenv
from google.adk import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import Workflow
from google.genai import types

load_dotenv()

APP_NAME = "sequential_workflow_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_workflow():
  create_essay_agent = Agent(
      name="create_essay_agent",
      model="gemini-2.5-flash",
      instruction="Write a concise 2-paragraph essay about the topic given by the user.",
      output_key="essay_output",
  )

  review_essay_agent = Agent(
      name="review_essay_agent",
      model="gemini-2.5-flash",
      instruction=(
          "Review the essay:\n{essay_output}\n"
          "Provide 3 bullet points of constructive critique and a score from 1-10."
      ),
  )

  # Graph workflow with sequential linear edge: START -> create -> review
  workflow = Workflow(
      name="essay_pipeline_workflow",
      edges=[("START", create_essay_agent, review_essay_agent)],
  )
  return workflow


async def main(topic: str):
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  workflow = get_workflow()
  runner = Runner(
      app_name=APP_NAME, agent=workflow, session_service=session_service
  )

  content = types.Content(role="user", parts=[types.Part(text=f"Topic: {topic}")])
  print(f"\nUser Topic: {topic}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if response.is_final_response and response.content and response.content.parts:
      last_response = response.content.parts[0].text
    elif hasattr(response, "output") and response.output:
      last_response = str(response.output)

  print(f"\nFinal Workflow Response:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\nWorkflow session.state keys: {list(session.state.keys())}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("The impact of autonomous agents on cloud engineering"))
