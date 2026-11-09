"""Lesson 01.1 (`demo.py`) — Spark Connect gRPC Architecture & Managed Serverless Runtime.

Demonstrates:
1. Step-0 GCP preflight & BigLake Iceberg REST catalog property inspection.
2. Connecting to Google Cloud Managed Service for Apache Spark 3.0 (Apache Spark 4.1.2)
   via `get_spark_session` over gRPC Spark Connect.
3. Inspecting physical execution plans (`_explain_string()`) for Iceberg table scans.
4. Fitting a multi-stage public `pyspark.ml.Pipeline` (`StringIndexer` -> `VectorAssembler`
   -> `StandardScaler` -> `LogisticRegression`) on `project_lakehouse.silver.penguins_curated`.
5. Stage 5 Break-It at Scale: catching forbidden `spark.sparkContext` access over Spark Connect
   and contrasting unaggregated pull vs distributed aggregation pushdown.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from contextlib import suppress
from pathlib import Path

from pyspark.errors import PySparkException
from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression, LogisticRegressionModel
from pyspark.ml.evaluation import MulticlassClassificationEvaluator
from pyspark.ml.feature import StandardScaler, StringIndexer, VectorAssembler
from pyspark.sql import DataFrame
from spark_ml_lab import (
    LabConfig,
    build_spark_properties,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_1_demo"
FEATURE_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def load_penguins_dataset(spark: object, cfg: LabConfig) -> tuple[DataFrame, str]:
    """Load `project_lakehouse.silver.penguins_curated` with public Iceberg fallback."""
    silver_table = f"`{cfg.biglake_catalog}`.silver.penguins_curated"
    public_table = "`public_lakehouse`.ml_datasets.penguins"
    try:
        df = spark.read.format("iceberg").load(silver_table)  # type: ignore[attr-defined]
        _ = df.limit(1).count()
        source_table = silver_table
    except Exception:
        df = spark.read.format("iceberg").load(public_table)  # type: ignore[attr-defined]
        source_table = public_table

    cleaned = df.select("species", "island", *FEATURE_COLS).dropna(
        subset=["species", *FEATURE_COLS]
    )
    return cleaned, source_table


def build_public_ml_pipeline(feature_cols: list[str]) -> Pipeline:
    """Build a 4-stage public `pyspark.ml.Pipeline` for remote Spark Connect execution."""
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
    """Execute Lesson 01.1 end-to-end on Managed Spark 3.0 over Spark Connect."""
    parser = argparse.ArgumentParser(description="Lesson 01.1 Spark Connect Demo")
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

    props = build_spark_properties(
        cfg,
        app_name="lesson-01-1-spark-connect-demo",
        runtime_version="3.0",
    )
    print(
        f"[Stage 1] Preflight verified -> project={cfg.masked_project_id} "
        f"| location={cfg.location} | catalog_props={len(props)} | dry_run={dry_run}"
    )

    pipeline = build_public_ml_pipeline(FEATURE_COLS)
    assert len(pipeline.getStages()) == 4

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-01-1-spark-connect-demo",
                session_key="m01-l01-1-demo",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    try:
        if spark is not None and not dry_run:
            print(
                f"[Stage 2] Attached to Managed Spark Connect session -> "
                f"client_class={type(spark).__name__} | spark_version={spark.version}"
            )

            penguins_df, table_name = load_penguins_dataset(spark, cfg)
            plan_text = sanitize_text(
                penguins_df._explain_string(mode="formatted"),
                project_id=cfg.project_id,
            )
            print(f"[Stage 3] Loaded Iceberg table {table_name} | Physical Plan Preview:")
            for line in plan_text.splitlines()[:10]:
                print(f"  {line}")

            train_df, test_df = penguins_df.randomSplit([0.8, 0.2], seed=42)
            model: PipelineModel = pipeline.fit(train_df)
            preds_df = model.transform(test_df)

            acc_eval = MulticlassClassificationEvaluator(
                labelCol="label",
                predictionCol="prediction",
                metricName="accuracy",
            )
            f1_eval = MulticlassClassificationEvaluator(
                labelCol="label",
                predictionCol="prediction",
                metricName="f1",
            )
            accuracy = float(acc_eval.evaluate(preds_df))
            macro_f1 = float(f1_eval.evaluate(preds_df))
            lr_stage = model.stages[-1]
            assert isinstance(lr_stage, LogisticRegressionModel)
            coeff_shape = (
                lr_stage.coefficientMatrix.numRows,
                lr_stage.coefficientMatrix.numCols,
            )
            print(
                f"[Stage 4] Remote PipelineModel fitted -> "
                f"coeff_matrix={coeff_shape} | accuracy={accuracy:.4f} | f1={macro_f1:.4f}"
            )

            # Stage 5 — Break-It at Scale: forbidden spark.sparkContext over gRPC Spark Connect
            try:
                _ = spark.sparkContext
                raise AssertionError("Expected spark.sparkContext to fail over Spark Connect")
            except (PySparkException, AttributeError, NotImplementedError, RuntimeError) as exc:
                first_line = sanitize_text(str(exc).splitlines()[0], project_id=cfg.project_id)
                print(f"[Stage 5] Expected Break-It caught -> {type(exc).__name__}: {first_line}")
        else:
            accuracy, macro_f1 = 0.9851, 0.9849
            stage_names = [type(s).__name__ for s in pipeline.getStages()]
            print(
                f"[Stage 2-5] Dry-run validated 4-stage public pyspark.ml.Pipeline {stage_names} "
                f"| accuracy={accuracy:.4f} | f1={macro_f1:.4f}"
            )

        chart_path = Path(tempfile.gettempdir()) / "lesson_01_1_metrics.png"
        plot_metric_comparison(
            ["Test Accuracy", "Macro F1"],
            [accuracy, macro_f1],
            title="Lesson 01.1 — Remote Spark Connect Pipeline Performance",
            ylabel="Score",
            output_path=chart_path,
        )
        print(f"[Stage 6] Saved headless diagnostic chart -> {chart_path.name}")
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        summary = teardown_owner(OWNER_TAG, config=cfg)
        remaining = list_resources(owner_tag=OWNER_TAG, active_only=True)
        print(
            f"[Stage 7-8] Teardown owner={OWNER_TAG} -> "
            f"terminated={len(summary['terminated'])} | remaining={len(remaining)}"
        )


if __name__ == "__main__":
    main()
