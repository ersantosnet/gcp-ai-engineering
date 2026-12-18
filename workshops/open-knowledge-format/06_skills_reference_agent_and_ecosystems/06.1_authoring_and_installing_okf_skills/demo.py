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
"""Lesson 06.1 demo: Auditing fresh Apache-2.0 OKF skills, deterministic wrappers, and discovery conventions."""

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
from okf_lab.scanner import pack_context_budget, scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

SKILLS_ROOT = WORKSHOP_ROOT / "skills"
BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
UPSTREAM_RESERVED_SLUGS: frozenset[str] = frozenset({"okf-generate", "okf-consume"})


def parse_skill_frontmatter(skill_md: Path) -> dict[str, Any]:
    """Extract and parse YAML 1.2 frontmatter from a `SKILL.md` file."""
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{skill_md.name} is missing opening YAML frontmatter delimiter.")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError(f"{skill_md.name} is missing closing YAML frontmatter delimiter.")
    raw_fm = "\n".join(lines[1:end_idx])
    loaded = yaml.load(raw_fm, Loader=YAML12SafeLoader)  # noqa: S506
    if not isinstance(loaded, dict):
        raise ValueError(f"{skill_md.name} frontmatter must be a YAML mapping.")
    return loaded


def inspect_skill_dir(skill_dir: Path) -> dict[str, Any]:
    """Audit a single Agent Skill package (`SKILL.md`, `references/`, `scripts/`, collision check)."""
    skill_md = skill_dir / "SKILL.md"
    fm = parse_skill_frontmatter(skill_md)
    name = str(fm.get("name", "")).strip()
    description = str(fm.get("description", "")).strip()
    ref_files = sorted(p.name for p in (skill_dir / "references").glob("*.md"))
    script_files = sorted(p.name for p in (skill_dir / "scripts").glob("*.py"))

    return {
        "directory": skill_dir.name,
        "name": name,
        "name_matches_dir": name == skill_dir.name,
        "collision_free_vs_upstream": name not in UPSTREAM_RESERVED_SLUGS,
        "description_len": len(description),
        "references": ref_files,
        "scripts": script_files,
    }


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Audit both workshop Apache-2.0 skills, run underlying validator/scanner checks, and emit discovery map."""
    author_audit = inspect_skill_dir(SKILLS_ROOT / "okf-bundle-author")
    consumer_audit = inspect_skill_dir(SKILLS_ROOT / "okf-trust-consumer")

    val_report = validate_bundle(BUNDLE_V03_DIR, strict=False)
    current_entries = scan_bundle(BUNDLE_V03_DIR, current_only=True)
    packed = pack_context_budget(BUNDLE_V03_DIR, current_entries, context_budget=4000)

    discovery_conventions = [
        {
            "mechanism": "AGENTS.md",
            "standardized": True,
            "role": "Explicit repository harness pointer directing agents to OKF bundle roots.",
        },
        {
            "mechanism": "llms.txt (# Knowledge)",
            "standardized": True,
            "role": "Public web discovery index linking to readable OKF bundles.",
        },
        {
            "mechanism": "Hosted Remote MCP / MCP Toolbox",
            "standardized": True,
            "role": "Enterprise discovery over Knowledge Catalog endpoints (Lesson 05.4).",
        },
        {
            "mechanism": ".well-known/okf",
            "standardized": False,
            "role": "Non-standardized community convention noted in okf.md/faq (not normative in SPEC.md).",
        },
    ]

    return {
        "lesson": "06.1_authoring_and_installing_okf_skills",
        "dry_run": dry_run,
        "skills_audited": [author_audit, consumer_audit],
        "deterministic_backends": {
            "validator_ok": val_report.ok,
            "validator_concepts": val_report.concept_count,
            "scanner_current_concepts": len(current_entries),
            "packed_chars": packed["used_chars"],
            "packed_budget": packed["budget_chars"],
        },
        "install_channels": {
            "antigravity_cli": "agy plugin install https://github.com/open-knowledge-format/open-knowledge-format",
            "claude_code": "/plugin marketplace add open-knowledge-format/open-knowledge-format",
            "codex_cli": "codex plugin add (or copy skill directory into ~/.agents/skills/)",
        },
        "discovery_conventions": discovery_conventions,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 06.1: Authoring & Installing OKF Skills"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Audit local Apache-2.0 skills and deterministic wrappers offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
