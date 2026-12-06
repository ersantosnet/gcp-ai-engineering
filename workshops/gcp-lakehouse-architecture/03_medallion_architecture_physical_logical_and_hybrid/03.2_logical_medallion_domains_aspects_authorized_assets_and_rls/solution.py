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
"""Lesson 03.2 Solution [LIVE-CORE]: Complete Break-It #5 Logical Governance Auditor."""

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
TITLE = "Solution — Logical Medallion & Break-It #5 Governance Auditor"

BIGQUERY_DATASET_ACL_LIMIT = 2_500


def audit_logical_medallion_guards(
    *,
    existing_aspect_fields: Mapping[str, Mapping[str, Any]],
    proposed_aspect_fields: Mapping[str, Mapping[str, Any]],
    domain_bindings: Sequence[Mapping[str, Any]],
    routine_redeployed: bool,
    authorized_views: int,
    authorized_routines: int,
    use_authorized_dataset: bool,
) -> dict[str, Any]:
    """Detect all four Break-It #5 failure modes and produce ordered remediations."""
    aspect_breaking: list[str] = []
    for fname, old_spec in existing_aspect_fields.items():
        if fname not in proposed_aspect_fields:
            aspect_breaking.append(f"Removed/renamed AspectType field '{fname}'.")
            continue
        new_spec = proposed_aspect_fields[fname]
        if old_spec.get("type") != new_spec.get("type"):
            aspect_breaking.append(
                f"Changed type of '{fname}': {old_spec.get('type')} -> {new_spec.get('type')}."
            )
        dropped_vals = sorted(
            set(old_spec.get("enumValues", ())) - set(new_spec.get("enumValues", ()))
        )
        if dropped_vals:
            aspect_breaking.append(f"Dropped enum values on '{fname}': {dropped_vals}.")

    orphaned_bindings = [
        str(b["binding_id"])
        for b in domain_bindings
        if not bool(b.get("principal_still_authorized", True))
    ]

    effective_slots = (
        1 if use_authorized_dataset and authorized_views > 0 else authorized_views
    ) + authorized_routines
    acl_exceeds = effective_slots > BIGQUERY_DATASET_ACL_LIMIT

    remediations: list[str] = []
    if aspect_breaking:
        remediations.append(
            "Keep AspectType updates additive or create a versioned ID (e.g. medallion-tier-spec-v2)."
        )
    if orphaned_bindings:
        remediations.append(
            f"Call dataDomains.bindings.delete explicitly for: {', '.join(orphaned_bindings)}."
        )
    if routine_redeployed:
        remediations.append(
            "Remove stale routine ACL entry on source dataset (avoids 24h wait) and re-authorize."
        )
    if acl_exceeds:
        remediations.append(
            f"Migrate {authorized_views} views into a single Authorized Dataset "
            f"(cuts ACL slots from {effective_slots} to {1 + authorized_routines} / 2500)."
        )

    return {
        "aspect_breaking_changes": aspect_breaking,
        "orphaned_domain_bindings": orphaned_bindings,
        "routine_reauth_required": bool(routine_redeployed),
        "effective_acl_slots": effective_slots,
        "acl_exceeds_limit": acl_exceeds,
        "remediations": remediations,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    managed_resources = (
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l032_user_region_map"),
        ("bq_view", f"{cfg.project_id}.lakehouse_silver.l032_gold_regional_kpi_v"),
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        for kind, resource_id in managed_resources:
            record_resource(kind, resource_id, owner_tag="lesson_03_2_solution")
    print(f"[LIVE-CORE] Executed Lesson 03.2 solution.sql in {cfg.bq_location}; rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.2 reference solution CLI."""
    broken = audit_logical_medallion_guards(
        existing_aspect_fields={"tier": {"type": "enum", "enumValues": ["BRONZE", "GOLD"]}},
        proposed_aspect_fields={"tier": {"type": "enum", "enumValues": ["GOLD"]}},
        domain_bindings=[
            {
                "binding_id": "bind-retail-01",
                "resource": "bigquery.googleapis.com/projects/acme-prod/datasets/orders",
                "principal_still_authorized": False,
            }
        ],
        routine_redeployed=True,
        authorized_views=2_800,
        authorized_routines=10,
        use_authorized_dataset=False,
    )
    fixed = audit_logical_medallion_guards(
        existing_aspect_fields={"tier": {"type": "enum", "enumValues": ["BRONZE", "GOLD"]}},
        proposed_aspect_fields={
            "tier": {"type": "enum", "enumValues": ["BRONZE", "SILVER", "GOLD"]},
            "owner_team": {"type": "string"},
        },
        domain_bindings=[],
        routine_redeployed=False,
        authorized_views=2_800,
        authorized_routines=10,
        use_authorized_dataset=True,
    )
    steps = [
        (
            "Break-It #5 Fault Detection",
            f"aspect_errors={len(broken['aspect_breaking_changes'])}, "
            f"orphaned_bindings={len(broken['orphaned_domain_bindings'])}, "
            f"routine_reauth={broken['routine_reauth_required']}, "
            f"acl_slots={broken['effective_acl_slots']}/2500.",
        ),
        (
            "Remediated State Verification",
            f"remediations_remaining={len(fixed['remediations'])}, "
            f"acl_slots={fixed['effective_acl_slots']}/2500 (Authorized Dataset).",
        ),
        (
            "Single-Org Lookup RLS",
            "Dynamic SESSION_USER() predicate over l032_user_region_map + Gold KPI view.",
        ),
    ]
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=LESSON_DIR / "solution.sql",
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
