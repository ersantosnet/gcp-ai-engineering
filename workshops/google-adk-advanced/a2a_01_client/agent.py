"""Module: a2a_01_client / agent.py

Demonstrates consuming a remote Agent2Agent (A2A) protocol service using ADK's `RemoteA2aAgent`.

Concepts Covered:
  - Consuming Remote Agents: `RemoteA2aAgent` fetches the remote `/.well-known/agent-card.json`,
    learns its input/output parameters, and creates a local proxy agent.
  - Transparent Delegation: The local coordinator places `RemoteA2aAgent` in its `sub_agents=[...]`.
    To the coordinator, the remote service behaves identically to a local Python sub-agent.
  - Network Boundary Crossing: Requests and responses are marshaled over HTTP/JSON-RPC seamlessly.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Decentralized enterprise multi-agent meshes, cross-cloud service integrations (GCP to AWS),
  and federated multi-vendor agent ecosystems.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

# =====================================================================
# 1. Remote A2A Agent Client Proxy
# =====================================================================
# Points to the Agent Card URL hosted by the A2A server (e.g. from lesson a2a_00_server)
remote_currency_agent = RemoteA2aAgent(
    name="RemoteCurrencyAgent",
    agent_card="http://localhost:8001/.well-known/agent-card.json",
    description="Remote currency exchange and conversion microservice.",
)

# =====================================================================
# 2. Local Coordinator Agent
# =====================================================================
# Coordinator delegates foreign exchange questions to the remote microservice
root_agent = LlmAgent(
    name="TravelPlanningCoordinator",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Assists users with travel logistics and delegates financial questions to specialists.",
    instruction=(
        "You are a travel planning coordinator. Answer general travel queries directly. "
        "When users ask about currency conversion or exchange rates, delegate to `RemoteCurrencyAgent`."
    ),
    sub_agents=[remote_currency_agent],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - RemoteA2aAgent supports authentication headers (e.g. API keys or OAuth tokens) for secure remote endpoints.
)
