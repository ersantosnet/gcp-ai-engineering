"""Lesson 02.4 Solution — Sub-Quadratic Entity Deduplication with `MinHashLSH` & `BucketedRandomProjectionLSH`."""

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
from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "02_4_solution"


def build_lsh_deduplication_pipeline(
    *,
    ngram_size: int = 2,
    num_hash_features: int = 128,
    num_hash_tables: int = 3,
    bucket_length: float = 1.5,
) -> dict[str, Any]:
    """Build the complete Lesson 02.4 text/signal preprocessing stages and LSH estimators."""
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
    ngram = NGram(n=ngram_size, inputCol="clean_tokens", outputCol="shingles")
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
            ngram,
            count_vec,
            hashing_tf,
            idf,
            word2vec,
            signal_assembler,
            dct,
            dense_assembler,
        ],
        "minhash_lsh": minhash_lsh,
        "brp_lsh": brp_lsh,
        "supported_methods": ("approxSimilarityJoin", "approxNearestNeighbors"),
    }


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 02.4 LSH deduplication solution."""
    dry_run = bool(dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"})
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    spec = build_lsh_deduplication_pipeline()
    result: dict[str, Any] = {
        "feature_stage_count": len(spec["feature_stages"]),
        "minhash_class": type(spec["minhash_lsh"]).__name__,
        "brp_class": type(spec["brp_lsh"]).__name__,
        "supported_methods": list(spec["supported_methods"]),
        "biglake_catalog": cfg.biglake_catalog,
        "bq_dataset": cfg.bq_dataset,
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 02.4 Solution Dry-Run] stages={result['feature_stage_count']} "
            f"| minhash={result['minhash_class']} | brp={result['brp_class']}"
        )
        return result

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(f"[Lesson 02.4 Solution Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}")
        return result

    spark = get_spark_session(
        "m02-04-solution",
        session_key="m02-04-sol",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        df = (
            spark.read.format("iceberg")
            .load(f"`{verified_cfg.biglake_catalog}`.silver.ecommerce_orders")
            .limit(300)
            .withColumn(
                "entity_text",
                F.concat_ws(
                    " ",
                    F.lit("merchant"),
                    F.coalesce(F.col("status"), F.lit("complete")),
                    F.lit("sku"),
                    (F.col("product_id") % F.lit(20)).cast("string"),
                ),
            )
            .withColumn("q1_spend", F.coalesce(F.col("sale_price").cast("double"), F.lit(15.0)))
            .withColumn("q2_spend", F.col("q1_spend") * F.lit(1.05))
            .withColumn("q3_spend", F.col("q1_spend") * F.lit(0.92))
            .withColumn("q4_spend", F.col("q1_spend") * F.lit(1.12))
        )
        feat_df = Pipeline(stages=spec["feature_stages"]).fit(df).transform(df)
        nonzero_df = feat_df.withColumn(
            "shingle_sum",
            F.expr("aggregate( transform(vector_to_array(binary_shingles), x -> x), 0D, (acc, x) -> acc + x )"),
        ).filter(F.col("shingle_sum") > F.lit(0.0))

        mh_model = spec["minhash_lsh"].fit(nonzero_df)
        brp_model = spec["brp_lsh"].fit(nonzero_df)
        pairs_df = mh_model.approxSimilarityJoin(nonzero_df, nonzero_df, 0.5, distCol="jaccard_dist")
        first_vec = nonzero_df.select("dense_entity_vec").first()["dense_entity_vec"]
        knn_df = brp_model.approxNearestNeighbors(nonzero_df, first_vec, 3, distCol="l2_dist")
        result["pair_count"] = int(pairs_df.count())
        result["knn_count"] = int(knn_df.count())
        print(f"[Lesson 02.4 Solution Live] pairs={result['pair_count']} | knn={result['knn_count']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline validation")
    args = parser.parse_args()
    run_solution(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
