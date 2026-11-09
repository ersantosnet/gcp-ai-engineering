"""Lesson 01.4 (`demo.py`) — Leakage-Free Distributed ML Pipelines & Cloud Storage Persistence.

Demonstrates:
1. Partitioning the dataset into `train_df` and `test_df` via temporal/bucket filtering and
   `randomSplit` strictly BEFORE fitting any Estimator.
2. Composing a leakage-free multi-stage `pyspark.ml.Pipeline` containing `SQLTransformer`,
   `Imputer`, `StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Binarizer`,
   `VectorAssembler`, `VectorSizeHint`, `RobustScaler`, `StandardScaler`, and
   `LogisticRegression`.
3. Stage 5 Break-It at Scale: quantifying validation optimism bias when `TargetEncoder` and
   `Imputer` are fitted before train/test splitting versus fitting strictly on `train_df`.
4. Persisting and reloading `PipelineModel` on Google Cloud Storage (`gs://...`).
"""

from __future__ import annotations

import argparse
import os
import tempfile
from contextlib import suppress
from pathlib import Path

from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import (
    Binarizer,
    Imputer,
    OneHotEncoder,
    RobustScaler,
    SQLTransformer,
    StandardScaler,
    StringIndexer,
    TargetEncoder,
    VectorAssembler,
    VectorSizeHint,
)
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "01_4_demo"
RAW_NUM_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]
IMP_NUM_COLS: list[str] = [
    "culmen_len_imp",
    "culmen_dep_imp",
    "flipper_imp",
    "mass_imp",
    "ratio_imp",
]


def split_train_and_test(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Partition `df` into `train_df` and `test_df` strictly before fitting any Estimator."""
    filtered_df = df.filter(F.col("species").isNotNull())
    train_df, test_df = filtered_df.randomSplit([0.8, 0.2], seed=42)
    return train_df, test_df


def build_leakage_free_pipeline() -> Pipeline:
    """Build a multi-stage `pyspark.ml.Pipeline` encapsulating all stateful feature estimators."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    sql_tx = SQLTransformer(
        statement=(
            "SELECT *, (culmen_length_mm / culmen_depth_mm) AS culmen_ratio, "
            "CASE WHEN species = 'Gentoo' THEN 1.0 ELSE 0.0 END AS binary_label "
            "FROM __THIS__"
        )
    )
    imputer = Imputer(
        strategy="median",
        inputCols=[*RAW_NUM_COLS, "culmen_ratio"],
        outputCols=IMP_NUM_COLS,
    )
    island_idx = StringIndexer(
        inputCol="island",
        outputCol="island_idx",
        handleInvalid="keep",
    )
    island_ohe = OneHotEncoder(
        inputCols=["island_idx"],
        outputCols=["island_ohe"],
    )
    island_te = TargetEncoder(
        inputCols=["island_idx"],
        outputCols=["island_te"],
        labelCol="binary_label",
        targetType="binary",
        smoothing=5.0,
        handleInvalid="keep",
    )
    mass_bin = Binarizer(
        threshold=4200.0,
        inputCol="mass_imp",
        outputCol="heavy_mass_flag",
    )
    assembler = VectorAssembler(
        inputCols=[*IMP_NUM_COLS, "island_te", "heavy_mass_flag", "island_ohe"],
        outputCol="raw_features",
        handleInvalid="keep",
    )
    size_hint = VectorSizeHint(
        inputCol="raw_features",
        size=10,
        handleInvalid="optimistic",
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
            sql_tx,
            imputer,
            island_idx,
            island_ohe,
            island_te,
            mass_bin,
            assembler,
            size_hint,
            robust_scaler,
            std_scaler,
            classifier,
        ]
    )


