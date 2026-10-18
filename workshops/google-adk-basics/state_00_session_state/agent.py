"""Module: state_00_session_state / agent.py

Demonstrates ADK session state management across all 4 state scopes:
1. Session Scope (no prefix, e.g. `preferred_language`): Tied to a single `session_id`.
2. User Scope (`user:` prefix, e.g. `user:preferred_language`): Persists across all sessions for the same `user_id`.
3. App Scope (`app:` prefix, e.g. `app:default_currency`): Shared globally across all users of `app_name`.
4. Invocation Temporary Scope (`temp:` prefix, e.g. `temp:last_mutation_id`): Ephemeral scratchpad cleared after the current turn completes.
"""

import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


def update_language_preference(
    language: str,
    tool_context: ToolContext,
) -> dict:
  """Updates preferred language in both session scope and persistent `user:` scope, plus a `temp:` scratch marker."""
  tool_context.state["preferred_language"] = language
  tool_context.state["user:preferred_language"] = language
  tool_context.state["app:supported_locales"] = "en,es,pt,ja"
  tool_context.state["temp:last_mutation_language"] = language
  return {
      "status": "success",
      "new_language": language,
      "user_scoped_key": "user:preferred_language",
      "temp_scoped_key": "temp:last_mutation_language",
  }


root_agent = LlmAgent(
    name="personalized_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A personalized assistant that adapts to session, user:, app:, and temp: state scopes.",
    instruction="""You are assisting {user_name}.
Current preferred language: {preferred_language}.
Always address the user by their name ({user_name}) and communicate in {preferred_language}.
If the user requests to change languages, invoke the update_language_preference tool.""",
    tools=[update_language_preference],
)
