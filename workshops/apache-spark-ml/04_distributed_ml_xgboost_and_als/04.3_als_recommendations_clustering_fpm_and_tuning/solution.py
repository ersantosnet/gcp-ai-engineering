"""Lesson 04.3 Solution — Blocked `ALS(coldStartStrategy="drop")`, Clustering, `FPGrowth` & `CrossValidator`."""

from __future__ import annotations

import argparse
import math
import os
from contextlib import suppress
from dataclasses import replace
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

from pyspark.ml.clustering import KMeans
from pyspark.ml.evaluation import RankingEvaluator, RegressionEvaluator
from pyspark.ml.fpm import FPGrowth
from pyspark.ml.recommendation import ALS
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    list_resources,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "04_3_solution"


def build_blocked_als_and_tuning_spec(
    cfg: LabConfig,
    *,
    parallelism: int = 4,
) -> dict[str, Any]:
    """Build Blocked `ALS(coldStartStrategy='drop')`, `RankingEvaluator`, `KMeans`, `FPGrowth`, and `CrossValidator`."""
    _ = cfg
    als = ALS(
        userCol="user_id",
        itemCol="zone_id",
        ratingCol="trip_count",
        rank=16,
        maxIter=15,
        regParam=0.08,
        implicitPrefs=True,
        alpha=40.0,
        nonnegative=True,
        numUserBlocks=16,
        numItemBlocks=16,
        checkpointInterval=5,
        coldStartStrategy="drop",
        seed=42,
    )
    ranking_eval = RankingEvaluator(
        predictionCol="recommended_zones",
        labelCol="ground_truth_zones",
        metricName="ndcgAtK",
        k=10,
    )
    reg_eval = RegressionEvaluator(
        predictionCol="prediction",
        labelCol="trip_count",
        metricName="rmse",
    )
    kmeans = KMeans(
        featuresCol="features",
        predictionCol="cluster_id",
        k=6,
        initMode="k-means||",
        maxIter=30,
        seed=42,
    )
    fp_growth = FPGrowth(
        itemsCol="zone_basket",
        minSupport=0.05,
        minConfidence=0.35,
    )
    grid = ParamGridBuilder().addGrid(als.rank, [8, 16]).addGrid(als.regParam, [0.05, 0.10]).build()
    cv = CrossValidator(
        estimator=als,
        estimatorParamMaps=grid,
        evaluator=reg_eval,
        numFolds=3,
        parallelism=parallelism,
        collectSubModels=False,
        seed=42,
    )
    return {
        "als": als,
        "ranking_evaluator": ranking_eval,
        "kmeans": kmeans,
        "fp_growth": fp_growth,
        "cross_validator": cv,
    }


def evaluate_ranking_and_clustering_metrics(
    recommended: list[int],
    ground_truth: set[int],
    *,
    k: int = 3,
) -> dict[str, Any]:
    """Compute NDCG@K and precision@K for top-K ALS recommendations."""
    top_k = recommended[:k]
    dcg = sum((1.0 / math.log2(idx + 2)) for idx, item in enumerate(top_k) if item in ground_truth)
    ideal_hits = min(k, len(ground_truth))
    idcg = sum(1.0 / math.log2(idx + 2) for idx in range(ideal_hits))
    ndcg = round(dcg / idcg, 4) if idcg > 0 else 0.0
    precision = round(sum(1 for item in top_k if item in ground_truth) / max(1, k), 4)
    return {"ndcg_at_k": ndcg, "precision_at_k": precision}


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 04.3 Blocked ALS, Clustering, FPM & Tuning solution."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    spec = build_blocked_als_and_tuning_spec(cfg, parallelism=4)
    metrics = evaluate_ranking_and_clustering_metrics([132, 237, 161], {132, 161}, k=3)
    result: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "cold_start_strategy": spec["als"].getColdStartStrategy(),
        "cv_parallelism": spec["cross_validator"].getParallelism(),
        "ndcg_at_3": metrics["ndcg_at_k"],
        "precision_at_3": metrics["precision_at_k"],
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-03-solution",
                session_key="m04-03-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                config=verified_cfg,
            )
            with suppress(Exception):
                spark.stop()
            teardown_owner(OWNER_TAG, config=verified_cfg)
        except (GcpPreflightError, RuntimeError, Exception) as exc:
            result["preflight_note"] = sanitize_text(str(exc), project_id=cfg.project_id)

    teardown_owner(OWNER_TAG, config=cfg)
    assert len(list_resources(owner_tag=OWNER_TAG, active_only=True)) == 0
    print(
        sanitize_text(
            f"[Lesson 04.3 Solution] project={result['project']} | coldStartStrategy={result['cold_start_strategy']} "
            f"| ndcg@3={result['ndcg_at_3']:.4f} | cv_parallelism={result['cv_parallelism']}",
            project_id=cfg.project_id,
        )
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline validation")
    args, _ = parser.parse_known_args()
    run_solution(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
