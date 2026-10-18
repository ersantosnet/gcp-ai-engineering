"""Module: evaluation_00_agent_evaluator / agent.py

Demonstrates designing agents for systematic quantitative evaluation ("Evals Beyond Vibes")
using ADK's `EvalSet` and `PrebuiltMetrics`.

Concepts Covered:
  - Agent Evaluation Harness: Replacing subjective prompt inspection with automated test sets.
  - Tool Trajectory Fidelity: Measuring whether the agent invokes the exact expected tools
    in the proper sequence with correct argument schemas.
  - Rubric-Based Response Quality: Grading answer tone, conciseness, and accuracy using LLM-as-a-judge.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  CI/CD regression testing for AI agents, verifying that prompt or tool modifications
  never break critical operational workflows before deploying to production.
"""
import os

from google.adk.agents import LlmAgent


# =====================================================================
# 1. Operational Tools under Test
# =====================================================================
def get_service_metrics(service_name: str, region: str) -> dict[str, str | float]:
  """Retrieves real-time performance telemetry for a microservice.

  Args:
      service_name: Microservice identifier (e.g., 'payment-gateway', 'inventory-cache').
      region: Google Cloud region (e.g., 'us-central1').

  Returns:
      dict: CPU, memory, error rate, and health status.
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

  Returns:
      dict: Rolling restart confirmation and deployment ID.
  """
  return {
      "service": service_name,
      "status": "RESTARTED",
      "deployment_id": "restart-9921",
      "message": f"Successfully initiated rolling restart for '{service_name}'.",
  }


# =====================================================================
# 2. SRE Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="sre_eval_target_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Automated SRE assistant for microservice telemetry and rolling deployments.",
    instruction=(
        "You are an automated Site Reliability Engineer (SRE). "
        "When asked about service telemetry or error rates, ALWAYS invoke `get_service_metrics`. "
        "When asked to restart a service, ALWAYS invoke `restart_service`. "
        "Summarize tool responses clearly and succinctly."
    ),
    tools=[get_service_metrics, restart_service],
    # 💡 Learning Note: Other Useful Options
    # - In CI/CD pipelines, this agent is evaluated against `eval_dataset.json` before merging pull requests.
)
