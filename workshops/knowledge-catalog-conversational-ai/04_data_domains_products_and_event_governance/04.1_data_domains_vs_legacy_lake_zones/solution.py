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
"""Lesson 04.1 reference solution: Domain vs. Lake Zone classifier, teardown order & quotas."""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Mapping, Sequence

STORAGE_WORDS: frozenset[str] = frozenset(
    {"raw", "curated", "bronze", "silver", "gold", "landing", "staging", "zone"}
)


def classify_legacy_vs_domain(candidate_name: str, *, groups_by_storage_stage: bool) -> str:
    """Return `'LEGACY_LAKE_ZONE'` or `'DATA_DOMAIN'` for a proposed governance grouping."""
    if groups_by_storage_stage:
        return "LEGACY_LAKE_ZONE"
    tokens = [tok for tok in re.split(r"[-_\s]+", candidate_name.strip().lower()) if tok]
    if not tokens or set(tokens) <= STORAGE_WORDS:
        return "LEGACY_LAKE_ZONE"
    return "DATA_DOMAIN"


def compute_domain_teardown_order(parent_map: Mapping[str, str | None]) -> list[str]:
    """Return domain IDs ordered deepest-first so child subdomains delete before parents."""
    depths: dict[str, int] = {}
    for domain_id in parent_map:
        depth = 1
        seen = {domain_id}
        curr = parent_map[domain_id]
        while curr is not None:
            if curr not in parent_map:
                raise ValueError(f"Unknown parent domain {curr!r} for {domain_id!r}.")
            if curr in seen:
                raise ValueError(f"Cycle detected involving {curr!r}.")
            seen.add(curr)
            depth += 1
            if depth > 5:
                raise ValueError(f"Domain {domain_id!r} exceeds 5-level maximum nesting depth.")
            curr = parent_map[curr]
        depths[domain_id] = depth
    return sorted(depths, key=lambda d: (-depths[d], d))


def check_domain_quotas(
    *,
    nesting_depth: int,
    direct_subdomains: int,
    regional_domains: int,
    bound_resources: int,
) -> list[str]:
    """Return a list of violated Preview Data Domain quotas (empty list when all fit)."""
    violations: list[str] = []
    if nesting_depth > 5:
        violations.append(f"nesting_depth={nesting_depth} exceeds max 5")
    if direct_subdomains > 50:
        violations.append(f"direct_subdomains={direct_subdomains} exceeds max 50")
    if regional_domains > 1000:
        violations.append(f"regional_domains={regional_domains} exceeds max 1000")
    if bound_resources > 500:
        violations.append(f"bound_resources={bound_resources} exceeds max 500")
    return violations


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.1 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[04.1][solution][plan]")
        print("  1. Classify raw-zone / curated-gold vs retail-orders-margin")
        print("  2. Compute deepest-first teardown order for 3-level domain tree")
        print("  3. Verify quota checker flags depth>5, direct>50, region>1000, resources>500")
        if not args.dry_run:
            return 0

    assert classify_legacy_vs_domain("raw-landing-zone", groups_by_storage_stage=False) == "LEGACY_LAKE_ZONE"
    assert classify_legacy_vs_domain("retail-commerce", groups_by_storage_stage=True) == "LEGACY_LAKE_ZONE"
    assert classify_legacy_vs_domain("retail-orders-margin", groups_by_storage_stage=False) == "DATA_DOMAIN"

    order = compute_domain_teardown_order(
        {
            "enterprise-mesh": None,
            "retail-commerce": "enterprise-mesh",
            "retail-orders-margin": "retail-commerce",
            "fintech-lending": "enterprise-mesh",
        }
    )
    assert order[0] == "retail-orders-margin" and order[-1] == "enterprise-mesh"
    assert check_domain_quotas(
        nesting_depth=3, direct_subdomains=4, regional_domains=7, bound_resources=3
    ) == []
    assert len(
        check_domain_quotas(
            nesting_depth=6, direct_subdomains=51, regional_domains=1001, bound_resources=501
        )
    ) == 4

    print(json.dumps({"status": "ok", "teardown_order": order}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
