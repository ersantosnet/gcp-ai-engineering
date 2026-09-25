"""ADK Package Entrypoint for `adk web` and Vertex AI Agent Runtime (`agent_engines`)."""

from .agent import admin_subagent, analyst_subagent, root_agent

agent = root_agent
__all__ = ["agent", "root_agent", "analyst_subagent", "admin_subagent"]
