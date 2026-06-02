from mcp.server.fastmcp import FastMCP
import requests

# create mcp server
mcp = FastMCP("Weather Service")

# add a tool
@mcp.tool()
def get_current_weather(city: str):
    """Get current weather in a city."""
    endpoint = "https://wttr.in"
    response = requests.get(f"{endpoint}/{city}")
    #return response.json()
    return response.text

if __name__ == "__main__":
    mcp.run(
      transport="streamable-http", # other options: sse, streamable-http
    )