#!/usr/bin/env python3
"""05.1 — Comprehensive Model Evaluators (`Binary`, `Multiclass`, `Regression`, `Clustering`, `Multilabel`, `Ranking`)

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
from pyspark.ml.evaluation import (
    BinaryClassificationEvaluator, MulticlassClassificationEvaluator,
    RegressionEvaluator, RankingEvaluator, MultilabelClassificationEvaluator
)


def run_demo() -> None:
    spark = get_spark_session("M05_01_Comprehensive_Model_Evaluators")
    bin_df = spark.createDataFrame(
        [(1.0, 1.0, Vectors.dense([0.1, 0.9])), (0.0, 0.0, Vectors.dense([0.85, 0.15])), (1.0, 0.0, Vectors.dense([0.6, 0.4]))],
        ["label", "prediction", "rawPrediction"],
    )
    roc_auc = BinaryClassificationEvaluator(metricName="areaUnderROC").evaluate(bin_df)
    pr_auc = BinaryClassificationEvaluator(metricName="areaUnderPR").evaluate(bin_df)
    f1 = MulticlassClassificationEvaluator(metricName="f1").evaluate(bin_df)
    rmse = RegressionEvaluator(metricName="rmse").evaluate(bin_df)

    rank_df = spark.createDataFrame([([1.0, 2.0, 3.0], [1.0, 3.0])], ["prediction", "label"])
    ndcg = RankingEvaluator(metricName="ndcgAtK", k=2).evaluate(rank_df)
    mlab_f1 = MultilabelClassificationEvaluator(metricName="f1Measure").evaluate(rank_df)

    print(f"[05.1] Binary ROC-AUC={roc_auc:.4f} | PR-AUC={pr_auc:.4f} | Multiclass F1={f1:.4f}")
    print(f"[05.1] Regression RMSE={rmse:.4f} | Ranking NDCG@2={ndcg:.4f} | Multilabel F1={mlab_f1:.4f}")
    spark.stop()


if __name__ == "__main__":
    run_demo()
