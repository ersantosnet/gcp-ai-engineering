"""Lesson: Creating an MCP Server in Google ADK - Agent Definition.

Exposes the customer service tools natively in ADK for web interaction, while
`server.py` exposes them simultaneously over the Model Context Protocol (MCP).
"""

from google.adk.agents import LlmAgent
from server import create_support_ticket, lookup_customer

root_agent = LlmAgent(
    name="EnterpriseCustomerDesk",
    model="gemini-2.5-flash",
    description="Enterprise customer desk agent that looks up customer tiers and files support tickets.",
    instruction=(
        "You are an enterprise customer success desk agent. Use lookup_customer to verify accounts "
        "and create_support_ticket to file escalations. Be courteous, clear, and professional."
    ),
    tools=[lookup_customer, create_support_ticket],
)
