#!/usr/bin/env python3
"""01.1 — Spark ML Overview, DataFrames & Pipeline Architecture (`Estimator`, `Transformer`, `ParamMap`)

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
from pyspark.ml.feature import Imputer, VectorAssembler, StandardScaler
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.evaluation import BinaryClassificationEvaluator


def run_demo() -> None:
    spark = get_spark_session("M01_01_Pipeline_Architecture")
    data = [
        (1, 25.0, 42000.0, 0.12, 0),
        (2, 38.0, 88000.0, 0.05, 0),
        (3, None, 31000.0, 0.78, 1),
        (4, 29.0, None, 0.82, 1),
        (5, 52.0, 115000.0, 0.04, 0),
        (6, 22.0, 27000.0, 0.91, 1),
        (7, 45.0, 94000.0, 0.09, 0),
        (8, 31.0, 36000.0, 0.85, 1),
        (9, 60.0, 130000.0, 0.03, 0),
        (10, 26.0, 29000.0, 0.88, 1),
    ]
    df = spark.createDataFrame(data, ["account_id", "age", "income_usd", "utilization_ratio", "label"])

    # Strict Leakage-Free Split BEFORE fitting any Estimator
    train_df, test_df = df.randomSplit([0.7, 0.3], seed=42)

    imputer = Imputer(inputCols=["age", "income_usd"], outputCols=["age_imp", "income_imp"]).setStrategy("median")
    assembler = VectorAssembler(inputCols=["age_imp", "income_imp", "utilization_ratio"], outputCol="raw_features")
    scaler = StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True)
    lr = LogisticRegression(featuresCol="features", labelCol="label", maxIter=25, regParam=0.05)

    pipeline = Pipeline(stages=[imputer, assembler, scaler, lr])
    pipeline_model = pipeline.fit(train_df)

    predictions = pipeline_model.transform(test_df).withColumn("prob_array", vector_to_array(F.col("probability")))
    evaluator = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
    auc = evaluator.evaluate(predictions)

    print(f"[01.1] Fitted Pipeline stages: {[type(s).__name__ for s in pipeline_model.stages]}")
    print(f"[01.1] Held-out Test ROC-AUC : {auc:.4f}")
    summary_pd = predictions.select("account_id", "label", "prediction", F.col("prob_array")[1].alias("p_default")).limit(10).toPandas()
    print(summary_pd.to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
