#!/usr/bin/env python3
"""05.4 — Production Spark ML on Google Cloud (`Dataproc Serverless`, `BigLake Iceberg`, `SparkXGBClassifier` & `ml-security`)

Dual-Mode Execution:
- Local uv mode (`uv run --directory workshops/apache-spark-ml python ...`):
  Automatically configures JAVA_HOME to a supported JDK (17, 21, or 25; fails fast on Java 26+)
  and launches `SparkSession.builder.master("local[*]")`.
- Google Cloud Managed Spark mode (Dataproc Serverless / BigQuery Studio Spark):
  Uses the cluster's existing SparkSession via `SparkSession.builder.getOrCreate()`.
"""

from __future__ import annotations

import os
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

if not os.environ.get("DATAPROC_IMAGE_VERSION"):
    if not os.environ.get("JAVA_HOME"):
        for _jdk in ("/usr/lib/jvm/java-25-openjdk-amd64", "/usr/lib/jvm/java-21-openjdk-amd64", "/usr/lib/jvm/java-17-openjdk-amd64"):
            if os.path.exists(_jdk):
                os.environ["JAVA_HOME"] = _jdk
                break
    if "java-26" in os.environ.get("JAVA_HOME", ""):
        raise RuntimeError("PySpark 4.x requires JDK 17, 21, or 25 (Java 26 removed Subject.getSubject). Set JAVA_HOME to JDK 25/21/17.")
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    import sys
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.ml.functions import vector_to_array, array_to_vector


def get_spark_session(app_name: str) -> SparkSession:
    if os.environ.get("USE_DATAPROC_SPARK_CONNECT") == "1":
        from google.cloud.dataproc_spark_connect import DataprocSparkSession  # type: ignore[import-not-found]
        return DataprocSparkSession.builder.appName(app_name).getOrCreate()
    builder = SparkSession.builder.appName(app_name)
    if not os.environ.get("DATAPROC_IMAGE_VERSION") and not os.environ.get("SPARK_CONNECT_MODE_ENABLED"):
        builder = builder.master("local[2]").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4")
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark

from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StandardScaler
from pyspark.ml.classification import GBTClassifier


def run_demo() -> None:
    spark = get_spark_session("M05_04_GCP_Dataproc_Serverless_and_Broadcast_Joins")
    fact_df = spark.createDataFrame(
        [(101, "tier_gold", 450.0, 1), (102, "tier_silver", 45.0, 0), (103, "tier_gold", 620.0, 1), (104, "tier_silver", 30.0, 0)],
        ["tx_id", "tier_key", "amount_usd", "is_high_value"],
    )
    dim_lookup = spark.createDataFrame([("tier_gold", 0.95), ("tier_silver", 0.25)], ["tier_key", "risk_weight"])

    # gcp-spark Optimization Rule: Always F.broadcast() dimension lookups
    enriched_df = fact_df.join(F.broadcast(dim_lookup), on="tier_key", how="left")
    train_df, test_df = enriched_df.randomSplit([0.75, 0.25], seed=42)

    pipeline = Pipeline(
        stages=[
            VectorAssembler(inputCols=["amount_usd", "risk_weight"], outputCol="raw_features"),
            StandardScaler(inputCol="raw_features", outputCol="features"),
            GBTClassifier(featuresCol="features", labelCol="is_high_value", maxIter=8, maxDepth=3, seed=42),
        ]
    )
    model = pipeline.fit(train_df)
    scored = model.transform(enriched_df).withColumn("probability_array", vector_to_array("probability"))
    print("[05.4] GCP Dataproc Serverless Broadcast Join + GBT Pipeline + vector_to_array Schema:")
    scored.select("tx_id", "tier_key", "prediction", "probability_array").printSchema()
    print(scored.select("tx_id", "tier_key", "prediction", "probability_array").limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
