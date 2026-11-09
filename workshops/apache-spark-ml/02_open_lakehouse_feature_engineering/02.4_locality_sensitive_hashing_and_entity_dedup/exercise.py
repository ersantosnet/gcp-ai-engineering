"""Lesson 02.4 Exercise — Sub-Quadratic Entity Deduplication with `MinHashLSH` & `BucketedRandomProjectionLSH`."""

from __future__ import annotations

from typing import Any


def build_lsh_deduplication_pipeline(
    *,
    ngram_size: int = 2,
    num_hash_features: int = 128,
    num_hash_tables: int = 3,
    bucket_length: float = 1.5,
) -> dict[str, Any]:
    """TODO: Build the Lesson 02.4 text/signal preprocessing stages and LSH estimators.

    Requirements:
    1. Tokenize `entity_text` with `RegexTokenizer` (or `Tokenizer`), strip stop words with
       `StopWordsRemover`, and generate contiguous shingles with `NGram(n=ngram_size)`.
    2. Project binary shingle indicators with `HashingTF(binary=True, numFeatures=num_hash_features)`
       and term-frequency / TF-IDF features with `CountVectorizer` + `IDF`.
    3. Train distributed `Word2Vec` embeddings and compress 4-quarter spend trajectories with
       1-D `DCT(inverse=False)`.
    4. Configure `MinHashLSH(numHashTables=num_hash_tables)` over binary shingles and
       `BucketedRandomProjectionLSH(bucketLength=bucket_length, numHashTables=num_hash_tables)`
       over dense embeddings for `approxSimilarityJoin` and `approxNearestNeighbors`.
    """
    raise NotImplementedError(
        "TODO: Implement build_lsh_deduplication_pipeline with RegexTokenizer, StopWordsRemover, "
        "NGram, CountVectorizer, HashingTF, IDF, Word2Vec, DCT, MinHashLSH, and "
        "BucketedRandomProjectionLSH."
    )


def main() -> None:
    pipeline_spec = build_lsh_deduplication_pipeline(
        ngram_size=2,
        num_hash_features=128,
        num_hash_tables=3,
        bucket_length=1.5,
    )
    print(f"Configured LSH pipeline specification: {list(pipeline_spec)}")


if __name__ == "__main__":
    main()
