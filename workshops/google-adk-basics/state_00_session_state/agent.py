"""Module: state_00_session_state / agent.py

Demonstrates ADK session state management, atomic state updates via `ToolContext`,
and dynamic instruction prompt templating with `{variable_name}` syntax.

Concepts Covered:
  - Session State: A persistent key-value store tied to a user session.
  - Prompt Templating: Automatic interpolation of `{var}` keys from `session.state` into agent instructions.
  - `ToolContext`: Exposing session state to tools for reading and in-place mutating (`tool_context.state[...]`).
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Personalized virtual assistants, user preferences (language, time zone, dark mode),
  shopping cart contents, authentication tokens, or conversational stage flags.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


# =====================================================================
# 1. Tool with State Access (ToolContext)
# =====================================================================
def update_language_preference(
    language: str,
    tool_context: ToolContext,
) -> dict:
  """Updates the user's preferred language directly inside session state.

  Args:
      language: The desired language (e.g., 'Spanish', 'Portuguese', 'Japanese').
      tool_context: ADK runtime context injected automatically by the runner.
                    Provides read/write access to `tool_context.state`.

  Returns:
      dict: Confirmation status and the newly configured language.
  """
  # Modifying tool_context.state writes directly to the session's state dictionary.
  # Subsequent turns and instruction templating will immediately reflect this change.
  tool_context.state["preferred_language"] = language
  return {"status": "success", "new_language": language}


# =====================================================================
# 2. Agent Definition with Instruction Templating
# =====================================================================
# ADK evaluates curly-bracket expressions like {user_name} and {preferred_language}
# against keys present in session.state before passing the system prompt to the LLM.
root_agent = LlmAgent(
    name="personalized_agent",
    model="gemini-2.5-flash",
    description="A personalized assistant that adapts to user session state and preferences.",
    instruction="""You are assisting {user_name}.
Current preferred language: {preferred_language}.
Always address the user by their name ({user_name}) and communicate in {preferred_language}.
If the user requests to change languages, invoke the update_language_preference tool.""",
    tools=[update_language_preference],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - output_key: Automatically save the agent's output back into a state key.
    # - generate_content_config: Control generation temperature, top_p, etc.
    # - sub_agents: Child agents that can also read or manipulate session.state.
)
