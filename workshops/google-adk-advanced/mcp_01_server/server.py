"""Lesson: Creating an MCP Server in Google ADK.

Demonstrates creating a Model Context Protocol (MCP) server that exposes
business tools and data sources so external MCP clients (such as Claude Desktop,
Cursor, or other AI agents) can discover and execute them.
"""

import sys
from google.adk.dependencies._mcp import FastMCP

# Initialize the MCP Server instance
mcp = FastMCP("EnterpriseCustomerService")


@mcp.tool()
def lookup_customer(customer_id: str) -> dict:
  """Looks up customer account details, tier, and open tickets.

  Args:
      customer_id: The unique identifier for the customer (e.g. 'CUST-1001').

  Returns:
      dict: Customer profile and status.
  """
  db = {
      "CUST-1001": {
          "name": "Alice Johnson",
          "tier": "Enterprise Platinum",
          "open_tickets": 0,
          "status": "Active",
      },
      "CUST-1002": {
          "name": "Bob Smith",
          "tier": "Standard Business",
          "open_tickets": 2,
          "status": "Active",
      },
  }
  return db.get(
      customer_id,
      {"error": f"Customer '{customer_id}' not found in registry."},
  )


@mcp.tool()
def create_support_ticket(
    customer_id: str, issue_summary: str, priority: str = "medium"
) -> dict:
  """Files a new support escalation ticket for a customer.

  Args:
      customer_id: The customer account identifier.
      issue_summary: Brief description of the reported issue.
      priority: Severity level ('low', 'medium', 'high', 'critical').

  Returns:
      dict: Support ticket receipt.
  """
  return {
      "ticket_id": "TICK-98214",
      "customer_id": customer_id,
      "summary": issue_summary,
      "priority": priority.upper(),
      "status": "QUEUED_FOR_DISPATCH",
  }


if __name__ == "__main__":
  # Run over standard input/output (stdio) transport
  mcp.run(transport="stdio")
