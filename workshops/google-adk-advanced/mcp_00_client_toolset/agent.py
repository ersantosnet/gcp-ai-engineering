"""Module: mcp_00_client_toolset / agent.py

Demonstrates connecting an ADK agent to an external Model Context Protocol (MCP) server
using `McpToolset` over the Standard I/O (`stdio`) transport.

Concepts Covered:
  - Model Context Protocol (MCP): Open industry standard for exposing tools, prompts, and resources.
  - `McpToolset`: High-level ADK adapter that spawns the MCP server as a managed subprocess,
    discovers tool schemas, and exposes them dynamically to Gemini.
  - Subprocess Isolation: Financial calculation tools execute inside a separate process boundary.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Financial services, mortgage calculators, investment advisory bots, and enterprise
  risk modeling engines integrated through open MCP tool plugins.
"""

import os
import sys
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset, StdioConnectionParams
from mcp.client.stdio import StdioServerParameters

server_script_path = os.path.join(os.path.dirname(__file__), "server_mcp.py")

# =====================================================================
# 1. MCP Toolset Configuration
# =====================================================================
# McpToolset launches server_mcp.py as a subprocess using the current Python binary.
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[server_script_path],
        )
    )
)

# =====================================================================
# 2. Agent Definition with MCP Toolset
# =====================================================================
root_agent = LlmAgent(
    name="FinancialAdvisoryAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Financial advisory agent powered by an external MCP server for interest and loan calculations.",
    instruction=(
        "You are an expert financial consultant. When users inquire about compound interest, "
        "savings growth, or mortgage/loan payments, use the external MCP calculation tools. "
        "Summarize the calculations clearly with formatted dollar amounts."
    ),
    tools=[mcp_toolset],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - mcp_toolset.close(): Always ensure clean connection shutdown in custom runner pipelines.
    # - generate_content_config: Adjust temperature (e.g. 0.1) for exact mathematical reporting.
)
