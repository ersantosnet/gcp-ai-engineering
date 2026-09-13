"""Module: mcp_server_01_remote_sse / server.py

Standalone FastMCP server providing tools over Server-Sent Events (SSE) HTTP transport.

Concepts Covered:
  - Remote MCP Architecture: Server runs independently over HTTP, decoupled from agent clients.
  - SSE Transport: Server pushes event streams to clients over persistent HTTP connections.
  - Port & Host Configuration: Defaults to `http://localhost:8000/sse`.
"""

import requests
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server with a service title
mcp = FastMCP("Remote Weather Service (SSE)")


# Expose weather tool over SSE
@mcp.tool()
def get_current_weather(city: str) -> str:
  """Get the current weather forecast for a given city in Celsius.

  Args:
      city: Name of the city (e.g., 'London', 'Madrid', 'Berlin').

  Returns:
      str: Concise weather condition and temperature.
  """
  endpoint = "https://wttr.in"
  try:
    response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
    response.raise_for_status()
    return response.text.strip()
  except Exception as err:
    return f"Unable to fetch weather for {city}: {err}"


if __name__ == "__main__":
  # Run FastMCP server using Server-Sent Events (SSE) transport.
  # Clients connect to http://localhost:8000/sse by default.
  mcp.run(transport="sse")