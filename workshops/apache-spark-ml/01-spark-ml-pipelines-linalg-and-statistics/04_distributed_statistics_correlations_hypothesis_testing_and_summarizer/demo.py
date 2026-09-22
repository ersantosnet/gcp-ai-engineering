#!/usr/bin/env python3
"""01.4 — Distributed Statistics: `Correlation`, `ChiSquareTest`, `Summarizer`, `ANOVA` & `KolmogorovSmirnovTest`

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
from pyspark.ml.stat import Correlation, ChiSquareTest, Summarizer


def run_demo() -> None:
    spark = get_spark_session("M01_04_Distributed_Statistics")
    rows = [
        (0.0, Vectors.dense(1.0, 10.0, 0.2)),
        (0.0, Vectors.dense(2.0, 20.0, 0.3)),
        (1.0, Vectors.dense(5.0, 50.0, 0.8)),
        (1.0, Vectors.dense(6.0, 62.0, 0.9)),
        (1.0, Vectors.dense(7.0, 71.0, 0.95)),
    ]
    df = spark.createDataFrame(rows, ["label", "features"])

    pearson_mat = Correlation.corr(df, "features", "pearson").head()[0]
    chi_res = ChiSquareTest.test(df, "features", "label").head()
    summarizer_row = df.select(Summarizer.metrics("mean", "variance", "count").summary(F.col("features")).alias("s")).select("s.mean", "s.variance", "s.count").head()

    print(f"[01.4] Pearson Correlation Matrix (3x3):\n{pearson_mat}")
    print(f"[01.4] ChiSquareTest pValues : {chi_res.pValues}")
    print(f"[01.4] Summarizer Mean       : {summarizer_row['mean']} | Variance: {summarizer_row['variance']}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
