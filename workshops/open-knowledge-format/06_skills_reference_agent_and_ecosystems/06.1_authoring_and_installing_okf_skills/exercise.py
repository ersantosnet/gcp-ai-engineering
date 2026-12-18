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
"""Lesson 06.1 exercise: Skill package auditor, explicit discovery manifest, and wrapper verification."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import YAML12SafeLoader  # noqa: E402, F401
from okf_lab.scanner import scan_bundle  # noqa: E402, F401
from okf_lab.validator import validate_bundle  # noqa: E402, F401

SKILLS_ROOT = WORKSHOP_ROOT / "skills"
BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def audit_skill_package(skill_dir: Path) -> dict[str, Any]:
    """Validate `SKILL.md` frontmatter (`name`, `description`), collision safety, `references/`, and `scripts/`."""
    raise NotImplementedError("TODO(06.1): Implement audit_skill_package.")


def build_discovery_manifest(bundle_rel_path: str) -> list[dict[str, Any]]:
    """Build an explicit discovery manifest marking `.well-known/okf` as `standardized=False`."""
    raise NotImplementedError("TODO(06.1): Implement build_discovery_manifest.")


def verify_skill_scripts_against_bundle(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, Any]:
    """Run `validate_bundle(..., strict=False)` and `scan_bundle(..., current_only=True)` on `bundle_root`."""
    raise NotImplementedError("TODO(06.1): Implement verify_skill_scripts_against_bundle.")


if __name__ == "__main__":
    audit_skill_package(SKILLS_ROOT / "okf-bundle-author")
