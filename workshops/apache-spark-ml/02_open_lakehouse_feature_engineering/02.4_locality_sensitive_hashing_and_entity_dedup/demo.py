"""Lesson 02.4 Demo — Distributed Text, DCT & LSH Entity Deduplication (`MinHashLSH` & `BucketedRandomProjectionLSH`)."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from typing import Any

from pyspark.ml import Pipeline
from pyspark.ml.feature import (
    DCT,
    IDF,
    BucketedRandomProjectionLSH,
    CountVectorizer,
    HashingTF,
    MinHashLSH,
    NGram,
    RegexTokenizer,
    StopWordsRemover,
    Tokenizer,
    VectorAssembler,
    Word2Vec,
)
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_4_lsh_dedup"


def build_text_and_lsh_stages(
    *,
    num_hash_features: int = 128,
    num_hash_tables: int = 3,
    bucket_length: float = 1.5,
) -> dict[str, list[Any]]:
    """Construct the text/shingle/DCT feature stages and both LSH estimators."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    ws_tokenizer = Tokenizer(inputCol="entity_text", outputCol="ws_tokens")
    regex_tokenizer = RegexTokenizer(
        inputCol="entity_text",
        outputCol="raw_tokens",
        pattern="\\W+",
        minTokenLength=2,
    )
    from pyspark.sql import SparkSession

    if SparkSession.getActiveSession() is not None:
        try:
            remover = StopWordsRemover(inputCol="raw_tokens", outputCol="clean_tokens")
        except AssertionError:
            remover = StopWordsRemover.__new__(StopWordsRemover)
            remover._java_obj = None
    else:
        remover = StopWordsRemover.__new__(StopWordsRemover)
        remover._java_obj = None
    bigram = NGram(n=2, inputCol="clean_tokens", outputCol="shingles")
    count_vec = CountVectorizer(
        inputCol="clean_tokens",
        outputCol="tf_counts",
        vocabSize=128,
        minDF=1.0,
    )
    hashing_tf = HashingTF(
        inputCol="shingles",
        outputCol="binary_shingles",
        numFeatures=num_hash_features,
        binary=True,
    )
    idf = IDF(inputCol="tf_counts", outputCol="tfidf_features", minDocFreq=1)
    word2vec = Word2Vec(
        vectorSize=8,
        minCount=1,
        numPartitions=1,
        stepSize=0.025,
        maxIter=5,
        seed=42,
        inputCol="clean_tokens",
        outputCol="w2v_embedding",
    )
    signal_assembler = VectorAssembler(
        inputCols=["q1_spend", "q2_spend", "q3_spend", "q4_spend"],
        outputCol="spend_trajectory",
        handleInvalid="keep",
    )
    dct = DCT(inverse=False, inputCol="spend_trajectory", outputCol="dct_spectrum")
    dense_assembler = VectorAssembler(
        inputCols=["w2v_embedding", "dct_spectrum"],
        outputCol="dense_entity_vec",
        handleInvalid="keep",
    )

    minhash_lsh = MinHashLSH(
        inputCol="binary_shingles",
        outputCol="minhash_buckets",
        numHashTables=num_hash_tables,
        seed=42,
    )
    brp_lsh = BucketedRandomProjectionLSH(
        inputCol="dense_entity_vec",
        outputCol="brp_buckets",
        bucketLength=bucket_length,
        numHashTables=num_hash_tables,
        seed=42,
    )
    return {
        "feature_stages": [
            ws_tokenizer,
            regex_tokenizer,
            remover,
            bigram,
            count_vec,
            hashing_tf,
            idf,
            word2vec,
            signal_assembler,
            dct,
            dense_assembler,
        ],
        "lsh_estimators": [minhash_lsh, brp_lsh],
    }


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 02.4 LSH entity deduplication."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    components = build_text_and_lsh_stages()
    feat_names = [type(s).__name__ for s in components["feature_stages"]]
    lsh_names = [type(s).__name__ for s in components["lsh_estimators"]]

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "biglake_catalog": cfg.biglake_catalog,
        "bq_dataset": cfg.bq_dataset,
        "feature_stages": feat_names,
        "lsh_estimators": lsh_names,
        "lsh_queries": ["approxSimilarityJoin", "approxNearestNeighbors"],
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 02.4 Dry-Run] project={summary['project']} "
            f"| catalog={cfg.biglake_catalog} | lsh={', '.join(lsh_names)}"
        )
        print(f"  Feature stages ({len(feat_names)}): {', '.join(feat_names)}")
        print("  Supported LSH ops   : approxSimilarityJoin, approxNearestNeighbors")
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 02.4 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return summary

    spark = get_spark_session(
        "m02-04-lsh-entity-dedup",
        session_key="m02-04-lsh",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        orders_df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.ecommerce_orders")
            .limit(400)
            .withColumn(
                "entity_text",
                F.concat_ws(
                    " ",
                    F.lit("merchant"),
                    F.coalesce(F.col("status"), F.lit("complete")),
                    F.lit("category"),
                    (F.col("product_id") % F.lit(25)).cast("string"),
                    F.lit("region"),
                    (F.col("user_id") % F.lit(12)).cast("string"),
                ),
            )
            .withColumn("q1_spend", F.coalesce(F.col("sale_price").cast("double"), F.lit(20.0)))
            .withColumn("q2_spend", F.col("q1_spend") * F.lit(1.08))
            .withColumn("q3_spend", F.col("q1_spend") * F.lit(0.95))
            .withColumn("q4_spend", F.col("q1_spend") * F.lit(1.15))
        )

        feat_model = Pipeline(stages=components["feature_stages"]).fit(orders_df)
        featurized_df = feat_model.transform(orders_df)

        # Guard against all-zero sparse shingle vectors before MinHashLSH
        nonzero_df = featurized_df.withColumn(
            "shingle_sum",
            F.expr("aggregate( transform(vector_to_array(binary_shingles), x -> x), 0D, (acc, x) -> acc + x )"),
        ).filter(F.col("shingle_sum") > F.lit(0.0))

        minhash_est, brp_est = components["lsh_estimators"]
        minhash_model = minhash_est.fit(nonzero_df)
        brp_model = brp_est.fit(nonzero_df)

        jaccard_pairs = (
            minhash_model.approxSimilarityJoin(nonzero_df, nonzero_df, 0.45, distCol="jaccard_dist")
            .filter(F.col("datasetA.order_id") < F.col("datasetB.order_id"))
        )
        sample_key_row = nonzero_df.select("dense_entity_vec", vector_to_array("dense_entity_vec")).first()
        knn_df = brp_model.approxNearestNeighbors(
            nonzero_df,
            sample_key_row["dense_entity_vec"],
            5,
            distCol="euclidean_dist",
        )
        summary["jaccard_candidate_pairs"] = int(jaccard_pairs.count())
        summary["brp_top_k_neighbors"] = int(knn_df.count())
        print(
            f"[Lesson 02.4 Live] jaccard_pairs={summary['jaccard_candidate_pairs']} "
            f"| brp_knn={summary['brp_top_k_neighbors']}"
        )
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate LSH stages offline")
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
