"""Lesson 01.2 (`solution.py`) — Reference Solution for Sparse/Dense Crossover & Catalyst Vector Projections."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress

from pyspark.ml.functions import array_to_vector, vector_to_array
from pyspark.ml.linalg import Matrices, SparseVector, Vectors
from pyspark.sql import functions as F
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_2_solution"
FEATURE_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def compute_sparse_crossover_and_vectors(
    dim: int,
    non_zero_indices: list[int],
    non_zero_values: list[float],
) -> tuple[int, int, SparseVector]:
    """Compute `(dense_bytes, sparse_bytes, sparse_vec)` for dimension `dim`."""
    dense_bytes = 8 * dim
    sparse_bytes = 12 * len(non_zero_indices) + 4
    sparse_vec: SparseVector = Vectors.sparse(dim, non_zero_indices, non_zero_values)
    return dense_bytes, sparse_bytes, sparse_vec


def main() -> None:
    """Verify sparse crossover math and Catalyst `array_to_vector` / `vector_to_array` on Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.2 Catalyst & Distributed Linalg Solution")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    dense_b, sparse_b, sv = compute_sparse_crossover_and_vectors(1024, [0, 17, 512], [1.5, -2.0, 4.25])
    assert dense_b == 8192 and sparse_b == 40 and sv.numNonzeros() == 3

    csc_mat = Matrices.sparse(3, 3, [0, 1, 2, 3], [0, 1, 2], [2.0, 3.0, 4.0])
    assert len(csc_mat.values) == 3 and len(csc_mat.rowIndices) == 3

    try:
        cfg = verify_gcp_preflight()
    except (RuntimeError, Exception):
        cfg = LabConfig.from_env()
        if not cfg.project_id:
            cfg = LabConfig(project_id="my-project-id")
        dry_run = True

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-01-2-catalyst-linalg-solution",
                session_key="m01-l01-2-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    try:
        if spark is not None and not dry_run:
            table_name = f"`{cfg.biglake_catalog}`.silver.penguins_curated"
            try:
                df = spark.read.format("iceberg").load(table_name)
                _ = df.limit(1).count()
            except Exception:
                table_name = "`public_lakehouse`.ml_datasets.penguins"
                df = spark.read.format("iceberg").load(table_name)

            projected_df = (
                df.select("species", *FEATURE_COLS)
                .dropna(subset=["species", *FEATURE_COLS])
                .withColumn("raw_arr", F.array(*[F.col(c).cast("double") for c in FEATURE_COLS]))
                .withColumn("features", array_to_vector(F.col("raw_arr")))
                .withColumn("vec_arr", vector_to_array(F.col("features")))
                .withColumn("culmen_ratio", F.col("vec_arr")[0] / F.col("vec_arr")[1])
            )

            plan_str = projected_df._explain_string(mode="formatted")
            assert "EvalPython" not in plan_str, "Native vector_to_array must not trigger EvalPython!"

            agg_pdf = (
                projected_df.groupBy("species")
                .agg(
                    F.count("*").alias("n"),
                    F.round(F.avg("culmen_ratio"), 3).alias("avg_culmen_ratio"),
                )
                .orderBy("species")
                .toPandas()
            )
            print(
                f"[Lesson 01.2 Solution] dense_bytes={dense_b} | sparse_bytes={sparse_b} "
                f"| zero_EvalPython_verified=True"
            )
            print(agg_pdf.to_string(index=False))
        else:
            vec_arr_col = vector_to_array(
                array_to_vector(F.array(*[F.col(c).cast("double") for c in FEATURE_COLS]))
            )
            print(
                f"[Lesson 01.2 Solution] Dry-run verified dense_bytes={dense_b} | sparse_bytes={sparse_b} "
                f"| csc_nnz={len(csc_mat.values)} | expr={vec_arr_col}"
            )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
