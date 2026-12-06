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
"""Lesson 01.4 solution: Iceberg v3 table health, table-rules & WAP auto-GC auditor."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    build_table_options_payload,
    probe_public_datasets,
    validate_table_rule_path,
)
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "01.4"
LESSON_TITLE = "Iceberg v3, Table Options, Rules & Delta 4.0 — Solution"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "solution.sql"


def evaluate_iceberg_table_health(
    *,
    namespace_path: str,
    table_location: str,
    avg_file_size_mb: float,
    file_count: int,
    active_wap_branches_or_tags: Sequence[str],
    enable_table_management: bool = True,
    enable_bigquery_dml: bool = True,
    compression: str = "zstd",
    target_file_size_mb: float = 256.0,
) -> dict[str, object]:
    """Return a structured Iceberg REST table health report covering paths, options, and GC."""
    findings: list[str] = []
    path_ok, path_msg = validate_table_rule_path(namespace_path, table_location)
    if not path_ok:
        findings.append(f"table-rules violation: {path_msg}")

    options_ok = True
    try:
        build_table_options_payload(
            enable_table_management=enable_table_management,
            enable_bigquery_dml=enable_bigquery_dml,
            compression=compression,  # type: ignore[arg-type]
        )
    except ValueError as exc:
        options_ok = False
        findings.append(f"table-options violation: {exc}")

    needs_compaction = bool(file_count > 1 and avg_file_size_mb < (target_file_size_mb * 0.5))
    if needs_compaction:
        findings.append(
            f"Small-file compaction required: {file_count} files averaging "
            f"{avg_file_size_mb:.2f} MB (< {target_file_size_mb * 0.5:.0f} MB threshold)."
        )

    auto_gc_paused = bool(enable_table_management and len(active_wap_branches_or_tags) > 0)
    if auto_gc_paused:
        findings.append(
            "Automatic snapshot expiration is skipped while WAP branches/tags exist: "
            f"{list(active_wap_branches_or_tags)}."
        )

    if enable_table_management:
        findings.append(
            "Operational note: orphan files are not removed automatically; schedule periodic "
            "Storage Insights reconciliation with a >= 7-day grace window."
        )

    return {
        "path_ok": path_ok,
        "options_ok": options_ok,
        "needs_compaction": needs_compaction,
        "auto_gc_paused": auto_gc_paused,
        "findings": findings,
    }


def run_self_checks() -> tuple[dict[str, object], dict[str, object]]:
    """Verify healthy Iceberg table and degraded Break-It #2 table detection."""
    healthy = evaluate_iceberg_table_health(
        namespace_path="my-project-id-lakehouse-ws/medallion",
        table_location="gs://my-project-id-lakehouse-ws/medallion/gold_orders",
        avg_file_size_mb=240.0,
        file_count=12,
        active_wap_branches_or_tags=(),
    )
    assert healthy["path_ok"] is True
    assert healthy["options_ok"] is True
    assert healthy["needs_compaction"] is False
    assert healthy["auto_gc_paused"] is False

    degraded = evaluate_iceberg_table_health(
        namespace_path="my-project-id-lakehouse-ws/medallion",
        table_location="gs://my-project-id-lakehouse-ws/medallion/../escape",
        avg_file_size_mb=0.5,
        file_count=100,
        active_wap_branches_or_tags=("wap_audit_2026",),
        enable_table_management=True,
        enable_bigquery_dml=False,
    )
    assert degraded["path_ok"] is False
    assert degraded["options_ok"] is False
    assert degraded["needs_compaction"] is True
    assert degraded["auto_gc_paused"] is True
    return healthy, degraded


def run_live(cfg: LakehouseConfig) -> int:
    """Verify Iceberg health auditor and run read-only `US` public dataset REST probe."""
    healthy, degraded = run_self_checks()
    print(f"[PASS] Healthy table: path_ok={healthy['path_ok']} compact={healthy['needs_compaction']}")
    print(f"[PASS] Degraded table caught {len(degraded['findings'])} findings.")  # type: ignore[arg-type]
    probes = probe_public_datasets(cfg)
    for res in probes:
        print(f"  [US Public Probe] {res.warehouse} -> HTTP {res.status_code} ok={res.ok}")
    return 0 if any(r.ok for r in probes) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.4 solution CLI."""
    healthy, degraded = run_self_checks()
    steps = (
        ("Verify Healthy Nested ZSTD Iceberg Table", f"path_ok={healthy['path_ok']}, gc_paused={healthy['auto_gc_paused']}"),
        (
            "Verify Break-It #2 Detection (escape, DML dep, 100 small files, WAP pause)",
            f"Caught {len(degraded['findings'])} findings",  # type: ignore[arg-type]
        ),
        ("Validate solution.sql", "Static guardrail check on Iceberg lifecycle & Object Table SQL"),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=SQL_PATH,
    )


if __name__ == "__main__":
    raise SystemExit(main())
