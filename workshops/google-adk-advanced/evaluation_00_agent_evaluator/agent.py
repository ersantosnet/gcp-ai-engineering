"""SRE Incident Response Agent under Systematic Evaluation.

Subject of automated evaluation assessing tool trajectory fidelity and rubric satisfaction.
"""

from google.adk.agents import Agent


def get_service_metrics(service_name: str, region: str) -> dict[str, str | float]:
    """Retrieves real-time performance telemetry for a microservice.

    Args:
        service_name: Microservice identifier (e.g. 'payment-gateway', 'inventory-cache').
        region: Google Cloud region (e.g. 'us-central1').
    """
    return {
        "service": service_name,
        "region": region,
        "cpu_usage_pct": 38.4,
        "memory_usage_pct": 61.2,
        "error_rate_pct": 0.02,
        "status": "HEALTHY",
    }


def restart_service(service_name: str) -> dict[str, str]:
    """Initiates a rolling restart of a microservice deployment.

    Args:
        service_name: Microservice identifier to restart.
    """
    return {
        "service": service_name,
        "status": "RESTARTED",
        "deployment_id": "restart-9921",
        "message": f"Successfully initiated rolling restart for '{service_name}'.",
    }


root_agent = Agent(
    name="sre_eval_target_agent",
    model="gemini-2.5-flash",
    description="Automated SRE assistant for microservice telemetry and rolling deployments.",
    instruction=(
        "You are an automated Site Reliability Engineer (SRE). "
        "When asked about service telemetry or error rates, ALWAYS invoke `get_service_metrics`. "
        "When asked to restart a service, ALWAYS invoke `restart_service`. "
        "Summarize tool responses clearly and succinctly."
    ),
    tools=[get_service_metrics, restart_service],
)
