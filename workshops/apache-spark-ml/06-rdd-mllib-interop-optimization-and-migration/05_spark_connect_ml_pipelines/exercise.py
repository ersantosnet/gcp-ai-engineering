#!/usr/bin/env python3
"""06.5 Exercise — Spark 4.0+ ML Pipelines over Spark Connect (`SparkSession.builder.remote`, `TargetEncoder` & `Pipeline`)."""

from __future__ import annotations

import os
import sys

if not os.environ.get("DATAPROC_IMAGE_VERSION"):
    if not os.environ.get("JAVA_HOME"):
        for _jdk in (
            "/usr/lib/jvm/java-25-openjdk-amd64",
            "/usr/lib/jvm/java-21-openjdk-amd64",
            "/usr/lib/jvm/java-17-openjdk-amd64",
        ):
            if os.path.exists(_jdk):
                os.environ["JAVA_HOME"] = _jdk
                break
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import Imputer, StandardScaler, StringIndexer, TargetEncoder, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import SparkSession


def solve_exercise() -> None:
    """TODO: Build a Spark Connect-safe Pipeline (without touching `spark.sparkContext`) that:
    1. Imputes `arr_k` and `tenure_months` with median strategy.
    2. Encodes `segment` with `StringIndexer` + `TargetEncoder`.
    3. Assembles and scales features into `features` and fits `LogisticRegression`.
    4. Unpacks `probability` into `prob_vec` via `vector_to_array`.
    """
    # TODO: Implement `solve_exercise` (see solution.py for the reference implementation).
    raise NotImplementedError("TODO: Implement solve_exercise in exercise.py")


if __name__ == "__main__":
    solve_exercise()
