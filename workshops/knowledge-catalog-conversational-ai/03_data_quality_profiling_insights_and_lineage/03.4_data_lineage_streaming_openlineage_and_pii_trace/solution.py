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
"""Lesson 03.4 reference solution: Column-level PII risk classifier & OpenLineage 5 MB guard."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.datasets import RESTRICTED_TABLES  # noqa: E402


def classify_upstream_pii_risk(
    upstream_edges: Sequence[Mapping[str, str]],
    *,
    restricted_tables: Collection[str],
) -> dict[str, Any]:
    """Classify downstream table risk (`BLOCK`, `REVIEW`, or `ALLOW`) from column lineage edges."""
    restricted_lower = {name.strip().lower() for name in restricted_tables}
    hits: list[dict[str, str]] = []
    action = "ALLOW"
    for edge in upstream_edges:
        source_fqn = str(edge.get("source_fqn", "")).strip()
        table_name = source_fqn.rsplit(".", 1)[-1].lower()
        if table_name not in restricted_lower:
            continue
        dep = str(edge.get("dependency_type", "OTHER")).strip().upper()
        hits.append(
            {
                "source_fqn": source_fqn,
                "source_field": str(edge.get("source_field", "")),
                "target_field": str(edge.get("target_field", "")),
                "dependency_type": dep,
            }
        )
        if dep == "EXACT_COPY":
            action = "BLOCK"
        elif action != "BLOCK":
            action = "REVIEW"
    return {"action": action, "hits": hits}


def check_openlineage_payload_size(
    event: Mapping[str, Any],
    *,
    max_bytes: int = 5 * 1024 * 1024,
) -> int:
    """Return UTF-8 JSON byte size of `event`, raising `ValueError` if it exceeds `max_bytes`."""
    if max_bytes <= 0:
        raise ValueError("`max_bytes` must be positive.")
    size = len(json.dumps(dict(event), ensure_ascii=False).encode("utf-8"))
    if size > max_bytes:
        raise ValueError(f"OpenLineage event size {size} bytes exceeds limit of {max_bytes} bytes.")
    return size


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.4 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[03.4][solution][plan]")
        print("  1. Classify EXACT_COPY edge from kc_banking_customers_pii -> expect BLOCK")
        print("  2. Classify OTHER edge (hashed/aggregated) -> expect REVIEW")
        print("  3. Classify certified non-PII edge -> expect ALLOW")
        print("  4. Verify check_openlineage_payload_size() enforces 5 MB cap")
        if not args.dry_run:
            return 0

    leak = classify_upstream_pii_risk(
        [
            {
                "source_fqn": "bigquery:your-gcp-project-id.kc_ai_workshop.fintech_acct_balances",
                "source_field": "eod_bal_usd",
                "target_field": "eod_bal_usd",
                "dependency_type": "EXACT_COPY",
            },
            {
                "source_fqn": "bigquery:your-gcp-project-id.kc_ai_workshop.kc_banking_customers_pii",
                "source_field": "email_address",
                "target_field": "contact_email",
                "dependency_type": "EXACT_COPY",
            },
        ],
        restricted_tables=RESTRICTED_TABLES,
    )
    hashed = classify_upstream_pii_risk(
        [
            {
                "source_fqn": "bigquery:your-gcp-project-id.kc_ai_workshop.kc_banking_customers_pii",
                "source_field": "email_address",
                "target_field": "email_sha256",
                "dependency_type": "OTHER",
            }
        ],
        restricted_tables=RESTRICTED_TABLES,
    )
    clean = classify_upstream_pii_risk(
        [
            {
                "source_fqn": "bigquery:your-gcp-project-id.kc_ai_workshop.thelook_orders_copy",
                "source_field": "sale_price",
                "target_field": "sale_price",
                "dependency_type": "EXACT_COPY",
            }
        ],
        restricted_tables=RESTRICTED_TABLES,
    )
    assert leak["action"] == "BLOCK" and len(leak["hits"]) == 1
    assert hashed["action"] == "REVIEW"
    assert clean["action"] == "ALLOW"

    size = check_openlineage_payload_size({"eventType": "COMPLETE", "inputs": [], "outputs": []})
    print(
        json.dumps(
            {
                "status": "ok",
                "stg_pii_leak_demo_action": leak["action"],
                "hashed_email_action": hashed["action"],
                "clean_retail_action": clean["action"],
                "sample_openlineage_bytes": size,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
