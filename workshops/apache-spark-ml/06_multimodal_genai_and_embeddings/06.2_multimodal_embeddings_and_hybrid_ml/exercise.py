"""Lesson 06.2 Exercise — Multimodal Embeddings (gemini-embedding-2), Hybrid SparkXGB & VECTOR_SEARCH."""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_hybrid_multimodal_xgb_stages(
    *,
    embedding_dim: int = 768,
    num_workers: int = 2,
    use_gpu: bool = False,
) -> list[Any]:
    """TODO: Build `VectorSizeHint(size=768)` -> `VectorAssembler` -> `SparkXGBClassifier` stages.

    Requirements:
    1. Convert `embedding_768d` (`Array<Float>`) to `emb_vec` (`VectorUDT`) via `array_to_vector`.
    2. Annotate `emb_vec` with `VectorSizeHint(inputCol="emb_vec", size=embedding_dim, handleInvalid="optimistic")`.
    3. Fuse `["trip_distance", "fare_amount", "surge_multiplier", "emb_vec"]` into `"hybrid_features"`
       using `VectorAssembler(handleInvalid="keep")`.
    4. Configure `SparkXGBClassifier(features_col="hybrid_features", label_col="label", tree_method="hist")`
       without passing unsupported `objective=` or `nthread=` keyword arguments.
    """
    raise NotImplementedError(
        "TODO: Implement build_hybrid_multimodal_xgb_stages using VectorSizeHint, VectorAssembler, "
        "and SparkXGBClassifier."
    )


def compute_reciprocal_rank_fusion(
    lexical_ranks: dict[str, int],
    vector_ranks: dict[str, int],
    *,
    k: int = 60,
) -> list[dict[str, Any]]:
    """TODO: Compute Reciprocal Rank Fusion (`1/(k + r_lex) + 1/(k + r_vec)`) across lexical and vector ranks."""
    raise NotImplementedError(
        "TODO: Implement compute_reciprocal_rank_fusion with smoothing parameter k=60."
    )


def build_bigquery_vector_search_sql(cfg: LabConfig, *, top_k: int = 5) -> str:
    """TODO: Return a BigQuery `VECTOR_SEARCH` + `ML.GENERATE_EMBEDDING` SQL query using `gemini-embedding-2`."""
    raise NotImplementedError(
        "TODO: Implement build_bigquery_vector_search_sql using gemini-embedding-2 and VECTOR_SEARCH."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    stages = build_hybrid_multimodal_xgb_stages(embedding_dim=768)
    sql = build_bigquery_vector_search_sql(cfg, top_k=5)
    print(f"Configured {len(stages)} hybrid stages and {len(sql)} bytes of VECTOR_SEARCH SQL.")


if __name__ == "__main__":
    main()
