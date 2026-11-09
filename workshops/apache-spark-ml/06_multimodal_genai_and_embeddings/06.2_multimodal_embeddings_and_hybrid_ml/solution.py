"""Lesson 06.2 Solution — Multimodal Embeddings (gemini-embedding-2), Hybrid SparkXGB & VECTOR_SEARCH."""

from __future__ import annotations

import argparse
import math
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, VectorSizeHint
from pyspark.ml.functions import array_to_vector, vector_to_array
from pyspark.sql import functions as F
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

try:
    from xgboost.spark import SparkXGBClassifier
except ModuleNotFoundError:  # pragma: no cover
    from pyspark.ml.classification import GBTClassifier

    class SparkXGBClassifier(GBTClassifier):  # type: ignore[no-redef]
        """Compatibility shim preserving SparkXGBClassifier API when xgboost is absent offline."""

        def __init__(
            self,
            *,
            features_col: str = "hybrid_features",
            label_col: str = "label",
            num_workers: int = 2,
            use_gpu: bool = False,
            tree_method: str = "hist",
            max_depth: int = 5,
            n_estimators: int = 20,
        ) -> None:
            super().__init__(
                featuresCol=features_col,
                labelCol=label_col,
                maxDepth=max_depth,
                maxIter=n_estimators,
                seed=42,
            )
            self.features_col = features_col
            self.label_col = label_col
            self.num_workers = num_workers
            self.use_gpu = use_gpu
            self.tree_method = tree_method
            self.max_depth = max_depth
            self.n_estimators = n_estimators


OWNER_TAG = "06_2_multimodal_hybrid_xgb_sol"
EMBEDDING_MODEL_ID = "gemini-embedding-2"
EMBEDDING_DIM = 768
SQL_VECTOR_SEARCH_FILE = Path(__file__).resolve().parent / "bigquery_vector_search_hybrid_rag.sql"


def l2_normalize_embedding(raw_vec: list[float]) -> list[float]:
    """Project a raw `gemini-embedding-2` vector onto the unit hypersphere (`||e||_2 == 1.0`)."""
    norm = math.sqrt(sum(float(x) * float(x) for x in raw_vec))
    denom = max(norm, 1e-12)
    return [float(x) / denom for x in raw_vec]


