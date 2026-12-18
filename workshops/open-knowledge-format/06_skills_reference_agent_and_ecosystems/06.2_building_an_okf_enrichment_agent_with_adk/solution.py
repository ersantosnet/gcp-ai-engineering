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
"""Lesson 06.2 reference solution: BigQuery shard collapsing, okf_enricher guardrails, and index preview."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.okf_enricher.agent import (  # noqa: E402
    SUMMARY_MODEL,
    plan_enrichment_write,
    preview_index_regeneration,
)
from okf_lab.parser import parse_okf_file  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")


def plan_sharded_concept_targets(table_names: Sequence[str]) -> list[str]:
    """Collapse `YYYYMM`/`YYYYMMDD` tables with `_SHARD_SUFFIX_RE` into sorted unique `tables/<target>` IDs."""
    targets: set[str] = set()
    for name in table_names:
        m = _SHARD_SUFFIX_RE.match(name.strip())
        target = f"tables/{m.group('prefix')}" if m else f"tables/{name.strip()}"
        targets.add(target)
    return sorted(targets)


def verify_enrichment_guardrails(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, bool]:
    """Verify safe additive writes pass (`dry_run=True`) while schema/source drops and fabricated `verified` fail."""
    doc = parse_okf_file(bundle_root, bundle_root / "tables" / "orders.md")

    additive = plan_enrichment_write(
        "tables/orders",
        copy.deepcopy(doc.frontmatter),
        doc.body.rstrip() + "\n\n## Fresh Note\n\nAdded in dry-run preview.\n",
        bundle_path=str(bundle_root),
        dry_run=True,
    )
    drop_schema = plan_enrichment_write(
        "tables/orders",
        copy.deepcopy(doc.frontmatter),
        "# Orders\n\nBody missing schema heading.\n",
        bundle_path=str(bundle_root),
        dry_run=True,
    )
    no_src_fm = copy.deepcopy(doc.frontmatter)
    no_src_fm.pop("sources", None)
    drop_sources = plan_enrichment_write(
        "tables/orders",
        no_src_fm,
        doc.body,
        bundle_path=str(bundle_root),
        dry_run=True,
    )
    fabricated = plan_enrichment_write(
        "tables/draft_shipments",
        {
            "type": "BigQuery Table",
            "title": "Shipments",
            "generated": {"by": "okf-enricher/0.3", "at": "2026-12-01T00:00:00Z"},
            "verified": [{"by": "human:bot", "at": "2026-12-01T00:00:00Z"}],
        },
        "# Shipments\n\n## Schema\n\nPending.\n",
        bundle_path=str(bundle_root),
        dry_run=True,
    )

    return {
        "additive_allowed_and_unwritten": additive["allowed"] and not additive["written"],
        "drop_schema_blocked": not drop_schema["allowed"],
        "drop_sources_blocked": not drop_sources["allowed"],
        "fabricated_verified_blocked": not fabricated["allowed"],
    }


def audit_index_regeneration_preview(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, Any]:
    """Run `preview_index_regeneration(..., dry_run=True)` and verify root vs. subdirectory frontmatter rules."""
    preview = preview_index_regeneration(bundle_path=str(bundle_root), dry_run=True)
    indexes = preview["indexes"]
    root_ok = "index.md" in indexes and indexes["index.md"].startswith("---")
    subdirs_ok = all(
        not text.startswith("---") for rel, text in indexes.items() if rel != "index.md"
    )
    return {
        "dry_run": preview["dry_run"],
        "model": preview["model"],
        "index_count": preview["index_count"],
        "root_has_frontmatter": root_ok,
        "subdirs_frontmatter_free": subdirs_ok,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.2 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    targets = plan_sharded_concept_targets(
        ["events_20261101", "events_20261102", "revenue_202610", "revenue_202611", "orders"]
    )
    guards = verify_enrichment_guardrails(BUNDLE_V03_DIR)
    idx_audit = audit_index_regeneration_preview(BUNDLE_V03_DIR)

    assert targets == ["tables/events_", "tables/orders", "tables/revenue_"]
    assert all(guards.values())
    assert idx_audit["model"] == SUMMARY_MODEL
    assert idx_audit["root_has_frontmatter"] and idx_audit["subdirs_frontmatter_free"]

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "collapsed_targets": targets,
                "guardrails": guards,
                "index_audit": idx_audit,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
