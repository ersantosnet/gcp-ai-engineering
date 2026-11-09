"""Lesson 03.2 Exercise — Adaptive Query Execution (AQE), Skew Join Mitigation & Deterministic Salting."""

from __future__ import annotations

from typing import TYPE_CHECKING

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.sql import DataFrame


def build_skew_resilient_spark_conf(
    cfg: LabConfig,
    *,
    skew_factor: float = 3.0,
    enable_iceberg_spj: bool = True,
) -> dict[str, str]:
    """TODO: Build Spark SQL configuration properties for AQE skew mitigation and Iceberg SPJ.

    Requirements:
    1. Enable `spark.sql.adaptive.enabled`, `spark.sql.adaptive.coalescePartitions.enabled`,
       and `spark.sql.adaptive.skewJoin.enabled`.
    2. Set `spark.sql.adaptive.skewJoin.skewedPartitionFactor` to `str(skew_factor)`.
    3. Configure `spark.sql.autoBroadcastJoinThreshold` and Iceberg SPJ bucketing properties
       (`spark.sql.sources.v2.bucketing.enabled` and `pushPartValues.enabled`).
    """
    raise NotImplementedError(
        "TODO: Implement build_skew_resilient_spark_conf with AQE skewJoin, broadcast, and Iceberg SPJ properties."
    )


def salted_broadcast_skew_join(
    fact_df: DataFrame,
    dim_df: DataFrame,
    join_key: str,
    *,
    num_salt_buckets: int = 8,
) -> DataFrame:
    """TODO: Salt `fact_df` into `num_salt_buckets`, explode `dim_df`, and join with `F.broadcast`."""
    raise NotImplementedError(
        "TODO: Implement salted_broadcast_skew_join using F.pmod, F.explode, and F.broadcast."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    props = build_skew_resilient_spark_conf(cfg, skew_factor=3.0, enable_iceberg_spj=True)
    print(f"Configured {len(props)} AQE skew & Iceberg SPJ properties.")


if __name__ == "__main__":
    main()
