"""Module 03: The Quality Flywheel - Agent Under Evaluation.

This agent is configured to be evaluated against `tax_eval_dataset.json`
using `agents-cli eval run`.

Key Architectural Concepts:
----------------------------
1. **Eval Grounding**:
   Instruction specifies strict adherence to tax calculations and formatting,
   aligning with evaluation dataset rubrics.
2. **Deterministic Tool Behavior**:
   Structured dictionaries returned from tools must match expected trajectory schemas.

Usage:
------
- Web Playground:
    agents-cli playground
- CLI Evaluation:
    agents-cli eval run
- Standalone runner:
    uv run python agent_noweb.py
"""
import os

from google.adk.agents import LlmAgent

TAX_RATES = {
    ("miami", "fl"): 0.070,
    ("austin", "tx"): 0.0825,
    ("seattle", "wa"): 0.1035,
}


def calculate_jurisdiction_tax(amount: float, city: str, state: str) -> dict:
  """Calculates sales tax for a given transaction amount in a US municipality.

  Args:
      amount: The pretax dollar amount.
      city: Municipal city name.
      state: State postal code.

  Returns:
      dict: Calculated tax, effective rate, and grand total.
  """
  key = (city.strip().lower(), state.strip().lower())
  rate = TAX_RATES.get(key, 0.065)

  tax_usd = round(amount * rate, 2)
  total_usd = round(amount + tax_usd, 2)

  return {
      "city": city.title(),
      "state": state.upper(),
      "rate_pct": round(rate * 100, 2),
      "pretax_amount_usd": amount,
      "tax_usd": tax_usd,
      "total_transaction_usd": total_usd,
  }


root_agent = LlmAgent(
    name="TaxEvaluatedAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Agent subject to automated evaluation testing and prompt optimization.",
    instruction=(
        "You are an automated tax calculation agent. When asked for tax, "
        "always use calculate_jurisdiction_tax. State the tax amount, rate percentage, "
        "and grand total clearly in your final response."
    ),
    tools=[calculate_jurisdiction_tax],
)
