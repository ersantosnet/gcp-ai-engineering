#!/usr/bin/env python3
"""06.5 — Spark 4.0+ ML Pipelines over Spark Connect (`SparkSession.builder.remote`, `spark.api.mode` & `DataprocSparkSession`).

Demonstrates writing a 100% Spark Connect-compatible `pyspark.ml.Pipeline` that:
1. Never accesses `spark.sparkContext` (which raises `PySparkAttributeError` in Spark Connect mode).
2. Connects to `SPARK_REMOTE` (`sc://...`) or `DataprocSparkSession` when configured, or falls back cleanly to `local[2]`.
3. Fits a leakage-free `Imputer` + `StringIndexer` + `TargetEncoder` + `VectorAssembler` + `StandardScaler` + `LogisticRegression` pipeline.
"""

from __future__ import annotations

import os
import sys

if not os.environ.get("DATAPROC_IMAGE_VERSION"):
    if not os.environ.get("JAVA_HOME"):
        for _jdk in (
            "/usr/lib/jvm/java-25-openjdk-amd64",
            "/usr/lib/jvm/java-21-openjdk-amd64",
            "/usr/lib/jvm/java-17-openjdk-amd64",
        ):
            if os.path.exists(_jdk):
                os.environ["JAVA_HOME"] = _jdk
                break
    if "java-26" in os.environ.get("JAVA_HOME", ""):
        raise RuntimeError("PySpark 4.x requires JDK 17, 21, or 25. Set JAVA_HOME to JDK 25/21/17.")
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import Imputer, StandardScaler, StringIndexer, TargetEncoder, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import SparkSession


def build_connect_ready_session(app_name: str, remote_url: str | None = None) -> SparkSession:
    """Create a SparkSession supporting Spark Connect (`sc://...`), Dataproc Serverless, or local mode."""
    target_remote = remote_url or os.environ.get("SPARK_REMOTE")
    if target_remote:
        return SparkSession.builder.remote(target_remote).appName(app_name).getOrCreate()
    if os.environ.get("USE_DATAPROC_SPARK_CONNECT") == "1":
        from google.cloud.dataproc_spark_connect import DataprocSparkSession  # type: ignore[import-not-found]
        return DataprocSparkSession.builder.appName(app_name).getOrCreate()
    builder = SparkSession.builder.appName(app_name)
    if not os.environ.get("DATAPROC_IMAGE_VERSION"):
        builder = (
            builder.master("local[2]")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
        )
    return builder.getOrCreate()


def run_demo() -> None:
    spark = build_connect_ready_session("M06_05_Spark_Connect_ML_Pipelines")
    api_mode = spark.conf.get("spark.api.mode", "classic")

    rows = [
        (1, "enterprise", 220.0, 24.0, 1.0),
        (2, "enterprise", 180.0, 18.0, 1.0),
        (3, "enterprise", None, 12.0, 1.0),
        (4, "midmarket", 95.0, 10.0, 1.0),
        (5, "midmarket", 40.0, 5.0, 0.0),
        (6, "smb", 25.0, 3.0, 0.0),
        (7, "smb", 19.0, None, 0.0),
        (8, "smb", 15.0, 1.0, 0.0),
    ]
    df = spark.createDataFrame(rows, ["account_id", "segment", "arr_k", "tenure_months", "retained"])
    train_df, test_df = df.randomSplit([0.75, 0.25], seed=42)

    pipeline = Pipeline(
        stages=[
            Imputer(inputCols=["arr_k", "tenure_months"], outputCols=["arr_imp", "tenure_imp"]).setStrategy("median"),
            StringIndexer(inputCol="segment", outputCol="segment_idx", handleInvalid="keep"),
            TargetEncoder(inputCols=["segment_idx"], outputCols=["segment_te"], labelCol="retained", handleInvalid="keep"),
            VectorAssembler(inputCols=["arr_imp", "tenure_imp", "segment_te"], outputCol="raw_features"),
            StandardScaler(inputCol="raw_features", outputCol="features"),
            LogisticRegression(featuresCol="features", labelCol="retained", maxIter=25),
        ]
    )

    fitted_model = pipeline.fit(train_df)
    scored_df = fitted_model.transform(df).withColumn("prob_array", vector_to_array("probability"))
    evaluator = BinaryClassificationEvaluator(labelCol="retained", rawPredictionCol="rawPrediction", metricName="areaUnderROC")
    roc_auc = evaluator.evaluate(scored_df)

    print(f"[06.5] Spark 4.0+ Connect-Safe ML Pipeline (spark.api.mode={api_mode}) | ROC-AUC={roc_auc:.4f}")
    print(scored_df.select("account_id", "segment", "segment_te", "prediction", "prob_array").limit(5).toPandas().to_string(index=False))
    assert roc_auc >= 0.75
    spark.stop()


if __name__ == "__main__":
    run_demo()
