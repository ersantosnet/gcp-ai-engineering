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
"""Lesson 05.1 [LIVE-OPT-IN] — Managed Spark, Lightning Engine, Micro-ETL & Multi-Engine Demo.

All optional embedded engines (`duckdb`, `deltalake`, `pyiceberg`) are imported lazily inside
runtime helpers so `--print-plan` runs fast offline without requiring them to be loaded.
Zero JVM (`pyspark`/`py4j`) dependencies are required.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    build_iceberg_rest_headers,
    build_spark_iceberg_catalog_config,
)
from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    GLOBAL_ICEBERG_REST_ENDPOINT,
    PUBLIC_DATASET_WAREHOUSES,
    LakehouseConfig,
)

LESSON_ID = "05.1"
LESSON_TITLE = "Managed Spark, Lightning Engine, Cloud Run Micro-ETL & Multi-Engine Concurrency"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
PREREQUISITE_NOTE = (
    "Submitting remote Managed Service for Apache Spark batches, Spark Stored Procedures, "
    "Cloud Run Jobs, or BigQuery Engine for Apache Flink (managedflink, "
    "roles/managedflink.developer, Beta) requires opt-in Terraform (`enable_spark_network = true`) "
    "and active GCP billing. Local JVM-free micro-ETL and catalog-config contracts run below."
)

MULTI_ENGINE_MATRIX: tuple[dict[str, Any], ...] = (
    {
        "engine": "Managed Service for Apache Spark",
        "model": "Serverless DCU (Lightning Engine: Gluten + Velox, C4A Axion, DWS)",
        "auth_type": "org.apache.iceberg.gcp.auth.GoogleAuthManager",
        "credential_vending": True,
        "optional_client_extra": "spark-connect",
    },
    {
        "engine": "Legacy GCE Dataproc (YARN) [comparison]",
        "model": "Customer-managed VMs (transitional legacy YARN/HDFS only)",
        "auth_type": "org.apache.iceberg.gcp.auth.GoogleAuthManager (2.2.60+ / 2.3.10+)",
        "credential_vending": True,
        "optional_client_extra": None,
    },
    {
        "engine": "Cloud Run Jobs Micro-ETL",
        "model": "Ephemeral single-node (< 50 GB) PyIceberg / deltalake / DuckDB",
        "auth_type": "ADC + x-goog-user-project REST headers",
        "credential_vending": True,
        "optional_client_extra": None,
    },
    {
        "engine": "Apache Flink / BigQuery Engine for Apache Flink (Beta)",
        "model": "Stateful streaming via Iceberg REST (`managedflink`, roles/managedflink.developer)",
        "auth_type": "org.apache.iceberg.gcp.auth.GoogleAuthManager",
        "credential_vending": True,
        "optional_client_extra": None,
    },
    {
        "engine": "Trino (481+ / 482+)",
        "model": "Interactive federated SQL (GCE Google auth 2.2.65+ / 2.3.11+, not 3.0)",
        "auth_type": "Iceberg REST OAuth/Google auth (481+ cred vending, 482+ Iceberg Views)",
        "credential_vending": True,
        "optional_client_extra": None,
    },
)


def compute_lightning_amdahl_speedup(
    native_coverage: float,
    native_kernel_speedup: float = 4.0,
) -> float:
    """Compute theoretical Lightning Engine (Gluten/Velox) speedup from `run-nqe-tool` coverage."""
    if not (0.0 <= native_coverage <= 1.0):
        raise ValueError("native_coverage must be between 0.0 and 1.0.")
    if native_kernel_speedup <= 0.0:
        raise ValueError("native_kernel_speedup must be strictly positive.")
    return round(1.0 / ((1.0 - native_coverage) + (native_coverage / native_kernel_speedup)), 4)


def run_duckdb_micro_etl_contract() -> dict[str, Any]:
    """Run a self-contained single-node DuckDB micro-ETL aggregation using a lazy import."""
    if importlib.util.find_spec("duckdb") is None:
        return {"engine": "duckdb", "available": False, "reason": "duckdb package not installed"}
    import duckdb  # Lazy import so `--print-plan` stays dependency-light

    con = duckdb.connect(":memory:")
    try:
        rows = con.execute(
            """
            WITH sample_orders(region, channel, total_usd) AS (
              VALUES
                ('us-central1', 'web', 149.50),
                ('us-central1', 'mobile', 90.50),
                ('us-east1', 'partner_api', 420.75)
            )
            SELECT region, COUNT(*) AS cnt, ROUND(SUM(total_usd), 2) AS revenue_usd
            FROM sample_orders
            GROUP BY region
            ORDER BY revenue_usd DESC
            """
        ).fetchall()
    finally:
        con.close()
    return {
        "engine": "duckdb",
        "available": True,
        "rows": [{"region": r[0], "cnt": int(r[1]), "revenue_usd": float(r[2])} for r in rows],
    }


def run_deltalake_micro_etl_contract() -> dict[str, Any]:
    """Verify local `deltalake` (delta-rs) Parquet + `_delta_log` write/read via lazy import."""
    if importlib.util.find_spec("deltalake") is None or importlib.util.find_spec("pyarrow") is None:
        return {
            "engine": "deltalake",
            "available": False,
            "reason": "deltalake or pyarrow not installed",
        }
    import pyarrow as pa  # Lazy import
    from deltalake import DeltaTable, write_deltalake  # Lazy import

    table = pa.table(
        {
            "order_id": ["ORD-1", "ORD-2"],
            "region": ["us-central1", "us-central1"],
            "total_usd": [149.50, 215.20],
        }
    )
    with tempfile.TemporaryDirectory(prefix="lh_05_1_delta_") as tmp_dir:
        write_deltalake(tmp_dir, table, mode="overwrite")
        dt = DeltaTable(tmp_dir)
        version = dt.version()
        row_count = dt.to_pyarrow_table().num_rows
    return {"engine": "deltalake", "available": True, "version": version, "row_count": row_count}


def inspect_pyiceberg_availability() -> dict[str, Any]:
    """Check lazy availability of `pyiceberg` for Cloud Run Jobs Iceberg REST micro-ETL."""
    spec = importlib.util.find_spec("pyiceberg")
    if spec is None:
        return {"engine": "pyiceberg", "available": False}
    import pyiceberg  # Lazy import

    return {"engine": "pyiceberg", "available": True, "version": getattr(pyiceberg, "__version__", "")}


def build_public_benchmark_configs(cfg: LakehouseConfig) -> dict[str, dict[str, str]]:
    """Render both `rest.auth.type` modes targeting read-only `US` public Iceberg warehouses."""
    return {
        "spark_sql_public_data": build_spark_iceberg_catalog_config(
            cfg,
            client_mode="spark_sql",
            warehouse=PUBLIC_DATASET_WAREHOUSES["lakehouse_public_data"],
            endpoint=GLOBAL_ICEBERG_REST_ENDPOINT,
        ),
        "dataproc_session_nyc_taxi": build_spark_iceberg_catalog_config(
            cfg,
            client_mode="dataproc_session",
            warehouse=PUBLIC_DATASET_WAREHOUSES["nyc_taxi_iceberg"],
            endpoint=GLOBAL_ICEBERG_REST_ENDPOINT,
        ),
    }


def _run_opt_in_contracts(cfg: LakehouseConfig) -> int:
    """Execute deterministic local multi-engine and micro-ETL contract checks (zero fake GCP calls)."""
    spark_cfg_sql = build_spark_iceberg_catalog_config(cfg, client_mode="spark_sql")
    spark_cfg_sess = build_spark_iceberg_catalog_config(cfg, client_mode="dataproc_session")
    rest_headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)

    cat_key = f"spark.sql.catalog.{cfg.lakehouse_catalog}.rest.auth.type"
    summary = {
        "writable_endpoint": cfg.regional_rest_endpoint,
        "public_benchmark_endpoint": GLOBAL_ICEBERG_REST_ENDPOINT,
        "public_warehouses": PUBLIC_DATASET_WAREHOUSES,
        "rest_auth_type_split": {
            "spark_sql": spark_cfg_sql[cat_key],
            "dataproc_session": spark_cfg_sess[cat_key],
        },
        "credential_vending_header": rest_headers["X-Iceberg-Access-Delegation"],
        "lightning_amdahl_speedup_85pct_4x": compute_lightning_amdahl_speedup(0.85, 4.0),
        "lightning_amdahl_speedup_35pct_4x": compute_lightning_amdahl_speedup(0.35, 4.0),
        "duckdb_micro_etl": run_duckdb_micro_etl_contract(),
        "deltalake_micro_etl": run_deltalake_micro_etl_contract(),
        "pyiceberg": inspect_pyiceberg_availability(),
        "engines_cataloged": len(MULTI_ENGINE_MATRIX),
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and contract checks."""
    steps = (
        (
            "Managed Spark & Lightning Engine",
            "Qualify event logs with run-nqe-tool (Amdahl 85% @ 4x = 2.76x), size on C4A Axion "
            "and DWS; optional thin `[spark-connect]` extra (zero local JVM).",
        ),
        (
            "Spark Stored Procedures & Delta Lake",
            "Validate `demo.sql` Spark Stored Procedure targeting regional Iceberg REST catalog "
            "and compare Lakehouse Hive Delta Lake endpoint (Spark RW, BigQuery RO).",
        ),
        (
            "Cloud Run Jobs Micro-ETL (< 50 GB)",
            "Verify lazy-loaded DuckDB, deltalake (delta-rs), and PyIceberg single-node contracts.",
        ),
        (
            "Multi-Engine Concurrency & Auth Split",
            "Enforce `rest.auth.type` (`google` vs `GoogleAuthManager`), BigQuery Storage API "
            "compute delegation, Flink (`managedflink` Beta, `roles/managedflink.developer`), "
            "and Trino 481+ (credential vending) / 482+ (Iceberg Views).",
        ),
        (
            "Public US Benchmarks & Graph Bridge",
            "Configure standalone US probes (`gs://lakehouse-public-data`, "
            "`gs://biglake-public-nyc-taxi-iceberg`) and inspect `CREATE PROPERTY GRAPH` over Iceberg.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_run_opt_in_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
