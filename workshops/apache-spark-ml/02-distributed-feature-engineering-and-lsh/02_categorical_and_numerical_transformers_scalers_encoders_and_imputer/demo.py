#!/usr/bin/env python3
"""02.2 — Categorical & Numerical Transformers (`StringIndexer`, `OneHotEncoder`, `TargetEncoder`, `Scalers`, `Imputer`)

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
from pyspark.ml.feature import (
    Imputer, StringIndexer, OneHotEncoder, TargetEncoder,
    VectorAssembler, RobustScaler, QuantileDiscretizer, PolynomialExpansion
)


def run_demo() -> None:
    spark = get_spark_session("M02_02_Categorical_and_Numerical_Transformers")
    rows = [
        (1, "enterprise", 120.0, 15.0, 1.0),
        (2, "enterprise", None, 18.0, 1.0),
        (3, "smb", 30.0, 4.0, 0.0),
        (4, "smb", 45.0, None, 0.0),
        (5, "consumer", 12.0, 1.5, 0.0),
        (6, "consumer", 18.0, 2.0, 1.0),
        (7, "enterprise", 250.0, 22.0, 1.0),
        (8, "smb", 38.0, 5.0, 0.0),
    ]
    df = spark.createDataFrame(rows, ["id", "segment", "spend", "tenure", "label"])
    train_df, test_df = df.randomSplit([0.75, 0.25], seed=42)

    imputer = Imputer(inputCols=["spend", "tenure"], outputCols=["spend_imp", "tenure_imp"]).setStrategy("median")
    indexer = StringIndexer(inputCol="segment", outputCol="segment_idx", handleInvalid="keep")
    ohe = OneHotEncoder(inputCols=["segment_idx"], outputCols=["segment_ohe"])
    te = TargetEncoder(inputCols=["segment_idx"], outputCols=["segment_te"], labelCol="label", handleInvalid="keep")
    discretizer = QuantileDiscretizer(numBuckets=3, inputCol="spend_imp", outputCol="spend_bucket", handleInvalid="keep")
    assembler = VectorAssembler(inputCols=["spend_imp", "tenure_imp", "segment_te", "spend_bucket"], outputCol="raw_vec")
    scaler = RobustScaler(inputCol="raw_vec", outputCol="scaled_vec", withCentering=True, withScaling=True)
    poly = PolynomialExpansion(degree=2, inputCol="scaled_vec", outputCol="poly_features")

    fitted = Pipeline(stages=[imputer, indexer, ohe, te, discretizer, assembler, scaler, poly]).fit(train_df)
    out = fitted.transform(df).withColumn("scaled_arr", vector_to_array("scaled_vec"))
    print("[02.2] Leakage-Free Imputer + StringIndexer + OHE + TargetEncoder + RobustScaler + PolynomialExpansion:")
    print(out.select("id", "segment", "segment_te", "spend_bucket", "scaled_arr").limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
