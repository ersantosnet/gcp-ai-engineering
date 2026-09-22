#!/usr/bin/env python3
"""03.1 — Linear, Margin & Factorization Classifiers (`LogisticRegression`, `LinearSVC`, `NaiveBayes`, `FMClassifier`, `OneVsRest`)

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

from pyspark.ml.linalg import Vectors
from pyspark.ml.classification import LogisticRegression, LinearSVC, NaiveBayes, FMClassifier, OneVsRest


def run_demo() -> None:
    spark = get_spark_session("M03_01_Linear_and_Probabilistic_Classifiers")
    rows = [
        (0.0, Vectors.dense([1.0, 2.0, 0.5])),
        (0.0, Vectors.dense([1.5, 1.8, 0.4])),
        (1.0, Vectors.dense([6.0, 7.5, 2.5])),
        (1.0, Vectors.dense([7.0, 8.2, 3.1])),
        (0.0, Vectors.dense([1.2, 2.2, 0.6])),
        (1.0, Vectors.dense([6.5, 7.9, 2.8])),
    ]
    df = spark.createDataFrame(rows, ["label", "features"])

    lr = LogisticRegression(maxIter=25, regParam=0.05, elasticNetParam=0.5).fit(df)
    svc = LinearSVC(maxIter=25, regParam=0.05).fit(df)
    nb = NaiveBayes(smoothing=1.0, modelType="multinomial").fit(df)
    fm = FMClassifier(factorSize=2, maxIter=20, seed=42).fit(df)
    ovr = OneVsRest(classifier=LinearSVC(maxIter=15, regParam=0.1)).fit(df)

    print(f"[03.1] LogisticRegression Summary ROC-AUC : {lr.summary.areaUnderROC:.4f}")
    print(f"[03.1] LinearSVC coefficients             : {svc.coefficients}")
    print(f"[03.1] NaiveBayes class prior log-probs   : {nb.pi}")
    print(f"[03.1] FMClassifier pairwise factor shape : ({fm.factors.numRows}, {fm.factors.numCols}) | OneVsRest models: {len(ovr.models)}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
