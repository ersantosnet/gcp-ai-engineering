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
"""Lesson 04.4 reference solution: RLS lockout detector, CMEK compliance gate & policy-tag check."""

from __future__ import annotations

import argparse
import json
from collections.abc import Collection, Mapping, Sequence

EXEMPT_DC_RESOURCES: frozenset[str] = frozenset(
    {"policy_tag", "policy_tags", "taxonomy", "taxonomies", "data_policy", "data_policies"}
)
NON_CMEK_CAPABILITIES: frozenset[str] = frozenset(
    {
        "data_lineage",
        "knowledge_studio",
        "context_sets",
        "enrichment_tasks",
        "governance_workflows",
    }
)


def detect_rls_lockout(
    policies: Sequence[Mapping[str, object]],
    *,
    required_principals: Collection[str],
) -> list[str]:
    """Return principals from `required_principals` that would silently see 0 rows under RLS."""
    if not policies:
        return []
    covered: set[str] = set()
    for policy in policies:
        grantees = policy.get("grantees", ())
        if isinstance(grantees, Sequence) and not isinstance(grantees, (str, bytes)):
            for grantee in grantees:
                covered.add(str(grantee).strip().lower())
    return sorted(p for p in required_principals if p.strip().lower() not in covered)


def check_cmek_readiness(
    capabilities: Sequence[str],
    *,
    non_cmek_capabilities: Collection[str] = NON_CMEK_CAPABILITIES,
) -> dict[str, object]:
    """Return `{'compliant': bool, 'blocked': sorted_list}` against CMEK requirements."""
    blocked_set = {c.strip().lower() for c in non_cmek_capabilities}
    blocked = sorted({c.strip().lower() for c in capabilities if c.strip().lower() in blocked_set})
    return {"compliant": not blocked, "blocked": blocked}


def should_preserve_during_dc_deprecation(resource_kind: str) -> bool:
    """Return `True` for Data Catalog policy tags / taxonomies exempt from `2026-06-01` deprecation."""
    return resource_kind.strip().lower().replace("-", "_") in EXEMPT_DC_RESOURCES


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.4 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[04.4][solution][plan]")
        print("  1. Detect missing steward/scanner principal on single-region RLS policy")
        print("  2. Verify CMEK readiness catches Data Lineage + all 4 Preview non-CMEK features")
        print("  3. Confirm policy_tag / taxonomy exemption vs legacy tag_template deprecation")
        if not args.dry_run:
            return 0

    required = (
        "group:retail-data-stewards@example.com",
        "group:emea-retail-analysts@example.com",
    )
    locked = detect_rls_lockout(
        [{"grantees": ["group:emea-retail-analysts@example.com"], "filter_expr": "region = 'EMEA'"}],
        required_principals=required,
    )
    safe = detect_rls_lockout(
        [
            {"grantees": ["group:emea-retail-analysts@example.com"], "filter_expr": "region = 'EMEA'"},
            {"grantees": ["group:retail-data-stewards@example.com"], "filter_expr": "TRUE"},
        ],
        required_principals=required,
    )
    assert locked == ["group:retail-data-stewards@example.com"]
    assert safe == []

    cmek_bad = check_cmek_readiness(
        ["universal_catalog_core", "data_lineage", "governance_workflows", "context_sets"]
    )
    cmek_ok = check_cmek_readiness(["universal_catalog_core", "bigquery_datapolicy_and_rls"])
    assert cmek_bad["compliant"] is False and len(cmek_bad["blocked"]) == 3  # type: ignore[arg-type]
    assert cmek_ok["compliant"] is True

    assert should_preserve_during_dc_deprecation("policy_tag") is True
    assert should_preserve_during_dc_deprecation("taxonomy") is True
    assert should_preserve_during_dc_deprecation("legacy_tag_template") is False

    print(
        json.dumps(
            {
                "status": "ok",
                "locked_out_before_steward_policy": locked,
                "cmek_blocked_sample": cmek_bad["blocked"],
                "policy_tag_exempt": True,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
