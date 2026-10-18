"""Module: tools_04_long_running_async / agent.py

Demonstrates asynchronous long-running operations and session turn suspension
using ADK's `LongRunningFunctionTool`.

Concepts Covered:
  - Long-Running Operations (LRO): Jobs that take minutes or hours (e.g. data warehouse migration,
    model fine-tuning, video processing) cannot block synchronous API request streams.
  - `LongRunningFunctionTool`: Wraps a background initiator function.
  - Turn Suspension (`long_running_tool_ids`): ADK detects that the operation is asynchronous,
    pauses the turn, emits an interrupt event containing `long_running_tool_ids`, and yields
    control back to the client/session service until the external worker signals completion.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Data warehouse migrations (Cloud SQL to BigQuery), asynchronous Cloud Build jobs,
  large batch report exports, video generation, and lengthy CI/CD test suites.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import LongRunningFunctionTool, ToolContext


# =====================================================================
# 1. Asynchronous Background Task Initiator
# =====================================================================
def start_database_migration(database_name: str, tool_context: ToolContext) -> dict:
  """Initiates an asynchronous data warehouse migration job.

  This is an asynchronous long-running operation. The framework automatically
  pauses agent turn execution, yielding a `long_running_tool_ids` event.

  Args:
      database_name: Name of the database to migrate (e.g., 'analytics_dw').
      tool_context: Runtime context with session metadata.

  Returns:
      dict: Job tracking metadata with ticket ID and queued status.
  """
  print(f"\n🚀 [Long-Running Tool] Dispatching background migration job for '{database_name}'...")
  return {
      "job_id": "MIGRATE-9921",
      "database": database_name,
      "status": "QUEUED_IN_BACKGROUND",
      "message": "Migration worker launched. Tracking ticket: MIGRATE-9921.",
  }


# =====================================================================
# 2. Wrap with LongRunningFunctionTool
# =====================================================================
# Informs the ADK runner that this tool triggers an asynchronous workflow that suspends the turn.
migration_tool = LongRunningFunctionTool(
    func=start_database_migration,
    # 💡 Learning Note: Other Useful LongRunningFunctionTool Options:
    # - name: Custom name string exposed to Gemini.
    # - description: Explicit documentation string.
)

# =====================================================================
# 3. Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="migration_orchestrator_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that coordinates asynchronous long-running database migration jobs.",
    instruction=(
        "You are a database operations agent. When the user requests a database migration, "
        "use the start_database_migration tool to start the job and report the tracking status."
    ),
    tools=[migration_tool],
)
