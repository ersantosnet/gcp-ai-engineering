#!/usr/bin/env python3
"""06.2 — RDD `pyspark.mllib` Classifiers, Regressors, Decision Trees & Ensembles (`SVMWithSGD`, `RandomForest`, `GradientBoostedTrees`)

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

from pyspark.mllib.linalg import Vectors as OldVectors
from pyspark.mllib.regression import LabeledPoint
from pyspark.mllib.stat import Statistics
from pyspark.ml.linalg import Vectors as NewVectors


def run_demo() -> None:
    spark = get_spark_session("M06_RDD_MLlib_and_Migration")
    sc = spark.sparkContext
    rdd = sc.parallelize([
        LabeledPoint(0.0, OldVectors.dense([1.0, 2.0, 0.1])),
        LabeledPoint(0.0, OldVectors.dense([1.5, 1.8, 0.2])),
        LabeledPoint(1.0, OldVectors.dense([5.0, 8.0, 0.9])),
        LabeledPoint(1.0, OldVectors.dense([6.0, 9.0, 0.85])),
    ])
    vec_rdd = rdd.map(lambda lp: lp.features)
    summary = Statistics.colStats(vec_rdd)
    print(f"[06.2] RDD MLlib colStats Mean: {summary.mean()} | Variance: {summary.variance()}")

    # Migrate RDD[LabeledPoint] -> DataFrame with pyspark.ml.linalg.Vector via .asML()
    migrated_rows = [(float(lp.label), lp.features.asML()) for lp in rdd.collect()]
    ml_df = spark.createDataFrame(migrated_rows, ["label", "features"])
    print(f"[06.2] Migrated pyspark.ml DataFrame count: {ml_df.count()}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
