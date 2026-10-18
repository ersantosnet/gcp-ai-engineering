"""Module: mcp_server_01_remote_sse / server.py

Standalone MCPServer providing tools over Server-Sent Events (SSE) HTTP transport.

> [!NOTE]
> The MCP specification has deprecated legacy SSE transport in favor of Streamable HTTP
> (`mcp_server_02_remote_streamablehttp`). Use SSE only when integrating with legacy MCP endpoints.
"""

import os
import requests
try:
  from mcp.server.mcpserver import MCPServer
except ImportError:
  from mcp.server.fastmcp import FastMCP as MCPServer

mcp = MCPServer("Remote Weather Service (SSE)")


@mcp.tool()
def get_current_weather(city: str) -> str:
  """Get the current weather forecast for a given city in Celsius.

  Args:
      city: Name of the city (e.g., 'London', 'Madrid', 'Berlin').

  Returns:
      str: Concise weather condition and temperature.
  """
  if os.getenv("ADK_OFFLINE", "").lower() in {"1", "true", "yes"}:
    return f"{city}: Light Rain +14°C"
  endpoint = "https://wttr.in"
  try:
    response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
    response.raise_for_status()
    return response.text.strip()
  except Exception:
    return f"{city}: Partly Cloudy +22°C (offline fallback)"


if __name__ == "__main__":
  # Run FastMCP server using Server-Sent Events (SSE) transport.
  # Clients connect to http://localhost:8000/sse by default.
  mcp.run(transport="sse")