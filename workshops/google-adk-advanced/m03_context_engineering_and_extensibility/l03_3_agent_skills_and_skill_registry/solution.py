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
"""Reference solution for Lesson l03_3: Validate Skill Bundles for Google Cloud Skill Registry."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml
from adk_lab.offline import is_offline_mode, offline_mode_context

ALLOWED_POLICIES: frozenset[str] = frozenset(
    {"ENABLED_BLOCKING", "ENABLED_NONBLOCKING", "DISABLED"}
)


def validate_skill_bundle_for_registry(
    skill_dir: Path | str,
    scanning_policy: str = "ENABLED_BLOCKING",
    *,
    skill_id: str | None = None,
) -> dict[str, Any]:
    """Validate `private-` ID naming, SKILL.md YAML frontmatter, and scanning policy compliance."""
    root = Path(skill_dir)
    if scanning_policy not in ALLOWED_POLICIES:
        raise ValueError(f"Invalid scanning_policy={scanning_policy!r}; expected {sorted(ALLOWED_POLICIES)}")
    resolved_id = skill_id or f"private-{root.name}"
    if not resolved_id.startswith("private-"):
        raise ValueError(f"Skill Registry private IDs must start with 'private-'; got {resolved_id!r}")

    skill_md = root / "SKILL.md"
    if not skill_md.is_file():
        raise ValueError(f"Missing root SKILL.md in {root}")

    raw = skill_md.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must open with YAML frontmatter ('---').")
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end_idx == -1:
        raise ValueError("Unclosed YAML frontmatter in SKILL.md.")
    meta = yaml.safe_load("\n".join(lines[1:end_idx])) or {}
    if not isinstance(meta, dict) or not str(meta.get("name", "")).strip() or not str(meta.get("description", "")).strip():
        raise ValueError("SKILL.md frontmatter requires non-empty `name` and `description`.")

    has_unsafe = "UnsafeLocalCodeExecutor" in raw
    if has_unsafe and scanning_policy == "ENABLED_BLOCKING":
        raise ValueError("ENABLED_BLOCKING policy rejected skill referencing UnsafeLocalCodeExecutor.")

    return {
        "valid": True,
        "skill_id": resolved_id,
        "name": str(meta["name"]).strip(),
        "scanning_policy": scanning_policy,
        "warning": "unsafe_reference_flagged" if has_unsafe else "",
    }


def run_checks() -> None:
    """Assert valid TheLook skill passes and unsafe/non-private/bad-policy bundles are rejected."""
    valid_dir = Path(__file__).resolve().parent / "skills" / "thelook-kpi-playbook"
    res = validate_skill_bundle_for_registry(valid_dir, scanning_policy="ENABLED_BLOCKING")
    assert res["valid"] is True and res["skill_id"] == "private-thelook-kpi-playbook"

    try:
        validate_skill_bundle_for_registry(valid_dir, skill_id="public-invalid")
        raise AssertionError("Expected ValueError for non-private skill_id.")
    except ValueError:
        pass

    with tempfile.TemporaryDirectory(prefix="adk_l03_3_sol_") as tmpdir:
        unsafe = Path(tmpdir) / "bad-skill"
        unsafe.mkdir()
        (unsafe / "SKILL.md").write_text(
            "---\nname: bad-skill\ndescription: Test blocking scan.\n---\nUse UnsafeLocalCodeExecutor.\n",
            encoding="utf-8",
        )
        try:
            validate_skill_bundle_for_registry(unsafe, scanning_policy="ENABLED_BLOCKING")
            raise AssertionError("Expected ENABLED_BLOCKING rejection.")
        except ValueError:
            pass
        non_blocking = validate_skill_bundle_for_registry(unsafe, scanning_policy="ENABLED_NONBLOCKING")
        assert non_blocking["warning"] == "unsafe_reference_flagged"

    print("[offline] l03_3 solution checks passed (valid skill + ENABLED_BLOCKING rejection verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l03_3 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
