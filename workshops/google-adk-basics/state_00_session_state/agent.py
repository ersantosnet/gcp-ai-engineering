"""Lesson: Session State & Prompt Templating.

Demonstrates how ADK dynamically interpolates `{variable_name}` from session.state
into agent instructions, and how tools can update session.state atomically.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


def update_language_preference(
    language: str, tool_context: ToolContext
) -> dict:
  """Updates the user's preferred language in the session state.

  Args:
      language (str): The new language (e.g., "Spanish", "Portuguese",
        "French").

  Returns:
      dict: Status of the update.
  """
  # Modifying tool_context.state updates session.state atomically
  tool_context.state["preferred_language"] = language
  return {"status": "success", "new_language": language}


# Root agent uses {user_name} and {preferred_language} from session.state
root_agent = LlmAgent(
    name="personalized_agent",
    model="gemini-2.5-flash",
    description="A personalized assistant that adapts to user session state",
    instruction="""You are assisting {user_name}.
Current preferred language: {preferred_language}.
Always address the user by their name ({user_name}) and communicate in {preferred_language}.
If the user requests to change languages, invoke the update_language_preference tool.""",
    tools=[update_language_preference],
)
