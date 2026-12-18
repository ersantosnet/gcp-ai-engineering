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
"""Lesson 02.4 demo: 4-level conflict resolution and lossless OKF v0.2 <-> v0.3 migration."""

from __future__ import annotations

import argparse
import datetime
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.migration import (  # noqa: E402
    detect_bundle_layout,
    export_v03_to_v02_context_set,
    migrate_v02_to_v03,
)
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import (  # noqa: E402
    derive_trust_tier,
    effective_status,
    is_stale,
    resolve_conflict,
)
from okf_lab.validator import validate_bundle  # noqa: E402

BUNDLES_DIR: Path = WORKSHOP_ROOT / "data" / "bundles"
REFERENCE_NOW = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)


def demonstrate_conflict_ranking(bundle_root: Path) -> list[dict[str, Any]]:
    """Rank competing margin & policy concepts in `acme_retail_v03` by 4-level OKF precedence."""
    candidate_rels = (
        "metrics/gross-margin-legacy.md",
        "policies/revenue-recognition.md",
        "policies/margin-standard.md",
        "metrics/gross-margin.md",
    )
    docs = [parse_okf_file(bundle_root, bundle_root / rel) for rel in candidate_rels]
    ranked = resolve_conflict(docs, as_of=REFERENCE_NOW)
    out: list[dict[str, Any]] = []
    for pos, doc in enumerate(ranked, start=1):
        stale_flag, _ = is_stale(doc.frontmatter, as_of=REFERENCE_NOW)
        out.append(
            {
                "rank": pos,
                "concept_id": doc.concept_id,
                "status": effective_status(doc.frontmatter),
                "trust_tier": derive_trust_tier(doc.frontmatter),
                "stale": stale_flag,
                "generated_at": (doc.frontmatter.get("generated") or {}).get("at"),
            }
        )
    return out


def demonstrate_dual_v02_migration() -> dict[str, Any]:
    """Migrate BOTH `legacy_v02_bundle` and `acme_retail_v02_context_set` into validated OKF v0.3."""
    legacy_src = BUNDLES_DIR / "legacy_v02_bundle"
    context_src = BUNDLES_DIR / "acme_retail_v02_context_set"
    v03_src = BUNDLES_DIR / "acme_retail_v03"

    with tempfile.TemporaryDirectory(prefix="okf_l02_4_") as tmp:
        tmp_path = Path(tmp)
        legacy_out = tmp_path / "legacy_migrated_v03"
        cs_out = tmp_path / "context_set_migrated_v03"
        roundtrip_v02 = tmp_path / "exported_v02_context_set"

        rep_legacy = migrate_v02_to_v03(legacy_src, legacy_out, dry_run=False)
        val_legacy = validate_bundle(legacy_out, strict=True)

        rep_cs = migrate_v02_to_v03(context_src, cs_out, dry_run=False)
        val_cs = validate_bundle(cs_out, strict=True)

        rep_export = export_v03_to_v02_context_set(v03_src, roundtrip_v02, dry_run=False)

        # Break-It: confirm in-place overwrite is rejected so read-only catalog.yaml stays untouched.
        try:
            migrate_v02_to_v03(context_src, context_src, dry_run=False)
            inplace_guard = "UNEXPECTED_ALLOW"
        except ValueError:
            inplace_guard = "BLOCKED (ValueError)"

        return {
            "legacy_layout": detect_bundle_layout(legacy_src),
            "legacy_migrated_ok": val_legacy.ok,
            "legacy_links_rewritten": rep_legacy.links_rewritten,
            "legacy_preserved_keys": list(rep_legacy.preserved_extension_keys),
            "context_set_layout": detect_bundle_layout(context_src),
            "context_set_migrated_ok": val_cs.ok,
            "context_set_links_rewritten": rep_cs.links_rewritten,
            "context_set_preserved_keys": list(rep_cs.preserved_extension_keys),
            "export_files_written": len(rep_export.written_files),
            "export_forged_catalog_yaml": (roundtrip_v02 / "catalog.yaml").exists(),
            "inplace_mutation_guard": inplace_guard,
        }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.4: Conflict Resolution & v0.2 to v0.3 Migration."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[02.4] 4-Level Conflict Resolution & Lossless OKF v0.2 <-> v0.3 Migration (offline)")
    if args.print_plan and not args.dry_run:
        print("  1. Rank competing concepts in `acme_retail_v03` across all 4 conflict precedence levels.")
        print("  2. Detect and migrate BOTH `legacy_v02_bundle/` and `acme_retail_v02_context_set/` to OKF v0.3.")
        print("  3. Validate migrated bundles strictly and verify inverse export omits `catalog.yaml`.")
        return 0

    print("\n--- 4-Level Conflict Resolution Order ---")
    for row in demonstrate_conflict_ranking(BUNDLES_DIR / "acme_retail_v03"):
        print(
            f"  #{row['rank']} {row['concept_id']:30s} | status={row['status']:10s} "
            f"| tier={row['trust_tier']:17s} | stale={str(row['stale']):5s} "
            f"| generated_at={row['generated_at']}"
        )

    print("\n--- Lossless OKF v0.2 <-> v0.3 Migration & Guardrails ---")
    mig = demonstrate_dual_v02_migration()
    for key, val in mig.items():
        print(f"  {key:28s}: {val}")

    # Quick sanity scan of active concepts in primary v0.3 bundle
    current_entries = scan_bundle(BUNDLES_DIR / "acme_retail_v03", current_only=True)
    print(f"\n  Active non-deprecated concepts in acme_retail_v03: {len(current_entries)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
