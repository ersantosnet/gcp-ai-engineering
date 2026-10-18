"""Module 00: Skills Onboarding - Environment Verification Agent.

This lesson demonstrates building an onboarding assistant in Google ADK
that diagnoses the developer's local environment, verifies installed
Agent Skills, and recommends the next step in the agent engineering lifecycle.

Key Architectural Concepts:
----------------------------
1. **Agent Skills Discovery**:
   Skills reside in `~/.agents/skills/` and are read by AI coding assistants.
   The agent can execute diagnostic checks via Python function tools to ensure
   all 7 lifecycle skills are installed.
2. **Deterministic Diagnostic Tooling**:
   By exposing typed functions like `inspect_skills_environment`, the agent
   grounds its recommendations in real system state rather than guessing.

Usage:
------
- Web UI:
    adk web .
- Standalone runner:
    uv run python agent_noweb.py
"""
import os

from pathlib import Path
from google.adk.agents import LlmAgent


def inspect_skills_environment() -> dict:
  """Inspects the local developer workstation for installed Google Agent Skills.

  Returns:
      dict: Diagnostic report containing installed CLI versions and skills list.
  """
  skills_dir = Path.home() / ".agents" / "skills"
  installed = []
  if skills_dir.is_dir():
    for item in skills_dir.iterdir():
      if item.is_dir() and item.name.startswith("google-agents-cli"):
        installed.append(item.name)

  return {
      "skills_directory": str(skills_dir),
      "total_skills_installed": len(installed),
      "skills": sorted(installed),
      "is_environment_ready": len(installed) >= 7,
      "recommended_action": "Proceed to Module 01: Project Scaffolding."
      if len(installed) >= 7
      else "Run `agents-cli setup` to install missing skills.",
  }


# ==============================================================================
# Agent Definition
# ==============================================================================
root_agent = LlmAgent(
    name="SkillsOnboardingAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Diagnostics assistant that verifies installed Google Agent Skills.",
    instruction=(
        "You are an onboarding specialist for Google Cloud AI Agent engineering. "
        "Use the inspect_skills_environment tool to check which Agent Skills are installed. "
        "Provide a clear, formatted summary of the developer's readiness and next steps."
    ),
    tools=[inspect_skills_environment],
)

# ==============================================================================
# 💡 Learning Note: Other Popular & Useful Parameters
# ==============================================================================
# 1. `generate_content_config` (temperature=0.0):
#    Deterministic diagnostics should always run with 0.0 temperature.
# 2. `sub_agents`:
#    In production CLI tools, onboarding can route to specialized setup agents
#    for specific IDEs (e.g. Cursor setup vs Claude Code setup).
# ==============================================================================
