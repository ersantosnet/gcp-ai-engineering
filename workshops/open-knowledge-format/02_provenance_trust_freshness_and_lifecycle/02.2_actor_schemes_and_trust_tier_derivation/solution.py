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
"""Lesson 02.2 reference solution: Actor schemes, trust tiers, recency, and trivial-edit rules."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import (  # noqa: E402
    classify_actor,
    derive_trust_tier,
    partition_verifications,
    should_bump_generated_at,
)


def classify_actor_samples(actors: Sequence[str]) -> dict[str, dict[str, str]]:
    """Classify each actor and compute its trust tier when acting as sole current verifier."""
    out: dict[str, dict[str, str]] = {}
    for actor in actors:
        kind = classify_actor(actor)
        tier = derive_trust_tier(
            {
                "generated": {"by": "okf-enricher/0.3", "at": "2026-10-15T12:00:00Z"},
                "verified": [{"by": actor, "at": "2026-10-16T12:00:00Z"}],
            }
        )
        out[actor] = {"kind": kind, "tier_if_current": tier}
    return out


def audit_bundle_trust_tiers(bundle_root: Path) -> dict[str, Any]:
    """Summarize trust tiers and historical (`I204`) verification counts across `bundle_root`."""
    by_tier: dict[str, list[str]] = {
        "human-reviewed": [],
        "machine-confirmed": [],
        "unverified": [],
    }
    historical_i204: list[str] = []
    for entry in scan_bundle(bundle_root):
        doc = parse_okf_file(bundle_root, bundle_root / entry.rel_path)
        tier = derive_trust_tier(doc.frontmatter)
        by_tier[tier].append(doc.concept_id)
        _, historical = partition_verifications(doc.frontmatter)
        if historical:
            historical_i204.append(doc.concept_id)
    return {
        "by_tier": {k: sorted(v) for k, v in by_tier.items()},
        "historical_i204_concepts": sorted(historical_i204),
    }


def evaluate_edit_impact(
    old_doc: OkfDocument,
    new_body: str,
    new_fm: Mapping[str, Any],
) -> dict[str, Any]:
    """Determine whether an edit must bump `generated.at` and whether it requires re-verification."""
    must_bump = should_bump_generated_at(old_doc, new_body, new_fm)
    existing_tier = derive_trust_tier(old_doc.frontmatter)
    return {
        "must_bump_generated_at": must_bump,
        "existing_tier": existing_tier,
        "requires_reverification": must_bump and existing_tier != "unverified",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.2 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    actors = classify_actor_samples(
        ("human:analytics-lead", "team:finance-ops", "process:ci-check", "okf-enricher/0.3", "alice")
    )
    assert actors["human:analytics-lead"]["tier_if_current"] == "human-reviewed", actors
    assert actors["team:finance-ops"]["tier_if_current"] == "machine-confirmed", actors
    assert actors["alice"]["kind"] == "invalid" and actors["alice"]["tier_if_current"] == "unverified"

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    audit = audit_bundle_trust_tiers(bundle)
    assert "tables/orders" in audit["by_tier"]["human-reviewed"], audit
    assert "policies/margin-standard" in audit["by_tier"]["machine-confirmed"], audit
    assert "metrics/gross-margin-legacy" in audit["by_tier"]["unverified"], audit
    assert audit["historical_i204_concepts"] == ["metrics/gross-margin-legacy"], audit

    orders = parse_okf_file(bundle, bundle / "tables" / "orders.md")
    trivial = evaluate_edit_impact(
        orders, orders.body.replace("../metrics/revenue.md", "/metrics/revenue.md"), orders.frontmatter
    )
    substantive = evaluate_edit_impact(
        orders, orders.body.replace("COMPLETED", "SHIPPED"), orders.frontmatter
    )
    assert trivial["must_bump_generated_at"] is False and trivial["requires_reverification"] is False
    assert substantive["must_bump_generated_at"] is True and substantive["requires_reverification"] is True

    print(
        f"[02.2][solution] PASS | human={len(audit['by_tier']['human-reviewed'])} "
        f"machine={len(audit['by_tier']['machine-confirmed'])} "
        f"unverified={len(audit['by_tier']['unverified'])} i204={audit['historical_i204_concepts']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
