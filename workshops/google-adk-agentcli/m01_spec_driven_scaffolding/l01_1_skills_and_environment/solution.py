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
"""Lesson l01_1 Reference Solution: Open Agent Skills frontmatter & progressive disclosure."""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import yaml
from adk_lab.offline import is_offline_mode, offline_mode_context

REFERENCE_SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "reference_app"
    / "app"
    / "skills"
    / "thelook-kpi-analyst"
)
_SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_skill_frontmatter(skill_md: Path) -> dict[str, str]:
    """Parse YAML frontmatter between leading `---` fences into string key/value pairs."""
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must begin with a '---' YAML frontmatter fence.")
    end_idx = -1
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx == -1:
        raise ValueError("SKILL.md frontmatter is missing its closing '---' fence.")
    parsed = yaml.safe_load("\n".join(lines[1:end_idx]))
    if not isinstance(parsed, dict):
        raise TypeError("SKILL.md frontmatter must parse as a YAML mapping.")
    return {str(k): str(v).strip() for k, v in parsed.items()}


def validate_skill_directory(skill_dir: Path) -> list[str]:
    """Validate `skill_dir/SKILL.md` against the agentskills.io metadata contract."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"Missing SKILL.md inside {skill_dir.name}"]
    try:
        meta = parse_skill_frontmatter(skill_md)
    except (ValueError, TypeError) as exc:
        return [str(exc)]

    errors: list[str] = []
    name = meta.get("name", "")
    desc = meta.get("description", "")
    if not name or not _SKILL_NAME_RE.match(name) or len(name) > 64:
        errors.append(f"Invalid skill name {name!r}; must match lowercase slug (<= 64 chars).")
    if name and name != skill_dir.name:
        errors.append(f"Skill name {name!r} does not match directory name {skill_dir.name!r}.")
    if not desc:
        errors.append("Skill description must be non-empty.")
    elif len(desc) > 1024:
        errors.append(f"Skill description exceeds 1024 characters ({len(desc)}).")
    return errors


def estimate_progressive_disclosure_savings(
    num_skills: int,
    active_skills: int,
    meta_tokens: int = 50,
    body_tokens: int = 3500,
) -> float:
    """Compute percentage token savings from loading only metadata for inactive skills."""
    if num_skills <= 0:
        raise ValueError("num_skills must be positive.")
    if active_skills < 0 or active_skills > num_skills:
        raise ValueError("active_skills must lie in [0, num_skills].")
    eager_tokens = num_skills * (meta_tokens + body_tokens)
    progressive_tokens = num_skills * meta_tokens + active_skills * body_tokens
    return round(100.0 * (eager_tokens - progressive_tokens) / eager_tokens, 2)


def run_checks(*, offline: bool = False) -> None:
    """Verify reference skill validation, mismatch rejection, and progressive-disclosure math."""
    prefix = "[offline] " if offline else ""
    meta = parse_skill_frontmatter(REFERENCE_SKILL_DIR / "SKILL.md")
    assert meta["name"] == "thelook-kpi-analyst"
    assert validate_skill_directory(REFERENCE_SKILL_DIR) == []

    with tempfile.TemporaryDirectory(prefix="l01_1_sol_") as td:
        bad_dir = Path(td) / "wrong-folder"
        bad_dir.mkdir()
        (bad_dir / "SKILL.md").write_text(
            "---\nname: thelook-kpi-analyst\ndescription: mismatch\n---\n",
            encoding="utf-8",
        )
        bad_errors = validate_skill_directory(bad_dir)
        assert len(bad_errors) == 1

    savings = estimate_progressive_disclosure_savings(num_skills=7, active_skills=1)
    assert savings == 84.51, f"Expected 84.51% savings, got {savings}"
    print(
        f"{prefix}All l01_1 solution checks passed "
        f"(skill={meta['name']}, savings={savings:.2f}%)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
