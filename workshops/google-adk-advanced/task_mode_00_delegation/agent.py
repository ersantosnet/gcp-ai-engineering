"""Lesson: Task Mode Delegation (request_task and finish_task).

Demonstrates ADK's `mode="task"`. Unlike freeform chat delegation, Task Mode enforces
strict, type-safe contract validation between a coordinator and worker:
- On Coordinator: Auto-generates `request_task_{worker_name}` tool based on the worker's `input_schema`.
- On Worker: Auto-generates `finish_task` tool based on the worker's `output_schema`.
"""

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


# 1. Worker Input Schema (determines request_task tool arguments)
class CodeReviewInput(BaseModel):
  code_snippet: str = Field(..., description="The source code snippet to review")
  language: str = Field(default="python", description="Programming language of the code")


# 2. Worker Output Schema (determines finish_task tool arguments)
class CodeReviewOutput(BaseModel):
  issues_found: list[str] = Field(description="List of security or stylistic issues identified")
  quality_score: int = Field(description="Code quality rating between 1 and 10")
  recommendation: str = Field(description="Actionable suggestion for the author")


# 3. Task Worker Agent
# `mode="task"` automatically attaches the `finish_task` tool to this agent!
review_worker = LlmAgent(
    name="CodeReviewWorker",
    model="gemini-2.5-flash",
    description="Analyzes source code for security flaws, bugs, and best practices.",
    instruction=(
        "You are an expert code reviewer. Analyze the code provided via the task input. "
        "When your analysis is complete, call finish_task with issues_found, quality_score, and recommendation."
    ),
    mode="task",
    input_schema=CodeReviewInput,
    output_schema=CodeReviewOutput,
)

# 4. Coordinator Agent
# Having `review_worker` in `sub_agents` automatically generates `request_task_CodeReviewWorker`!
root_agent = LlmAgent(
    name="EngineeringManager",
    model="gemini-2.5-flash",
    description="Coordinator managing engineering tasks and delegating reviews to specialists.",
    instruction=(
        "You are an engineering manager. When the user asks for a code review, delegate "
        "the code to CodeReviewWorker using the request_task_CodeReviewWorker tool."
    ),
    sub_agents=[review_worker],
)
