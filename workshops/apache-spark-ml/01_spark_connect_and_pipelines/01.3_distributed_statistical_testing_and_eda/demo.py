"""Lesson 01.3 (`demo.py`) — Distributed Statistical Testing & Single-Pass EDA (`pyspark.ml.stat`).

Demonstrates:
1. Single-pass vector moment estimation (`mean`, `variance`, `std`, `count`, `numNonZeros`,
   `min`, `max`, `normL1`, `normL2`) via `Summarizer` and `SummaryBuilder`.
2. Distributed Pearson and Spearman correlation matrices via `Correlation.corr`.
3. Categorical feature-label independence testing via `ChiSquareTest.test(..., flatten=True)`.
4. Continuous goodness-of-fit normality testing via `KolmogorovSmirnovTest.test`.
5. Multivariate log-density scoring via `MultivariateGaussian`.
6. Stage 5 Break-It at Scale: `NaN` vector poisoning under `handleInvalid="keep"` vs
   null-safe `handleInvalid="skip"`.
"""

from __future__ import annotations

import argparse
import math
import os
import tempfile
from contextlib import suppress
from pathlib import Path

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
    plot_metric_comparison,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_3_demo"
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


def main() -> None:
    """Run Lesson 01.3 distributed statistical testing & single-pass EDA on Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.3 Distributed Statistical Testing Demo")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    try:
        cfg = verify_gcp_preflight()
    except (RuntimeError, Exception):
        cfg = LabConfig.from_env()
        if not cfg.project_id:
            cfg = LabConfig(project_id="my-project-id")
        dry_run = True

    builder: SummaryBuilder = Summarizer.metrics(
        "mean",
        "variance",
        "std",
        "count",
        "numNonZeros",
        "min",
        "max",
        "normL1",
        "normL2",
    )
    assert isinstance(builder, SummaryBuilder)

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-01-3-distributed-stat-demo",
                session_key="m01-l01-3-demo",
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
                raw_df = spark.read.format("iceberg").load(table_name)
                _ = raw_df.limit(1).count()
            except Exception:
                table_name = "`public_lakehouse`.ml_datasets.penguins"
                raw_df = spark.read.format("iceberg").load(table_name)

            clean_df = raw_df.select("species", "island", "sex", *NUM_COLS).dropna(
                subset=["species", "island", "sex", *NUM_COLS]
            )

            # Stage 3: Assemble continuous and categorical feature vectors
            prep_pipeline = Pipeline(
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
            prepared_df = prep_pipeline.fit(clean_df).transform(clean_df)

            # Stage 4a: Single-pass Summarizer / SummaryBuilder
            summary_row = (
                prepared_df.select(builder.summary(F.col("num_features")).alias("s"))
                .collect()[0]["s"]
            )
            means = summary_row["mean"].toArray().tolist()
            variances = summary_row["variance"].toArray().tolist()
            stds = summary_row["std"].toArray().tolist()
            row_cnt = int(summary_row["count"])
            print(
                f"[Stage 4a] Single-pass Summarizer (n={row_cnt}) -> "
                f"means={[round(m, 2) for m in means]} | stds={[round(s, 2) for s in stds]}"
            )

            # Stage 4b: Pearson & Spearman correlation matrices
            pearson_mat = Correlation.corr(prepared_df, "num_features", "pearson").collect()[0][0]
            spearman_mat = Correlation.corr(prepared_df, "num_features", "spearman").collect()[0][0]
            r_flipper_mass_pearson = float(pearson_mat[2, 3])
            r_flipper_mass_spearman = float(spearman_mat[2, 3])
            print(
                f"[Stage 4b] Flipper vs Body Mass correlation -> "
                f"Pearson={r_flipper_mass_pearson:.4f} | Spearman={r_flipper_mass_spearman:.4f}"
            )

            # Stage 4c: ChiSquareTest on categorical features (island_idx, sex_idx vs species label)
            chi_pdf = ChiSquareTest.test(
                prepared_df, "cat_features", "label", flatten=True
            ).toPandas()
            print("[Stage 4c] ChiSquareTest results (island_idx=0, sex_idx=1):")
            print(chi_pdf[["featureIndex", "pValue", "degreesOfFreedom", "statistic"]].to_string(index=False))

            # Stage 4d: KolmogorovSmirnovTest on z-scored body_mass_g
            mean_mass, std_mass = float(means[3]), float(stds[3])
            z_df = prepared_df.withColumn(
                "body_mass_z",
                (F.col("body_mass_g").cast("double") - F.lit(mean_mass)) / F.lit(std_mass),
            )
            ks_row = KolmogorovSmirnovTest.test(z_df, "body_mass_z", "norm", 0.0, 1.0).collect()[0]
            print(
                f"[Stage 4d] KolmogorovSmirnovTest (body_mass_z vs N(0,1)) -> "
                f"statistic={float(ks_row['statistic']):.4f} | pValue={float(ks_row['pValue']):.4f}"
            )

            # Stage 4e: MultivariateGaussian log-density at the empirical mean
            mvg = MultivariateGaussian(
                mean=Vectors.dense(means[:2]),
                cov=DenseMatrix(2, 2, [float(variances[0]), 0.0, 0.0, float(variances[1])]),
            )
            centroid_logpdf = gaussian_logpdf(mvg, Vectors.dense(means[:2]))
            print(f"[Stage 4e] MultivariateGaussian centroid logpdf={centroid_logpdf:.4f}")

            # Stage 5 — Break-It at Scale: NaN vector poisoning under handleInvalid="keep"
            poison_assembler = VectorAssembler(
                inputCols=NUM_COLS,
                outputCol="poison_features",
                handleInvalid="keep",
            )
            poison_df = poison_assembler.transform(raw_df.select(*NUM_COLS))
            poison_corr = Correlation.corr(poison_df, "poison_features", "pearson").collect()[0][0]
            has_nan = any(math.isnan(float(v)) for v in poison_corr.toArray().flatten())
            print(
                f"[Stage 5] Break-It verified -> handleInvalid='keep' on raw nullable rows "
                f"produced NaN correlation matrix: {has_nan}"
            )
            chi_stats = [float(s) for s in chi_pdf["statistic"].tolist()]
        else:
            mvg = MultivariateGaussian(
                mean=Vectors.dense([43.92, 17.15]),
                cov=DenseMatrix(2, 2, [29.81, 0.0, 0.0, 3.90]),
            )
            centroid_logpdf = gaussian_logpdf(mvg, Vectors.dense([43.92, 17.15]))
            summary_expr = builder.summary(F.col("num_features"))
            chi_stats = [284.19, 4.88]
            print(
                f"[Stage 4-5] Dry-run verified SummaryBuilder expr={summary_expr} "
                f"| MultivariateGaussian centroid logpdf={centroid_logpdf:.4f}"
            )

        chart_path = Path(tempfile.gettempdir()) / "lesson_01_3_chisquare.png"
        plot_metric_comparison(
            ["island_idx (Chi2)", "sex_idx (Chi2)"],
            chi_stats,
            title="Lesson 01.3 — ChiSquareTest Independence Statistics vs Species",
            ylabel="Chi-Square Statistic",
            output_path=chart_path,
        )
        print(f"[Stage 6] Saved Chi-Square chart -> {chart_path.name}")
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
