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
"""Lesson 08.3 [LIVE-EXTERNAL] — Reference Solution (Break-It #14 STS Reconciliation Sweeper)."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402


def _load_sibling_demo() -> Any:
    mod_name = "lakehouse_lesson_08_3_demo"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / "demo.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


assert_no_sts_deletion_gap = _load_sibling_demo().assert_no_sts_deletion_gap

LESSON_ID = "08.3"
LESSON_TITLE = "Solution — Circuit-Broken STS Deletion Reconciliation Sweep (Break-It #14)"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
SQL_PATH = LESSON_DIR / "solution.sql"


def reconcile_sts_event_driven_sink(
    source_manifest: Mapping[str, str],
    sink_manifest: Mapping[str, str],
    *,
    max_delete_ratio: float = 0.05,
) -> dict[str, Any]:
    """Plan a circuit-broken batch reconciliation sweep for event-driven STS sinks."""
    if not (0.0 < max_delete_ratio <= 1.0):
        raise ValueError("max_delete_ratio must be in (0.0, 1.0].")

    to_copy = sorted(
        key for key, etag in source_manifest.items() if sink_manifest.get(key) != etag
    )
    phantom_deletes = sorted(key for key in sink_manifest if key not in source_manifest)
    delete_ratio = (len(phantom_deletes) / len(sink_manifest)) if sink_manifest else 0.0

    if not phantom_deletes:
        status = "CLEAN_NO_OP"
        approved_deletes: list[str] = []
    elif delete_ratio > max_delete_ratio:
        status = "HALT_OPERATOR_REVIEW"
        approved_deletes = []
    else:
        status = "SAFE_TO_PRUNE"
        approved_deletes = list(phantom_deletes)

    return {
        "status": status,
        "delete_ratio": round(delete_ratio, 4),
        "to_copy": to_copy,
        "phantom_deletes": phantom_deletes,
        "approved_deletes": approved_deletes,
    }


def _run_solution_checks(_cfg: LakehouseConfig) -> int:
    """Verify safe pruning under 5% and automatic circuit-breaker halt on anomalous wipe."""
    source_100 = {f"part-{i:04d}.parquet": f"etag-{i}" for i in range(98)}
    sink_100 = {f"part-{i:04d}.parquet": f"etag-{i}" for i in range(100)}
    safe_plan = reconcile_sts_event_driven_sink(source_100, sink_100, max_delete_ratio=0.05)
    assert safe_plan["status"] == "SAFE_TO_PRUNE"
    assert len(safe_plan["approved_deletes"]) == 2

    pruned_sink = set(sink_100) - set(safe_plan["approved_deletes"])
    assert_no_sts_deletion_gap(source_100.keys(), pruned_sink)

    # Misconfigured empty source listing must trip the 5% circuit breaker and delete ZERO files!
    halted = reconcile_sts_event_driven_sink({}, sink_100, max_delete_ratio=0.05)
    assert halted["status"] == "HALT_OPERATOR_REVIEW"
    assert halted["approved_deletes"] == []

    print(
        f"[PASS] Routine sweep (2/100 = {safe_plan['delete_ratio']:.2%}): "
        f"{safe_plan['status']} -> pruned {len(safe_plan['approved_deletes'])} phantom objects"
    )
    print(
        f"[PASS] Empty-source anomaly (100/100 = {halted['delete_ratio']:.2%}): "
        f"{halted['status']} -> approved_deletes=0 (sink protected)"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.3 solution CLI."""
    steps = (
        ("Manifest Diff", "Computes missing/stale copies and sink-only phantom deletions."),
        ("Safe Routine Prune (2%)", "Approves deletion of 2/100 orphans and confirms 0 gap."),
        ("Blast-Radius Circuit Breaker (100%)", "Trips HALT_OPERATOR_REVIEW with 0 deletions."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        prerequisite_note=(
            "Live STS reconciliation runs require external S3/Azure/HDFS manifests and "
            "storagetransfer.googleapis.com."
        ),
        live_runner=_run_solution_checks,
    )


if __name__ == "__main__":
    raise SystemExit(main())
