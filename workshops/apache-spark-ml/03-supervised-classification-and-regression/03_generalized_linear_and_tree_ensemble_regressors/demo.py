#!/usr/bin/env python3
"""03.3 — Linear, Generalized Linear (`GLR`) & Tree Ensemble Regressors (`LinearRegression`, `GBTRegressor`, `FMRegressor`)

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
from pyspark.ml.regression import (
    LinearRegression, GeneralizedLinearRegression, RandomForestRegressor, GBTRegressor, FMRegressor
)


def run_demo() -> None:
    spark = get_spark_session("M03_03_GLM_and_Tree_Regressors")
    rows = [
        (12.5, Vectors.dense([1.0, 2.0])),
        (18.0, Vectors.dense([1.5, 3.0])),
        (45.0, Vectors.dense([4.0, 7.5])),
        (62.0, Vectors.dense([5.5, 9.5])),
        (25.0, Vectors.dense([2.2, 4.1])),
    ]
    df = spark.createDataFrame(rows, ["label", "features"])

    lr = LinearRegression(loss="huber", regParam=0.1, maxIter=25).fit(df)
    glr = GeneralizedLinearRegression(family="gamma", link="log", maxIter=25, regParam=0.05).fit(df)
    rf_reg = RandomForestRegressor(numTrees=10, maxDepth=3, seed=42).fit(df)
    gbt_reg = GBTRegressor(maxIter=10, maxDepth=3, seed=42).fit(df)
    fm_reg = FMRegressor(factorSize=2, maxIter=20, seed=42).fit(df)

    print(f"[03.3] Huber LinearRegression RMSE: {lr.summary.rootMeanSquaredError:.4f}")
    print(f"[03.3] Gamma-Log GLR AIC          : {glr.summary.aic:.4f} | Deviance: {glr.summary.deviance:.4f}")
    print(f"[03.3] GBTRegressor featureImportances: {gbt_reg.featureImportances} | FMRegressor intercept: {fm_reg.intercept:.4f}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
