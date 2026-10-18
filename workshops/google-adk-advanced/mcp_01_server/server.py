"""Module: mcp_01_server / server.py

Standalone FastMCP server providing Customer Success tools (lookup_customer, create_support_ticket)
over the Model Context Protocol (MCP).

Concepts Covered:
  - Building an MCP Server: Exposing internal databases, customer portals, or APIs
    as standardized MCP tools.
  - Interoperability: Any external MCP-compliant host (Cursor, Claude Desktop, other ADK agents)
    can discover and invoke these tools over JSON-RPC.
  - Stdio Transport: Server communicates over standard I/O pipes.
"""

import sys

try:
  from mcp.server.mcpserver import MCPServer
except ImportError:
  from mcp.server.fastmcp import FastMCP as MCPServer

# Initialize MCPServer with service name
mcp = MCPServer("EnterpriseCustomerService")


# In-memory customer record store
CUSTOMER_DATABASE = {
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


@mcp.tool()
def lookup_customer(customer_id: str) -> dict:
  """Looks up customer account details, tier, and open tickets.

  Args:
      customer_id: The unique identifier for the customer (e.g. 'CUST-1001').

  Returns:
      dict: Customer profile and status.
  """
  return CUSTOMER_DATABASE.get(
      customer_id,
      {"error": f"Customer '{customer_id}' not found in registry."},
  )


@mcp.tool()
def create_support_ticket(
    customer_id: str,
    issue_summary: str,
    priority: str = "medium",
) -> dict:
  """Files a new support escalation ticket for a customer.

  Args:
      customer_id: The customer account identifier (e.g. 'CUST-1001').
      issue_summary: Brief description of the reported issue.
      priority: Severity level ('low', 'medium', 'high', 'critical').

  Returns:
      dict: Support ticket receipt with dispatch status.
  """
  return {
      "ticket_id": "TICK-98214",
      "customer_id": customer_id,
      "summary": issue_summary,
      "priority": priority.upper(),
      "status": "QUEUED_FOR_DISPATCH",
  }


if __name__ == "__main__":
  # Run FastMCP over stdio transport
  mcp.run(transport="stdio")
