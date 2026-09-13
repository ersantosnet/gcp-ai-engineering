"""Production Agent for FastAPI Microservice Deployment.

Equipped with FinOps cost inspection tools to demonstrate enterprise microservice execution.
"""

from google.adk.agents import Agent


def get_cloud_cost_summary(billing_account: str) -> dict[str, str | float]:
    """Retrieves current monthly spend and optimization recommendations for a billing account.

    Args:
        billing_account: GCP Billing Account identifier (e.g. '01A2B3-4C5D6E').
    """
    return {
        "billing_account": billing_account,
        "current_month_spend_usd": 12450.75,
        "forecasted_month_end_usd": 18200.00,
        "idle_vm_savings_usd": 1420.00,
        "status": "ANALYSIS_COMPLETE",
    }


root_agent = Agent(
    name="finops_microservice_agent",
    model="gemini-2.5-flash",
    description="Enterprise FinOps assistant providing real-time cloud cost analytics.",
    instruction=(
        "You are an enterprise FinOps assistant. "
        "When the user asks about cloud costs, billing, or spend analysis, "
        "invoke `get_cloud_cost_summary` to retrieve verified billing metrics."
    ),
    tools=[get_cloud_cost_summary],
)
