"""Lesson 03.2 Solution — Adaptive Query Execution (AQE), Skew Join Mitigation & Deterministic Salting."""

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

OWNER_TAG = "03_2_solution"


def build_skew_resilient_spark_conf(
    cfg: LabConfig,
    *,
    skew_factor: float = 3.0,
    enable_iceberg_spj: bool = True,
) -> dict[str, str]:
    """Build Spark SQL configuration properties for AQE skew mitigation and Iceberg SPJ."""
    extra_conf: dict[str, str] = {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": str(skew_factor),
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "16777216b",
        "spark.sql.autoBroadcastJoinThreshold": "33554432b",
    }
    if enable_iceberg_spj:
        extra_conf["spark.sql.sources.v2.bucketing.enabled"] = "true"
        extra_conf["spark.sql.sources.v2.bucketing.pushPartValues.enabled"] = "true"
    return build_spark_properties(
        cfg,
        app_name="m03-02-solution",
        runtime_version="3.0",
        extra_conf=extra_conf,
    )


def salted_broadcast_skew_join(
    fact_df: DataFrame,
    dim_df: DataFrame,
    join_key: str,
    *,
    num_salt_buckets: int = 8,
) -> DataFrame:
    """Salt `fact_df` into `num_salt_buckets`, explode `dim_df`, and join with `F.broadcast`."""
    salted_fact = fact_df.withColumn(
        "salt_bucket",
        F.pmod(F.hash(F.monotonically_increasing_id()), F.lit(num_salt_buckets)),
    )
    salted_dim = dim_df.withColumn(
        "salt_bucket",
        F.explode(F.sequence(F.lit(0), F.lit(num_salt_buckets - 1))),
    )
    return salted_fact.join(
        F.broadcast(salted_dim),
        on=[join_key, "salt_bucket"],
        how="inner",
    )


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 03.2 AQE skew & salting solution."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    props = build_skew_resilient_spark_conf(cfg, skew_factor=3.0, enable_iceberg_spj=True)
    result: dict[str, Any] = {
        "adaptive": props["spark.sql.adaptive.enabled"],
        "skew_join": props["spark.sql.adaptive.skewJoin.enabled"],
        "skew_factor": props["spark.sql.adaptive.skewJoin.skewedPartitionFactor"],
        "broadcast_threshold": props["spark.sql.autoBroadcastJoinThreshold"],
        "iceberg_spj": props["spark.sql.sources.v2.bucketing.enabled"],
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 03.2 Solution Dry-Run] adaptive={result['adaptive']} "
            f"| skewJoin={result['skew_join']} | factor={result['skew_factor']} "
            f"| broadcast={result['broadcast_threshold']}"
        )
        return result

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 03.2 Solution Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return result

    spark = get_spark_session(
        "m03-02-solution",
        session_key="m03-02-sol",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        fact_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.nyc_taxi_sample")
            .filter(F.col("PULocationID").isNotNull())
        )
        dim_df = fact_df.select("PULocationID").distinct().withColumn("is_core_zone", F.col("PULocationID") == F.lit(237))
        joined = salted_broadcast_skew_join(fact_df, dim_df, "PULocationID", num_salt_buckets=8)
        result["salted_rows"] = int(joined.count())
        print(f"[Lesson 03.2 Solution Live] salted_rows={result['salted_rows']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline validation")
    args = parser.parse_args()
    run_solution(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
