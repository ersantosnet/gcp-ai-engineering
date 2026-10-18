#!/usr/bin/env python3
"""02.3 — Vector Assembly, `SQLTransformer`, `RFormula`, `VectorSizeHint` & Dimensionality Reduction (`PCA`)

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
from pyspark.ml.feature import SQLTransformer, RFormula, VectorSizeHint, PCA


def run_demo() -> None:
    spark = get_spark_session("M02_03_SQLTransformer_RFormula_and_PCA")
    df = spark.createDataFrame(
        [
            (1, "us-east", 100.0, 20.0, 5.0, 1.0),
            (2, "us-west", 220.0, 45.0, 12.0, 1.0),
            (3, "eu-west", 40.0, 8.0, 1.5, 0.0),
            (4, "us-east", 55.0, 11.0, 2.0, 0.0),
            (5, "eu-west", 310.0, 62.0, 15.0, 1.0),
            (6, "us-west", 35.0, 7.0, 1.0, 0.0),
        ],
        ["host_id", "region", "cpu_ms", "mem_gb", "io_ops", "anomaly"],
    )

    sql_tx = SQLTransformer(
        statement="SELECT *, (cpu_ms / (mem_gb + 1.0)) AS cpu_per_gb, log1p(io_ops) AS log_io FROM __THIS__"
    )
    rformula = RFormula(
        formula="anomaly ~ region + cpu_ms + mem_gb + cpu_per_gb + log_io",
        featuresCol="assembled_features",
        labelCol="label",
        handleInvalid="keep",
    )
    pca = PCA(k=2, inputCol="assembled_features", outputCol="pca_features")

    model = Pipeline(stages=[sql_tx, rformula, pca]).fit(df)
    pca_stage = model.stages[-1]
    out = model.transform(df).withColumn("pca_coords", vector_to_array("pca_features"))
    print(f"[02.3] PCA(k=2) Explained Variance Ratio: {pca_stage.explainedVariance}")
    print(out.select("host_id", "region", "cpu_per_gb", "pca_coords").limit(6).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
