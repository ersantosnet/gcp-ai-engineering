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
"""Lesson 03.2 exercise: Progressive disclosure scanning, budget packing, and index preview."""

from __future__ import annotations

import datetime
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.scanner import pack_context_budget, regenerate_indexes, scan_bundle  # noqa: E402, F401

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def scan_certified_margin_context(
    bundle_root: Path = ACME_BUNDLE,
    *,
    budget_chars: int = 5000,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Scan current `margin`-tagged concepts and pack them under `budget_chars`.

    Requirements:
    - Call `scan_bundle(bundle_root, tag="margin", current_only=True, as_of=as_of)`.
    - Call `pack_context_budget(bundle_root, entries, context_budget=budget_chars)`.
    - Verify no deprecated concept appears in `packed["included"]`.
    """
    raise NotImplementedError("TODO(03.2): Implement scan_certified_margin_context.")


def audit_steward_attention_queue(
    bundle_root: Path = ACME_BUNDLE,
    *,
    as_of: datetime.datetime | None = None,
) -> dict[str, list[str]]:
    """Return `stale`, `deprecated`, and `unverified` concept ID lists for stewardship triage."""
    raise NotImplementedError("TODO(03.2): Implement audit_steward_attention_queue.")


def preview_clean_index_regeneration(bundle_root: Path = ACME_BUNDLE) -> dict[str, Any]:
    """Run `regenerate_indexes(bundle_root, dry_run=True)` and verify root vs. subdir frontmatter rules."""
    raise NotImplementedError("TODO(03.2): Implement preview_clean_index_regeneration.")


if __name__ == "__main__":
    scan_certified_margin_context(ACME_BUNDLE)
