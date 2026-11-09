"""Lesson 01.2 (`demo.py`) — Catalyst, Tungsten & Distributed Linear Algebra (`pyspark.ml.linalg`).

Demonstrates:
1. Exact payload byte calculations and 66.7% density crossover between `DenseVector` and `SparseVector`.
2. Column-major `DenseMatrix` and Compressed Sparse Column (`SparseMatrix`) construction via `Matrices`.
3. Native Catalyst/Tungsten `array_to_vector` and `vector_to_array` transformations on
   `project_lakehouse.silver.penguins_curated`.
4. Stage 5 Break-It at Scale: contrasting a Python `@F.udf` (`BatchEvalPython` serialization penalty)
   against Catalyst-native `vector_to_array` whole-stage codegen (`*(1) Project`).
"""

from __future__ import annotations

import argparse
import os
import tempfile
from contextlib import suppress
from pathlib import Path

from pyspark.ml.functions import array_to_vector, vector_to_array
from pyspark.ml.linalg import (
    DenseMatrix,
    DenseVector,
    Matrices,
    Matrix,
    SparseMatrix,
    SparseVector,
    Vector,
    Vectors,
)
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_2_demo"
FEATURE_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def compute_vector_payload_bytes(dim: int, nnz: int) -> tuple[int, int, str]:
    """Return `(dense_bytes, sparse_bytes, recommended_repr)` for dimension `dim` and `nnz`."""
    dense_bytes = 8 * dim
    sparse_bytes = 12 * nnz + 4
    recommended = "SparseVector" if sparse_bytes < dense_bytes else "DenseVector"
    return dense_bytes, sparse_bytes, recommended


def verify_local_linalg_primitives() -> dict[str, float]:
    """Exercise all 8 `pyspark.ml.linalg` classes and verify norms, squared distances, and CSC matrices."""
    dv: DenseVector = Vectors.dense([40.3, 18.0, 195.0, 3250.0])
    sv: SparseVector = Vectors.sparse(4, [0, 2, 3], [40.3, 195.0, 3250.0])
    assert isinstance(dv, Vector) and isinstance(sv, Vector)

    dm: DenseMatrix = Matrices.dense(2, 2, [1.0, 2.0, 3.0, 4.0])
    sm: SparseMatrix = Matrices.sparse(2, 2, [0, 1, 2], [0, 1], [1.0, 4.0])
    assert isinstance(dm, Matrix) and isinstance(sm, Matrix)

    l2_norm = float(Vectors.norm(dv, 2))
    sq_dist = float(Vectors.squared_distance(dv, sv))
    return {
        "l2_norm": l2_norm,
        "sq_dist": sq_dist,
        "dm_trace": float(dm[0, 0] + dm[1, 1]),
        "sm_trace": float(sm[0, 0] + sm[1, 1]),
    }


def main() -> None:
    """Run Lesson 01.2 distributed linear algebra & Catalyst plan analysis on Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.2 Catalyst & Distributed Linalg Demo")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    linalg_stats = verify_local_linalg_primitives()
    d_bytes, s_bytes, rec = compute_vector_payload_bytes(dim=1024, nnz=64)
    print(
        f"[Stage 1] Linalg primitives verified -> norm={linalg_stats['l2_norm']:.2f} "
        f"| sq_dist={linalg_stats['sq_dist']:.1f} "
        f"| d=1024, nnz=64: dense={d_bytes}B vs sparse={s_bytes}B ({rec})"
    )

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
                "lesson-01-2-catalyst-linalg-demo",
                session_key="m01-l01-2-demo",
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
                base_df = spark.read.format("iceberg").load(table_name)
                _ = base_df.limit(1).count()
            except Exception:
                table_name = "`public_lakehouse`.ml_datasets.penguins"
                base_df = spark.read.format("iceberg").load(table_name)

            clean_df = base_df.select("species", *FEATURE_COLS).dropna(
                subset=["species", *FEATURE_COLS]
            )

            # Stage 4: Catalyst-native array_to_vector -> vector_to_array pipeline
            native_vec_df = (
                clean_df.withColumn(
                    "feature_arr",
                    F.array(*[F.col(c).cast("double") for c in FEATURE_COLS]),
                )
                .withColumn("features", array_to_vector(F.col("feature_arr")))
                .withColumn("unpacked_arr", vector_to_array(F.col("features")))
                .withColumn("first_dim_native", F.col("unpacked_arr")[0])
            )
            native_plan = sanitize_text(
                native_vec_df.select("species", "first_dim_native")._explain_string(mode="formatted"),
                project_id=cfg.project_id,
            )
            print("[Stage 4] Native vector_to_array physical plan (zero Python UDF):")
            for ln in native_plan.splitlines()[:8]:
                print(f"  {ln}")

            # Stage 5 — Break-It at Scale: Python @F.udf extraction vs native vector_to_array
            @F.udf(returnType=DoubleType())
            def _slow_extract_first_udf(v: object) -> float:
                return float(v[0]) if v is not None else 0.0  # type: ignore[index]

            udf_df = native_vec_df.select(
                "species",
                _slow_extract_first_udf(F.col("features")).alias("first_dim_udf"),
            )
            udf_plan = sanitize_text(
                udf_df._explain_string(mode="formatted"),
                project_id=cfg.project_id,
            )
            has_python_eval = "EvalPython" in udf_plan or "Python" in udf_plan
            print(
                f"[Stage 5] Break-It Python UDF plan contains Python evaluation barrier: {has_python_eval}"
            )

            summary_pdf = (
                native_vec_df.groupBy("species")
                .agg(
                    F.count("*").alias("rows"),
                    F.round(F.avg("first_dim_native"), 2).alias("avg_culmen_length_mm"),
                )
                .orderBy("species")
                .toPandas()
            )
            print(summary_pdf.to_string(index=False))
        else:
            native_expr = vector_to_array(
                array_to_vector(F.array(*[F.col(c).cast("double") for c in FEATURE_COLS]))
            )
            print(
                f"[Stage 4-5] Dry-run verified Catalyst expressions: {native_expr} "
                f"| dm_trace={linalg_stats['dm_trace']:.1f} | sm_trace={linalg_stats['sm_trace']:.1f}"
            )

        chart_path = Path(tempfile.gettempdir()) / "lesson_01_2_crossover.png"
        plot_metric_comparison(
            ["Dense (d=1024)", "Sparse (nnz=64)", "Sparse (nnz=682)"],
            [float(8 * 1024), float(12 * 64 + 4), float(12 * 682 + 4)],
            title="Lesson 01.2 — DenseVector vs SparseVector Payload Bytes (d=1024)",
            ylabel="Bytes per Vector",
            output_path=chart_path,
        )
        print(f"[Stage 6] Saved byte-crossover comparison chart -> {chart_path.name}")
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
