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
"""Lesson 01.4 learner exercise: File-relative link resolution and index/log conformance."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any


def resolve_link_matrix(
    bundle_root: Path,
    source_rel: str,
    targets: Sequence[str],
    *,
    allow_v02_root_fallback: bool = False,
) -> dict[str, dict[str, Any]]:
    """Resolve each target from `source_rel` using `okf_lab.paths.resolve_okf_link`.

    For each target return `{"status": "exists"|"missing"|"blocked", "resolved_rel": str | None}`.
    """
    raise NotImplementedError("TODO: Call `resolve_okf_link` and classify exists/missing/blocked.")


def audit_index_and_log_rules(bundle_root: Path) -> dict[str, Any]:
    """Validate `bundle_root` and summarize `E201` (subdir index), `E202` (log.md), and `W130` (links).

    Return `{"ok": bool, "e201_count": int, "e202_count": int, "w130_count": int, "e230_count": int}`.
    """
    raise NotImplementedError("TODO: Run `okf_lab.validator.validate_bundle` and tally error/warning codes.")


def preview_regenerated_indexes(bundle_root: Path) -> dict[str, bool]:
    """Run `regenerate_indexes(bundle_root, dry_run=True)` and verify frontmatter rules.

    Return `{rel_index_path: has_frontmatter}` where only `"index.md"` should be `True`.
    """
    raise NotImplementedError("TODO: Call `okf_lab.scanner.regenerate_indexes(..., dry_run=True)`.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 01.4 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
