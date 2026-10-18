#!/usr/bin/env python3
"""04.4 — Frequent Pattern Mining (`FPGrowth` Association Rules & Sequential `PrefixSpan`)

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

from pyspark.ml.fpm import FPGrowth, PrefixSpan


def run_demo() -> None:
    spark = get_spark_session("M04_04_FPGrowth_and_PrefixSpan")
    baskets = spark.createDataFrame(
        [
            (1, ["bigquery", "spark", "iceberg"]),
            (2, ["bigquery", "spark", "vertex_ai"]),
            (3, ["bigquery", "spark"]),
            (4, ["spark", "iceberg", "vertex_ai"]),
        ],
        ["tx_id", "items"],
    )
    fp = FPGrowth(itemsCol="items", minSupport=0.5, minConfidence=0.6).fit(baskets)
    print("[04.4] FPGrowth Frequent Itemsets:")
    print(fp.freqItemsets.limit(5).toPandas().to_string(index=False))
    print("[04.4] FPGrowth Association Rules (Lift & Confidence):")
    print(fp.associationRules.select("antecedent", "consequent", "confidence", "lift").limit(5).toPandas().to_string(index=False))

    seq_df = spark.createDataFrame(
        [([[1, 2], [3]],), ([[1], [3, 2], [1, 2]],), ([[1, 2], [5]],), ([[6]],)],
        ["sequence"],
    )
    ps = PrefixSpan(minSupport=0.5, maxPatternLength=3)
    print("[04.4] PrefixSpan Frequent Sequential Patterns:")
    print(ps.findFrequentSequentialPatterns(seq_df).limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
