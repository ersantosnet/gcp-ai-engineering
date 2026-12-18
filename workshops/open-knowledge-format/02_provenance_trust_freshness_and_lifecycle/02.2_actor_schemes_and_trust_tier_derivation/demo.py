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
"""Lesson 02.2 demo: Actor schemes, trust tier derivation, recency (`I204`), and trivial-edit rule."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import (  # noqa: E402
    classify_actor,
    derive_trust_tier,
    partition_verifications,
    should_bump_generated_at,
)
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def demonstrate_actor_schemes() -> list[tuple[str, str, str]]:
    """Classify sample actors and show derived trust tier when used as sole current verifier."""
    samples = (
        "human:analytics-lead",
        "team:finance-ops",
        "process:ci-schema-gate",
        "okf-enricher/0.3",
        "alice",
    )
    rows: list[tuple[str, str, str]] = []
    for actor in samples:
        kind = classify_actor(actor)
        tier = derive_trust_tier(
            {
                "generated": {"by": "okf-enricher/0.3", "at": "2026-10-15T12:00:00Z"},
                "verified": [{"by": actor, "at": "2026-10-16T12:00:00Z"}],
            }
        )
        rows.append((actor, kind, tier))
    return rows


def audit_acme_trust(bundle_root: Path) -> list[dict[str, Any]]:
    """Audit current vs. historical verifications and derived trust tier across `acme_retail_v03`."""
    rows: list[dict[str, Any]] = []
    for entry in scan_bundle(bundle_root):
        doc = parse_okf_file(bundle_root, bundle_root / entry.rel_path)
        current, historical = partition_verifications(doc.frontmatter)
        rows.append(
            {
                "concept_id": doc.concept_id,
                "current_count": len(current),
                "historical_count": len(historical),
                "trust_tier": derive_trust_tier(doc.frontmatter),
            }
        )
    return rows


def demonstrate_trivial_edit_and_e211(bundle_root: Path) -> dict[str, Any]:
    """Compare trivial link/whitespace edits vs. substantive claim changes and verify `E211`."""
    orders = parse_okf_file(bundle_root, bundle_root / "tables" / "orders.md")
    link_only_body = orders.body.replace("../metrics/revenue.md", "/metrics/revenue.md")
    whitespace_body = orders.body.replace("\n", "\r\n")
    substantive_body = orders.body.replace("gross_amount - discount_amount", "gross_amount")

    with tempfile.TemporaryDirectory(prefix="okf_l02_2_") as tmp:
        root = Path(tmp)
        (root / "missing_at.md").write_text(
            "---\ntype: Policy\nverified:\n  - by: human:analytics-lead\n---\n# Missing At\n",
            encoding="utf-8",
        )
        rep = validate_bundle(root, strict=False)
        e211_codes = [f.code for f in rep.findings if f.severity == "error"]

    return {
        "bump_on_link_rewrite": should_bump_generated_at(orders, link_only_body, orders.frontmatter),
        "bump_on_crlf_whitespace": should_bump_generated_at(orders, whitespace_body, orders.frontmatter),
        "bump_on_formula_change": should_bump_generated_at(orders, substantive_body, orders.frontmatter),
        "missing_at_error_codes": e211_codes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.2: Actor Schemes & Trust Tier Derivation."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[02.2] Actor Schemes, Trust Tier Derivation & Trivial-Edit Rule (offline)")
    if args.print_plan and not args.dry_run:
        print("  1. Classify `<scheme>:<id>` actors and show why `team:` yields `machine-confirmed`.")
        print("  2. Partition current vs. historical (`I204`) verifications across `acme_retail_v03`.")
        print("  3. Run trivial-edit vs. substantive-edit checks and `E211` Break-It validation.")
        return 0

    print("\n--- Actor Scheme Classification ---")
    for actor, kind, tier in demonstrate_actor_schemes():
        print(f"  {actor:26s} | kind={kind:9s} | derived_tier={tier}")

    print("\n--- Acme Retail Trust Tier Audit ---")
    for row in audit_acme_trust(DEFAULT_BUNDLE_DIR):
        print(
            f"  {row['concept_id']:34s} | current={row['current_count']} "
            f"| historical(I204)={row['historical_count']} | tier={row['trust_tier']}"
        )

    print("\n--- Trivial-Edit Rule & E211 Break-It ---")
    res = demonstrate_trivial_edit_and_e211(DEFAULT_BUNDLE_DIR)
    for key, val in res.items():
        print(f"  {key:26s}: {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