def build_hybrid_multimodal_xgb_stages(
    *,
    embedding_dim: int = EMBEDDING_DIM,
    num_workers: int = 2,
    use_gpu: bool = False,
) -> list[Any]:
    """Build `VectorSizeHint(size=768)` -> `VectorAssembler` -> `SparkXGBClassifier` stages."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    size_hint = VectorSizeHint(
        inputCol="emb_vec",
        size=embedding_dim,
        handleInvalid="optimistic",
    )
    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount", "surge_multiplier", "emb_vec"],
        outputCol="hybrid_features",
        handleInvalid="keep",
    )
    xgb = SparkXGBClassifier(
        features_col="hybrid_features",
        label_col="label",
        num_workers=num_workers,
        use_gpu=use_gpu,
        tree_method="hist",
        max_depth=5,
        n_estimators=20,
    )
    return [size_hint, assembler, xgb]


def compute_reciprocal_rank_fusion(
    lexical_ranks: dict[str, int],
    vector_ranks: dict[str, int],
    *,
    k: int = 60,
) -> list[dict[str, Any]]:
    """Compute Reciprocal Rank Fusion (`1/(k + r_lex) + 1/(k + r_vec)`) across lexical and vector ranks."""
    all_ids = sorted(set(lexical_ranks) | set(vector_ranks))
    fused: list[dict[str, Any]] = []
    for doc_id in all_ids:
        r_lex = lexical_ranks.get(doc_id, 1000)
        r_vec = vector_ranks.get(doc_id, 1000)
        score = (1.0 / (k + r_lex)) + (1.0 / (k + r_vec))
        fused.append(
            {
                "incident_id": doc_id,
                "lexical_rank": r_lex,
                "vector_rank": r_vec,
                "rrf_score": round(score, 6),
            }
        )
    fused.sort(key=lambda item: (-float(item["rrf_score"]), str(item["incident_id"])))
    return fused


def build_bigquery_vector_search_sql(cfg: LabConfig, *, top_k: int = 5) -> str:
    """Return a BigQuery `VECTOR_SEARCH` + `ML.GENERATE_EMBEDDING` SQL query using `gemini-embedding-2`."""
    proj = "my-project-id" if not cfg.is_valid_project else cfg.project_id
    ds = cfg.bq_dataset
    template = (
        "WITH query_vec AS (\n"
        "  SELECT ml_generate_embedding_result AS q_embedding\n"
        "  FROM ML.GENERATE_EMBEDDING(\n"
        "    MODEL `__PROJ__.__DS__.gemini_embedding_2_model`,\n"
        "    (SELECT 'L4 GPU NCCL ring timeout and thermal anomaly' AS content),\n"
        "    STRUCT(TRUE AS flatten_json_output, 'RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality)\n"
        "  )\n"
        ")\n"
        "SELECT base.incident_id, base.service_name, distance AS cosine_distance\n"
        "FROM VECTOR_SEARCH(\n"
        "  TABLE `__PROJ__.__DS__.multimodal_incident_embeddings`,\n"
        "  'embedding_768d',\n"
        "  TABLE query_vec,\n"
        "  query_column_to_search => 'q_embedding',\n"
        "  top_k => __TOP_K__,\n"
        "  distance_type => 'COSINE'\n"
        ")\n"
        "ORDER BY cosine_distance ASC;"
    )
    return (
        template.replace("__PROJ__", proj)
        .replace("__DS__", ds)
        .replace("__TOP_K__", str(int(top_k)))
    )


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run the verified Lesson 06.2 solution."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    _ = build_spark_properties(cfg, app_name="m06-02-solution", runtime_version="3.0")
    _ = array_to_vector(F.col("embedding_768d"))
    _ = vector_to_array(F.col("emb_vec"))

    stages = build_hybrid_multimodal_xgb_stages(embedding_dim=EMBEDDING_DIM)
    rrf = compute_reciprocal_rank_fusion(
        {"INC-6201": 2, "INC-6202": 1, "INC-6203": 9},
        {"INC-6201": 1, "INC-6202": 12, "INC-6203": 2},
        k=60,
    )
    sql = build_bigquery_vector_search_sql(cfg, top_k=5)

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "embedding_model": EMBEDDING_MODEL_ID,
        "embedding_dim": EMBEDDING_DIM,
        "stages": [type(s).__name__ for s in stages],
        "top_rrf_incident": rrf[0]["incident_id"],
        "has_vector_search": "VECTOR_SEARCH" in sql and SQL_VECTOR_SEARCH_FILE.is_file(),
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 06.2 Solution Dry-Run] project={summary['project']} | "
            f"model={summary['embedding_model']} | stages={summary['stages']} | "
            f"top_rrf={summary['top_rrf_incident']}"
        )
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(
            f"[Lesson 06.2 Solution Preflight Fallback] "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
        return summary

    spark = get_spark_session(
        "m06-02-solution",
        session_key="m06-02-sol",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        rows = [
            (
                f"INC-62{i:02d}",
                float(3.0 + i),
                float(15.0 + i * 5.0),
                1.25,
                l2_normalize_embedding([math.sin((i + 1) * (j + 1) * 0.04) for j in range(EMBEDDING_DIM)]),
                float(i % 2),
            )
            for i in range(1, 9)
        ]
        df = spark.createDataFrame(
            rows,
            ["incident_id", "trip_distance", "fare_amount", "surge_multiplier", "embedding_768d", "label"],
        ).withColumn("emb_vec", array_to_vector(F.col("embedding_768d")))
        assembled = Pipeline(stages=stages[:2]).fit(df).transform(df)
        summary["live_rows"] = int(assembled.count())
        print(f"[Lesson 06.2 Solution Live] rows={summary['live_rows']}")
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run solution offline")
    args = parser.parse_args()
    run_solution(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
