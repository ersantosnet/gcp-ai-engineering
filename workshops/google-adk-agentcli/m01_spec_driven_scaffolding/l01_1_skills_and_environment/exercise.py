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
"""Lesson l01_1 Exercise: Open Agent Skills frontmatter & progressive disclosure math."""

from __future__ import annotations

from pathlib import Path

REFERENCE_SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "reference_app"
    / "app"
    / "skills"
    / "thelook-kpi-analyst"
)


def parse_skill_frontmatter(skill_md: Path) -> dict[str, str]:
    """TODO: Parse YAML frontmatter between leading `---` fences into string key/value pairs."""
    raise NotImplementedError("Implement parse_skill_frontmatter() per agentskills.io specification.")


def validate_skill_directory(skill_dir: Path) -> list[str]:
    """TODO: Return validation errors for `skill_dir/SKILL.md` (name slug, folder match, description <= 1024)."""
    raise NotImplementedError("Implement validate_skill_directory() for open Agent Skills.")


def estimate_progressive_disclosure_savings(
    num_skills: int,
    active_skills: int,
    meta_tokens: int = 50,
    body_tokens: int = 3500,
) -> float:
    """TODO: Return percentage token savings of progressive disclosure vs loading all skill bodies eagerly."""
    raise NotImplementedError("Implement estimate_progressive_disclosure_savings().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    meta = parse_skill_frontmatter(REFERENCE_SKILL_DIR / "SKILL.md")
    assert meta["name"] == "thelook-kpi-analyst"
    assert validate_skill_directory(REFERENCE_SKILL_DIR) == []
    savings = estimate_progressive_disclosure_savings(num_skills=7, active_skills=1)
    assert 80.0 < savings < 90.0, f"Unexpected savings: {savings}"
    print(f"All l01_1 exercise checks passed (progressive disclosure savings={savings:.2f}%).")


if __name__ == "__main__":
    run_checks()
