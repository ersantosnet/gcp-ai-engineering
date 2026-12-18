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
"""Lesson 02.3 learner exercise: Freshness, lifecycle statuses, and cycle-safe forwarding."""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def audit_freshness_and_lifecycle(
    bundle_root: Path,
    *,
    as_of: datetime.datetime,
) -> dict[str, Any]:
    """Audit all concepts in `bundle_root` for staleness and lifecycle statuses.

    Return `{"stale_concepts": [...], "deprecated_redirects": {old_id: final_id}, "status_counts": {...}}`.
    """
    raise NotImplementedError("TODO: Combine `scan_bundle`, `is_stale`, `effective_status`, and `resolve_superseded_chain`.")


def follow_replacement_safely(
    concepts_by_id: Mapping[str, Any],
    start_id: str,
    *,
    max_hops: int = 16,
) -> dict[str, Any]:
    """Follow `superseded_by` links without crashing on cycles or escaping paths.

    Return `{"ok": True, "final_id": ..., "chain": [...]}` on success, or
    `{"ok": False, "error_type": "cycle"|"security", "message": ...}` when blocked.
    """
    raise NotImplementedError("TODO: Wrap `resolve_superseded_chain` handling `SupersededCycleError` and `PathSecurityError`.")


def inspect_nonstandard_keys(bundle_root: Path) -> dict[str, Any]:
    """Validate `bundle_root` and report `W140` / `W150` advisory findings vs. default conformance.

    Return `{"default_ok": bool, "strict_ok": bool, "w140_paths": [...], "w150_paths": [...]}`.
    """
    raise NotImplementedError("TODO: Inspect `validate_bundle` findings for `W140` and `W150`.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 02.3 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
