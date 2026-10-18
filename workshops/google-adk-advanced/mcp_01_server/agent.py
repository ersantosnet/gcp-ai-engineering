"""Module: mcp_01_server / agent.py

Demonstrates dual-use tool design: reusing native Python functions decorated with `@mcp.tool()`
directly inside an ADK `LlmAgent` for the Web UI, while also serving them externally via FastMCP.

Concepts Covered:
  - Dual-Use Architecture: Clean Python tool functions can be imported into ADK agents natively
    without network overhead, while simultaneously being served to external MCP clients.
  - Zero Duplication: A single source of truth for business tool logic and docstrings.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Customer success desks, IT service management (ITSM), and CRM integrations.
"""
import os

from google.adk.agents import LlmAgent
from server import create_support_ticket, lookup_customer

# =====================================================================
# 1. Native ADK Agent Definition
# =====================================================================
# Reuses the exact same functions defined in server.py
root_agent = LlmAgent(
    name="EnterpriseCustomerDesk",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Enterprise customer desk agent that looks up customer tiers and files support tickets.",
    instruction=(
        "You are an enterprise customer success desk agent. Use `lookup_customer` to verify accounts "
        "and `create_support_ticket` to file escalations. Be courteous, clear, and professional."
    ),
    tools=[lookup_customer, create_support_ticket],
    # 💡 Learning Note: Other Useful Options
    # - This agent runs in ADK Web directly, while server.py can be invoked concurrently by Claude Desktop or Cursor.
)
