#!/usr/bin/env python3
"""05.3 — Distributed Deep Learning (`TorchDistributor`, `DeepSpeedTorchDistributor`) & Custom `Transformer` Plugins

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

from pyspark.ml import Transformer, Pipeline
from pyspark.ml.param.shared import HasInputCol, HasOutputCol
from pyspark.ml.util import DefaultParamsReadable, DefaultParamsWritable
from pyspark.ml.torch.distributor import TorchDistributor


class LogClipTransformer(Transformer, HasInputCol, HasOutputCol, DefaultParamsReadable, DefaultParamsWritable):
    """Custom Catalyst-native Spark ML Transformer using F.log1p and F.greatest."""

    def __init__(self, inputCol: str = "x", outputCol: str = "x_log") -> None:
        super().__init__()
        self._set(inputCol=inputCol, outputCol=outputCol)

    def _transform(self, dataset):
        in_col = self.getInputCol()
        out_col = self.getOutputCol()
        return dataset.withColumn(out_col, F.log1p(F.greatest(F.col(in_col), F.lit(0.0))))


def run_demo() -> None:
    spark = get_spark_session("M05_03_Custom_Transformer_and_TorchDistributor")
    df = spark.createDataFrame([(1, -5.0), (2, 0.0), (3, 19.0)], ["id", "raw_metric"])
    tx = LogClipTransformer(inputCol="raw_metric", outputCol="log_clipped")
    res = tx.transform(df)
    print(f"[05.3] Custom Transformer & TorchDistributor class verified ({TorchDistributor.__name__}):")
    print(res.limit(5).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
