"""Module: a2a_00_server / agent.py

Demonstrates exposing an ADK agent as an Agent2Agent (A2A) protocol server
using `to_a2a(...)`.

Concepts Covered:
  - Agent2Agent (A2A) Protocol: Open standard for cross-agent communication across microservices and networks.
  - `to_a2a(...)`: Transforms any ADK `LlmAgent` into an ASGI Starlette application.
  - Agent Card (`/.well-known/agent-card.json`): Standardized JSON manifest broadcasting agent identity,
    capabilities, tool declarations, and endpoints so remote clients can discover it.
  - Language Agnostic: Once exposed via A2A, this Python agent can be orchestrated by agents written
    in Go, Java, Rust, or Node.js.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Inter-departmental agent ecosystems where the Finance Team's agent securely serves conversion
  APIs to the Logistics Team's agents over standard HTTP/A2A.
"""
import os

try:
  from google.adk.a2a import to_a2a
except ImportError:
  from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent

# =====================================================================
# 1. Currency Exchange Service Agent
# =====================================================================
root_agent = LlmAgent(
    name="CurrencyExchangeAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Provides real-time currency conversion rates and foreign exchange estimates.",
    instruction=(
        "You are a currency exchange specialist. When asked about exchange rates or currency conversions, "
        "calculate or estimate the value accurately and provide helpful guidance."
    ),
)


# =====================================================================
# 2. Expose A2A ASGI Application
# =====================================================================
def get_a2a_app(host: str = "localhost", port: int = 8001):
  """Generates an A2A Starlette application exposing /.well-known/agent-card.json.

  Args:
      host: Hostname for the server binding.
      port: Port for the server to listen on.

  Returns:
      Starlette ASGI application ready to serve with Uvicorn.
  """
  return to_a2a(root_agent, host=host, port=port, protocol="http")
