import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

mcp_url = os.getenv("MCP_HTTP_URL", "http://localhost:8000/mcp")

# Configure connection to remote MCP server via Streamable HTTP
toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=mcp_url
    )
)

# Export root_agent for ADK Web and CLI runners
root_agent = LlmAgent(
    name="mcp_streamable_http_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that accesses remote MCP weather tools over modern Streamable HTTP.",
    instruction="You are a weather assistant. Use the remote Streamable HTTP weather tool to look up current weather data.",
    tools=[toolset],
)
