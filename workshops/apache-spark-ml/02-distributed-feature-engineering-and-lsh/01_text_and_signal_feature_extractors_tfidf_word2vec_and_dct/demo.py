#!/usr/bin/env python3
"""02.1 — Text & Signal Feature Extractors (`Tokenizer`, `StopWordsRemover`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`)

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
from pyspark.ml.feature import RegexTokenizer, StopWordsRemover, NGram, HashingTF, IDF, Word2Vec, DCT
from pyspark.ml.linalg import Vectors


def run_demo() -> None:
    spark = get_spark_session("M02_01_Text_and_Signal_Extractors")
    docs = [
        (1, "Spark ML pipelines accelerate distributed feature engineering on Dataproc", Vectors.dense([1.0, 2.0, 3.0, 4.0])),
        (2, "PySpark HashingTF and IDF extract sparse lexical representations at scale", Vectors.dense([4.0, 3.0, 2.0, 1.0])),
        (3, "Word2Vec learns dense distributed embeddings over tokenized sequences", Vectors.dense([2.0, 4.0, 2.0, 4.0])),
        (4, "Discrete cosine transform DCT compresses continuous sensor signal waveforms", Vectors.dense([5.0, 1.0, 5.0, 1.0])),
    ]
    df = spark.createDataFrame(docs, ["doc_id", "raw_text", "signal_vec"])

    tokenizer = RegexTokenizer(inputCol="raw_text", outputCol="tokens", pattern="\\W+")
    remover = StopWordsRemover(inputCol="tokens", outputCol="filtered_tokens")
    ngram = NGram(n=2, inputCol="filtered_tokens", outputCol="bigrams")
    hashing_tf = HashingTF(inputCol="filtered_tokens", outputCol="raw_tf", numFeatures=32)
    idf = IDF(inputCol="raw_tf", outputCol="tfidf_features", minDocFreq=1)
    w2v = Word2Vec(vectorSize=4, minCount=1, inputCol="filtered_tokens", outputCol="w2v_embedding", seed=42)
    dct = DCT(inverse=False, inputCol="signal_vec", outputCol="dct_freq_vec")

    model = Pipeline(stages=[tokenizer, remover, ngram, hashing_tf, idf, w2v, dct]).fit(df)
    transformed = model.transform(df).withColumn("w2v_arr", vector_to_array("w2v_embedding")).withColumn("dct_arr", vector_to_array("dct_freq_vec"))
    print("[02.1] Extracted Bigrams, TF-IDF, Word2Vec & DCT Frequency Vectors:")
    print(transformed.select("doc_id", "bigrams", "w2v_arr", "dct_arr").limit(4).toPandas().to_string(index=False))
    spark.stop()


if __name__ == "__main__":
    run_demo()
