"""Module: mcp_server_02_remote_streamablehttp / server.py

Standalone FastMCP server providing tools over Streamable HTTP transport.

Concepts Covered:
  - Streamable HTTP Transport: Uses standard HTTP POST with streaming response bodies (chunked transfer).
  - Proxy & Gateway Friendly: Unlike SSE or WebSockets, works seamlessly through all modern cloud
    load balancers, Cloud Run, API Gateways, and corporate proxies without connection timeouts.
  - Port & Host Configuration: Defaults to `http://localhost:8000/mcp`.
"""

import requests
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server with Streamable HTTP branding
mcp = FastMCP("Remote Weather Service (Streamable HTTP)")


# Expose weather tool over Streamable HTTP
@mcp.tool()
def get_current_weather(city: str) -> str:
  """Get the current weather forecast for a given city in Celsius.

  Args:
      city: Name of the city (e.g., 'Berlin', 'Madrid', 'San Francisco').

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
  # Run FastMCP server using Streamable HTTP transport.
  # Clients connect to http://localhost:8000/mcp by default.
  mcp.run(transport="streamable-http")