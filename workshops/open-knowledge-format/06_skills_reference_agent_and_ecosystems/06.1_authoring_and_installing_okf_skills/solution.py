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
"""Lesson 06.1 reference solution: Skill package auditor, explicit discovery manifest, and wrapper verification."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import YAML12SafeLoader  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

SKILLS_ROOT = WORKSHOP_ROOT / "skills"
BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
UPSTREAM_RESERVED_SLUGS = frozenset({"okf-generate", "okf-consume"})


def audit_skill_package(skill_dir: Path) -> dict[str, Any]:
    """Validate `SKILL.md` frontmatter (`name`, `description`), collision safety, `references/`, and `scripts/`."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise ValueError(f"Missing SKILL.md inside {skill_dir}.")
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must begin with YAML frontmatter.")
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        raise ValueError("SKILL.md is missing closing frontmatter delimiter.")
    fm = yaml.load("\n".join(lines[1:end_idx]), Loader=YAML12SafeLoader)  # noqa: S506
    if not isinstance(fm, dict):
        raise ValueError("SKILL.md frontmatter must be a mapping.")

    name = str(fm.get("name", "")).strip()
    desc = str(fm.get("description", "")).strip()
    refs = sorted(p.name for p in (skill_dir / "references").glob("*.md"))
    scripts = sorted(p.name for p in (skill_dir / "scripts").glob("*.py"))
    passed = (
        bool(name)
        and name == skill_dir.name
        and name not in UPSTREAM_RESERVED_SLUGS
        and len(desc) >= 20
        and len(refs) >= 1
        and len(scripts) >= 1
    )
    return {
        "skill": name,
        "passed": passed,
        "references": refs,
        "scripts": scripts,
    }


def build_discovery_manifest(bundle_rel_path: str) -> list[dict[str, Any]]:
    """Build an explicit discovery manifest marking `.well-known/okf` as `standardized=False`."""
    return [
        {"channel": "AGENTS.md", "target": bundle_rel_path, "standardized": True},
        {"channel": "llms.txt", "target": f"# Knowledge -> {bundle_rel_path}", "standardized": True},
        {"channel": "mcp_config", "target": "https://dataplex.googleapis.com/mcp", "standardized": True},
        {"channel": ".well-known/okf", "target": bundle_rel_path, "standardized": False},
    ]


def verify_skill_scripts_against_bundle(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, Any]:
    """Run `validate_bundle(..., strict=False)` and `scan_bundle(..., current_only=True)` on `bundle_root`."""
    report = validate_bundle(bundle_root, strict=False)
    current = scan_bundle(bundle_root, current_only=True)
    return {
        "validator_ok": report.ok,
        "concept_count": report.concept_count,
        "current_concept_count": len(current),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.1 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    author = audit_skill_package(SKILLS_ROOT / "okf-bundle-author")
    consumer = audit_skill_package(SKILLS_ROOT / "okf-trust-consumer")
    manifest = build_discovery_manifest("data/bundles/acme_retail_v03")
    bundle_check = verify_skill_scripts_against_bundle(BUNDLE_V03_DIR)

    assert author["passed"] is True and consumer["passed"] is True
    assert any(m["channel"] == ".well-known/okf" and m["standardized"] is False for m in manifest)
    assert bundle_check["validator_ok"] is True and bundle_check["current_concept_count"] >= 7

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "skills": [author, consumer],
                "discovery_manifest": manifest,
                "bundle_check": bundle_check,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
