#!/usr/bin/env python3
"""06.5 Reference Solution — Spark 4.0+ ML Pipelines over Spark Connect (`SparkSession.builder.remote`, `TargetEncoder` & `Pipeline`)."""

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
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import Imputer, StandardScaler, StringIndexer, TargetEncoder, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import SparkSession


def solve_exercise() -> None:
    """Reference Solution for 06.5 — Spark 4.0+ ML Pipelines over Spark Connect."""
    spark = (
        SparkSession.builder.appName("Exercise_06_5")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )
    rows = [
        (1, "enterprise", 220.0, 24.0, 1.0),
        (2, "enterprise", 180.0, 18.0, 1.0),
        (3, "enterprise", None, 12.0, 1.0),
        (4, "smb", 25.0, 3.0, 0.0),
        (5, "smb", 19.0, None, 0.0),
        (6, "smb", 15.0, 1.0, 0.0),
    ]
    df = spark.createDataFrame(rows, ["account_id", "segment", "arr_k", "tenure_months", "retained"])
    train_df, _ = df.randomSplit([0.8, 0.2], seed=42)

    pipeline = Pipeline(
        stages=[
            Imputer(inputCols=["arr_k", "tenure_months"], outputCols=["arr_imp", "tenure_imp"]).setStrategy("median"),
            StringIndexer(inputCol="segment", outputCol="segment_idx", handleInvalid="keep"),
            TargetEncoder(inputCols=["segment_idx"], outputCols=["segment_te"], labelCol="retained", handleInvalid="keep"),
            VectorAssembler(inputCols=["arr_imp", "tenure_imp", "segment_te"], outputCol="raw_vec"),
            StandardScaler(inputCol="raw_vec", outputCol="features"),
            LogisticRegression(featuresCol="features", labelCol="retained", maxIter=20),
        ]
    )
    fitted = pipeline.fit(train_df)
    scored = fitted.transform(df).withColumn("prob_vec", vector_to_array("probability"))
    assert "prob_vec" in scored.columns
    print(f"[06.5] Reference Solution PASSED! Scored rows: {scored.count()}")
    spark.stop()


if __name__ == "__main__":
    solve_exercise()
