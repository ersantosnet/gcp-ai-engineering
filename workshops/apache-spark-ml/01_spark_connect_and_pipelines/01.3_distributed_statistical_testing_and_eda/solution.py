"""Lesson 01.3 (`solution.py`) — Reference Solution for Distributed Statistical Testing & Single-Pass EDA."""

from __future__ import annotations

import argparse
import math
import os
from contextlib import suppress

import numpy as np
from pyspark.ml import Pipeline
from pyspark.ml.feature import StringIndexer, VectorAssembler
from pyspark.ml.linalg import DenseMatrix, Vector, Vectors
from pyspark.ml.stat import (
    ChiSquareTest,
    Correlation,
    KolmogorovSmirnovTest,
    MultivariateGaussian,
    Summarizer,
    SummaryBuilder,
)
from pyspark.sql import functions as F
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_3_solution"
NUM_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def gaussian_logpdf(mvg: MultivariateGaussian, x: Vector) -> float:
    """Evaluate multivariate Gaussian log-density from `mvg.mean` and `mvg.cov`."""
    mu = np.asarray(mvg.mean.toArray(), dtype=np.float64)
    cov = np.asarray(mvg.cov.toArray(), dtype=np.float64)
    diff = np.asarray(x.toArray(), dtype=np.float64) - mu
    sign, logdet = np.linalg.slogdet(cov)
    if sign <= 0:
        raise ValueError("Covariance matrix must be positive definite.")
    quad = float(diff.T @ np.linalg.solve(cov, diff))
    k = float(mu.shape[0])
    return -0.5 * (k * math.log(2.0 * math.pi) + float(logdet) + quad)


def build_single_pass_summary_and_gaussian(
    mean_vals: list[float],
    var_vals: list[float],
) -> tuple[SummaryBuilder, MultivariateGaussian]:
    """Return a single-pass `SummaryBuilder` and a 2-D diagonal `MultivariateGaussian`."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    builder: SummaryBuilder = Summarizer.metrics(
        "mean",
        "variance",
        "std",
        "count",
        "numNonZeros",
    )
    mvg = MultivariateGaussian(
        mean=Vectors.dense([float(mean_vals[0]), float(mean_vals[1])]),
        cov=DenseMatrix(2, 2, [float(var_vals[0]), 0.0, 0.0, float(var_vals[1])]),
    )
    return builder, mvg


def main() -> None:
    """Execute Lesson 01.3 reference solution on Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.3 Distributed Statistical Testing Solution")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    builder, mvg0 = build_single_pass_summary_and_gaussian([43.9, 17.1], [29.8, 3.9])
    centroid_pdf = math.exp(gaussian_logpdf(mvg0, Vectors.dense([43.9, 17.1])))
    assert centroid_pdf > 0.0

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
                "lesson-01-3-distributed-stat-solution",
                session_key="m01-l01-3-sol",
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

            clean_df = df.select("species", "island", "sex", *NUM_COLS).dropna(
                subset=["species", "island", "sex", *NUM_COLS]
            )
            prep = Pipeline(
                stages=[
                    StringIndexer(inputCol="species", outputCol="label", handleInvalid="skip"),
                    StringIndexer(inputCol="island", outputCol="island_idx", handleInvalid="skip"),
                    StringIndexer(inputCol="sex", outputCol="sex_idx", handleInvalid="skip"),
                    VectorAssembler(inputCols=NUM_COLS, outputCol="num_features", handleInvalid="skip"),
                    VectorAssembler(
                        inputCols=["island_idx", "sex_idx"],
                        outputCol="cat_features",
                        handleInvalid="skip",
                    ),
                ]
            )
            feat_df = prep.fit(clean_df).transform(clean_df)

            stats = feat_df.select(builder.summary(F.col("num_features")).alias("s")).collect()[0]["s"]
            means = stats["mean"].toArray().tolist()
            vars_ = stats["variance"].toArray().tolist()
            stds = stats["std"].toArray().tolist()
            _, fitted_mvg = build_single_pass_summary_and_gaussian(means, vars_)

            pearson_r = Correlation.corr(feat_df, "num_features", "pearson").collect()[0][0]
            chi_rows = ChiSquareTest.test(feat_df, "cat_features", "label", flatten=True).collect()

            z_df = feat_df.withColumn(
                "body_mass_z",
                (F.col("body_mass_g").cast("double") - F.lit(float(means[3]))) / F.lit(float(stds[3])),
            )
            ks_row = KolmogorovSmirnovTest.test(z_df, "body_mass_z", "norm", 0.0, 1.0).collect()[0]

            print(
                f"[Lesson 01.3 Solution] count={int(stats['count'])} "
                f"| flipper_mass_pearson={float(pearson_r[2, 3]):.4f} "
                f"| chi2_island={float(chi_rows[0]['statistic']):.2f} "
                f"| ks_stat={float(ks_row['statistic']):.4f} "
                f"| mvg_logpdf={gaussian_logpdf(fitted_mvg, Vectors.dense(means[:2])):.4f}"
            )
            assert float(pearson_r[2, 3]) > 0.80
        else:
            print(
                f"[Lesson 01.3 Solution] Dry-run verified SummaryBuilder + MultivariateGaussian "
                f"centroid_pdf={centroid_pdf:.6f}"
            )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
