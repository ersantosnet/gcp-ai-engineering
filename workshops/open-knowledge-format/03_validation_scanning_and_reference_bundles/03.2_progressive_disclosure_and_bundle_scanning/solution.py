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
"""Lesson 03.2 reference solution: Progressive disclosure scanning, budget packing, and index preview."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.scanner import pack_context_budget, regenerate_indexes, scan_bundle  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)


def scan_certified_margin_context(
    bundle_root: Path = ACME_BUNDLE,
    *,
    budget_chars: int = 5000,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Scan current `margin`-tagged concepts and pack them under `budget_chars`."""
    entries = scan_bundle(bundle_root, tag="margin", current_only=True, as_of=as_of)
    packed = pack_context_budget(bundle_root, entries, context_budget=budget_chars)
    for item in packed["included"]:
        if item.get("status") == "deprecated":
            raise ValueError(f"Deprecated concept leaked into certified context: {item['concept_id']}")
    return packed


def audit_steward_attention_queue(
    bundle_root: Path = ACME_BUNDLE,
    *,
    as_of: datetime.datetime | None = None,
) -> dict[str, list[str]]:
    """Return `stale`, `deprecated`, and `unverified` concept ID lists for stewardship triage."""
    return {
        "stale": [e.concept_id for e in scan_bundle(bundle_root, stale_only=True, as_of=as_of)],
        "deprecated": [
            e.concept_id for e in scan_bundle(bundle_root, deprecated_only=True, as_of=as_of)
        ],
        "unverified": [
            e.concept_id for e in scan_bundle(bundle_root, unverified_only=True, as_of=as_of)
        ],
    }


def preview_clean_index_regeneration(bundle_root: Path = ACME_BUNDLE) -> dict[str, Any]:
    """Preview regenerated indexes and verify root frontmatter vs. frontmatter-free subdirs."""
    previews = regenerate_indexes(bundle_root, dry_run=True)
    root_has_fm = previews.get("index.md", "").startswith("---") and 'okf_version: "0.3"' in previews.get(
        "index.md", ""
    )
    subdirs_clean = all(
        not content.startswith("---")
        for rel_path, content in previews.items()
        if rel_path != "index.md"
    )
    return {
        "index_files": sorted(previews.keys()),
        "root_has_frontmatter": root_has_fm,
        "subdirs_frontmatter_free": subdirs_clean,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.2 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    packed = scan_certified_margin_context(ACME_BUNDLE, budget_chars=5000, as_of=REFERENCE_AS_OF)
    queue = audit_steward_attention_queue(ACME_BUNDLE, as_of=REFERENCE_AS_OF)
    regen = preview_clean_index_regeneration(ACME_BUNDLE)

    assert packed["included"][0]["preserved_root_index"] is True
    assert "metrics/gross-margin-legacy" in queue["stale"]
    assert "metrics/gross-margin-legacy" in queue["deprecated"]
    assert "policies/revenue-recognition" in queue["unverified"]
    assert regen["root_has_frontmatter"] and regen["subdirs_frontmatter_free"]

    print(
        json.dumps(
            {
                "lesson": "03.2_progressive_disclosure_and_bundle_scanning",
                "packed_summary": {
                    "used_chars": packed["used_chars"],
                    "budget_chars": packed["budget_chars"],
                    "included_ids": [i["concept_id"] for i in packed["included"]],
                    "skipped_ids": [i["concept_id"] for i in packed["skipped"]],
                },
                "steward_queue": queue,
                "index_preview": regen,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
