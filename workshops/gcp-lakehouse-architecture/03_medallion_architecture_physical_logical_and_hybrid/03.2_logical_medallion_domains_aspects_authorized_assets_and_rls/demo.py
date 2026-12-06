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
"""Lesson 03.2 [LIVE-CORE]: Pure Logical Medallion & Break-It #5 Governance Diagnostics."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.ledger import record_resource  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.2"
TITLE = "Pure Logical Medallion: Domains, Aspects, Authorized Assets, RLS & Break-It #5"

BIGQUERY_DATASET_ACL_LIMIT = 2_500
MAX_DATA_GOVERNANCE_TAGS_PER_TABLE = 1_000


def build_medallion_aspect_type_schema(aspect_id: str = "medallion-tier-spec-v1") -> dict[str, Any]:
    """Return a Knowledge Catalog `AspectType` `MetadataTemplate` for logical Medallion tagging."""
    return {
        "aspectTypeId": aspect_id,
        "location": "global",
        "metadataTemplate": {
            "name": "MedallionTierSpec",
            "type": "record",
            "recordFields": [
                {
                    "name": "data_stage",
                    "type": "enum",
                    "enumValues": ["raw", "curated", "published", "transient"],
                    "constraints": {"required": True},
                },
                {
                    "name": "product_tier",
                    "type": "enum",
                    "enumValues": ["BRONZE_ADHOC", "SILVER_STANDARD", "GOLD_CRITICAL"],
                    "constraints": {"required": True},
                },
                {
                    "name": "data_criticality",
                    "type": "enum",
                    "enumValues": ["P0", "P1", "P2"],
                    "constraints": {"required": False},
                },
                {"name": "contains_pii", "type": "boolean", "constraints": {"required": True}},
                {"name": "retention_period_days", "type": "integer", "constraints": {"required": False}},
                {"name": "sla_target_pct", "type": "double", "constraints": {"required": False}},
            ],
        },
    }


def check_aspect_type_evolution(
    existing_fields: Mapping[str, Mapping[str, Any]],
    proposed_fields: Mapping[str, Mapping[str, Any]],
) -> list[str]:
    """Break-It #5b detector: Knowledge Catalog `AspectType` supports additive changes only."""
    errors: list[str] = []
    for fname, old_spec in existing_fields.items():
        if fname not in proposed_fields:
            errors.append(f"Field '{fname}' removed or renamed (breaking; version AspectType ID).")
            continue
        new_spec = proposed_fields[fname]
        if old_spec.get("type") != new_spec.get("type"):
            errors.append(
                f"Field '{fname}' type changed {old_spec.get('type')} -> {new_spec.get('type')}."
            )
        old_enums = set(old_spec.get("enumValues", ()))
        new_enums = set(new_spec.get("enumValues", ()))
        removed_enums = sorted(old_enums - new_enums)
        if removed_enums:
            errors.append(f"Field '{fname}' dropped enum values: {removed_enums}.")
    return errors


def check_dataset_acl_budget(
    *,
    authorized_views: int,
    authorized_routines: int,
    use_authorized_dataset: bool,
) -> dict[str, Any]:
    """Break-It #5d detector: compare per-view ACL slots vs. single Authorized Dataset slot."""
    slots_used = (1 if use_authorized_dataset and authorized_views > 0 else authorized_views) + (
        authorized_routines
    )
    return {
        "slots_used": slots_used,
        "acl_limit": BIGQUERY_DATASET_ACL_LIMIT,
        "utilization_pct": round((slots_used / BIGQUERY_DATASET_ACL_LIMIT) * 100.0, 2),
        "exceeds_limit": slots_used > BIGQUERY_DATASET_ACL_LIMIT,
        "recommended_action": (
            "Consolidate Authorized Views into a CI/CD-controlled Authorized Dataset (1 ACL slot)."
            if slots_used > BIGQUERY_DATASET_ACL_LIMIT
            else "Within BigQuery 2,500 authorized-resource dataset ACL ceiling."
        ),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    managed_resources = (
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l032_orders_logical"),
        ("bq_view", f"{cfg.project_id}.lakehouse_silver.l032_completed_orders_v"),
        ("bq_routine", f"{cfg.project_id}.lakehouse_silver.l032_orders_by_region"),
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        for kind, resource_id in managed_resources:
            record_resource(kind, resource_id, owner_tag="lesson_03_2")
    print(f"[LIVE-CORE] Executed Lesson 03.2 demo.sql in {cfg.bq_location}; rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.2 CLI (`--print-plan`, `--sql-dry-run`, or live GCP execution)."""
    schema = build_medallion_aspect_type_schema()
    acl_direct = check_dataset_acl_budget(
        authorized_views=2_600,
        authorized_routines=15,
        use_authorized_dataset=False,
    )
    acl_grouped = check_dataset_acl_budget(
        authorized_views=2_600,
        authorized_routines=15,
        use_authorized_dataset=True,
    )
    old_fields = {f["name"]: f for f in schema["metadataTemplate"]["recordFields"]}
    broken_fields = {k: dict(v) for k, v in old_fields.items() if k != "data_criticality"}
    broken_fields["product_tier"] = {
        "name": "product_tier",
        "type": "enum",
        "enumValues": ["SILVER_STANDARD", "GOLD_CRITICAL"],
    }
    aspect_errs = check_aspect_type_evolution(old_fields, broken_fields)

    steps = [
        (
            "Knowledge Catalog Domain & AspectType",
            f"DataDomain retail_commerce (raw/curated/published) + "
            f"{schema['aspectTypeId']} ({len(old_fields)} fields, additive-only).",
        ),
        (
            "Managed Folders & Data Governance Tags",
            f"GCS UBLA Managed Folders (bronze/, silver/, gold/) + purpose=DATA_GOVERNANCE "
            f"(1/column, <= {MAX_DATA_GOVERNANCE_TAGS_PER_TABLE} unique/table).",
        ),
        (
            "Break-It #5a & #5c Lifecycle Checks",
            "DataDomainBinding Preview does NOT auto-unbind after IAM revocation (call bindings.delete); "
            "Authorized Routine CREATE OR REPLACE expires grant (stale clears <= 24h; remove manually).",
        ),
        (
            "Break-It #5b Immutable AspectType Check",
            f"Detected {len(aspect_errs)} breaking schema change(s) before API call.",
        ),
        (
            "Break-It #5d 2,500-ACL Ceiling Check",
            f"Direct={acl_direct['slots_used']}/2500 (exceeds={acl_direct['exceeds_limit']}) vs. "
            f"Authorized Dataset={acl_grouped['slots_used']}/2500 (exceeds={acl_grouped['exceeds_limit']}).",
        ),
    ]
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=LESSON_DIR / "demo.sql",
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
