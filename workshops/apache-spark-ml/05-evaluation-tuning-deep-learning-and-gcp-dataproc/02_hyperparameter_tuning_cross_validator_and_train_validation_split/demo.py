#!/usr/bin/env python3
"""05.2 — Hyperparameter Tuning at Scale (`ParamGridBuilder`, `CrossValidator`, `TrainValidationSplit`, `parallelism`)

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
from pyspark.ml.tuning import ParamGridBuilder, CrossValidator, TrainValidationSplit
from pyspark.ml.evaluation import BinaryClassificationEvaluator


def run_demo() -> None:
    spark = get_spark_session("M05_02_CrossValidator_and_TrainValidationSplit")
    rows = [
        (1.0, 10.0, 0.9, 0), (0.0, 1.2, 0.1, 0),
        (1.0, 9.5, 0.85, 1), (0.0, 1.5, 0.15, 1),
        (1.0, 8.8, 0.82, 0), (0.0, 0.9, 0.12, 0),
        (1.0, 9.2, 0.88, 1), (0.0, 1.1, 0.14, 1),
    ]
    df = spark.createDataFrame(rows, ["label", "x1", "x2", "fold_id"])

    assembler = VectorAssembler(inputCols=["x1", "x2"], outputCol="raw_vec")
    scaler = StandardScaler(inputCol="raw_vec", outputCol="features")
    lr = LogisticRegression(featuresCol="features", labelCol="label", maxIter=20)
    pipeline = Pipeline(stages=[assembler, scaler, lr])

    param_grid = (
        ParamGridBuilder()
        .addGrid(lr.regParam, [0.01, 0.2])
        .addGrid(lr.elasticNetParam, [0.0, 0.5])
        .build()
    )
    evaluator = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
    cv = CrossValidator(
        estimator=pipeline,
        estimatorParamMaps=param_grid,
        evaluator=evaluator,
        numFolds=2,
        foldCol="fold_id",
        parallelism=2,
        seed=42,
    )
    cv_model = cv.fit(df)

    tvs = TrainValidationSplit(estimator=pipeline, estimatorParamMaps=param_grid, evaluator=evaluator, trainRatio=0.75, seed=42)
    tvs_model = tvs.fit(df)

    print(f"[05.2] CrossValidator avgMetrics: {cv_model.avgMetrics} | stdMetrics: {cv_model.stdMetrics}")
    print(f"[05.2] TrainValidationSplit validationMetrics: {tvs_model.validationMetrics}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
