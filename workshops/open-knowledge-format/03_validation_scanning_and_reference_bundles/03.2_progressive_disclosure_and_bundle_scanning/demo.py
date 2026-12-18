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
"""Lesson 03.2 demo: Progressive disclosure, 7-flag bundle scanning, budget packing, and index previews."""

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


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Demonstrate all 7 scanner filter flags, greedy budget packing, and index preview."""
    all_entries = scan_bundle(ACME_BUNDLE, as_of=REFERENCE_AS_OF)

    scans = {
        "type_attested_computation": scan_bundle(
            ACME_BUNDLE, concept_type="Attested Computation", as_of=REFERENCE_AS_OF
        ),
        "tag_margin": scan_bundle(ACME_BUNDLE, tag="margin", as_of=REFERENCE_AS_OF),
        "grep_left_join": scan_bundle(ACME_BUNDLE, grep="LEFT JOIN", as_of=REFERENCE_AS_OF),
        "current_only": scan_bundle(ACME_BUNDLE, current_only=True, as_of=REFERENCE_AS_OF),
        "stale_only": scan_bundle(ACME_BUNDLE, stale_only=True, as_of=REFERENCE_AS_OF),
        "deprecated_only": scan_bundle(ACME_BUNDLE, deprecated_only=True, as_of=REFERENCE_AS_OF),
        "unverified_only": scan_bundle(ACME_BUNDLE, unverified_only=True, as_of=REFERENCE_AS_OF),
    }

    current_margin = scan_bundle(
        ACME_BUNDLE, tag="margin", current_only=True, as_of=REFERENCE_AS_OF
    )
    budget_comparison: dict[str, dict[str, Any]] = {}
    for budget in (2500, 5000, 12000):
        packed = pack_context_budget(ACME_BUNDLE, current_margin, context_budget=budget)
        budget_comparison[str(budget)] = {
            "used_chars": packed["used_chars"],
            "budget_chars": packed["budget_chars"],
            "root_index_preserved": bool(
                packed["included"] and packed["included"][0].get("preserved_root_index")
            ),
            "included_ids": [item["concept_id"] for item in packed["included"]],
            "skipped_ids": [item["concept_id"] for item in packed["skipped"]],
        }

    # Dry-run preview of deterministic index regeneration (never mutates data/bundles/).
    regenerated = regenerate_indexes(ACME_BUNDLE, dry_run=True)
    subdir_frontmatter_free = all(
        not text.startswith("---")
        for rel, text in regenerated.items()
        if rel != "index.md"
    )
    if not regenerated.get("index.md", "").startswith("---"):
        raise RuntimeError("Root index.md preview lost YAML frontmatter.")
    if not subdir_frontmatter_free:
        raise RuntimeError("Subdirectory index.md preview must stay frontmatter-free.")

    return {
        "lesson": "03.2_progressive_disclosure_and_bundle_scanning",
        "dry_run": dry_run,
        "total_concepts": len(all_entries),
        "ranked_order_top3": [
            {
                "concept_id": e.concept_id,
                "status": e.status,
                "trust_tier": e.trust_tier,
                "stale": e.stale,
            }
            for e in all_entries[:3]
        ],
        "flag_results": {
            key: [entry.concept_id for entry in items] for key, items in scans.items()
        },
        "budget_comparison": budget_comparison,
        "index_regeneration_preview": {
            "files_previewed": sorted(regenerated.keys()),
            "root_has_frontmatter": regenerated["index.md"].startswith("---"),
            "subdirs_frontmatter_free": subdir_frontmatter_free,
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 03.2: Progressive Disclosure & 7-Flag Bundle Scanning"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic offline bundle scanning and budget packing (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
