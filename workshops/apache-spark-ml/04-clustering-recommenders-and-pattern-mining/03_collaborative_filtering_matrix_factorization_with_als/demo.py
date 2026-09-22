#!/usr/bin/env python3
"""04.3 — Collaborative Filtering & Matrix Factorization (`ALS`, `implicitPrefs`, `coldStartStrategy='drop'`)

Dual-Mode Execution:
- Local uv mode (`uv run --directory workshops/apache-spark-ml python ...`):
  Automatically configures JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 (if present)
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

if os.path.exists("/usr/lib/jvm/java-21-openjdk-amd64") and not os.environ.get("DATAPROC_IMAGE_VERSION"):
    os.environ.setdefault("JAVA_HOME", "/usr/lib/jvm/java-21-openjdk-amd64")

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.ml.functions import vector_to_array, array_to_vector


def get_spark_session(app_name: str) -> SparkSession:
    builder = SparkSession.builder.appName(app_name)
    if not os.environ.get("DATAPROC_IMAGE_VERSION") and not os.environ.get("SPARK_CONNECT_MODE_ENABLED"):
        builder = builder.master("local[2]").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4")
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark

from pyspark.ml.recommendation import ALS
from pyspark.ml.evaluation import RegressionEvaluator


def run_demo() -> None:
    spark = get_spark_session("M04_03_Collaborative_Filtering_ALS")
    ratings = spark.createDataFrame(
        [
            (1, 10, 4.5), (1, 20, 5.0), (1, 30, 1.5),
            (2, 10, 5.0), (2, 20, 4.0), (2, 40, 1.0),
            (3, 30, 4.5), (3, 40, 5.0), (3, 10, 1.5),
        ],
        ["user_id", "item_id", "rating"],
    )
    als = ALS(
        rank=4,
        maxIter=10,
        regParam=0.1,
        userCol="user_id",
        itemCol="item_id",
        ratingCol="rating",
        coldStartStrategy="drop",
        nonnegative=True,
        seed=42,
    )
    model = als.fit(ratings)
    preds = model.transform(ratings)
    rmse = RegressionEvaluator(metricName="rmse", labelCol="rating", predictionCol="prediction").evaluate(preds)
    top_recs = model.recommendForAllUsers(2)
    print(f"[04.3] ALS Matrix Factorization RMSE (coldStartStrategy='drop'): {rmse:.4f}")
    print(top_recs.limit(3).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
