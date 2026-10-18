"""Module: mcp_server_00_custom / agent.py

Demonstrates integrating local Model Context Protocol (MCP) servers using
ADK's `McpToolset` over the Standard I/O (`stdio`) transport.

Concepts Covered:
  - `McpToolset`: High-level ADK adapter that negotiates capability handshakes with MCP servers.
  - `StdioConnectionParams`: Spawns the MCP server as a managed sub-process and communicates via pipes.
  - Dynamic Tool Discovery: ADK queries the MCP server for available tools at runtime and
    registers them directly with Gemini.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Interfacing with local command-line tools, desktop databases (SQLite/DuckDB),
  git repositories, or local file systems via standardized MCP plugins.
"""

import os
import sys
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams

server_script = os.path.join(os.path.dirname(__file__), "server.py")

# =====================================================================
# 1. MCP Stdio Toolset Configuration
# =====================================================================
# McpToolset launches server.py as a child subprocess using the current Python interpreter.
toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params={
            "command": sys.executable,
            "args": [server_script],
        }
    )
)

# =====================================================================
# 2. Agent Definition with MCP Toolset
# =====================================================================
root_agent = LlmAgent(
    name="mcp_stdio_weather_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that uses a local FastMCP weather service via Stdio transport.",
    instruction=(
        "You are a weather assistant. When asked about weather in any city, "
        "use the MCP weather tool discovered from the local MCP server to provide accurate information."
    ),
    tools=[toolset],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - toolset.close(): In custom runners, call `await toolset.close()` to cleanly terminate the subprocess.
    # - generate_content_config: Control temperature and generation parameters.
)
