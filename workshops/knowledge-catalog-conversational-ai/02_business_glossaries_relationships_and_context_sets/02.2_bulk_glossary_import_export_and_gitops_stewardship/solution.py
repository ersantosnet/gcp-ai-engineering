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
"""Lesson 02.2 reference solution: Bulk deletion circuit breaker & Sheets row normalization."""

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

from kc_ai_lab.catalog_ops import get_catalog_client  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

STAGE_ORDER: tuple[str, ...] = ("glossary", "category", "term", "entry_link")


def check_full_sync_circuit_breaker(
    existing_term_ids: Sequence[str],
    incoming_term_ids: Sequence[str],
    *,
    max_deletion_ratio: float = 0.20,
) -> tuple[bool, dict[str, Any]]:
    """Block `SyncMode.FULL` when omitted terms exceed `max_deletion_ratio` of existing terms."""
    if not (0.0 <= max_deletion_ratio <= 1.0):
        raise ValueError(f"`max_deletion_ratio` must be in [0.0, 1.0], got {max_deletion_ratio}.")
    existing = {t.strip() for t in existing_term_ids if t.strip()}
    incoming = {t.strip() for t in incoming_term_ids if t.strip()}
    removed = sorted(existing - incoming)
    ratio = round(len(removed) / len(existing), 4) if existing else 0.0
    safe = ratio <= max_deletion_ratio
    reason = (
        "deletion ratio within threshold"
        if safe
        else f"FULL sync would delete {len(removed)}/{len(existing)} terms ({ratio:.1%} > {max_deletion_ratio:.1%})"
    )
    return safe, {"removed_ids": removed, "deletion_ratio": ratio, "reason": reason}


def parse_sheets_term_row(row: Mapping[str, str]) -> dict[str, Any]:
    """Normalize a Google Sheets glossary export row into `glossary_seed.json` term format."""
    required = ("term_id", "category_id", "display_name", "description")
    cleaned: dict[str, Any] = {}
    for key in required:
        val = str(row.get(key, "")).strip()
        if not val:
            raise ValueError(f"Missing required Sheets column {key!r}.")
        cleaned[key] = val
    cleaned["synonyms"] = sorted(
        {item.strip() for item in str(row.get("synonyms", "")).split(",") if item.strip()}
    )
    cleaned["linked_columns"] = sorted(
        {item.strip() for item in str(row.get("linked_columns", "")).split(",") if item.strip()}
    )
    link_type = str(row.get("entry_link_type", "definition")).strip().lower() or "definition"
    if link_type not in {"definition", "synonym", "related"}:
        raise ValueError(f"Invalid entry_link_type {link_type!r}.")
    cleaned["entry_link_type"] = link_type
    return cleaned


def select_import_order(file_kinds: Sequence[str]) -> list[str]:
    """Order bulk import stages safely: `glossary` -> `category` -> `term` -> `entry_link`."""
    normalized = [k.strip().lower() for k in file_kinds]
    unknown = sorted(set(normalized) - set(STAGE_ORDER))
    if unknown:
        raise ValueError(f"Unknown import stage kinds: {unknown}.")
    return sorted(normalized, key=STAGE_ORDER.index)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.2 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline GitOps & Sheets checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `check_full_sync_circuit_breaker` blocks truncated 2-of-7 FULL import and allows 6-of-7.",
        "2. Verify `parse_sheets_term_row` strips whitespace, deduplicates, and sorts synonyms/columns.",
        "3. Verify `select_import_order` schedules `entry_link` strictly after `term`.",
        "4. [Live only] List existing Dataplex `metadataJobs` read-only.",
    ]

    if args.print_plan or args.dry_run:
        load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        all_ids = [f"term-{i}" for i in range(7)]
        safe_ok, _ = check_full_sync_circuit_breaker(all_ids, all_ids[:6], max_deletion_ratio=0.20)
        safe_bad, info_bad = check_full_sync_circuit_breaker(all_ids, all_ids[:2], max_deletion_ratio=0.20)
        assert safe_ok is True and safe_bad is False

        parsed = parse_sheets_term_row(
            {
                "term_id": " active-order-revenue ",
                "category_id": "retail-kpis",
                "display_name": "Active Order Revenue",
                "description": "SUM(net_amount) excluding Cancelled/Returned.",
                "synonyms": "realized revenue, net sales, net sales",
                "linked_columns": "kc_ai_workshop.retail_fct_orders_certified.net_amount",
            }
        )
        assert parsed["synonyms"] == ["net sales", "realized revenue"]
        assert select_import_order(["entry_link", "term", "glossary", "category"]) == list(STAGE_ORDER)
        print(f"[02.2][solution][dry-run] All checks passed | circuit_breaker={info_bad['reason']}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = get_catalog_client(cfg)
    jobs = list(client.list_metadata_jobs(parent=f"projects/{cfg.project_id}/locations/global"))
    print(f"[02.2][solution][live] Listed {len(jobs)} metadataJobs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
