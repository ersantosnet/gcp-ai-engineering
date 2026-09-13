"""Lesson: Multi-Turn Conversation Memory Agent.

Demonstrates how an agent retains conversational context and memory across multiple
sequential user turns within the same session ID using `InMemorySessionService`.

Usage:
  - Interactive UI: `adk web`
  - Standalone CLI: `uv run python agent_noweb.py`
"""

from google.adk.agents import LlmAgent

# -----------------------------------------------------------------------------
# Declarative Root Agent Definition
# -----------------------------------------------------------------------------
root_agent = LlmAgent(
    name="simple_agent_01",
    model="gemini-2.5-flash",
    description="A conversational assistant demonstrating multi-turn session memory.",
    instruction=(
        "You are a helpful, observant assistant. Pay close attention to details the user "
        "shares (such as their name, preferences, or calculations) and reference them naturally "
        "in subsequent turns of the conversation."
    ),
    # -------------------------------------------------------------------------
    # 💡 Learning Note: Multi-Turn Memory & Sampling Considerations:
    # -------------------------------------------------------------------------
    # - In multi-turn dialogues, setting a moderate temperature (e.g. 0.2 - 0.4)
    #   helps the model balance conversational fluency with strict factual recall
    #   of earlier session turns.
    # - Session history is automatically managed by the configured SessionService;
    #   the agent developer does NOT need to manually append or format chat history.
)
