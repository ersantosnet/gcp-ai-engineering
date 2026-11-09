"""Lesson 06.2 Demo — Multimodal Embeddings (gemini-embedding-2), Hybrid SparkXGBClassifier & VECTOR_SEARCH."""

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


OWNER_TAG = "06_2_multimodal_hybrid_xgb"
EMBEDDING_MODEL_ID = "gemini-embedding-2"
EMBEDDING_DIM = 768
SQL_VECTOR_SEARCH_FILE = Path(__file__).resolve().parent / "bigquery_vector_search_hybrid_rag.sql"


def l2_normalize_embedding(raw_vec: list[float]) -> list[float]:
    """Project a raw `gemini-embedding-2` vector onto the unit hypersphere (`||e||_2 == 1.0`)."""
    norm = math.sqrt(sum(float(x) * float(x) for x in raw_vec))
    denom = max(norm, 1e-12)
    return [float(x) / denom for x in raw_vec]


def validate_multimodal_embedding_contract(
    *,
    spark_vec_size: int,
    bq_output_dimensionality: int,
    l2_norm: float = 1.0,
) -> dict[str, Any]:
    """Validate `VectorSizeHint` dimension parity and unit-sphere L2 normalization for `VECTOR_SEARCH`."""
    valid_dims = {256, 512, 768, 1536, 3072}
    if (
        spark_vec_size <= 0
        or bq_output_dimensionality not in valid_dims
        or spark_vec_size != bq_output_dimensionality
    ):
        raise ValueError(
            f"Mismatched embedding dimensions: spark_vec_size={spark_vec_size}, "
            f"bq_output_dimensionality={bq_output_dimensionality}."
        )
    if abs(l2_norm - 1.0) > 1e-3:
        raise ValueError(
            f"Unnormalized embedding vector detected (||e||_2={l2_norm:.4f} != 1.0); "
            "DOT_PRODUCT and COSINE equivalence violated."
        )
    return {
        "embedding_model": EMBEDDING_MODEL_ID,
        "spark_vec_size": spark_vec_size,
        "bq_output_dimensionality": bq_output_dimensionality,
        "l2_norm": round(l2_norm, 6),
        "status": "VALID",
    }


def build_hybrid_multimodal_xgb_stages(
    *,
    embedding_dim: int = EMBEDDING_DIM,
    num_workers: int = 2,
    use_gpu: bool = False,
) -> list[Any]:
    """Build `VectorSizeHint` -> `VectorAssembler` -> `SparkXGBClassifier` hybrid multimodal stages."""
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
    """Fuse lexical BM25 rankings and BigQuery `VECTOR_SEARCH` dense cosine rankings via RRF (`k=60`)."""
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


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 06.2 Multimodal Embeddings, Hybrid SparkXGBClassifier & VECTOR_SEARCH."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = LabConfig(project_id="my-project-id")

    _ = build_spark_properties(cfg, app_name="m06-02-multimodal-hybrid-xgb", runtime_version="3.0")
    _ = array_to_vector(F.col("embedding_768d"))
    _ = vector_to_array(F.col("emb_vec"))

    raw_vec = [math.sin((i + 1) * 0.13) for i in range(EMBEDDING_DIM)]
    norm_vec = l2_normalize_embedding(raw_vec)
    norm_val = math.sqrt(sum(x * x for x in norm_vec))
    contract = validate_multimodal_embedding_contract(
        spark_vec_size=EMBEDDING_DIM,
        bq_output_dimensionality=EMBEDDING_DIM,
        l2_norm=norm_val,
    )

    stages = build_hybrid_multimodal_xgb_stages(
        embedding_dim=EMBEDDING_DIM,
        num_workers=2,
        use_gpu=False,
    )
    rrf_ranked = compute_reciprocal_rank_fusion(
        lexical_ranks={"INC-6201": 2, "INC-6202": 1, "INC-6203": 9, "INC-6204": 4},
        vector_ranks={"INC-6201": 1, "INC-6202": 12, "INC-6203": 2, "INC-6204": 5},
        k=60,
    )
    sql_text = SQL_VECTOR_SEARCH_FILE.read_text(encoding="utf-8")

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "embedding_model": EMBEDDING_MODEL_ID,
        "embedding_dim": EMBEDDING_DIM,
        "l2_norm": contract["l2_norm"],
        "stage_names": [type(s).__name__ for s in stages],
        "top_rrf_incident": rrf_ranked[0]["incident_id"],
        "top_rrf_score": rrf_ranked[0]["rrf_score"],
        "has_vector_search_sql": "VECTOR_SEARCH" in sql_text and "ML.GENERATE_EMBEDDING" in sql_text,
    }

    if dry_run or not cfg.is_valid_project:
        print(
            f"[Lesson 06.2 Dry-Run] project={summary['project']} | "
            f"model={summary['embedding_model']} ({summary['embedding_dim']}-D, "
            f"||e||_2={summary['l2_norm']}) | stages={summary['stage_names']}"
        )
        print(
            f"  Top RRF hybrid match   : {summary['top_rrf_incident']} "
            f"(rrf_score={summary['top_rrf_score']})"
        )
        print(
            f"  BigQuery VECTOR_SEARCH : verified={summary['has_vector_search_sql']} "
            f"({SQL_VECTOR_SEARCH_FILE.name})"
        )
        return summary

    try:
        verified_cfg = verify_gcp_preflight(check_live_apis=True)
    except (GcpPreflightError, Exception) as exc:
        print(
            f"[Lesson 06.2 Preflight Fallback] {sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
        return summary

    spark = get_spark_session(
        "m06-02-multimodal-hybrid-xgb",
        session_key="m06-02-hybrid",
        runtime_version="3.0",
        owner_tag=OWNER_TAG,
        config=verified_cfg,
    )
    try:
        rows = [
            (
                f"INC-62{i:02d}",
                float(4.5 + i * 2.1),
                float(18.0 + i * 6.5),
                float(1.0 + (i % 3) * 0.35),
                l2_normalize_embedding([math.cos((i + 1) * (j + 1) * 0.05) for j in range(EMBEDDING_DIM)]),
                float(1 if i % 2 == 0 else 0),
            )
            for i in range(1, 13)
        ]
        df = spark.createDataFrame(
            rows,
            [
                "incident_id",
                "trip_distance",
                "fare_amount",
                "surge_multiplier",
                "embedding_768d",
                "label",
            ],
        ).withColumn("emb_vec", array_to_vector(F.col("embedding_768d")))

        feature_pipeline = Pipeline(stages=stages[:2]).fit(df)
        assembled_df = feature_pipeline.transform(df)
        summary["live_hybrid_rows"] = int(assembled_df.count())
        print(
            f"[Lesson 06.2 Live] Assembled 771-D hybrid feature rows={summary['live_hybrid_rows']}"
        )
    finally:
        with suppress(Exception):
            spark.stop()
        teardown_owner(OWNER_TAG, config=verified_cfg)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate gemini-embedding-2, SparkXGBClassifier & VECTOR_SEARCH SQL offline",
    )
    args = parser.parse_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
