#!/usr/bin/env python3
"""02.4 — Feature Selection (`ChiSqSelector`, `UnivariateFeatureSelector`) & Locality Sensitive Hashing (`MinHashLSH`, `BRP-LSH`)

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

from pyspark.ml.feature import (
    UnivariateFeatureSelector, BucketedRandomProjectionLSH, MinHashLSH
)
from pyspark.ml.linalg import Vectors


def run_demo() -> None:
    spark = get_spark_session("M02_04_FeatureSelection_and_LSH")
    rows = [
        (1, Vectors.dense([1.0, 10.0, 0.01, 0.02]), Vectors.sparse(6, [0, 1, 2], [1.0, 1.0, 1.0]), 0.0),
        (2, Vectors.dense([1.2, 11.0, 0.02, 0.01]), Vectors.sparse(6, [0, 1, 3], [1.0, 1.0, 1.0]), 0.0),
        (3, Vectors.dense([8.5, 90.0, 0.01, 0.03]), Vectors.sparse(6, [3, 4, 5], [1.0, 1.0, 1.0]), 1.0),
        (4, Vectors.dense([9.0, 95.0, 0.02, 0.02]), Vectors.sparse(6, [2, 4, 5], [1.0, 1.0, 1.0]), 1.0),
    ]
    df = spark.createDataFrame(rows, ["item_id", "cont_features", "sparse_tags", "label"])

    selector = UnivariateFeatureSelector(featuresCol="cont_features", outputCol="selected_features", labelCol="label")
    selector.setFeatureType("continuous").setLabelType("categorical").setSelectionMode("numTopFeatures").setSelectionThreshold(2)
    sel_model = selector.fit(df)
    sel_df = sel_model.transform(df)
    print(f"[02.4] UnivariateFeatureSelector top 2 indices: {sel_model.selectedFeatures}")

    brp = BucketedRandomProjectionLSH(inputCol="selected_features", outputCol="brp_hashes", bucketLength=4.0, numHashTables=2)
    brp_model = brp.fit(sel_df)
    nn_df = brp_model.approxNearestNeighbors(sel_df, Vectors.dense([1.1, 10.5]), numNearestNeighbors=2)
    print("[02.4] BucketedRandomProjectionLSH approxNearestNeighbors:")
    print(nn_df.select("item_id", "distCol").limit(4).toPandas().to_string(index=False))

    mh = MinHashLSH(inputCol="sparse_tags", outputCol="mh_hashes", numHashTables=2)
    mh_model = mh.fit(df)
    sim_pairs = mh_model.approxSimilarityJoin(df, df, threshold=0.8, distCol="jaccardDist").filter("datasetA.item_id < datasetB.item_id")
    print("[02.4] MinHashLSH approxSimilarityJoin pairs:")
    print(sim_pairs.select(F.col("datasetA.item_id").alias("item_a"), F.col("datasetB.item_id").alias("item_b"), "jaccardDist").limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
