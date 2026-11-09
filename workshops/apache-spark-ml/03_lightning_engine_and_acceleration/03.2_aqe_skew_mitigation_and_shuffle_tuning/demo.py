"""Lesson 03.2 Demo — Adaptive Query Execution (AQE), Skew Join Mitigation, Iceberg SPJ & Key Salting."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.sql import DataFrame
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

OWNER_TAG = "03_2_aqe_skew_salting"


def build_aqe_and_spj_properties(
    cfg: LabConfig,
    *,
    advisory_partition_bytes: str = "67108864b",
    skew_partition_factor: str = "3.0",
    skew_partition_threshold_bytes: str = "16777216b",
    broadcast_threshold_bytes: str = "33554432b",
) -> dict[str, str]:
    """Build Managed Spark properties enabling AQE skew join splitting and Iceberg SPJ."""
    extra_conf = {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.advisoryPartitionSizeInBytes": advisory_partition_bytes,
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": skew_partition_factor,
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": skew_partition_threshold_bytes,
        "spark.sql.autoBroadcastJoinThreshold": broadcast_threshold_bytes,
        "spark.sql.sources.v2.bucketing.enabled": "true",
        "spark.sql.sources.v2.bucketing.pushPartValues.enabled": "true",
        "spark.sql.requireAllClusterKeysForCoPartition": "false",
    }
    return build_spark_properties(
        cfg,
        app_name="m03-02-aqe-skew-salting",
        runtime_version="3.0",
        extra_conf=extra_conf,
    )


def apply_deterministic_key_salting(
    fact_df: DataFrame,
    dim_df: DataFrame,
    join_key: str,
    *,
    num_salt_buckets: int = 8,
) -> DataFrame:
    """Execute a deterministic N-bucket salted join and F.broadcast lookup over skewed keys."""
    if num_salt_buckets < 2:
        raise ValueError(f"num_salt_buckets must be >= 2 (got {num_salt_buckets})")

    salted_fact = fact_df.withColumn(
        "salt_bucket",
        F.pmod(F.hash(F.monotonically_increasing_id()), F.lit(num_salt_buckets)),
    )
    exploded_dim = dim_df.withColumn(
        "salt_bucket",
        F.explode(F.sequence(F.lit(0), F.lit(num_salt_buckets - 1))),
    )
    return salted_fact.join(
        F.broadcast(exploded_dim),
        on=[join_key, "salt_bucket"],
        how="inner",
    )


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 03.2 AQE skew mitigation, Iceberg SPJ & deterministic salting."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    props = build_aqe_and_spj_properties(cfg)
    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "adaptive_enabled": props["spark.sql.adaptive.enabled"],
        "coalesce_enabled": props["spark.sql.adaptive.coalescePartitions.enabled"],
        "skew_join_enabled": props["spark.sql.adaptive.skewJoin.enabled"],
        "skew_factor": props["spark.sql.adaptive.skewJoin.skewedPartitionFactor"],
        "spj_bucketing_enabled": props["spark.sql.sources.v2.bucketing.enabled"],
        "broadcast_threshold": props["spark.sql.autoBroadcastJoinThreshold"],
        "salt_buckets": 8,
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.2 Dry-Run] project={summary['project']} "
            f"| adaptive={summary['adaptive_enabled']} | skewJoin={summary['skew_join_enabled']}"
        )
        print(
            f"  Iceberg SPJ bucketing={summary['spj_bucketing_enabled']} "
            f"| broadcastThreshold={summary['broadcast_threshold']} "
            f"| salt_buckets={summary['salt_buckets']}"
        )
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.2 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return summary

    spark = get_spark_session(
        "m03-02-aqe-skew-salting",
        session_key="m03-02-aqe",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        extra_conf={
            "spark.sql.adaptive.skewJoin.skewedPartitionFactor": "3.0",
            "spark.sql.sources.v2.bucketing.enabled": "true",
            "spark.sql.sources.v2.bucketing.pushPartValues.enabled": "true",
        },
        config=verified_cfg,
    )
    try:
        taxi_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.nyc_taxi_sample")
            .filter(F.col("PULocationID").isNotNull())
        )
        zone_dim_df = (
            taxi_df.select("PULocationID")
            .distinct()
            .withColumn(
                "zone_tier",
                F.when(F.col("PULocationID") == F.lit(237), F.lit("Tier-1-Manhattan-Core")).otherwise(
                    F.lit("Tier-2-Regional")
                ),
            )
        )
        joined_df = apply_deterministic_key_salting(
            taxi_df,
            zone_dim_df,
            "PULocationID",
            num_salt_buckets=8,
        )
        stage1_df = joined_df.groupBy("PULocationID", "zone_tier", "salt_bucket").agg(
            F.count("*").alias("partial_trips"),
            F.sum("total_amount").alias("partial_revenue"),
        )
        stage2_df = stage1_df.groupBy("PULocationID", "zone_tier").agg(
            F.sum("partial_trips").alias("total_trips"),
            F.round(F.sum("partial_revenue"), 2).alias("total_revenue"),
        )
        summary["distinct_zones_joined"] = int(stage2_df.count())
        print(f"[Lesson 03.2 Live] distinct_zones_joined={summary['distinct_zones_joined']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate AQE & salting config offline")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
