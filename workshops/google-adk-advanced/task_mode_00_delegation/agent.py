"""Module: task_mode_00_delegation / agent.py

Demonstrates structured multi-agent delegation using ADK's `mode="task"`
with `request_task_{worker}` and `finish_task`.

Concepts Covered:
  - Task Mode (`mode="task"`): Elevates multi-agent collaboration from unstructured text
    into a rigid, type-safe contract between a coordinator and specialist workers.
  - `request_task_{worker_name}`: Tool auto-synthesized by ADK on the coordinator agent,
    with parameter schema strictly matching the worker's `input_schema`.
  - `finish_task`: Tool auto-synthesized on the worker agent, with parameter schema strictly
    matching the worker's `output_schema`.
  - Task Termination: Calling `finish_task` signals completion and returns the validated Pydantic
    payload back to the coordinator.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Enterprise engineering management (delegating automated code reviews, vulnerability scans,
  or unit test generation with structured results).
"""
import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


# =====================================================================
# 1. Worker Input Contract (determines request_task tool arguments)
# =====================================================================
class CodeReviewInput(BaseModel):
  """Defines the input parameters that the coordinator must supply when delegating."""
  code_snippet: str = Field(..., description="The source code snippet to analyze.")
  language: str = Field(default="python", description="Programming language of the code.")


# =====================================================================
# 2. Worker Output Contract (determines finish_task tool arguments)
# =====================================================================
class CodeReviewOutput(BaseModel):
  """Defines the structured completion payload returned by the worker upon finish_task."""
  issues_found: list[str] = Field(description="List of security vulnerabilities, bugs, or style violations.")
  quality_score: int = Field(description="Code quality score from 1 (unacceptable) to 10 (flawless).")
  recommendation: str = Field(description="Actionable remediation advice for the author.")


# =====================================================================
# 3. Task Worker Agent (Specialist)
# =====================================================================
# Setting `mode="task"` automatically provisions the `finish_task` tool on this agent!
review_worker = LlmAgent(
    name="CodeReviewWorker",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Analyzes source code for security flaws, bugs, and architectural best practices.",
    instruction=(
        "You are an expert code reviewer. Analyze the code provided in the task input. "
        "When your analysis is complete, you MUST invoke `finish_task` with issues_found, "
        "quality_score, and recommendation."
    ),
    mode="task",
    input_schema=CodeReviewInput,
    output_schema=CodeReviewOutput,
)

# =====================================================================
# 4. Coordinator Agent (Manager)
# =====================================================================
# Registering `review_worker` in `sub_agents` automatically synthesizes
# the `request_task_CodeReviewWorker` tool on this coordinator!
root_agent = LlmAgent(
    name="EngineeringManager",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Coordinator managing engineering tasks and delegating reviews to specialists.",
    instruction=(
        "You are an engineering manager. When the user asks for a code review, delegate "
        "the code to CodeReviewWorker using the `request_task_CodeReviewWorker` tool. "
        "Summarize the structured findings returned from the worker clearly."
    ),
    sub_agents=[review_worker],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - In task mode, the coordinator can manage a fleet of different specialist workers
    #   (e.g., CodeReviewWorker, SecurityScannerWorker, DocumentationWorker).
)
