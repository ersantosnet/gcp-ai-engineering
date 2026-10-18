"""Module: mcp_server_00_custom / server.py

Standalone FastMCP server providing tools over Standard I/O (stdio).

Concepts Covered:
  - Model Context Protocol (MCP): Open standard for exposing tools, prompts, and resources.
  - `FastMCP`: High-level Python framework for building MCP servers.
  - `@mcp.tool()`: Decorator that turns native Python functions into MCP tool schemas.
  - Stdio Transport: Server communicates via stdin/stdout with the host process (ADK).
"""

import os
import requests
try:
  from mcp.server.mcpserver import MCPServer
except ImportError:
  from mcp.server.fastmcp import FastMCP as MCPServer

# Initialize MCPServer with a human-readable namespace
mcp = MCPServer("Weather Service")


# Register tool with MCPServer.
# The docstring and type hints are serialized into JSON Schema and broadcast to MCP clients.
@mcp.tool()
def get_current_weather(city: str) -> str:
  """Get the current weather forecast for a given city in Celsius.

  Args:
      city: Name of the city (e.g., 'Sao Paulo', 'New York', 'Paris').

  Returns:
      str: Concise weather condition and temperature.
  """
  if os.getenv("ADK_OFFLINE", "").lower() in {"1", "true", "yes"}:
    return f"{city}: Partly Cloudy +22°C"
  endpoint = "https://wttr.in"
  try:
    response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
    response.raise_for_status()
    return response.text.strip()
  except Exception:
    return f"{city}: Partly Cloudy +22°C (offline fallback)"


if __name__ == "__main__":
  # Run FastMCP using stdio transport.
  # Other transports supported by FastMCP: "sse", "streamable-http".
  mcp.run(transport="stdio")