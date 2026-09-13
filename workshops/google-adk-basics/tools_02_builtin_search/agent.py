"""Lesson: Built-in Google Search Grounding Tool.

Shows how to equip an agent with ADK's native `google_search` tool
for real-time web retrieval with zero custom tool code.
"""

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

# initialize the root agent with the built-in search tool
root_agent = LlmAgent(
    name="search_grounded_agent",
    model="gemini-2.5-flash",
    description="A research agent grounded with live Google Search results",
    instruction=(
        "You are a research assistant. Ground all your answers with up-to-date facts "
        "using the google_search tool. Provide concise answers with relevant details."
    ),
    tools=[google_search],
)
