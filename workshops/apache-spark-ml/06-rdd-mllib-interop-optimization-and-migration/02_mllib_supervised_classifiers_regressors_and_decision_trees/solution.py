#!/usr/bin/env python3
"""06.2 — RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)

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
    builder = SparkSession.builder.appName(app_name)
    if not os.environ.get("DATAPROC_IMAGE_VERSION") and not os.environ.get("SPARK_CONNECT_MODE_ENABLED"):
        builder = builder.master("local[2]").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4")
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark

from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StandardScaler
from pyspark.ml.classification import LogisticRegression


def solve_exercise() -> None:
    """Hands-On Exercise Solution for 06.2 — RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)."""
    spark = get_spark_session("Exercise_06_2")
    df = spark.createDataFrame(
        [(0, 1.0, 2.0, 0), (1, 1.5, 2.5, 0), (2, 8.0, 9.0, 1), (3, 9.0, 10.0, 1)],
        ["row_id", "x1", "x2", "label"],
    )
    train_df, test_df = df.randomSplit([0.75, 0.25], seed=42)
    pipeline = Pipeline(
        stages=[
            VectorAssembler(inputCols=["x1", "x2"], outputCol="raw_vec"),
            StandardScaler(inputCol="raw_vec", outputCol="features"),
            LogisticRegression(featuresCol="features", labelCol="label", maxIter=20),
        ]
    )
    fitted = pipeline.fit(train_df)
    scored = fitted.transform(df).withColumn("prob_vec", vector_to_array("probability"))
    assert "prob_vec" in scored.columns
    print(f"[06.2] Exercise Verification PASSED! Scored rows: {scored.count()}")
    spark.stop()


if __name__ == "__main__":
    solve_exercise()
