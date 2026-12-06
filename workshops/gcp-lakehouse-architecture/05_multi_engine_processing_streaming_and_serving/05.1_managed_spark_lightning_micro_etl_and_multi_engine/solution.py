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
"""Lesson 05.1 [LIVE-OPT-IN] — Reference Solution (Right-Sized Multi-Engine Selector & Trino Guard)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.catalog_ops import build_spark_iceberg_catalog_config  # noqa: E402
from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "05.1"
LESSON_TITLE = "Reference Solution — Multi-Engine Selector, Lightning Gate & Trino Matrix"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
PREREQUISITE_NOTE = (
    "Remote Managed Service for Apache Spark execution requires opt-in Terraform "
    "(`enable_spark_network = true`); deterministic engine-selection checks run locally below."
)
WorkloadKind = Literal["sql_analytics", "micro_etl_python", "distributed_spark", "stateful_stream"]


def select_compute_engine(
    *,
    workload_kind: WorkloadKind,
    input_size_gb: float,
    nqe_native_coverage: float = 0.0,
    latency_tolerant: bool = False,
) -> dict[str, object]:
    """Select the right-sized Google Cloud Lakehouse engine with Lightning Engine gating."""
    if input_size_gb < 0.0:
        raise ValueError("input_size_gb must be non-negative.")
    if not (0.0 <= nqe_native_coverage <= 1.0):
        raise ValueError("nqe_native_coverage must be between 0.0 and 1.0.")

    if workload_kind == "sql_analytics":
        engine = "bigquery_sql"
        note = "Execute in BigQuery with maximum_bytes_billed >= 50 MiB and P.C.N.T addressing."
    elif workload_kind == "micro_etl_python":
        if input_size_gb < 50.0:
            engine = "cloud_run_jobs_micro_etl"
            note = "Single-node PyIceberg / deltalake / DuckDB avoids Spark startup overhead."
        else:
            engine = "managed_spark"
            note = "Promoted to serverless Managed Spark above the 50 GB single-node threshold."
    elif workload_kind == "distributed_spark":
        engine = "managed_spark"
        note = "Use serverless Managed Spark with optional thin `[spark-connect]` client."
    elif workload_kind == "stateful_stream":
        engine = "apache_flink"
        note = (
            "Connect via Iceberg REST; consider BigQuery Engine for Apache Flink "
            "(managedflink, roles/managedflink.developer, Beta) for managed operations."
        )
    else:
        raise ValueError(f"Unsupported workload_kind: {workload_kind!r}")

    enable_lightning = engine == "managed_spark" and nqe_native_coverage >= 0.60
    use_dws = engine == "managed_spark" and latency_tolerant
    return {
        "engine": engine,
        "enable_lightning_engine": enable_lightning,
        "evaluate_c4a_axion": enable_lightning,
        "use_dws_recommended": use_dws,
        "note": note,
    }


def validate_trino_capabilities(trino_version: int) -> dict[str, bool]:
    """Return verified Trino Lakehouse Iceberg REST capability flags."""
    if trino_version <= 0:
        raise ValueError("trino_version must be a positive integer.")
    return {
        "credential_vending": trino_version >= 481,
        "iceberg_views": trino_version >= 482,
    }


def _verify_solution(cfg: LakehouseConfig) -> int:
    micro = select_compute_engine(workload_kind="micro_etl_python", input_size_gb=12.0)
    big_spark = select_compute_engine(
        workload_kind="distributed_spark",
        input_size_gb=1_200.0,
        nqe_native_coverage=0.84,
        latency_tolerant=True,
    )
    stream = select_compute_engine(workload_kind="stateful_stream", input_size_gb=500.0)
    trino_480 = validate_trino_capabilities(480)
    trino_481 = validate_trino_capabilities(481)
    trino_482 = validate_trino_capabilities(482)

    assert micro["engine"] == "cloud_run_jobs_micro_etl"
    assert big_spark["engine"] == "managed_spark" and big_spark["enable_lightning_engine"] is True
    assert stream["engine"] == "apache_flink"
    assert trino_480 == {"credential_vending": False, "iceberg_views": False}
    assert trino_481 == {"credential_vending": True, "iceberg_views": False}
    assert trino_482 == {"credential_vending": True, "iceberg_views": True}

    spark_props = build_spark_iceberg_catalog_config(cfg, client_mode="dataproc_session")
    print(
        json.dumps(
            {
                "micro_etl_12gb": micro,
                "spark_1200gb_nqe_84pct": big_spark,
                "stream_routing": stream,
                "trino_481": trino_481,
                "trino_482": trino_482,
                "spark_session_auth_type": spark_props[
                    f"spark.sql.catalog.{cfg.lakehouse_catalog}.rest.auth.type"
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.1 reference solution."""
    steps = (
        ("Verify Engine Routing", "Route 12 GB Python micro-ETL to Cloud Run Jobs; >= 50 GB to Managed Spark."),
        ("Gate Lightning Engine", "Enable Gluten/Velox + evaluate C4A Axion when run-nqe-tool coverage >= 60%."),
        ("Validate Trino Versions", "Verify 481+ credential vending and 482+ Iceberg Views boundaries."),
        ("Validate Solution SQL", "Check 4-part P.C.N.T aggregation and ISO GQL property graph traversal."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_verify_solution,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
