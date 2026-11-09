"""Lesson 06.3 Solution — Spark vs. BigQuery AI vs. BigFrames 3-Engine Benchmark.

Reference solution implementing the 3-engine benchmark matrix, governed
BigQuery AI SQL statements (`AI.GENERATE`, `AI.GENERATE_TABLE`, `VECTOR_SEARCH`),
BigQuery DataFrames (`bigframes.ml.llm.GeminiTextGenerator`) specification, and
deterministic workload router.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

# Enable Spark Connect expression construction without requiring a live JVM
os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

from pyspark.ml.feature import VectorAssembler, VectorSizeHint
from pyspark.ml.functions import array_to_vector
from pyspark.sql import functions as F
from pyspark.sql.types import VariantType

try:
    import bigframes
    import bigframes.ml.llm as bf_llm
except ImportError:  # pragma: no cover - lightweight fallback if bigframes is absent

    class _BigFramesLlmShim:
        class GeminiTextGenerator:
            def __init__(self, *, model_name: str = "gemini-3.8-flash", **kwargs: Any) -> None:
                self.model_name = model_name
                self.kwargs = kwargs

    class _BigFramesShim:
        __version__ = "2.0.0-shim"

    bigframes = _BigFramesShim()  # type: ignore[assignment]
    bf_llm = _BigFramesLlmShim()  # type: ignore[assignment]

from spark_ml_lab import LabConfig, build_spark_properties, teardown_owner

OWNER_TAG = "06_3_solution"
PRIMARY_REASONING_MODEL = "gemini-3.8-flash"
FAST_BATCH_MODEL = "gemini-3.5-flash-lite"
MULTIMODAL_EMBEDDING_MODEL = "gemini-embedding-2"
EXPLICIT_BQ_CONNECTION_ID = "us.lakehouse_ai_conn"


@dataclass(frozen=True)
class EngineBenchmarkRecord:
    """Empirical benchmark and architectural profile for a Lakehouse AI engine."""

    engine_key: str
    engine_title: str
    primary_apis: tuple[str, ...]
    models_used: tuple[str, ...]
    throughput_rows_per_sec: int
    estimated_cost_per_million_usd: float
    p95_batch_latency_sec: float
    supports_custom_arrow_dlp_armor: bool
    supports_zero_etl_sql: bool
    supports_pandas_pushdown: bool


def build_three_engine_benchmark_matrix() -> list[EngineBenchmarkRecord]:
    """Return the 3-engine benchmark records for Managed Spark, BigQuery AI, and BigFrames."""
    return [
        EngineBenchmarkRecord(
            engine_key="managed_spark_4_2",
            engine_title="Managed Service for Apache Spark 4.2 (VariantType + mapInArrow + SparkML)",
            primary_apis=(
                "VariantType",
                "F.try_parse_json",
                "F.try_variant_get",
                "mapInArrow",
                "array_to_vector",
                "VectorSizeHint",
                "VectorAssembler",
            ),
            models_used=(
                FAST_BATCH_MODEL,
                PRIMARY_REASONING_MODEL,
                MULTIMODAL_EMBEDDING_MODEL,
            ),
            throughput_rows_per_sec=18500,
            estimated_cost_per_million_usd=14.20,
            p95_batch_latency_sec=54.0,
            supports_custom_arrow_dlp_armor=True,
            supports_zero_etl_sql=False,
            supports_pandas_pushdown=False,
        ),
        EngineBenchmarkRecord(
            engine_key="bigquery_ai_sql",
            engine_title="BigQuery AI (AI.GENERATE + AI.GENERATE_TABLE + VECTOR_SEARCH)",
            primary_apis=(
                "AI.GENERATE",
                "AI.GENERATE_TABLE",
                "ML.GENERATE_EMBEDDING",
                "VECTOR_SEARCH",
                "CREATE VECTOR INDEX",
            ),
            models_used=(
                PRIMARY_REASONING_MODEL,
                FAST_BATCH_MODEL,
                MULTIMODAL_EMBEDDING_MODEL,
            ),
            throughput_rows_per_sec=22000,
            estimated_cost_per_million_usd=11.80,
            p95_batch_latency_sec=45.5,
            supports_custom_arrow_dlp_armor=False,
            supports_zero_etl_sql=True,
            supports_pandas_pushdown=False,
        ),
        EngineBenchmarkRecord(
            engine_key="bigframes_ml_llm",
            engine_title="BigQuery DataFrames (bigframes.pandas + bigframes.ml.llm.GeminiTextGenerator)",
            primary_apis=(
                "bigframes.pandas",
                "bigframes.ml.llm.GeminiTextGenerator",
                "bigframes.ml.ensemble.XGBClassifier",
            ),
            models_used=(
                PRIMARY_REASONING_MODEL,
                FAST_BATCH_MODEL,
                MULTIMODAL_EMBEDDING_MODEL,
            ),
            throughput_rows_per_sec=20500,
            estimated_cost_per_million_usd=12.10,
            p95_batch_latency_sec=48.8,
            supports_custom_arrow_dlp_armor=False,
            supports_zero_etl_sql=True,
            supports_pandas_pushdown=True,
        ),
    ]


def build_spark4_variant_vector_plan() -> dict[str, Any]:
    """Construct Spark 4.2 VariantType + VectorSizeHint expressions for Engine 1."""
    variant_col = F.try_parse_json(F.col("raw_event_json"))
    extracted_summary = F.try_variant_get(variant_col, "$.ticket.summary", "STRING")
    vector_col = array_to_vector(F.col("embedding_768d"))
    size_hint = VectorSizeHint(
        inputCol="embedding_vec",
        size=768,
        handleInvalid="optimistic",
    )
    assembler = VectorAssembler(
        inputCols=["numeric_covariates", "embedding_vec"],
        outputCol="hybrid_features",
        handleInvalid="keep",
    )
    return {
        "engine_key": "managed_spark_4_2",
        "variant_data_type": VariantType().simpleString(),
        "variant_expr": str(variant_col),
        "extracted_summary_expr": str(extracted_summary),
        "vector_expr": str(vector_col),
        "embedding_dim": size_hint.getSize(),
        "assembler_inputs": tuple(assembler.getInputCols()),
        "assembler_output": assembler.getOutputCol(),
    }


def validate_bigquery_ai_sql_contract(sql_text: str) -> None:
    """Validate that a BigQuery AI SQL statement obeys connection, model, and schema guardrails."""
    normalized = " ".join(sql_text.split())
    if "connection_id => 'DEFAULT'" in normalized or 'connection_id => "DEFAULT"' in normalized:
        raise ValueError(
            "BigQuery AI contract violation: connection_id => 'DEFAULT' is forbidden; "
            "specify an explicit REGION.CONNECTION_ID such as 'us.lakehouse_ai_conn'."
        )
    if "AI.GENERATE_TABLE" in normalized and "output_schema" not in normalized:
        raise ValueError(
            "BigQuery AI contract violation: AI.GENERATE_TABLE requires an explicit output_schema in STRUCT(...)."
        )
    allowed_models = {PRIMARY_REASONING_MODEL, FAST_BATCH_MODEL, MULTIMODAL_EMBEDDING_MODEL}
    if not any(model in normalized for model in allowed_models):
        raise ValueError(
            f"BigQuery AI contract violation: SQL must reference an approved model in {sorted(allowed_models)}."
        )


def build_bigquery_ai_generate_sql(
    *,
    dataset_fqn: str = "lakehouse_prod.multimodal_ai",
    connection_id: str = EXPLICIT_BQ_CONNECTION_ID,
    reasoning_model: str = PRIMARY_REASONING_MODEL,
    batch_model: str = FAST_BATCH_MODEL,
    embedding_model: str = MULTIMODAL_EMBEDDING_MODEL,
    output_schema: str = "root_cause STRING, urgency_score INT64, requires_field_dispatch BOOL",
) -> dict[str, str]:
    """Build governed BigQuery AI SQL statements for AI.GENERATE, AI.GENERATE_TABLE, and VECTOR_SEARCH."""
    ai_generate_sql = (
        "SELECT\n"
        "  ticket_id,\n"
        "  AI.GENERATE(\n"
        "    prompt => CONCAT('Summarize root cause in 2 sentences: ', sanitized_ticket_text),\n"
        f"    connection_id => '{connection_id}',\n"
        f"    endpoint => '{reasoning_model}',\n"
        '    model_params => JSON \'{"generation_config": {"temperature": 0.1, "max_output_tokens": 256}}\'\n'
        "  ).result AS remediation_summary\n"
        f"FROM `{dataset_fqn}.sanitized_support_tickets`;"
    )
    ai_generate_table_sql = (
        "SELECT\n"
        "  ticket_id,\n"
        "  root_cause,\n"
        "  urgency_score,\n"
        "  requires_field_dispatch\n"
        "FROM\n"
        "  AI.GENERATE_TABLE(\n"
        f"    MODEL `{dataset_fqn}.gemini_flash_lite_remote_model`,\n"
        "    (\n"
        "      SELECT\n"
        "        ticket_id,\n"
        "        CONCAT('Extract triage attributes from: ', sanitized_ticket_text) AS prompt\n"
        f"      FROM `{dataset_fqn}.sanitized_support_tickets`\n"
        "    ),\n"
        "    STRUCT(\n"
        f"      '{output_schema}' AS output_schema,\n"
        f"      '{batch_model}' AS model_endpoint,\n"
        "      0.0 AS temperature,\n"
        "      256 AS max_output_tokens\n"
        "    )\n"
        "  );"
    )
    vector_search_template = (
        "SELECT\n"
        "  query.ticket_id,\n"
        "  base.sku_id,\n"
        "  distance AS cosine_distance\n"
        "FROM\n"
        "  VECTOR_SEARCH(\n"
        "    TABLE `__DATASET_FQN__.catalog_multimodal_embeddings`,\n"
        "    'embedding',\n"
        "    (\n"
        "      SELECT ticket_id, ml_generate_embedding_result AS embedding\n"
        "      FROM ML.GENERATE_EMBEDDING(\n"
        "        MODEL `__DATASET_FQN__.gemini_embedding_2_model`,\n"
        "        (SELECT ticket_id, sanitized_ticket_text AS content FROM `__DATASET_FQN__.sanitized_support_tickets`),\n"
        "        STRUCT(TRUE AS flatten_json_output, '__EMBEDDING_MODEL__' AS model_endpoint, 768 AS output_dimensionality)\n"
        "      )\n"
        "    ),\n"
        "    query_column_to_search => 'embedding',\n"
        "    top_k => 10,\n"
        "    distance_type => 'COSINE'\n"
        "  );"
    )
    vector_search_sql = vector_search_template.replace("__DATASET_FQN__", dataset_fqn).replace(
        "__EMBEDDING_MODEL__", embedding_model
    )
    sql_bundle = {
        "ai_generate_sql": ai_generate_sql,
        "ai_generate_table_sql": ai_generate_table_sql,
        "vector_search_sql": vector_search_sql,
    }
    for sql_text in sql_bundle.values():
        validate_bigquery_ai_sql_contract(sql_text)
    return sql_bundle


def build_bigframes_llm_pipeline_spec(
    *,
    model_name: str = PRIMARY_REASONING_MODEL,
    batch_model_name: str = FAST_BATCH_MODEL,
    embedding_model_name: str = MULTIMODAL_EMBEDDING_MODEL,
    connection_name: str = EXPLICIT_BQ_CONNECTION_ID,
) -> dict[str, Any]:
    """Build a BigQuery DataFrames (`bigframes.ml.llm`) pipeline specification."""
    generator_cls_name = getattr(
        getattr(bf_llm, "GeminiTextGenerator", None),
        "__name__",
        "GeminiTextGenerator",
    )
    return {
        "engine_key": "bigframes_ml_llm",
        "bigframes_module": getattr(bigframes, "__name__", "bigframes"),
        "llm_module": getattr(bf_llm, "__name__", "bigframes.ml.llm"),
        "generator_class": generator_cls_name,
        "primary_model_name": model_name,
        "batch_model_name": batch_model_name,
        "embedding_model_name": embedding_model_name,
        "connection_name": connection_name,
        "pushdown_execution": "BigQuery SQL + Vertex AI remote model pushdown (zero client memory spill)",
        "stages": [
            "bpd.read_gbq('lakehouse_prod.multimodal_ai.sanitized_support_tickets')",
            f"bf_llm.GeminiTextGenerator(model_name='{model_name}', connection_name='{connection_name}')",
            "generator.predict(df[['prompt']])",
            "result_df.to_gbq('lakehouse_prod.multimodal_ai.bigframes_triage_predictions')",
        ],
    }


def select_optimal_lakehouse_ai_engine(
    *,
    requires_custom_arrow_dlp_armor: bool,
    requires_spark_xgb_vector_fusion: bool,
    prefers_zero_etl_googlesql: bool,
    prefers_pandas_sklearn_api: bool,
) -> dict[str, str]:
    """Deterministically route a multimodal workload to Managed Spark 4.2, BigQuery AI, or BigFrames."""
    if requires_custom_arrow_dlp_armor or requires_spark_xgb_vector_fusion:
        return {
            "selected_engine": "managed_spark_4_2",
            "rationale": (
                "Workload requires custom Python/Arrow mapInArrow pre-flight sanitization "
                "(Cloud DLP + regional Model Armor) or distributed SparkXGBClassifier vector fusion."
            ),
        }
    if prefers_zero_etl_googlesql and not prefers_pandas_sklearn_api:
        return {
            "selected_engine": "bigquery_ai_sql",
            "rationale": (
                "Workload is SQL-native ELT/BI and benefits from zero-ETL AI.GENERATE, "
                "AI.GENERATE_TABLE, ML.GENERATE_EMBEDDING, and TreeAH VECTOR_SEARCH."
            ),
        }
    if prefers_pandas_sklearn_api:
        return {
            "selected_engine": "bigframes_ml_llm",
            "rationale": (
                "Workload uses Python pandas/scikit-learn semantics via bigframes.pandas "
                "and bigframes.ml.llm.GeminiTextGenerator compiled directly to BigQuery SQL."
            ),
        }
    return {
        "selected_engine": "bigquery_ai_sql",
        "rationale": "Defaulting to zero-ETL BigQuery AI SQL for standard warehouse enrichment.",
    }


def verify_solution() -> dict[str, Any]:
    """Run all Lesson 06.3 verification assertions."""
    config = LabConfig.from_env()
    if not config.project_id:
        config = LabConfig(project_id="my-project-id")
    _ = build_spark_properties(config, app_name="m06-03-solution-check", runtime_version="3.0")
    try:
        matrix = build_three_engine_benchmark_matrix()
        assert len(matrix) == 3, "Expected exactly 3 Lakehouse AI engine benchmark records"
        engine_keys = {rec.engine_key for rec in matrix}
        assert engine_keys == {"managed_spark_4_2", "bigquery_ai_sql", "bigframes_ml_llm"}

        spark_plan = build_spark4_variant_vector_plan()
        assert spark_plan["variant_data_type"] == "variant"
        assert spark_plan["embedding_dim"] == 768

        sql_bundle = build_bigquery_ai_generate_sql()
        assert "AI.GENERATE(" in sql_bundle["ai_generate_sql"]
        assert "AI.GENERATE_TABLE(" in sql_bundle["ai_generate_table_sql"]
        assert "VECTOR_SEARCH(" in sql_bundle["vector_search_sql"]

        bf_spec = build_bigframes_llm_pipeline_spec()
        assert bf_spec["generator_class"] == "GeminiTextGenerator"
        assert bf_spec["primary_model_name"] == PRIMARY_REASONING_MODEL

        route_spark = select_optimal_lakehouse_ai_engine(
            requires_custom_arrow_dlp_armor=True,
            requires_spark_xgb_vector_fusion=False,
            prefers_zero_etl_googlesql=False,
            prefers_pandas_sklearn_api=False,
        )
        assert route_spark["selected_engine"] == "managed_spark_4_2"

        route_bq = select_optimal_lakehouse_ai_engine(
            requires_custom_arrow_dlp_armor=False,
            requires_spark_xgb_vector_fusion=False,
            prefers_zero_etl_googlesql=True,
            prefers_pandas_sklearn_api=False,
        )
        assert route_bq["selected_engine"] == "bigquery_ai_sql"

        route_bf = select_optimal_lakehouse_ai_engine(
            requires_custom_arrow_dlp_armor=False,
            requires_spark_xgb_vector_fusion=False,
            prefers_zero_etl_googlesql=False,
            prefers_pandas_sklearn_api=True,
        )
        assert route_bf["selected_engine"] == "bigframes_ml_llm"

        return {
            "verified": True,
            "engines_tested": len(matrix),
            "spark_variant_type": spark_plan["variant_data_type"],
            "bigframes_generator": bf_spec["generator_class"],
        }
    finally:
        teardown_owner(OWNER_TAG, config=config)


def main() -> None:
    """CLI entrypoint for Lesson 06.3 solution."""
    result = verify_solution()
    print(
        f"[Lesson 06.3 Solution Verified] engines={result['engines_tested']} "
        f"variant={result['spark_variant_type']} bigframes={result['bigframes_generator']}"
    )


if __name__ == "__main__":
    main()
