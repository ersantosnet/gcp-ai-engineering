"""Lesson: Agent2Agent (A2A) Protocol - Client.

Demonstrates consuming a remote A2A service using `RemoteA2aAgent`.
The remote agent proxy is attached to a local coordinator as a sub-agent,
enabling seamless cross-service agent collaboration.
"""

from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

# 1. Define remote agent client proxy pointing to the remote agent card URL
remote_currency_agent = RemoteA2aAgent(
    name="RemoteCurrencyAgent",
    agent_card="http://localhost:8001/.well-known/agent-card.json",
    description="Remote currency exchange and conversion microservice.",
)

# 2. Local coordinator agent that delegates currency questions to the remote agent
root_agent = LlmAgent(
    name="TravelPlanningCoordinator",
    model="gemini-2.5-flash",
    description="Assists users with travel logistics and delegates financial questions to specialists.",
    instruction=(
        "You are a travel planning coordinator. Answer general travel queries directly. "
        "When users ask about currency conversion or exchange rates, delegate to RemoteCurrencyAgent."
    ),
    sub_agents=[remote_currency_agent],
)
