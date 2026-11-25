# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l03_3: Progressive disclosure with SkillToolset and Preview GCPSkillRegistry."""

from __future__ import annotations

import os
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.integrations.skill_registry import GCPSkillRegistry
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
SKILL_DIR = Path(__file__).resolve().parent / "skills" / "thelook-kpi-playbook"

thelook_skill = load_skill_from_dir(SKILL_DIR)

# Lazy client: credentials load only on async network calls (safe for AgentLoader imports).
skill_registry = GCPSkillRegistry(
    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "").strip() or "us-central1",
)

skill_toolset = SkillToolset(skills=[thelook_skill])

root_agent = LlmAgent(
    name="thelook_skills_analyst",
    model=MODEL_ID,
    description="Loads TheLook KPI audit playbooks progressively via SkillToolset and Skill Registry.",
    instruction=(
        "Use `list_skills`, `load_skill`, and `load_skill_resource` to consult TheLook playbooks "
        "and cite the loaded skill name and margin thresholds concisely."
    ),
    tools=[skill_toolset],
)
