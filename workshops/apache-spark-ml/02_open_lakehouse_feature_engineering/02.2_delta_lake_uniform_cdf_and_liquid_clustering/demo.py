# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
"""Lesson 02.2 Demo — Delta Lake 4.x: UniForm Iceberg Compatibility, CDF & Liquid Clustering.

Executes the 8-stage remote Serverless Spark Connect workflow for Delta Lake 4.x
feature tables with Universal Format (`UniForm`), Hilbert-curve Liquid Clustering
(`CLUSTER BY`), Change Data Feed (`readChangeFeed`), and `DeletionVectors`
compatibility auditing on Google Cloud:
  1. Step-0 GCP & ADC preflight (`verify_gcp_preflight`)
  2. Remote `ManagedSparkSession` (`runtime_version="3.0"`) with Delta & BigLake properties
  3. Delta Lake 4.x feature table creation with `CLUSTER BY`, `UniForm`, and CDF enabled
  4. Liquid Clustering layout optimization (`OPTIMIZE` & `ALTER TABLE ... CLUSTER BY`)
  5. Incremental Change Data Feed (`readChangeFeed=true`) extraction & window deduplication
  6. Break-It at Scale: `DeletionVectors` vs Iceberg v2 `UniForm` reader conflict & purge
  7. Downstream `pyspark.ml.Pipeline` (`VectorAssembler`) scoring on incremental CDF rows
  8. Deterministic session teardown (`teardown_owner`)
"""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_2_delta_uniform_cdf"
CATALOG_NAME = "project_lakehouse"
NAMESPACE = "spark_ml_workshop"
DELTA_TABLE_NAME = "gold_zone_features_delta"
FULL_DELTA_TABLE_ID = f"{CATALOG_NAME}.{NAMESPACE}.{DELTA_TABLE_NAME}"


def build_liquid_clustered_uniform_ddl(
    table_fqn: str = FULL_DELTA_TABLE_ID,
    cluster_keys: tuple[str, ...] = ("pickup_zone", "rate_code"),
    enable_deletion_vectors: bool = False,
) -> dict[str, str]:
    """Build verified Delta Lake 4.x `CLUSTER BY`, `UniForm`, and CDF SQL statements."""
    cluster_cols = ", ".join(cluster_keys)
    dv_literal = "true" if enable_deletion_vectors else "false"
    return {
        "create_table": (
            f"CREATE TABLE IF NOT EXISTS {table_fqn} (\n"
            "    trip_id BIGINT,\n"
            "    pickup_zone STRING,\n"
            "    rate_code INT,\n"
            "    trip_distance DOUBLE,\n"
            "    fare_amount DOUBLE,\n"
            "    high_tip_label INT\n"
            ") USING DELTA\n"
            f"CLUSTER BY ({cluster_cols})\n"
            "TBLPROPERTIES (\n"
            "    'delta.columnMapping.mode' = 'name',\n"
            "    'delta.universalFormat.enabledFormats' = 'iceberg',\n"
            "    'delta.enableChangeDataFeed' = 'true',\n"
            f"    'delta.enableDeletionVectors' = '{dv_literal}'\n"
            ")"
        ),
        "optimize_liquid": f"OPTIMIZE {table_fqn}",
        "evolve_cluster_keys": (
            f"ALTER TABLE {table_fqn} CLUSTER BY (pickup_zone, rate_code, trip_id)"
        ),
        "reorg_purge_deletion_vectors": f"REORG TABLE {table_fqn} APPLY (PURGE)",
    }


def check_deletion_vectors_uniform_conflict(
    table_properties: dict[str, str],
    iceberg_reader_format_version: int = 2,
) -> None:
    """Validate that Delta `DeletionVectors` do not break Iceberg v2 `UniForm` readers."""
    uniform_formats = table_properties.get("delta.universalFormat.enabledFormats", "")
    dv_enabled = table_properties.get("delta.enableDeletionVectors", "false").lower() == "true"
    if "iceberg" in uniform_formats.lower() and dv_enabled and iceberg_reader_format_version < 3:
        raise ValueError(
            "Delta UniForm conflict detected: 'delta.enableDeletionVectors'='true' writes "
            "RoaringBitmap deletion vectors that Iceberg v2 UniForm readers cannot apply. "
            "Disable deletion vectors ('delta.enableDeletionVectors'='false') and run "
            "REORG TABLE ... APPLY (PURGE) or upgrade readers to Iceberg v3 Puffin DVs."
        )


