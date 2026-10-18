#!/usr/bin/env python3
"""03.4 — Survival Analysis (`AFTSurvivalRegression`) & Monotonic Calibration (`IsotonicRegression`)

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
from pyspark.ml.regression import AFTSurvivalRegression, IsotonicRegression


def run_demo() -> None:
    spark = get_spark_session("M03_04_Survival_AFT_and_Isotonic_Regression")
    aft_rows = [
        (120.0, 1.0, Vectors.dense([1.5, 0.2])),
        (240.0, 0.0, Vectors.dense([0.5, 0.1])),
        (65.0, 1.0, Vectors.dense([3.2, 0.8])),
        (310.0, 0.0, Vectors.dense([0.2, 0.05])),
        (90.0, 1.0, Vectors.dense([2.4, 0.6])),
    ]
    aft_df = spark.createDataFrame(aft_rows, ["label", "censor", "features"])
    aft = AFTSurvivalRegression(quantileProbabilities=[0.1, 0.5, 0.9], quantilesCol="quantiles").fit(aft_df)
    aft_out = aft.transform(aft_df).withColumn("quantile_arr", vector_to_array("quantiles"))
    print(f"[03.4] AFTSurvivalRegression Scale={aft.scale:.4f} | Intercept={aft.intercept:.4f}")
    print(aft_out.select("label", "censor", "prediction", "quantile_arr").limit(5).toPandas().to_string(index=False))

    iso_df = spark.createDataFrame([(0.1, 0.15), (0.2, 0.12), (0.5, 0.48), (0.8, 0.85), (0.9, 0.82)], ["label", "features"])
    iso_model = IsotonicRegression(isotonic=True).fit(iso_df)
    print(f"[03.4] IsotonicRegression Monotonic Boundaries: {iso_model.boundaries} -> Predictions: {iso_model.predictions}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
