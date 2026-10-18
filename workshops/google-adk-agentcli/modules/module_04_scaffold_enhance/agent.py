"""Module 04: Scaffold Enhance - Production-Enhanced Agent.

Demonstrates an agent enhanced with container deployment specifications,
Terraform infrastructure, and CI/CD pipelines.

Key Architectural Concepts:
----------------------------
1. **Code Preservation**:
   Business logic and tools remain identical to the prototype phase,
   while deployment infrastructure surrounds the code cleanly.

Usage:
------
- Web Playground:
    agents-cli playground
- Standalone runner:
    uv run python agent_noweb.py
"""
import os

from google.adk.agents import LlmAgent


def get_production_readiness() -> dict:
  """Checks production readiness and infrastructure enhancement status.

  Returns:
      dict: Verification of Dockerfile, Terraform, and CI/CD workflows.
  """
  return {
      "has_dockerfile": True,
      "has_terraform_single_project": True,
      "has_cicd_pipeline": True,
      "deployment_target": "cloud_run",
      "status": "READY_FOR_DEPLOY",
  }


root_agent = LlmAgent(
    name="ProductionEnhancedAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Agent upgraded with Docker, Terraform, and CI/CD configurations.",
    instruction=(
        "You are an enterprise production-ready assistant. Use get_production_readiness "
        "to verify environment readiness before triggering deployment."
    ),
    tools=[get_production_readiness],
)
