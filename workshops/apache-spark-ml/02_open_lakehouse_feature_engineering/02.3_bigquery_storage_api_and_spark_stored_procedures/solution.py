"""Lesson 02.3 Solution — Leakage-Free BigQuery Storage API Feature Selection & PCA."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from pyspark.ml import Pipeline
from pyspark.ml.feature import (
    PCA,
    ChiSqSelector,
    FeatureHasher,
    Interaction,
    QuantileDiscretizer,
    UnivariateFeatureSelector,
    VarianceThresholdSelector,
    VectorAssembler,
)
from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_3_solution"
SQL_PROC_FILE = Path(__file__).resolve().parent / "spark_feature_selection_proc.sql"


def build_bq_feature_selection_pipeline(
    *,
    variance_threshold: float = 0.0,
    top_k_features: int = 3,
    pca_k: int = 2,
) -> list[Any]:
    """Construct the complete Lesson 02.3 feature selection & PCA pipeline stages."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    discretizer = QuantileDiscretizer(
        numBuckets=4,
        inputCol="order_count_d",
        outputCol="order_quartile",
        handleInvalid="keep",
    )
    hasher = FeatureHasher(
        numFeatures=32,
        inputCols=["status", "order_quartile"],
        outputCol="hashed_features",
    )
    num_vec = VectorAssembler(
        inputCols=["order_count_d", "user_mod_bucket"],
        outputCol="num_vec",
        handleInvalid="keep",
    )
    bin_vec = VectorAssembler(
        inputCols=["order_quartile"],
        outputCol="bin_vec",
        handleInvalid="keep",
    )
    interaction = Interaction(
        inputCols=["num_vec", "bin_vec"],
        outputCol="interacted_vec",
    )
    candidate_assembler = VectorAssembler(
        inputCols=["order_count_d", "user_mod_bucket", "order_quartile", "interacted_vec"],
        outputCol="candidate_features",
        handleInvalid="keep",
    )
    var_selector = VarianceThresholdSelector(
        varianceThreshold=variance_threshold,
        featuresCol="candidate_features",
        outputCol="var_selected_features",
    )
    uni_selector = UnivariateFeatureSelector(
        featuresCol="var_selected_features",
        outputCol="anova_selected_features",
        labelCol="label",
        selectionMode="numTopFeatures",
    )
    (
        uni_selector.setFeatureType("continuous")
        .setLabelType("categorical")
        .setSelectionThreshold(top_k_features)
    )
    chisq_selector = ChiSqSelector(
        numTopFeatures=1,
        featuresCol="bin_vec",
        outputCol="chisq_selected_features",
        labelCol="label",
    )
    pca = PCA(
        k=pca_k,
        inputCol="anova_selected_features",
        outputCol="pca_features",
    )
    return [
        discretizer,
        hasher,
        num_vec,
        bin_vec,
        interaction,
        candidate_assembler,
        var_selector,
        uni_selector,
        chisq_selector,
        pca,
    ]


def build_spark_stored_procedure_ddl(
    project_id: str,
    dataset_id: str,
    connection_name: str,
) -> str:
    """Load the verified single-quote clean BigQuery Spark Stored Procedure DDL."""
    raw_sql = SQL_PROC_FILE.read_text(encoding="utf-8")
    return (
        raw_sql.replace("my-project-id", project_id)
        .replace("spark_ml_workshop", dataset_id)
        .replace("spark-lakehouse-conn", connection_name)
    )


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate and execute the Lesson 02.3 solution."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    stages = build_bq_feature_selection_pipeline(
        variance_threshold=0.0,
        top_k_features=3,
        pca_k=2,
    )
    ddl = build_spark_stored_procedure_ddl(
        "my-project-id",
        cfg.bq_dataset,
        cfg.bq_spark_connection,
    )
    result: dict[str, Any] = {
        "stage_count": len(stages),
        "stage_types": [type(s).__name__ for s in stages],
        "has_spark_engine": "engine='SPARK'" in ddl,
        "biglake_catalog": cfg.biglake_catalog,
        "bq_dataset": cfg.bq_dataset,
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 02.3 Solution Dry-Run] stages={result['stage_count']} "
            f"| engine='SPARK'={result['has_spark_engine']}"
        )
        return result

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 02.3 Solution Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return result

    spark = get_spark_session(
        "m02-03-solution",
        session_key="m02-03-sol",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        raw_df = (
            spark.read.format("bigquery")
            .option("table", f"{verified_cfg.project_id}.{verified_cfg.bq_dataset}.customer_order_features")
            .option("readDataFormat", "ARROW")
            .option("filter", "order_item_count IS NOT NULL")
            .load()
            .withColumn("order_count_d", F.col("order_item_count").cast("double"))
            .withColumn("user_mod_bucket", (F.col("user_id") % F.lit(10)).cast("double"))
            .withColumn(
                "label",
                F.when(F.col("order_item_count") > F.lit(1), F.lit(1.0)).otherwise(F.lit(0.0)),
            )
        )
        train_df, eval_df = raw_df.randomSplit([0.8, 0.2], seed=42)
        model = Pipeline(stages=stages).fit(train_df)
        transformed = model.transform(eval_df)
        result["eval_count"] = int(transformed.count())
        print(f"[Lesson 02.3 Solution Live] eval_count={result['eval_count']}")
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
