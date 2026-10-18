"""Module 02: Dev Inner Loop - Multi-Jurisdiction Tax & Audit Agent.

Demonstrates authoring rich, type-annotated domain tools with docstrings
and session state interaction, designed to be tested via `agents-cli playground`
and `agents-cli run`.

Key Architectural Concepts:
----------------------------
1. **OpenAPI Schema Generation**:
   ADK inspects function signatures and Google-style docstrings to generate
   parameter descriptions for Gemini function calling.
2. **Session Context Injection**:
   Accessing `tool_context: ToolContext` lets tools read user metadata and
   mutate `tool_context.state` across turns.

Usage:
------
- Web Playground:
    agents-cli playground
- Standalone runner:
    uv run python agent_noweb.py
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


# Pre-configured jurisdiction tax lookup
TAX_RATES = {
    ("miami", "fl"): 0.070,
    ("austin", "tx"): 0.0825,
    ("seattle", "wa"): 0.1035,
    ("new york", "ny"): 0.08875,
}


def calculate_jurisdiction_tax(
    amount: float, city: str, state: str, tool_context: ToolContext
) -> dict:
  """Calculates sales tax for a given transaction amount in a US municipality.

  Args:
      amount: The pretax financial amount in USD (e.g. 250.0).
      city: City name (e.g. 'Miami', 'Austin').
      state: Two-letter US state postal abbreviation (e.g. 'FL', 'TX').
      tool_context: Runtime context injected by ADK.

  Returns:
      dict: Breakdown containing base rate, computed tax, and total transaction amount.
  """
  key = (city.strip().lower(), state.strip().lower())
  rate = TAX_RATES.get(key, 0.065)  # Default fallback state rate

  tax_usd = round(amount * rate, 2)
  total_usd = round(amount + tax_usd, 2)

  # Track cumulative calculations in session state
  prior_total = tool_context.state.get("session_cumulative_tax", 0.0)
  tool_context.state["session_cumulative_tax"] = round(prior_total + tax_usd, 2)

  print(f"\n📊 [Tax Tool] {city}, {state} @ {rate*100}% on ${amount} -> Tax: ${tax_usd}")

  return {
      "city": city.title(),
      "state": state.upper(),
      "rate_pct": round(rate * 100, 3),
      "pretax_amount_usd": amount,
      "tax_usd": tax_usd,
      "total_transaction_usd": total_usd,
      "cumulative_session_tax_usd": tool_context.state["session_cumulative_tax"],
  }


# ==============================================================================
# Agent Definition
# ==============================================================================
root_agent = LlmAgent(
    name="TaxAuditAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Calculates municipal tax rates and tracks cumulative transaction amounts.",
    instruction=(
        "You are an expert sales tax and billing calculation assistant. "
        "When a user asks for tax calculation, use calculate_jurisdiction_tax. "
        "Provide a clear, tabular receipt breakdown showing the rate percentage, "
        "pretax amount, tax, and total."
    ),
    tools=[calculate_jurisdiction_tax],
)

# ==============================================================================
# 💡 Learning Note: Other Popular & Useful Parameters
# ==============================================================================
# 1. `generate_content_config` (temperature=0.0):
#    Tax calculation agents require deterministic math; zero temperature avoids variation.
# 2. `before_tool_callback`:
#    Can intercept arguments before execution to validate that `amount > 0`.
# ==============================================================================
