from google.adk.agents import LlmAgent
from google.adk.tools import LongRunningFunctionTool, ToolContext


def start_database_migration(database_name: str, tool_context: ToolContext) -> dict:
    """Initiates an asynchronous data warehouse migration job.
    
    This is an asynchronous long-running operation. The framework automatically
    pauses agent turn execution, yielding a long_running_tool_ids event.
    """
    print(f"[start_database_migration] Initiated migration for {database_name}")
    return {
        "job_id": "MIGRATE-9921",
        "database": database_name,
        "status": "QUEUED_IN_BACKGROUND",
        "message": "Migration worker launched. Tracking ticket: MIGRATE-9921.",
    }


# Wrapping with LongRunningFunctionTool flags this tool as an asynchronous interrupt
migration_tool = LongRunningFunctionTool(func=start_database_migration)

root_agent = LlmAgent(
    name="migration_orchestrator_agent",
    model="gemini-2.5-flash",
    description="An agent that coordinates asynchronous long-running database migration jobs.",
    instruction=(
        "You are a database operations agent. When the user requests a database migration, "
        "use the start_database_migration tool to start the job and report the tracking status."
    ),
    tools=[migration_tool],
)
