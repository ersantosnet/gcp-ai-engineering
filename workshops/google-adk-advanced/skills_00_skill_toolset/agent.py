"""Module: skills_00_skill_toolset / agent.py

Demonstrates ADK 2.x `SkillToolset` for progressive disclosure of domain skills
(`list_skills` -> `load_skill` -> `load_skill_resource`) without bloating the initial system prompt.

Security Note:
  - This lesson uses instruction and reference markdown files only (`SKILL.md` and `references/slo_policy.md`).
  - Never attach `UnsafeLocalCodeExecutor` to `SkillToolset` in untrusted or multi-tenant environments.
"""

import os
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
SKILLS_ROOT = Path(__file__).resolve().parent / "skills"

sre_skill = load_skill_from_dir(SKILLS_ROOT / "sre-runbook-skill")

skill_toolset = SkillToolset(
    skills=[sre_skill],
)

root_agent = LlmAgent(
    name="SreRunbookAgent",
    model=MODEL_ID,
    description="SRE incident commander equipped with progressive-disclosure SkillToolset runbooks.",
    instruction=(
        "You are an SRE Incident Commander. Discover available skills using `list_skills`, "
        "load relevant runbooks with `load_skill`, and inspect reference policies with `load_skill_resource`."
    ),
    tools=[skill_toolset],
)
