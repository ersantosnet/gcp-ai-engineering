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
"""Lesson 01.1 reference solution: Trap quantification, `@bigquery` FQNs & migration checks."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    get_catalog_client,
    wait_for_bigquery_entry,
)
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

EXEMPT_ARTIFACTS: frozenset[str] = frozenset(
    {"policy_tag", "policy_tags", "taxonomy", "taxonomies", "bigquery_policy_tags"}
)


def calculate_revenue_inflation_pct(reported_usd: float, certified_usd: float) -> float:
    """Return percentage inflation `((reported - certified) / certified) * 100`, rounded to 2 dp."""
    if certified_usd <= 0:
        raise ValueError(f"`certified_usd` must be strictly positive, got {certified_usd}.")
    return round(((reported_usd - certified_usd) / certified_usd) * 100.0, 2)


def classify_fintech_loan(dpd_bkt_cd: str, woff_flg: int, int_accr_bp: int) -> dict[str, object]:
    """Decode a single `fintech_loan_ledger` record using canonical FinTech rules."""
    bucket = dpd_bkt_cd.strip().upper()
    if bucket not in {"B0", "B1", "B2", "B3", "B4"}:
        raise ValueError(f"Unsupported `dpd_bkt_cd` value: {dpd_bkt_cd!r}.")
    return {
        "dpd_bkt_cd": bucket,
        "interest_rate_decimal": round(int_accr_bp / 10000.0, 6),
        "is_regulatory_default": bucket == "B4" or int(woff_flg) == 1,
        "is_dpd_30plus": bucket in {"B2", "B3", "B4"},
    }


def build_entry_lookup_spec(
    project_id: str,
    bq_location: str,
    dataset: str,
    table: str,
) -> dict[str, str]:
    """Return normalized `parent`, `entry_name`, and `fqn` for `CatalogServiceClient.lookup_entry`."""
    loc = bq_location.strip().lower()
    return {
        "parent": f"projects/{project_id}/locations/{loc}",
        "entry_name": build_bigquery_entry_name(project_id, bq_location, dataset, table),
        "fqn": f"bigquery:{project_id}.{dataset}.{table}",
    }


def is_exempt_from_data_catalog_deprecation(artifact_kind: str) -> bool:
    """Return True only for BigQuery policy tags / taxonomies (exempt from `2026-06-01` removal)."""
    normalized = artifact_kind.strip().lower().replace("-", "_").replace(" ", "_")
    return normalized in EXEMPT_ARTIFACTS


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.1 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print verification plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify pure-Python helpers offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `calculate_revenue_inflation_pct` catches positive inflation and rejects <= 0 denominators.",
        "2. Verify `classify_fintech_loan` decodes `int_accr_bp` basis points and separates B4/woff_flg from 30+ DPD.",
        "3. Verify `build_entry_lookup_spec` lowercases `US` -> `us` in `@bigquery` entry names.",
        "4. Verify `is_exempt_from_data_catalog_deprecation` marks only BigQuery policy tags/taxonomies exempt.",
        "5. [Live only] Poll `kc_ai_workshop.retail_fct_orders_certified` via `wait_for_bigquery_entry`.",
    ]

    if args.print_plan or args.dry_run:
        cfg = load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        inflation = calculate_revenue_inflation_pct(166.5, 100.0)
        assert inflation == 66.5
        early = classify_fintech_loan("B2", 0, 725)
        assert early["interest_rate_decimal"] == 0.0725
        assert early["is_dpd_30plus"] is True and early["is_regulatory_default"] is False
        defaulted = classify_fintech_loan("B1", 1, 1150)
        assert defaulted["is_regulatory_default"] is True and defaulted["is_dpd_30plus"] is False

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        spec = build_entry_lookup_spec(proj, "US", cfg.bq_dataset, "retail_fct_orders_certified")
        assert "/locations/us/entryGroups/@bigquery/" in spec["entry_name"]
        assert is_exempt_from_data_catalog_deprecation("bigquery_policy_tags") is True
        assert is_exempt_from_data_catalog_deprecation("tag_template") is False
        print(f"[01.1][solution][dry-run] All checks passed | fqn={spec['fqn']}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    spec = build_entry_lookup_spec(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
    )
    client = get_catalog_client(cfg)
    entry = wait_for_bigquery_entry(client, spec["entry_name"], max_attempts=4, base_delay_s=1.0)
    print(f"[01.1][solution][live] Verified entry: {entry.fully_qualified_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
