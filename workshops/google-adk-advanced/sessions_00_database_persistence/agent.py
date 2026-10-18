"""Module: sessions_00_database_persistence / agent.py

Demonstrates enterprise durable session persistence using `DatabaseSessionService`.
Stores user profile preferences directly in session state so conversational history
and memory survive application restarts and container scaling.

Concepts Covered:
  - Durable Session State: Backed by persistent relational databases (SQLite, PostgreSQL, Cloud SQL).
  - State Access via `ToolContext`: Reading and writing `tool_context.state` persists data across turns and process restarts.
  - Multi-Tenant Isolation: Sessions are scoped by `(app_name, user_id, session_id)`.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Production enterprise chatbots, multi-day user onboarding workflows, customer preference centers,
  and stateful microservices running on Cloud Run or GKE.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


# =====================================================================
# 1. State Persistence Tools
# =====================================================================
def save_user_preference(key: str, value: str, tool_context: ToolContext) -> str:
  """Saves or updates a user preference in the durable session state.

  Args:
      key: Name of the preference (e.g., 'language', 'theme', 'preferred_cloud').
      value: Value of the preference (e.g., 'python', 'dark', 'Google Cloud').
      tool_context: Injected runtime context providing access to `tool_context.state`.

  Returns:
      str: Confirmation message.
  """
  pref_key = f"pref_{key.strip().lower()}"
  tool_context.state[pref_key] = value.strip()
  print(f"\n💾 [Database Session] Persisted preference '{pref_key}' = '{value.strip()}'")
  return f"Successfully saved preference '{key}' as '{value}' to persistent session state."


def get_user_preference(key: str, tool_context: ToolContext) -> str:
  """Retrieves a previously saved preference from the durable session state.

  Args:
      key: Name of the preference to lookup.
      tool_context: Runtime context with session state.

  Returns:
      str: The stored preference value or a missing notice.
  """
  pref_key = f"pref_{key.strip().lower()}"
  val = tool_context.state.get(pref_key)
  if val:
    return f"Preference '{key}': '{val}'"
  return f"Preference '{key}' is not set in session state."


def list_saved_preferences(tool_context: ToolContext) -> dict[str, str]:
  """Lists all user preferences currently stored in durable session state.

  Args:
      tool_context: Runtime context.

  Returns:
      dict: Mapping of preference names to their configured values.
  """
  prefs = {
      k[5:]: v
      for k, v in tool_context.state.items()
      if k.startswith("pref_")
  }
  return prefs if prefs else {"status": "No preferences saved yet."}


# =====================================================================
# 2. Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="durable_preferences_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that manages user profile preferences backed by durable database sessions.",
    instruction=(
        "You are an intelligent preference management assistant. "
        "When the user mentions or asks about their settings, tools, or preferences, "
        "always use your tools to save, retrieve, or list preferences from durable session storage. "
        "Never invent values not found in session storage."
    ),
    tools=[save_user_preference, get_user_preference, list_saved_preferences],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - DatabaseSessionService handles connection pooling, auto-reconnect, and schema migrations.
    # - Supported dialects: SQLite (sqlite+aiosqlite), PostgreSQL (postgresql+asyncpg), MySQL (mysql+aiomysql).
)
