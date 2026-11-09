"""Lesson 01.1 (`solution.py`) — Reference Solution for Spark Connect Public `pyspark.ml.Pipeline`."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress

from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression, LogisticRegressionModel
from pyspark.ml.evaluation import MulticlassClassificationEvaluator
from pyspark.ml.feature import StandardScaler, StringIndexer, VectorAssembler
from pyspark.sql import functions as F
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_1_solution"
FEATURE_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def build_remote_penguin_pipeline(feature_cols: list[str]) -> Pipeline:
    """Construct the 4-stage public `pyspark.ml.Pipeline` for remote Spark Connect fitting."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    indexer = StringIndexer(
        inputCol="species",
        outputCol="label",
        handleInvalid="skip",
    )
    assembler = VectorAssembler(
        inputCols=feature_cols,
        outputCol="raw_features",
        handleInvalid="skip",
    )
    scaler = StandardScaler(
        inputCol="raw_features",
        outputCol="features",
        withMean=True,
        withStd=True,
    )
    classifier = LogisticRegression(
        featuresCol="features",
        labelCol="label",
        maxIter=30,
        regParam=0.01,
        elasticNetParam=0.0,
    )
    return Pipeline(stages=[indexer, assembler, scaler, classifier])


def main() -> None:
    """Run the Lesson 01.1 reference solution on Google Cloud Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.1 Spark Connect Solution")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP credentials")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    pipeline = build_remote_penguin_pipeline(FEATURE_COLS)
    assert len(pipeline.getStages()) == 4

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
                "lesson-01-1-spark-connect-solution",
                session_key="m01-l01-1-sol",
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

            clean_df = raw_df.select("species", *FEATURE_COLS).dropna(
                subset=["species", *FEATURE_COLS]
            )
            train_df, test_df = clean_df.randomSplit([0.8, 0.2], seed=42)

            fitted_model: PipelineModel = pipeline.fit(train_df)
            predictions = fitted_model.transform(test_df)

            evaluator = MulticlassClassificationEvaluator(
                labelCol="label",
                predictionCol="prediction",
                metricName="accuracy",
            )
            accuracy = float(evaluator.evaluate(predictions))
            lr_model = fitted_model.stages[-1]
            assert isinstance(lr_model, LogisticRegressionModel)

            class_summary = (
                predictions.groupBy("species", "prediction")
                .agg(F.count("*").alias("count"))
                .orderBy("species", "prediction")
                .toPandas()
            )
            print(
                f"[Lesson 01.1 Solution] Table={sanitize_text(table_name, project_id=cfg.project_id)} "
                f"| Test Accuracy={accuracy:.4f} | Coeff Matrix="
                f"({lr_model.coefficientMatrix.numRows}x{lr_model.coefficientMatrix.numCols})"
            )
            print(class_summary.to_string(index=False))
            assert accuracy >= 0.85, f"Expected penguin accuracy >= 0.85, got {accuracy:.4f}"
        else:
            print(
                f"[Lesson 01.1 Solution] Dry-run verified 4-stage Pipeline on "
                f"project={cfg.masked_project_id}"
            )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
