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
"""Exercise stub for Lesson l03_3: Validate Skill Bundles for Google Cloud Skill Registry."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def validate_skill_bundle_for_registry(
    skill_dir: Path | str,
    scanning_policy: str = "ENABLED_BLOCKING",
    *,
    skill_id: str | None = None,
) -> dict[str, Any]:
    """Validate a local skill directory for Google Cloud Skill Registry (`v1alpha`).

    Must verify:
      1. `scanning_policy` is one of `ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, or `DISABLED`.
      2. `skill_id` (defaulting to `f"private-{Path(skill_dir).name}"`) starts with `"private-"`.
      3. Root `SKILL.md` exists and declares YAML frontmatter `name` and `description`.
      4. Under `ENABLED_BLOCKING`, reject any skill referencing `UnsafeLocalCodeExecutor`.
    """
    raise NotImplementedError(
        "TODO: Implement validate_skill_bundle_for_registry(skill_dir, scanning_policy)."
    )


def run_checks() -> None:
    """Verify valid skill packaging and ENABLED_BLOCKING rejection."""
    validate_skill_bundle_for_registry(Path(__file__).resolve().parent / "skills" / "thelook-kpi-playbook")


if __name__ == "__main__":
    run_checks()
