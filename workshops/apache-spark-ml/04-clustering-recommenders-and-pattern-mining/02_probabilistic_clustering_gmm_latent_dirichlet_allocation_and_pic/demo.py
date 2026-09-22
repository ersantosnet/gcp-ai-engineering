#!/usr/bin/env python3
"""04.2 — Probabilistic Mixtures (`GaussianMixture`), Topic Modeling (`LDA`) & Graph Clustering (`PowerIterationClustering`)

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
from pyspark.ml.clustering import GaussianMixture, LDA, PowerIterationClustering


def run_demo() -> None:
    spark = get_spark_session("M04_02_GMM_LDA_and_PIC")
    vec_df = spark.createDataFrame(
        [
            (0, Vectors.dense([1.0, 2.0, 0.0])),
            (1, Vectors.dense([1.2, 2.1, 0.0])),
            (2, Vectors.dense([0.0, 1.0, 5.0])),
            (3, Vectors.dense([0.0, 1.2, 4.8])),
        ],
        ["id", "features"],
    )
    gmm = GaussianMixture(k=2, seed=42).fit(vec_df)
    lda = LDA(k=2, maxIter=15, seed=42).fit(vec_df)
    print(f"[04.2] GaussianMixture weights={gmm.weights} | LogLikelihood={gmm.summary.logLikelihood:.4f}")
    print(f"[04.2] LDA Topics description:")
    print(lda.describeTopics(maxTermsPerTopic=3).limit(2).toPandas().to_string(index=False))

    edges_df = spark.createDataFrame([(0, 1, 0.95), (1, 2, 0.1), (2, 3, 0.92)], ["src", "dst", "weight"])
    pic = PowerIterationClustering(k=2, maxIter=15, weightCol="weight")
    assignments = pic.assignClusters(edges_df)
    print("[04.2] PowerIterationClustering assignments:")
    print(assignments.orderBy("id").limit(4).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
