import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, SseConnectionParams

sse_url = os.getenv("MCP_SSE_URL", "http://localhost:8000/sse")

# Configure connection to remote MCP server via Server-Sent Events (SSE)
toolset = McpToolset(
    connection_params=SseConnectionParams(
        url=sse_url
    )
)

# Export root_agent for ADK Web and CLI runners
root_agent = LlmAgent(
    name="mcp_sse_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that accesses remote MCP weather tools over Server-Sent Events (SSE).",
    instruction="You are a weather assistant. Use the remote MCP weather tool to look up current weather data.",
    tools=[toolset],
)