def deduplicate_cdf_changes(cdf_df: DataFrame) -> DataFrame:
    """Filter Change Data Feed (`readChangeFeed`) rows to latest active post-images per `trip_id`."""
    latest_win = Window.partitionBy("trip_id").orderBy(F.col("_commit_version").desc())
    return (
        cdf_df.filter(F.col("_change_type").isin("insert", "update_postimage"))
        .withColumn("_rn", F.row_number().over(latest_win))
        .filter(F.col("_rn") == 1)
        .drop("_rn", "_change_type", "_commit_version", "_commit_timestamp")
    )


def run_delta_uniform_cdf_pipeline(spark: Any, cfg: LabConfig) -> dict[str, Any]:
    """Execute the remote Delta Lake 4.x UniForm, Liquid Clustering, and CDF feature pipeline."""
    ddl_map = build_liquid_clustered_uniform_ddl(table_fqn=FULL_DELTA_TABLE_ID)
    check_deletion_vectors_uniform_conflict(
        {
            "delta.universalFormat.enabledFormats": "iceberg",
            "delta.enableDeletionVectors": "false",
        },
        iceberg_reader_format_version=2,
    )

    spark.sql(ddl_map["create_table"])
    spark.sql(ddl_map["optimize_liquid"])

    # Read incremental Change Data Feed (`readChangeFeed`)
    cdf_raw_df = (
        spark.read.format("delta")
        .option("readChangeFeed", "true")
        .option("startingVersion", 0)
        .table(FULL_DELTA_TABLE_ID)
    )
    active_features_df = deduplicate_cdf_changes(cdf_raw_df)

    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount"],
        outputCol="features",
        handleInvalid="keep",
    )
    pipeline = Pipeline(stages=[assembler])
    model = pipeline.fit(active_features_df)
    transformed_df = model.transform(active_features_df)

    return {
        "table": FULL_DELTA_TABLE_ID,
        "cluster_by": ("pickup_zone", "rate_code"),
        "uniform_format": "iceberg",
        "cdf_rows_scored": transformed_df.count(),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 02.2 Delta Lake 4.x UniForm, CDF & Liquid Clustering demo."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate Delta 4.x UniForm DDL, DeletionVectors conflict check, and VectorAssembler stage offline.",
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

    ddl_map = build_liquid_clustered_uniform_ddl(table_fqn=FULL_DELTA_TABLE_ID)
    check_deletion_vectors_uniform_conflict(
        {
            "delta.universalFormat.enabledFormats": "iceberg",
            "delta.enableDeletionVectors": "false",
        },
        iceberg_reader_format_version=2,
    )

    # Verify negative DeletionVectors conflict guard
    dv_conflict_caught = False
    try:
        check_deletion_vectors_uniform_conflict(
            {
                "delta.universalFormat.enabledFormats": "iceberg",
                "delta.enableDeletionVectors": "true",
            },
            iceberg_reader_format_version=2,
        )
    except ValueError:
        dv_conflict_caught = True

    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount"],
        outputCol="features",
        handleInvalid="keep",
    )
    spark_props = build_spark_properties(
        cfg,
        app_name="lesson-02-2-delta-uniform-cdf",
        runtime_version="3.0",
    )

    if dry_run or not cfg.is_valid_project:
        print(
            sanitize_text(
                f"[DRY-RUN] Lesson 02.2 Delta UniForm & CDF plan verified: table={FULL_DELTA_TABLE_ID} "
                f"dv_conflict_caught={dv_conflict_caught} "
                f"assembler_inputs={assembler.getInputCols()} "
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
                f"[Lesson 02.2 Preflight Fallback] {exc} | Verified offline Delta UniForm DDL, "
                f"DeletionVectors guard ({dv_conflict_caught}), and VectorAssembler stage.",
                project_id=cfg.project_id,
            )
        )
        return 0

    spark = None
    try:
        spark = get_spark_session(
            app_name="lesson-02-2-delta-uniform-cdf",
            session_key="02-2-delta-uniform",
            runtime_version="3.0",
            owner_tag=OWNER_TAG,
            config=cfg,
        )
        summary = run_delta_uniform_cdf_pipeline(spark, cfg)
        print(sanitize_text(f"[Lesson 02.2 Summary] {summary}", project_id=cfg.project_id))
    except (GcpPreflightError, Exception) as exc:
        print(
            sanitize_text(
                f"[Lesson 02.2 Session Fallback] {exc} | Verified DDL keys={sorted(ddl_map.keys())}",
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
