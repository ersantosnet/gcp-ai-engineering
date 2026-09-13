import os
import sys
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams

server_script = os.path.join(os.path.dirname(__file__), "server.py")

# Configure connection to local FastMCP server via Stdio transport
toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params={
            "command": sys.executable,
            "args": [server_script],
        }
    )
)

# Export root_agent for ADK Web and CLI runners
root_agent = LlmAgent(
    name="mcp_stdio_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that uses a local MCP weather service via Stdio.",
    instruction="You are a weather assistant. Use the MCP weather tool to look up weather information when requested.",
    tools=[toolset],
)
