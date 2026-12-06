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
"""Lesson 01.4 demo: Iceberg v3 DVs, table-options/rules, US public datasets & Break-It #2."""

from __future__ import annotations

import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    build_spark_iceberg_catalog_config,
    build_table_options_payload,
    probe_public_datasets,
    validate_table_rule_path,
)
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import (  # noqa: E402
    iceberg_compaction_cost,
    small_file_planning_curve,
)

LESSON_ID = "01.4"
LESSON_TITLE = "Iceberg v3, Table Options, Rules, Public Datasets & Delta 4.0 (Break-It #2)"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def benchmark_small_vs_compacted_parquet(file_count: int = 64) -> dict[str, float | int]:
    """Write `file_count` tiny synthetic Parquet files vs 1 ZSTD file and time PyArrow scans."""
    if not (2 <= file_count <= 256):
        raise ValueError("file_count must be between 2 and 256 for fast local benchmarking.")

    with tempfile.TemporaryDirectory(prefix="lh_014_small_files_") as tmp:
        root = Path(tmp)
        small_dir = root / "uncompacted"
        small_dir.mkdir(parents=True, exist_ok=True)
        compacted_path = root / "compacted.parquet"

        tables: list[pa.Table] = []
        for idx in range(file_count):
            tbl = pa.table(
                {
                    "order_id": [f"ORD-{idx:05d}-A", f"ORD-{idx:05d}-B"],
                    "region": ["us-central1", "us-east1"],
                    "total_usd": [100.0 + idx, 50.5 + idx],
                }
            )
            pq.write_table(tbl, small_dir / f"part-{idx:05d}.parquet", compression="snappy")
            tables.append(tbl)

        merged = pa.concat_tables(tables)
        pq.write_table(merged, compacted_path, compression="zstd")

        # Measure metadata discovery + full scan across tiny files vs single compacted ZSTD file
        t0 = time.perf_counter()
        small_tbl = ds.dataset(small_dir, format="parquet").to_table()
        small_sum = round(float(pc.sum(small_tbl["total_usd"]).as_py()), 2)
        small_rows = (small_tbl.num_rows, small_sum)
        small_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        comp_tbl = pq.read_table(compacted_path)
        comp_sum = round(float(pc.sum(comp_tbl["total_usd"]).as_py()), 2)
        comp_rows = (comp_tbl.num_rows, comp_sum)
        comp_ms = (time.perf_counter() - t1) * 1000.0

        assert small_rows == comp_rows, f"Row parity mismatch: {small_rows} vs {comp_rows}"
        small_bytes = sum(p.stat().st_size for p in small_dir.glob("*.parquet"))
        comp_bytes = compacted_path.stat().st_size

    return {
        "small_file_count": file_count,
        "row_count": comp_rows[0],
        "uncompacted_bytes": small_bytes,
        "compacted_bytes": comp_bytes,
        "uncompacted_ms": round(small_ms, 2),
        "compacted_ms": round(comp_ms, 2),
    }


def run_live(cfg: LakehouseConfig) -> int:
    """Run local small-file benchmark, verify table-options/rules, and probe US public datasets."""
    bench = benchmark_small_vs_compacted_parquet(file_count=64)
    print(f"[Break-It #2A] Local 64-file vs 1-file ZSTD benchmark: {bench}")

    curve = small_file_planning_curve()
    print(
        f"[100k Curve] 1 file={curve[0]['planning_overhead_ms']} ms -> "
        f"100,000 files={curve[-1]['planning_overhead_ms']} ms"
    )

    opts = build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=5,
        min_snapshots_to_keep=1,
        compression="zstd",
    )
    print(f"[table-options] {opts}")

    sql_cfg = build_spark_iceberg_catalog_config(cfg, client_mode="spark_sql")
    sess_cfg = build_spark_iceberg_catalog_config(cfg, client_mode="dataproc_session")
    print(
        "[rest.auth.type split] "
        f"spark_sql={sql_cfg[f'spark.sql.catalog.{cfg.lakehouse_catalog}.rest.auth.type']} | "
        f"dataproc_session={sess_cfg[f'spark.sql.catalog.{cfg.lakehouse_catalog}.rest.auth.type']}"
    )

    probes = probe_public_datasets(cfg)
    for res in probes:
        print(f"  [US Public Probe] {res.warehouse} -> HTTP {res.status_code} ok={res.ok}")
    return 0 if any(r.ok for r in probes) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.4 CLI."""
    cow = iceberg_compaction_cost(table_size_gb=1000.0, update_fraction=0.05, mode="cow")
    mor = iceberg_compaction_cost(table_size_gb=1000.0, update_fraction=0.05, mode="mor")
    dv = iceberg_compaction_cost(table_size_gb=1000.0, update_fraction=0.05, mode="v3_dv")
    curve = small_file_planning_curve()
    escape_ok, escape_msg = validate_table_rule_path(
        "my-project-id-lakehouse-ws/medallion",
        "gs://my-project-id-lakehouse-ws/medallion/../escape",
    )
    assert escape_ok is False

    steps = (
        (
            "Formula #3 — CoW vs v2 MoR vs v3 .puffin DV (1 TB, 5% update)",
            f"cow=USD {cow['compaction_usd']} (rw={cow['rewrite_gb']} GB) | "
            f"mor=USD {mor['compaction_usd']} (del={mor['delete_file_gb']} GB) | "
            f"v3_dv=USD {dv['compaction_usd']} (del={dv['delete_file_gb']} GB)",
        ),
        (
            "Configure table-options & WAP Auto-GC Caveats",
            "table-management=true (implies bigquery-dml=true), 5d GC, 256 MB ZSTD; "
            "GC skipped when WAP branches/tags exist; orphan files not auto-cleaned",
        ),
        (
            "Break-It #2C — Nested table-rules Containment Guard",
            f"Blocked parent escape: {escape_msg}",
        ),
        (
            "Break-It #2A — 64 Live Small Files + 100k Analytical Curve",
            f"1 file={curve[0]['planning_overhead_ms']} ms -> "
            f"100,000 files={curve[-1]['planning_overhead_ms']} ms "
            "(run without --print-plan or open demo.ipynb for live 64-file timing)",
        ),
        (
            "Public Datasets & rest.auth.type Split",
            "US read-only gs://lakehouse-public-data (22 namespaces) & nyc-taxi-iceberg; "
            "spark-sql='google' vs DataprocSparkSession='GoogleAuthManager'",
        ),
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
