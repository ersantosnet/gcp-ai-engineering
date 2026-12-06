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
"""Lesson 04.2 Solution [LIVE-CORE]: Unstructured scan pacing & Custom Org Constraint guard."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
MAX_UNSTRUCTURED_DAILY_CAP = 140
MAX_CONSTRAINTS_PER_TYPE = 20
SUPPORTED_RESOURCE_TYPES: frozenset[str] = frozenset(
    {
        "dataplex.googleapis.com/AspectType",
        "dataplex.googleapis.com/EntryType",
        "dataplex.googleapis.com/EntryGroup",
        "dataplex.googleapis.com/DataScan",
        "dataplex.googleapis.com/MetadataJob",
        "datalineage.googleapis.com/Process",
    }
)


def plan_unstructured_profile_batches(
    object_tables: Sequence[str],
    *,
    daily_cap: int = MAX_UNSTRUCTURED_DAILY_CAP,
) -> list[list[str]]:
    """Partition `object_tables` into daily REST batches honoring the 140 scans/day quota cap."""
    if isinstance(daily_cap, bool) or not (1 <= daily_cap <= MAX_UNSTRUCTURED_DAILY_CAP):
        raise ValueError(f"daily_cap must be in 1..{MAX_UNSTRUCTURED_DAILY_CAP}; got {daily_cap!r}.")
    cleaned = list(dict.fromkeys(t.strip() for t in object_tables if t and t.strip()))
    return [cleaned[i : i + daily_cap] for i in range(0, len(cleaned), daily_cap)]


def validate_custom_constraint_spec(
    spec: Mapping[str, Any],
    *,
    existing_count_for_resource: int = 0,
) -> tuple[bool, str]:
    """Validate a `dataplex` or `lineage` CEL custom organization policy constraint."""
    if existing_count_for_resource >= MAX_CONSTRAINTS_PER_TYPE:
        return (
            False,
            f"Resource type already has {existing_count_for_resource} custom constraints "
            f"(limit is {MAX_CONSTRAINTS_PER_TYPE}).",
        )
    resources = list(spec.get("resourceTypes") or ())
    if not resources:
        return False, "resourceTypes must be non-empty."
    for rtype in resources:
        if rtype not in SUPPORTED_RESOURCE_TYPES:
            return (
                False,
                f"Unsupported custom constraint resourceType {rtype!r} "
                "(Data Lineage supports Process only; Run and LineageEvent are unsupported).",
            )
    methods = {str(m).upper() for m in (spec.get("methodTypes") or ())}
    if not methods or not methods.issubset({"CREATE", "UPDATE"}):
        return False, "methodTypes must be a non-empty subset of {'CREATE', 'UPDATE'}."
    if not str(spec.get("condition", "")).strip():
        return False, "CEL condition expression must be non-empty."
    return True, "ok"


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    failed = [r for r in rows if not r.get("gate_passed")]
    print(f"[SOLUTION DQ] Evaluated {len(rows)} rules; failed={len(failed)}.")
    return 0 if not failed else 1


def main(argv: Sequence[str] | None = None) -> int:
    batches = plan_unstructured_profile_batches([f"obj_table_{i:03d}" for i in range(320)])
    ok_proc, _ = validate_custom_constraint_spec(
        {
            "resourceTypes": ["datalineage.googleapis.com/Process"],
            "methodTypes": ["CREATE", "UPDATE"],
            "condition": "has(resource.origin.name)",
        },
        existing_count_for_resource=4,
    )
    ok_run, run_reason = validate_custom_constraint_spec(
        {
            "resourceTypes": ["datalineage.googleapis.com/Run"],
            "methodTypes": ["CREATE"],
            "condition": "true",
        }
    )
    steps = [
        (
            "Batch 320 Object Tables",
            f"Scheduled {len(batches)} daily batches ({[len(b) for b in batches]}, cap=140/day)",
        ),
        (
            "Validate Lineage Custom Constraint",
            f"Process allowed={ok_proc}; Run allowed={ok_run} ({run_reason})",
        ),
        (
            "Execute DQ Gate Scorecard",
            "Run solution.sql enforcing >= 99% completeness/validity and 100% positive totals",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.2-solution",
        title="Profiling, GraphProfile, Auto-DQ & Constraints (Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