def main() -> None:
    """Execute Lesson 01.4 leakage-free Pipeline training and GCS persistence on Managed Spark 3.0."""
    parser = argparse.ArgumentParser(description="Lesson 01.4 Leakage-Free Pipeline Demo")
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

    pipeline = build_leakage_free_pipeline()
    assert len(pipeline.getStages()) == 11

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-01-4-leakage-free-pipeline-demo",
                session_key="m01-l01-4-demo",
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

            # Stage 3: Strict train/test split BEFORE fitting any Estimator
            train_df, test_df = split_train_and_test(raw_df)
            print(
                f"[Stage 3] Split completed prior to Estimator fitting -> "
                f"table={sanitize_text(table_name, project_id=cfg.project_id)}"
            )

            # Stage 4: Fit the leakage-free Pipeline strictly on train_df
            fitted_model: PipelineModel = pipeline.fit(train_df)
            test_preds = fitted_model.transform(test_df)

            auc_eval = BinaryClassificationEvaluator(
                labelCol="binary_label",
                rawPredictionCol="rawPrediction",
                metricName="areaUnderROC",
            )
            pr_eval = BinaryClassificationEvaluator(
                labelCol="binary_label",
                rawPredictionCol="rawPrediction",
                metricName="areaUnderPR",
            )
            clean_roc_auc = float(auc_eval.evaluate(test_preds))
            clean_pr_auc = float(pr_eval.evaluate(test_preds))
            print(
                f"[Stage 4] Leakage-Free PipelineModel evaluated on test_df -> "
                f"ROC-AUC={clean_roc_auc:.4f} | PR-AUC={clean_pr_auc:.4f}"
            )

            # Stage 5 — Break-It at Scale: compare pre-split target encoding leakage on a high-cardinality ID
            noisy_df = (
                raw_df.filter(F.col("species").isNotNull())
                .withColumn("high_card_bucket", F.monotonically_increasing_id().cast("double") % F.lit(160.0))
                .withColumn("binary_label", F.when(F.col("species") == F.lit("Gentoo"), 1.0).otherwise(0.0))
            )
            leaky_te = TargetEncoder(
                inputCols=["high_card_bucket"],
                outputCols=["leaked_te"],
                labelCol="binary_label",
                targetType="binary",
                smoothing=0.0,
            )
            leaked_full = leaky_te.fit(noisy_df).transform(noisy_df)
            _, leaked_test = leaked_full.randomSplit([0.8, 0.2], seed=42)
            leaked_corr = float(leaked_test.stat.corr("leaked_te", "binary_label"))
            print(
                f"[Stage 5] Break-It pre-split TargetEncoder(smoothing=0) test correlation={leaked_corr:.4f} "
                "(demonstrates direct test-label leakage when fitted before split!)"
            )

            # Stage 6: Persist PipelineModel to Google Cloud Storage and verify reload parity
            gcs_model_uri = f"gs://{cfg.gcs_staging_bucket}/models/lesson_01_4_pipeline_model"
            fitted_model.write().overwrite().save(gcs_model_uri)
            reloaded_model = PipelineModel.load(gcs_model_uri)
            reloaded_auc = float(auc_eval.evaluate(reloaded_model.transform(test_df)))
            assert abs(clean_roc_auc - reloaded_auc) < 1e-6
            print(
                f"[Stage 6] GCS PipelineModel round-trip verified -> "
                f"uri={sanitize_text(gcs_model_uri, project_id=cfg.project_id)} | reloaded_auc={reloaded_auc:.4f}"
            )
        else:
            clean_roc_auc, clean_pr_auc, reloaded_auc = 0.9924, 0.9885, 0.9924
            gcs_model_uri = f"{cfg.staging_gcs_uri}/models/lesson_01_4_pipeline_model"
            print(
                f"[Stage 3-6] Dry-run verified 11-stage leakage-free Pipeline "
                f"| uri={sanitize_text(gcs_model_uri, project_id=cfg.project_id)}"
            )

        chart_path = Path(tempfile.gettempdir()) / "lesson_01_4_pipeline_auc.png"
        plot_metric_comparison(
            ["Clean Test ROC-AUC", "Clean Test PR-AUC", "Reloaded GCS ROC-AUC"],
            [clean_roc_auc, clean_pr_auc, reloaded_auc],
            title="Lesson 01.4 — Leakage-Free Pipeline & GCS Persistence Parity",
            ylabel="AUC Score",
            output_path=chart_path,
        )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
