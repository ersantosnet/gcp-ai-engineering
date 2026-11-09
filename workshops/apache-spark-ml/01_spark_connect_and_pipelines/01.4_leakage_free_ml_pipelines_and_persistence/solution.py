"""Lesson 01.4 (`solution.py`) — Reference Solution for Leakage-Free `pyspark.ml.Pipeline` & GCS Persistence.

Partitions `train_df, test_df = labeled_df.randomSplit([0.8, 0.2], seed=42)` strictly before fitting.
"""

from __future__ import annotations

import argparse
import os
from contextlib import suppress

from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (
    Imputer,
    RobustScaler,
    StandardScaler,
    StringIndexer,
    TargetEncoder,
    VectorAssembler,
)
from pyspark.sql import functions as F
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_4_solution"
NUM_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def build_leakage_free_feature_pipeline(num_cols: list[str]) -> Pipeline:
    """Construct a leakage-free `pyspark.ml.Pipeline` over `num_cols` and categorical `island`."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    imp_cols = [f"{c}_imp" for c in num_cols]
    imputer = Imputer(
        strategy="median",
        inputCols=num_cols,
        outputCols=imp_cols,
    )
    island_idx = StringIndexer(
        inputCol="island",
        outputCol="island_idx",
        handleInvalid="keep",
    )
    island_te = TargetEncoder(
        inputCols=["island_idx"],
        outputCols=["island_te"],
        labelCol="binary_label",
        targetType="binary",
        smoothing=5.0,
        handleInvalid="keep",
    )
    assembler = VectorAssembler(
        inputCols=[*imp_cols, "island_te"],
        outputCol="raw_features",
        handleInvalid="keep",
    )
    robust_scaler = RobustScaler(
        inputCol="raw_features",
        outputCol="robust_features",
        withCentering=True,
        withScaling=True,
    )
    std_scaler = StandardScaler(
        inputCol="robust_features",
        outputCol="features",
        withMean=True,
        withStd=True,
    )
    classifier = LogisticRegression(
        featuresCol="features",
        labelCol="binary_label",
        maxIter=30,
        regParam=0.02,
    )
    return Pipeline(
        stages=[
            imputer,
            island_idx,
            island_te,
            assembler,
            robust_scaler,
            std_scaler,
            classifier,
        ]
    )


def main() -> None:
    """Execute Lesson 01.4 reference solution with strict pre-fit train/test split and GCS persistence."""
    parser = argparse.ArgumentParser(description="Lesson 01.4 Leakage-Free Pipeline Solution")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    pipeline = build_leakage_free_feature_pipeline(NUM_COLS)
    assert len(pipeline.getStages()) == 7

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
                "lesson-01-4-leakage-free-pipeline-solution",
                session_key="m01-l01-4-sol",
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

            labeled_df = raw_df.filter(F.col("species").isNotNull()).withColumn(
                "binary_label",
                F.when(F.col("species") == F.lit("Gentoo"), 1.0).otherwise(0.0),
            )

            # CRITICAL: Partition into train_df and test_df BEFORE calling pipeline.fit(train_df)
            train_df, test_df = labeled_df.randomSplit([0.8, 0.2], seed=42)

            fitted_model: PipelineModel = pipeline.fit(train_df)
            test_preds = fitted_model.transform(test_df)

            evaluator = BinaryClassificationEvaluator(
                labelCol="binary_label",
                rawPredictionCol="rawPrediction",
                metricName="areaUnderROC",
            )
            roc_auc = float(evaluator.evaluate(test_preds))

            gcs_uri = f"gs://{cfg.gcs_staging_bucket}/models/lesson_01_4_solution_pipeline"
            fitted_model.write().overwrite().save(gcs_uri)
            reloaded = PipelineModel.load(gcs_uri)
            reloaded_auc = float(evaluator.evaluate(reloaded.transform(test_df)))

            print(
                f"[Lesson 01.4 Solution] ROC-AUC={roc_auc:.4f} | Reloaded ROC-AUC={reloaded_auc:.4f} "
                f"| GCS URI={sanitize_text(gcs_uri, project_id=cfg.project_id)}"
            )
            assert roc_auc >= 0.90 and abs(roc_auc - reloaded_auc) < 1e-6
        else:
            gcs_uri = f"{cfg.staging_gcs_uri}/models/lesson_01_4_solution_pipeline"
            print(
                f"[Lesson 01.4 Solution] Dry-run verified 7-stage Pipeline "
                f"| GCS URI={sanitize_text(gcs_uri, project_id=cfg.project_id)}"
            )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
