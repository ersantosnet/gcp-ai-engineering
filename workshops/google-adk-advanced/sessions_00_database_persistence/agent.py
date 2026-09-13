"""Durable Session Persistence Agent.

Demonstrates storing state attributes directly within the session context,
backed by DatabaseSessionService (e.g. SQLite, Cloud SQL, PostgreSQL) so that
state and message history survive application restarts.
"""

from google.adk.agents import Agent
from google.adk.tools import ToolContext


def save_user_preference(key: str, value: str, tool_context: ToolContext) -> str:
    """Saves or updates a user preference in the durable session state.

    Args:
        key: Name of the preference (e.g., 'language', 'theme', 'preferred_cloud').
        value: Value of the preference (e.g., 'python', 'dark', 'gcp').
    """
    pref_key = f"pref_{key.strip().lower()}"
    tool_context.session.state[pref_key] = value.strip()
    return f"Successfully saved preference '{key}' as '{value}' to persistent session state."


def get_user_preference(key: str, tool_context: ToolContext) -> str:
    """Retrieves a previously saved preference from the durable session state.

    Args:
        key: Name of the preference to lookup.
    """
    pref_key = f"pref_{key.strip().lower()}"
    val = tool_context.session.state.get(pref_key)
    if val:
        return f"Preference '{key}': '{val}'"
    return f"Preference '{key}' is not set in session state."


def list_saved_preferences(tool_context: ToolContext) -> dict[str, str]:
    """Lists all user preferences currently stored in the durable session state."""
    prefs = {
        k[5:]: v
        for k, v in tool_context.session.state.items()
        if k.startswith("pref_")
    }
    return prefs if prefs else {"status": "No preferences saved yet."}


root_agent = Agent(
    name="durable_preferences_agent",
    model="gemini-2.5-flash",
    description="An agent that manages user profile preferences backed by durable database sessions.",
    instruction=(
        "You are an intelligent preference management assistant. "
        "When the user mentions or asks about their settings, tools, or preferences, "
        "always use your tools to save, retrieve, or list preferences from durable session storage. "
        "Never invent values not found in session storage."
    ),
    tools=[save_user_preference, get_user_preference, list_saved_preferences],
)
