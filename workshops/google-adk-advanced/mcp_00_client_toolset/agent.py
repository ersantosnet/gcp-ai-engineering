"""Lesson: Model Context Protocol (MCP) Client via McpToolset.

Demonstrates connecting an ADK agent to an external Model Context Protocol (MCP) server
using `McpToolset`. The toolset spawns the MCP server as a subprocess, negotiates capabilities,
discovers tools, and exposes them directly to Gemini.
"""

import os
import sys
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset, StdioConnectionParams
from mcp.client.stdio import StdioServerParameters

server_script_path = os.path.join(os.path.dirname(__file__), "server_mcp.py")

# Configure McpToolset with standard I/O parameters
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[server_script_path],
        )
    )
)

# Define agent equipped with the MCP toolset
root_agent = LlmAgent(
    name="FinancialAdvisoryAgent",
    model="gemini-2.5-flash",
    description="Financial advisory agent powered by an external MCP server for interest and loan calculations.",
    instruction=(
        "You are an expert financial consultant. When users inquire about compound interest, "
        "savings growth, or mortgage/loan payments, use the external MCP calculation tools. "
        "Summarize the calculations clearly with formatted dollar amounts."
    ),
    tools=[mcp_toolset],
)
