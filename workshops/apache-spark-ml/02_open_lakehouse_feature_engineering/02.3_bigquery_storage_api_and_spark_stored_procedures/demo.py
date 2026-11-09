"""Lesson 02.3 Demo — BigQuery Storage Read/Write API, Spark Stored Procedures & PCA."""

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
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_3_bq_storage_pca"
SQL_PROC_FILE = Path(__file__).resolve().parent / "spark_feature_selection_proc.sql"


def build_feature_selection_stages(
    *,
    num_hash_features: int = 32,
    top_k_continuous: int = 3,
    top_k_chisq: int = 2,
    pca_k: int = 2,
) -> list[Any]:
    """Build leakage-free discretization, hashing, interaction, selector, and PCA stages."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    discretizer = QuantileDiscretizer(
        numBuckets=4,
        inputCol="order_count_d",
        outputCol="order_quartile",
        handleInvalid="keep",
    )
    hasher = FeatureHasher(
        numFeatures=num_hash_features,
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
    dense_assembler = VectorAssembler(
        inputCols=["order_count_d", "user_mod_bucket", "order_quartile", "interacted_vec"],
        outputCol="candidate_continuous_features",
        handleInvalid="keep",
    )
    var_selector = VarianceThresholdSelector(
        varianceThreshold=0.0,
        featuresCol="candidate_continuous_features",
        outputCol="variance_pruned_features",
    )
    uni_selector = UnivariateFeatureSelector(
        featuresCol="variance_pruned_features",
        outputCol="anova_selected_features",
        labelCol="label",
        selectionMode="numTopFeatures",
    )
    (
        uni_selector.setFeatureType("continuous")
        .setLabelType("categorical")
        .setSelectionThreshold(top_k_continuous)
    )
    chisq_selector = ChiSqSelector(
        numTopFeatures=top_k_chisq,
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
        dense_assembler,
        var_selector,
        uni_selector,
        chisq_selector,
        pca,
    ]


def build_storage_api_read_options(cfg: LabConfig) -> dict[str, str]:
    """Return BigQuery Storage Read API pushdown options for `customer_order_features`."""
    return {
        "table": f"{cfg.project_id}.{cfg.bq_dataset}.customer_order_features",
        "readDataFormat": "ARROW",
        "filter": "order_item_count IS NOT NULL AND order_item_count >= 1",
        "parentProject": cfg.project_id,
    }


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run the Lesson 02.3 BigQuery Storage API & Feature Selection workflow."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    props = build_spark_properties(cfg, app_name="m02-03-bq-storage-pca", runtime_version="3.0")
    read_opts = build_storage_api_read_options(cfg)
    stages = build_feature_selection_stages()
    sql_ddl = SQL_PROC_FILE.read_text(encoding="utf-8")

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "biglake_catalog": cfg.biglake_catalog,
        "bq_dataset": cfg.bq_dataset,
        "storage_read_format": read_opts["readDataFormat"],
        "storage_filter_pushdown": read_opts["filter"],
        "stage_names": [type(s).__name__ for s in stages],
        "has_spark_stored_proc": "engine='SPARK'" in sql_ddl,
        "temporary_gcs_bucket": sanitize_text(
            props["spark.datasource.bigquery.temporaryGcsBucket"],
            project_id=cfg.project_id,
        ),
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 02.3 Dry-Run] project={summary['project']} "
            f"| catalog={cfg.biglake_catalog} | dataset={cfg.bq_dataset}"
        )
        print(f"  Storage Read API options : {sanitize_text(str(read_opts), project_id=cfg.project_id)}")
        print(f"  Pipeline stages ({len(stages)})   : {', '.join(summary['stage_names'])}")
        print(f"  Spark Stored Proc verified: {summary['has_spark_stored_proc']} ({SQL_PROC_FILE.name})")
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 02.3 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return summary

    spark = get_spark_session(
        "m02-03-bq-storage-pca",
        session_key="m02-03-bq-pca",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        bq_df = (
            spark.read.format("bigquery")
            .options(**build_storage_api_read_options(verified_cfg))
            .load()
            .select("user_id", "status", "order_item_count")
        )
        iceberg_orders = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.ecommerce_orders")
            .groupBy("user_id")
            .agg(F.avg("sale_price").alias("avg_sale_price"))
        )
        joined_df = (
            bq_df.join(iceberg_orders, on="user_id", how="left")
            .fillna({"avg_sale_price": 25.0, "status": "Complete"})
            .withColumn("order_count_d", F.col("order_item_count").cast("double"))
            .withColumn("user_mod_bucket", (F.col("user_id") % F.lit(10)).cast("double"))
            .withColumn(
                "label",
                F.when(F.col("order_item_count") > F.lit(1), F.lit(1.0)).otherwise(F.lit(0.0)),
            )
        )

        train_df, eval_df = joined_df.randomSplit([0.8, 0.2], seed=42)
        pipeline_model = Pipeline(stages=stages).fit(train_df)
        scored_df = pipeline_model.transform(eval_df)
        pca_model = pipeline_model.stages[-1]
        explained = [round(float(x), 4) for x in pca_model.explainedVariance.toArray()]
        summary["pca_explained_variance"] = explained
        summary["eval_rows_scored"] = int(scored_df.count())
        print(
            f"[Lesson 02.3 Live] eval_rows={summary['eval_rows_scored']} "
            f"| PCA explainedVariance={explained}"
        )
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate pipeline & SQL offline")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
