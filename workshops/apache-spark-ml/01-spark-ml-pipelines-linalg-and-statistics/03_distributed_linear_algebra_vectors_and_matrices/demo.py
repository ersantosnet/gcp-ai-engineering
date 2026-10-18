#!/usr/bin/env python3
"""01.3 — Linear Algebra in `pyspark.ml.linalg` (`DenseVector`, `SparseVector`, `DenseMatrix`, `SparseMatrix`)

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

from pyspark.ml.linalg import Vectors, Matrices, DenseVector, SparseVector


def run_demo() -> None:
    spark = get_spark_session("M01_03_LinAlg_Vectors_and_Matrices")
    dense_v = Vectors.dense([1.5, 0.0, 3.2, 0.0, 4.5])
    sparse_v = Vectors.sparse(5, [0, 2, 4], [1.5, 3.2, 4.5])
    sq_dist = Vectors.squared_distance(dense_v, sparse_v)
    dot_val = float(dense_v.dot(sparse_v))

    dense_mat = Matrices.dense(2, 3, [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    sparse_mat = Matrices.sparse(2, 3, [0, 1, 2, 3], [0, 1, 0], [1.0, 4.0, 5.0])

    print(f"[01.3] DenseVector == SparseVector squared distance: {sq_dist:.6f} | Dot product: {dot_val:.4f}")
    print(f"[01.3] DenseMatrix shape: ({dense_mat.numRows}, {dense_mat.numCols}) | SparseMatrix non-zeros: {len(sparse_mat.values)}")

    df = spark.createDataFrame([(1, dense_v), (2, sparse_v)], ["vec_id", "features"])
    print(df.withColumn("as_array", vector_to_array("features")).select("vec_id", "as_array").limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
