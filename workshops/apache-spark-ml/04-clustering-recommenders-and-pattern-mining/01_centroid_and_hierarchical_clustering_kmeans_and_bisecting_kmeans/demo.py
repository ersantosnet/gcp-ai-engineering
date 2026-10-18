#!/usr/bin/env python3
"""04.1 — Centroid & Hierarchical Divisive Clustering (`KMeans||` & `BisectingKMeans`)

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

from pyspark.ml.linalg import Vectors
from pyspark.ml.clustering import KMeans, BisectingKMeans
from pyspark.ml.evaluation import ClusteringEvaluator


def run_demo() -> None:
    spark = get_spark_session("M04_01_KMeans_and_BisectingKMeans")
    rows = [
        (1, Vectors.dense([1.0, 1.0])),
        (2, Vectors.dense([1.2, 0.9])),
        (3, Vectors.dense([0.8, 1.1])),
        (4, Vectors.dense([9.0, 9.0])),
        (5, Vectors.dense([8.8, 9.2])),
        (6, Vectors.dense([9.3, 8.9])),
    ]
    df = spark.createDataFrame(rows, ["id", "features"])

    km = KMeans(k=2, initMode="k-means||", seed=42).fit(df)
    bkm = BisectingKMeans(k=2, minDivisibleClusterSize=2, seed=42).fit(df)
    evaluator = ClusteringEvaluator(metricName="silhouette")

    km_sil = evaluator.evaluate(km.transform(df))
    bkm_sil = evaluator.evaluate(bkm.transform(df))
    print(f"[04.1] KMeans|| Silhouette={km_sil:.4f} | Training Cost={km.summary.trainingCost:.4f}")
    print(f"[04.1] BisectingKMeans Silhouette={bkm_sil:.4f} | Cluster Sizes={bkm.summary.clusterSizes}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
