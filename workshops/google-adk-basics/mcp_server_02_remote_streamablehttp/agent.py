"""Module: mcp_server_02_remote_streamablehttp / agent.py

Demonstrates integrating remote Model Context Protocol (MCP) servers using
ADK's `McpToolset` over Streamable HTTP (`StreamableHTTPConnectionParams`).

Concepts Covered:
  - Modern Streamable HTTP: Successor to SSE for server-to-client streaming over HTTP.
  - `StreamableHTTPConnectionParams`: Configures connection to standard `/mcp` endpoints.
  - Cloud Run & Container Readiness: Ideal for deploying MCP microservices on Google Cloud Run.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Production cloud-native microservices, where tools are packaged as Cloud Run containers
  handling thousands of concurrent LLM agent requests without long-lived TCP socket dropouts.
"""

import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

mcp_url = os.getenv("MCP_HTTP_URL", "http://localhost:8000/mcp")

# =====================================================================
# 1. MCP Streamable HTTP Toolset Configuration
# =====================================================================
# Connects to an external running MCP server endpoint listening for Streamable HTTP requests.
toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=mcp_url,
    )
)

# =====================================================================
# 2. Agent Definition with Streamable HTTP Toolset
# =====================================================================
root_agent = LlmAgent(
    name="mcp_streamable_http_weather_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that accesses remote FastMCP weather tools over modern Streamable HTTP.",
    instruction=(
        "You are a weather assistant. Use the remote Streamable HTTP weather tool to look up "
        "current weather data when requested."
    ),
    tools=[toolset],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - StreamableHTTPConnectionParams: Supports headers for authentication, timeouts, and custom HTTP proxies.
    # - generate_content_config: Adjust temperature or system safety filters.
)
