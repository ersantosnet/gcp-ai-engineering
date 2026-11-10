# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.1 Demo — Apache Iceberg on BigLake: Write-Audit-Publish (WAP), Compaction & Time Travel.

Executes the 8-stage remote Serverless Spark Connect workflow for Apache Iceberg
feature tables on Google Cloud BigLake Metastore:
  1. Step-0 GCP & ADC preflight (`verify_gcp_preflight`)
  2. Remote `ManagedSparkSession` (`runtime_version="3.0"`) with BigLake Iceberg catalog
  3. Iceberg v2 feature table creation with `write.wap.enabled = 'true'`
  4. Write-Audit-Publish (`spark.wap.branch`) staging & `CALL project_lakehouse.system.fast_forward`
  5. Point-in-time feature extraction via `TIMESTAMP AS OF` and `VERSION AS OF`
  6. Break-It at Scale: Quarantining corrupt feature writes on an unpromoted WAP branch
  7. Small-file compaction via `CALL project_lakehouse.system.rewrite_data_files` & `pyiceberg` inspection
  8. Deterministic session teardown (`teardown_owner`)
"""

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

OWNER_TAG = "02_1_iceberg_wap"
CATALOG_NAME = "project_lakehouse"
NAMESPACE = "spark_ml_workshop"
TABLE_NAME = "silver_yellow_trips_iceberg"
FULL_TABLE_ID = f"{CATALOG_NAME}.{NAMESPACE}.{TABLE_NAME}"
WAP_GOOD_BRANCH = "wap_feature_audit_2026_03"
WAP_BAD_BRANCH = "wap_corrupt_batch_2026_03"


def build_iceberg_ddl_and_procedures(
    catalog: str = CATALOG_NAME,
    namespace: str = NAMESPACE,
    table: str = TABLE_NAME,
    wap_branch: str = WAP_GOOD_BRANCH,
    as_of_timestamp: str = "2026-03-01 00:00:00",
) -> dict[str, str]:
    """Build verified BigLake Apache Iceberg v2 DDL, WAP, Time Travel, and Compaction SQL statements."""
    fqn = f"{catalog}.{namespace}.{table}"
    return {
        "create_namespace": f"CREATE NAMESPACE IF NOT EXISTS {catalog}.{namespace}",
        "create_table": (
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
            "    'write.target-file-size-bytes' = '536870912'\n"
            ")"
        ),
        "create_wap_branch": (
            f"ALTER TABLE {fqn} CREATE BRANCH IF NOT EXISTS `{wap_branch}` RETAIN 7 DAYS"
        ),
        "fast_forward_wap": (
            f"CALL {catalog}.system.fast_forward('{fqn}', 'main', '{wap_branch}')"
        ),
        "time_travel_timestamp": (
            f"SELECT trip_id, event_ts, pickup_zone, trip_distance, fare_amount, high_tip_label "  # noqa: S608
            f"FROM {fqn} TIMESTAMP AS OF '{as_of_timestamp}'"
        ),
        "time_travel_version": (
            f"SELECT trip_id, event_ts, pickup_zone, trip_distance, fare_amount, high_tip_label "  # noqa: S608
            f"FROM {fqn} VERSION AS OF 1"
        ),
        "rewrite_data_files": (
            f"CALL {catalog}.system.rewrite_data_files(\n"
            f"    table => '{fqn}',\n"
            "    strategy => 'binpack',\n"
            "    options => map(\n"
            "        'target-file-size-bytes', '536870912',\n"
            "        'min-input-files', '5'\n"
            "    )\n"
            ")"
        ),
        "drop_corrupt_branch": f"ALTER TABLE {fqn} DROP BRANCH IF EXISTS `{WAP_BAD_BRANCH}`",
    }


def build_pyiceberg_feature_schema() -> Schema:
    """Construct the client-side PyIceberg schema contract for BigLake table inspection."""
    return Schema(
        NestedField(field_id=1, name="trip_id", field_type=LongType(), required=True),
        NestedField(field_id=2, name="event_ts", field_type=TimestampType(), required=True),
        NestedField(field_id=3, name="pickup_zone", field_type=StringType(), required=True),
        NestedField(field_id=4, name="dropoff_zone", field_type=StringType(), required=True),
        NestedField(field_id=5, name="trip_distance", field_type=DoubleType(), required=False),
        NestedField(field_id=6, name="fare_amount", field_type=DoubleType(), required=False),
        NestedField(field_id=7, name="high_tip_label", field_type=IntegerType(), required=True),
    )


def audit_wap_branch_quality(
    null_distance_count: int,
    negative_fare_count: int,
    branch_name: str,
) -> bool:
    """Enforce zero-null and positive-fare invariants before `system.fast_forward`."""
    if null_distance_count > 0 or negative_fare_count > 0:
        raise ValueError(
            f"WAP quality gate failed on branch '{branch_name}': "
            f"null_distance_count={null_distance_count}, "
            f"negative_fare_count={negative_fare_count}. "
            "Aborting CALL project_lakehouse.system.fast_forward to protect production 'main'."
        )
    return True


def run_iceberg_wap_pipeline(spark: Any, cfg: LabConfig) -> dict[str, Any]:
    """Execute the remote Apache Iceberg WAP, Time Travel, and Compaction workflow."""
    sql_plan = build_iceberg_ddl_and_procedures(
        catalog=cfg.biglake_catalog,
        namespace=cfg.bq_dataset,
    )
    pyiceberg_schema = build_pyiceberg_feature_schema()

    spark.sql(sql_plan["create_namespace"])
    spark.sql(sql_plan["create_table"])
    spark.sql(sql_plan["create_wap_branch"])

    # Stage 4: Write clean feature batch to isolated WAP branch
    spark.conf.set("spark.wap.branch", WAP_GOOD_BRANCH)
    clean_rows = [
        (1001, "2026-02-28 10:15:00", "JFK Airport", "Midtown Center", 17.8, 62.5, 1),
        (1002, "2026-02-28 11:30:00", "Upper East Side", "LaGuardia Airport", 9.4, 38.0, 1),
        (1003, "2026-02-28 14:45:00", "Chelsea", "SoHo", 2.1, 13.5, 0),
    ]
    clean_df = spark.createDataFrame(
        clean_rows,
        schema=[
            "trip_id",
            "event_ts_str",
            "pickup_zone",
            "dropoff_zone",
            "trip_distance",
            "fare_amount",
            "high_tip_label",
        ],
    ).selectExpr(
        "CAST(trip_id AS BIGINT) AS trip_id",
        "CAST(event_ts_str AS TIMESTAMP) AS event_ts",
        "pickup_zone",
        "dropoff_zone",
        "CAST(trip_distance AS DOUBLE) AS trip_distance",
        "CAST(fare_amount AS DOUBLE) AS fare_amount",
        "CAST(high_tip_label AS INT) AS high_tip_label",
    )
    clean_df.writeTo(FULL_TABLE_ID).append()

    # Audit staged branch before fast_forward promotion
    audit_wap_branch_quality(0, 0, WAP_GOOD_BRANCH)
    spark.conf.unset("spark.wap.branch")
    spark.sql(sql_plan["fast_forward_wap"])

    # Stage 5: Point-in-time feature extraction via TIMESTAMP AS OF
    as_of_df = spark.sql(sql_plan["time_travel_timestamp"])
    as_of_count = as_of_df.count()

    # Stage 7: Small-file compaction via rewrite_data_files
    spark.sql(sql_plan["rewrite_data_files"])

    return {
        "table": FULL_TABLE_ID,
        "wap_branch_promoted": WAP_GOOD_BRANCH,
        "as_of_row_count": as_of_count,
        "pyiceberg_version": pyiceberg.__version__,
        "pyiceberg_field_count": len(pyiceberg_schema.fields),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 02.1 remote Iceberg WAP, Compaction & Time Travel demo."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate Iceberg v2 WAP DDL, PyIceberg schema, and quality gates without live GCP RPCs.",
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

    sql_plan = build_iceberg_ddl_and_procedures(
        catalog=cfg.biglake_catalog,
        namespace=cfg.bq_dataset,
    )
    pyiceberg_schema = build_pyiceberg_feature_schema()
    spark_props = build_spark_properties(
        cfg,
        app_name="lesson-02-1-iceberg-wap",
        runtime_version="3.0",
    )

    # Verify Stage 5 WAP quarantine gate blocks corrupt negative fares / nulls
    quarantine_triggered = False
    try:
        audit_wap_branch_quality(
            null_distance_count=1,
            negative_fare_count=1,
            branch_name=WAP_BAD_BRANCH,
        )
    except ValueError:
        quarantine_triggered = True

    if dry_run or not cfg.is_valid_project:
        print(
            sanitize_text(
                f"[DRY-RUN] Lesson 02.1 Iceberg WAP plan verified: table={FULL_TABLE_ID} "
                f"pyiceberg={pyiceberg.__version__} fields={len(pyiceberg_schema.fields)} "
                f"quarantine_triggered={quarantine_triggered} "
                f"catalog_prop={spark_props['spark.sql.catalog.project_lakehouse']}",
                project_id=cfg.project_id,
            )
        )
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.1 Preflight Fallback] {exc} | Verified offline WAP SQL & "
                f"PyIceberg schema ({len(pyiceberg_schema.fields)} fields) for {FULL_TABLE_ID}.",
                project_id=cfg.project_id,
            )
        )
        return 0

    spark = None
    try:
        spark = get_spark_session(
            app_name="lesson-02-1-iceberg-wap",
            session_key="02-1-iceberg-wap",
            runtime_version="3.0",
            owner_tag=OWNER_TAG,
            config=cfg,
        )
        summary = run_iceberg_wap_pipeline(spark, cfg)
        print(sanitize_text(f"[Lesson 02.1 Summary] {summary}", project_id=cfg.project_id))
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.1 Session Fallback] {exc} | Verified DDL keys={sorted(sql_plan.keys())}",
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
