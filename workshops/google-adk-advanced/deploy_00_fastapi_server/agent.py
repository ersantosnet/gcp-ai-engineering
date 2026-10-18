"""Module: deploy_00_fastapi_server / agent.py

Demonstrates configuring an ADK agent for production microservice deployment
behind a high-performance FastAPI server.

Concepts Covered:
  - Containerized Microservice Deployment: Packaging an ADK agent into a standalone web service.
  - FinOps Domain Tools: Tool for calculating cloud infrastructure cost analytics and idle VM waste.
  - Decoupling Agent from Transport: The agent remains decoupled from HTTP/REST/SSE concerns,
    enabling it to run via `adk web`, CLI, or custom FastAPI routes.
  - Dual-entry execution: Run in ADK Web UI (`adk web`), terminal test client (`uv run python agent_noweb.py`),
    or serve with Uvicorn (`uvicorn server:app --port 8000`).

💡 Real-World Use Case:
  Exposing internal agents to frontend single-page apps (React/Next.js/Vue), mobile apps,
  or enterprise Slack/Teams bots via standard HTTP and Server-Sent Events (SSE).
"""
import os

from google.adk.agents import LlmAgent


# =====================================================================
# 1. FinOps Cost Analysis Tool
# =====================================================================
def get_cloud_cost_summary(billing_account: str) -> dict[str, str | float]:
  """Retrieves current monthly spend and optimization recommendations for a billing account.

  Args:
      billing_account: GCP Billing Account identifier (e.g. '01A2B3-4C5D6E').

  Returns:
      dict: Current spend, forecasted total, and potential idle VM cost savings.
  """
  print(f"\n📊 [FinOps Tool] Looking up billing summary for '{billing_account}'...")
  return {
      "billing_account": billing_account,
      "current_month_spend_usd": 12450.75,
      "forecasted_month_end_usd": 18200.00,
      "idle_vm_savings_usd": 1420.00,
      "status": "ANALYSIS_COMPLETE",
  }


# =====================================================================
# 2. Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="finops_microservice_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Enterprise FinOps assistant providing real-time cloud cost analytics.",
    instruction=(
        "You are an enterprise FinOps assistant. "
        "When the user asks about cloud costs, billing, or spend analysis, "
        "always invoke `get_cloud_cost_summary` to retrieve verified billing metrics."
    ),
    tools=[get_cloud_cost_summary],
)
