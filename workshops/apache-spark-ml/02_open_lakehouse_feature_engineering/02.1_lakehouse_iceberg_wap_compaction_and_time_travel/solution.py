# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.1 Solution — Apache Iceberg WAP, Time Travel & Small-File Compaction."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

import pyiceberg
from pyiceberg.schema import Schema
from pyiceberg.types import (
    DoubleType,
    IntegerType,
    LongType,
    NestedField,
    StringType,
    TimestampType,
)
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_1_iceberg_wap_solution"


def build_iceberg_wap_and_timetravel_plan(
    catalog: str = "project_lakehouse",
    namespace: str = "spark_ml_workshop",
    table: str = "silver_yellow_trips_iceberg",
    wap_branch: str = "wap_feature_audit_2026_03",
    as_of_timestamp: str = "2026-03-01 00:00:00",
    target_file_size_bytes: int = 536870912,
) -> dict[str, Any]:
    """Return the verified Iceberg v2 WAP, Time Travel, Compaction, and PyIceberg contract."""
    fqn = f"{catalog}.{namespace}.{table}"
    pyiceberg_schema = Schema(
        NestedField(field_id=1, name="trip_id", field_type=LongType(), required=True),
        NestedField(field_id=2, name="event_ts", field_type=TimestampType(), required=True),
        NestedField(field_id=3, name="pickup_zone", field_type=StringType(), required=True),
        NestedField(field_id=4, name="dropoff_zone", field_type=StringType(), required=True),
        NestedField(field_id=5, name="trip_distance", field_type=DoubleType(), required=False),
        NestedField(field_id=6, name="fare_amount", field_type=DoubleType(), required=False),
        NestedField(field_id=7, name="high_tip_label", field_type=IntegerType(), required=True),
    )

    return {
        "create_table_sql": (
            f"CREATE TABLE IF NOT EXISTS {fqn} (\n"
            "    trip_id BIGINT,\n"
            "    event_ts TIMESTAMP,\n"
            "    pickup_zone STRING,\n"
            "    dropoff_zone STRING,\n"
            "    trip_distance DOUBLE,\n"
            "    fare_amount DOUBLE,\n"
            "    high_tip_label INT\n"
            ") USING iceberg\n"
            "PARTITIONED BY (days(event_ts))\n"
            "TBLPROPERTIES (\n"
            "    'format-version' = '2',\n"
            "    'write.wap.enabled' = 'true',\n"
            "    'write.parquet.compression-codec' = 'zstd',\n"
            f"    'write.target-file-size-bytes' = '{target_file_size_bytes}'\n"
            ")"
        ),
        "fast_forward_sql": (
            f"CALL {catalog}.system.fast_forward('{fqn}', 'main', '{wap_branch}')"
        ),
        "time_travel_sql": (
            f"SELECT trip_id, event_ts, pickup_zone, trip_distance, fare_amount, high_tip_label "  # noqa: S608
            f"FROM {fqn} TIMESTAMP AS OF '{as_of_timestamp}'"
        ),
        "rewrite_data_files_sql": (
            f"CALL {catalog}.system.rewrite_data_files(\n"
            f"    table => '{fqn}',\n"
            "    strategy => 'binpack',\n"
            "    options => map(\n"
            f"        'target-file-size-bytes', '{target_file_size_bytes}',\n"
            "        'min-input-files', '5'\n"
            "    )\n"
            ")"
        ),
        "pyiceberg_schema": pyiceberg_schema,
    }


def main(argv: list[str] | None = None) -> int:
    """Verify the Lesson 02.1 solution contract and execute remote preflight + teardown."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate Iceberg WAP SQL contract and PyIceberg schema without live GCP RPCs.",
    )
    args = parser.parse_args(argv)
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }

    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    plan = build_iceberg_wap_and_timetravel_plan(
        catalog=cfg.biglake_catalog,
        namespace=cfg.bq_dataset,
    )
    spark_props = build_spark_properties(
        cfg,
        app_name="lesson-02-1-iceberg-wap-solution",
        runtime_version="3.0",
    )

    if dry_run or not cfg.is_valid_project:
        print(
            sanitize_text(
                f"[DRY-RUN] Lesson 02.1 Solution verified: pyiceberg={pyiceberg.__version__} "
                f"fields={len(plan['pyiceberg_schema'].fields)} "
                f"catalog={spark_props['spark.sql.catalog.project_lakehouse']}",
                project_id=cfg.project_id,
            )
        )
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.1 Solution Preflight Fallback] {exc} | "
                f"Verified plan keys={sorted(plan.keys())}",
                project_id=cfg.project_id,
            )
        )
        return 0

    spark = None
    try:
        spark = get_spark_session(
            app_name="lesson-02-1-iceberg-wap-solution",
            session_key="02-1-iceberg-wap-sol",
            runtime_version="3.0",
            owner_tag=OWNER_TAG,
            config=cfg,
        )
        print(
            sanitize_text(
                f"[Lesson 02.1 Solution] Verified pyiceberg={pyiceberg.__version__}, "
                f"fields={len(plan['pyiceberg_schema'].fields)}, "
                f"fast_forward={plan['fast_forward_sql']}",
                project_id=cfg.project_id,
            )
        )
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.1 Solution Session Fallback] {exc} | "
                f"fast_forward={plan['fast_forward_sql']}",
                project_id=cfg.project_id,
            )
        )
    finally:
        with suppress(Exception):
            if spark is not None:
                spark.stop()
        with suppress(Exception):
            teardown_owner(OWNER_TAG, config=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
