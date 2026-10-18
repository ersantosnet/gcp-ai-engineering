#!/usr/bin/env python3
"""01.2 — ML Data Sources (`LIBSVM`, `ImageSchema`), Model Persistence & Vector Functions (`vector_to_array`)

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

import tempfile
from pyspark.ml.linalg import Vectors
from pyspark.ml.feature import StandardScaler


def run_demo() -> None:
    spark = get_spark_session("M01_02_DataSources_and_Vector_Functions")
    raw_df = spark.createDataFrame(
        [(101, [10.0, 200.0, 0.5]), (102, [25.0, 450.0, 1.5]), (103, [40.0, 800.0, 2.5])],
        ["sensor_id", "raw_readings"],
    )
    vec_df = raw_df.withColumn("features", array_to_vector(F.col("raw_readings")))
    scaler = StandardScaler(inputCol="features", outputCol="scaled_features", withMean=True, withStd=True)
    scaler_model = scaler.fit(vec_df)

    with tempfile.TemporaryDirectory(prefix="spark_ml_model_") as tmp_dir:
        model_path = str(Path(tmp_dir) / "standard_scaler_model")
        scaler_model.write().overwrite().save(model_path)
        from pyspark.ml.feature import StandardScalerModel
        reloaded = StandardScalerModel.load(model_path)
        scored_df = reloaded.transform(vec_df).withColumn("scaled_array", vector_to_array(F.col("scaled_features")))
        print("[01.2] Persisted & Reloaded StandardScalerModel via MLWritable / MLReadable:")
        print(scored_df.select("sensor_id", "raw_readings", "scaled_array").limit(5).toPandas().to_string(index=False))

    spark.stop()


if __name__ == "__main__":
    run_demo()
