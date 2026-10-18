"""Module: mcp_00_client_toolset / server_mcp.py

Standalone Stdio FastMCP server providing financial interest and loan calculation tools.

Concepts Covered:
  - Model Context Protocol (MCP): Open standard enabling models to discover and execute tools securely.
  - `@mcp.tool()`: Auto-generates JSON Schema contracts for input parameters and return payloads.
  - Stdio Transport: Communicates over stdin/stdout pipes with parent processes.
"""

import sys

try:
  from mcp.server.mcpserver import MCPServer
except ImportError:
  from mcp.server.fastmcp import FastMCP as MCPServer

# Initialize MCPServer
mcp = MCPServer("FinancialCalculationServer")


@mcp.tool()
def calculate_compound_interest(
    principal: float,
    rate_percent: float,
    years: int,
) -> dict:
  """Calculates compound interest over a specified duration.

  Args:
      principal: Initial investment amount in USD.
      rate_percent: Annual interest rate in percent (e.g., 5.0 for 5%).
      years: Investment duration in years.

  Returns:
      dict: Investment calculation breakdown.
  """
  rate = rate_percent / 100.0
  total = principal * ((1 + rate) ** years)
  interest = total - principal
  return {
      "principal_usd": principal,
      "rate_percent": rate_percent,
      "years": years,
      "total_amount_usd": round(total, 2),
      "interest_earned_usd": round(interest, 2),
  }


@mcp.tool()
def estimate_monthly_loan_payment(
    principal: float,
    annual_rate_percent: float,
    loan_term_years: int,
) -> dict:
  """Calculates monthly amortized payment for a loan.

  Args:
      principal: Total loan principal amount in USD.
      annual_rate_percent: Annual interest rate in percent (e.g. 6.5).
      loan_term_years: Duration of the loan in years.

  Returns:
      dict: Monthly payment and total loan cost breakdown.
  """
  monthly_rate = (annual_rate_percent / 100.0) / 12.0
  n_payments = loan_term_years * 12
  if monthly_rate == 0:
    monthly_payment = principal / n_payments
  else:
    monthly_payment = (
        principal
        * (monthly_rate * (1 + monthly_rate) ** n_payments)
        / ((1 + monthly_rate) ** n_payments - 1)
    )
  total_payment = monthly_payment * n_payments
  return {
      "loan_principal_usd": principal,
      "monthly_payment_usd": round(monthly_payment, 2),
      "total_payment_usd": round(total_payment, 2),
      "total_interest_usd": round(total_payment - principal, 2),
  }


if __name__ == "__main__":
  mcp.run(transport="stdio")
