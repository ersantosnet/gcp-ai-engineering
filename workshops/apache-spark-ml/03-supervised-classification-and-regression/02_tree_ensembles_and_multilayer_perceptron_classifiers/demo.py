#!/usr/bin/env python3
"""03.2 — Distributed Tree Ensembles (`DecisionTree`, `RandomForest`, `GBTClassifier`) & `MultilayerPerceptronClassifier`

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
from pyspark.ml.classification import (
    DecisionTreeClassifier, RandomForestClassifier, GBTClassifier, MultilayerPerceptronClassifier
)


def run_demo() -> None:
    spark = get_spark_session("M03_02_Tree_Ensembles_and_MLP_Classifiers")
    rows = [
        (0.0, Vectors.dense([0.1, 0.2, 0.1])),
        (0.0, Vectors.dense([0.2, 0.1, 0.3])),
        (1.0, Vectors.dense([0.9, 0.8, 0.9])),
        (1.0, Vectors.dense([0.8, 0.9, 0.85])),
        (0.0, Vectors.dense([0.15, 0.25, 0.2])),
        (1.0, Vectors.dense([0.85, 0.88, 0.92])),
    ]
    df = spark.createDataFrame(rows, ["label", "features"])

    dt = DecisionTreeClassifier(maxDepth=3, seed=42).fit(df)
    rf = RandomForestClassifier(numTrees=10, maxDepth=3, seed=42).fit(df)
    gbt = GBTClassifier(maxIter=10, maxDepth=3, seed=42).fit(df)
    mlp = MultilayerPerceptronClassifier(layers=[3, 5, 2], maxIter=40, blockSize=2, seed=42).fit(df)

    print(f"[03.2] DecisionTree depth={dt.depth} | RF featureImportances={rf.featureImportances}")
    print(f"[03.2] GBT numTrees={gbt.getNumTrees} | MLP weights count={len(mlp.weights)}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
