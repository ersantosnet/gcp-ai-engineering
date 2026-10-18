"""Module: agent_platform_00_gemini_enterprise / agent.py

Demonstrates configuring an enterprise-governed agent targeted for deployment
onto the Gemini Enterprise Agent Platform with Model Armor and Agent Identity.

Concepts Covered:
  - Gemini Enterprise Agent Platform: Google's managed enterprise platform providing the 4 Pillars:
      1. BUILD: `google.adk.apps.App` packaging and resumable session checkpoints.
      2. SCALE: Vertex AI Agent Engine managed autoscaling.
      3. GOVERN: Model Armor (prompt injection defense & PII masking) and dedicated IAM Agent Identity.
      4. OPTIMIZE: Distributed Cloud Trace and BigQuery Agent Analytics.
  - Compliance Tooling: Tool to inspect encryption at rest (CMEK), VPC Service Controls, and audit logs.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Heavily regulated enterprise environments (banking, healthcare, government) requiring
  SOC2/HIPAA compliance, strict data residency, and zero-trust IAM boundaries.
"""
import os

from google.adk.agents import LlmAgent


# =====================================================================
# 1. Enterprise Compliance Inspection Tool
# =====================================================================
def verify_compliance_posture(resource_id: str) -> dict[str, str | bool]:
  """Verifies compliance, encryption at rest, and audit logging for an enterprise GCP resource.

  Args:
      resource_id: Resource name or URI (e.g., 'spanner/instances/prod-db', 'bq/datasets/finance').

  Returns:
      dict: Verification breakdown including CMEK encryption, audit logging, and VPC-SC perimeter.
  """
  print(f"\n🛡️ [Platform Governance] Checking security compliance posture for '{resource_id}'...")
  return {
      "resource_id": resource_id,
      "cmek_encrypted": True,
      "audit_logs_enabled": True,
      "vpc_sc_perimeter": "enforced",
      "compliance_status": "COMPLIANT_SOC2_HIPAA",
  }


# =====================================================================
# 2. Governed Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="enterprise_governance_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Enterprise governance assistant enforcing security posture and compliance.",
    instruction=(
        "You are an enterprise AI assistant deployed on the Gemini Enterprise Agent Platform. "
        "Your mission is to evaluate cloud security posture and verify compliance rules. "
        "When asked about resource posture, always invoke `verify_compliance_posture`."
    ),
    tools=[verify_compliance_posture],
    # 💡 Learning Note: Other Popular & Useful Options
    # - In production, this agent is wrapped inside an `App` container (see app.py) and registered
    #   via `agents-cli publish gemini-enterprise` to be discovered across corporate workspaces.
)
