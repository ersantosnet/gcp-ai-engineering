"""Offline (no-web) runner for task_mode_00_delegation.

Demonstrates Task Mode execution using Runner and InMemorySessionService:
Coordinator auto-invokes request_task_CodeReviewWorker, the worker evaluates
the code, and calls finish_task returning validated structured output.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

APP_NAME = "task_mode_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


class CodeReviewInput(BaseModel):
  code_snippet: str = Field(..., description="The source code snippet to review")
  language: str = Field(default="python", description="Programming language of the code")


class CodeReviewOutput(BaseModel):
  issues_found: list[str] = Field(description="List of security or stylistic issues identified")
  quality_score: int = Field(description="Code quality rating between 1 and 10")
  recommendation: str = Field(description="Actionable suggestion for the author")


def get_agent():
  review_worker = LlmAgent(
      name="CodeReviewWorker",
      model="gemini-2.5-flash",
      description="Analyzes source code for security flaws, bugs, and best practices.",
      instruction=(
          "You are an expert code reviewer. Analyze the code provided via the task input. "
          "When complete, call finish_task with issues_found, quality_score, and recommendation."
      ),
      mode="task",
      input_schema=CodeReviewInput,
      output_schema=CodeReviewOutput,
  )

  coordinator = LlmAgent(
      name="EngineeringManager",
      model="gemini-2.5-flash",
      description="Coordinator managing engineering tasks and delegating reviews to specialists.",
      instruction="Delegate code review requests to CodeReviewWorker using request_task_CodeReviewWorker.",
      sub_agents=[review_worker],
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

  snippet = """
def authenticate_user(username, password):
    # WARNING: Plaintext password comparison
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    return db.execute(query)
"""
  query = f"Please review this authentication function:\n{snippet}"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Request:\n{query}")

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

  print(f"\nCoordinator Final Output:\n{last_response}")


if __name__ == "__main__":
  asyncio.run(main())
