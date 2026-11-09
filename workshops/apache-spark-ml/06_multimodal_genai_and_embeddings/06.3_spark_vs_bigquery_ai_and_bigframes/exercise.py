"""Lesson 06.3 Exercise — Spark vs. BigQuery AI vs. BigFrames 3-Engine Benchmark.

Complete the three TODO functions below to construct the 3-engine benchmark
matrix, the governed BigQuery AI SQL bundle (`AI.GENERATE`, `AI.GENERATE_TABLE`,
`VECTOR_SEARCH`), and the `bigframes.ml.llm` pipeline specification.
"""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig

PRIMARY_REASONING_MODEL = "gemini-3.8-flash"
FAST_BATCH_MODEL = "gemini-3.5-flash-lite"
MULTIMODAL_EMBEDDING_MODEL = "gemini-embedding-2"
EXPLICIT_BQ_CONNECTION_ID = "us.lakehouse_ai_conn"


def build_three_engine_benchmark_matrix() -> list[dict[str, Any]]:
    """TODO(Exercise 06.3-A): Return benchmark profiles for Managed Spark 4.2, BigQuery AI, and BigFrames."""
    raise NotImplementedError(
        "TODO(Exercise 06.3-A): Build benchmark records for managed_spark_4_2, "
        "bigquery_ai_sql (AI.GENERATE, AI.GENERATE_TABLE, VECTOR_SEARCH), and bigframes_ml_llm."
    )


def build_bigquery_ai_generate_sql(
    *,
    dataset_fqn: str = "lakehouse_prod.multimodal_ai",
    connection_id: str = EXPLICIT_BQ_CONNECTION_ID,
    reasoning_model: str = PRIMARY_REASONING_MODEL,
    batch_model: str = FAST_BATCH_MODEL,
    embedding_model: str = MULTIMODAL_EMBEDDING_MODEL,
) -> dict[str, str]:
    """TODO(Exercise 06.3-B): Return governed BigQuery AI SQL statements without connection_id => 'DEFAULT'."""
    raise NotImplementedError(
        "TODO(Exercise 06.3-B): Construct AI.GENERATE, AI.GENERATE_TABLE, and VECTOR_SEARCH SQL "
        "using gemini-3.8-flash, gemini-3.5-flash-lite, and gemini-embedding-2."
    )


def build_bigframes_llm_pipeline_spec(
    *,
    model_name: str = PRIMARY_REASONING_MODEL,
    connection_name: str = EXPLICIT_BQ_CONNECTION_ID,
) -> dict[str, Any]:
    """TODO(Exercise 06.3-C): Return the BigQuery DataFrames (`bigframes.ml.llm`) pipeline specification."""
    raise NotImplementedError(
        "TODO(Exercise 06.3-C): Configure bigframes.ml.llm.GeminiTextGenerator with "
        "gemini-3.8-flash and explicit connection_name."
    )


def main() -> None:
    """Exercise runner verifying LabConfig and raising NotImplementedError stub."""
    config = LabConfig(project_id="my-project-id")
    matrix = build_three_engine_benchmark_matrix()
    sql = build_bigquery_ai_generate_sql(connection_id=EXPLICIT_BQ_CONNECTION_ID)
    print(f"[Lesson 06.3 Exercise] project={config.project_id} engines={len(matrix)} sql={len(sql)}")


if __name__ == "__main__":
    main()
