"""Lesson: Persistent Database Sessions (SQLite).

Demonstrates using DatabaseSessionService with SQLite so conversation history
and state survive process restarts and server cold-starts.
"""

from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="persistent_companion_agent",
    model="gemini-2.5-flash",
    description="A helpful assistant that remembers details across persistent sessions",
    instruction=(
        "You are a helpful assistant. Remember details the user shares with you "
        "(such as their preferences, names, projects) and reference them naturally."
    ),
)
