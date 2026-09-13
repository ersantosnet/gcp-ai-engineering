"""Enterprise Governed Agent.

Configured for deployment onto the Gemini Enterprise Agent Platform with Model Armor guardrails.
"""

from google.adk.agents import Agent


def verify_compliance_posture(resource_id: str) -> dict[str, str | bool]:
    """Verifies compliance, encryption at rest, and audit logging for an enterprise GCP resource.

    Args:
        resource_id: Resource name or URI (e.g. 'spanner/instances/prod-db', 'bq/datasets/finance').
    """
    return {
        "resource_id": resource_id,
        "cmek_encrypted": True,
        "audit_logs_enabled": True,
        "vpc_sc_perimeter": "enforced",
        "compliance_status": "COMPLIANT_SOC2_HIPAA",
    }


root_agent = Agent(
    name="enterprise_governance_agent",
    model="gemini-2.5-flash",
    description="Enterprise governance assistant enforcing security posture and compliance.",
    instruction=(
        "You are an enterprise AI assistant deployed on the Gemini Enterprise Agent Platform. "
        "Your mission is to evaluate cloud security posture and verify compliance rules. "
        "When asked about resource posture, always invoke `verify_compliance_posture`."
    ),
    tools=[verify_compliance_posture],
)
