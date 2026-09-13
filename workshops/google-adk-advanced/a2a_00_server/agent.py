"""Lesson: Agent2Agent (A2A) Protocol - Server.

Demonstrates converting an ADK `LlmAgent` into an A2A-compliant microservice
using `to_a2a()`. This exposes an open `/.well-known/agent-card.json` manifest
allowing other agents (in Python, Go, Java, or remote servers) to discover and invoke it.
"""

from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent

# 1. Define the service agent
root_agent = LlmAgent(
    name="CurrencyExchangeAgent",
    model="gemini-2.5-flash",
    description="Provides real-time currency conversion rates and foreign exchange estimates.",
    instruction=(
        "You are a currency exchange specialist. When asked about exchange rates or conversions, "
        "calculate or estimate the value accurately and provide helpful guidance."
    ),
)


# 2. Expose helper function to generate the A2A ASGI Starlette application
def get_a2a_app(host: str = "localhost", port: int = 8001):
  """Generates an A2A Starlette application exposing /.well-known/agent-card.json."""
  return to_a2a(root_agent, host=host, port=port, protocol="http")
