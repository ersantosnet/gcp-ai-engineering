"""Module: mcp_server_01_remote_sse / agent.py

Demonstrates integrating remote Model Context Protocol (MCP) servers using
ADK's `McpToolset` over HTTP Server-Sent Events (`sse`).

Concepts Covered:
  - Network-Decoupled Tools: MCP server runs on a remote host or microservice container.
  - `SseConnectionParams`: Connects via HTTP GET stream to receive tool schemas and execution events.
  - Resilience & Scalability: Multiple agents can share a single centralized MCP tool server.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Microservices architectures where tools (payment processing, enterprise search, CRM lookup)
  are hosted in separate containers or behind API gateways.
"""

import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, SseConnectionParams

sse_url = os.getenv("MCP_SSE_URL", "http://localhost:8000/sse")

# =====================================================================
# 1. MCP SSE Toolset Configuration
# =====================================================================
# Connects to an external running MCP server endpoint listening for SSE connections.
toolset = McpToolset(
    connection_params=SseConnectionParams(
        url=sse_url,
    )
)

# =====================================================================
# 2. Agent Definition with Remote SSE Toolset
# =====================================================================
root_agent = LlmAgent(
    name="mcp_sse_weather_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that accesses remote FastMCP weather tools over Server-Sent Events (SSE).",
    instruction=(
        "You are a weather assistant. Use the remote MCP weather tool over SSE to look up "
        "current weather data when requested."
    ),
    tools=[toolset],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - SseConnectionParams: Supports custom headers (e.g. Authorization bearer tokens for secured remote endpoints).
    # - generate_content_config: Control temperature and generation parameters.
)
