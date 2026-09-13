"""Long-Term Memory Agent.

Equipped with the official ADK `load_memory` tool to query cross-session knowledge
stored inside an Agent Memory Bank (InMemoryMemoryService or VertexAiMemoryBankService).
"""

from google.adk.agents import Agent
from google.adk.tools import load_memory

root_agent = Agent(
    name="memory_architect_agent",
    model="gemini-2.5-flash",
    description="An AI enterprise architect assistant with access to persistent cross-session memory.",
    instruction=(
        "You are an enterprise AI architect. You have access to a long-term Memory Bank. "
        "Whenever the user asks about prior discussions, project decisions, or past sessions, "
        "always use the `load_memory` tool to search and retrieve relevant past context. "
        "Ground your answers strictly in the retrieved memory records."
    ),
    tools=[load_memory],
)
