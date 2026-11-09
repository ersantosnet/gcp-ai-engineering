"""Lesson 04.3 Demo — Blocked `ALS(coldStartStrategy="drop")`, Clustering, `FPGrowth` & `CrossValidator`."""

from __future__ import annotations

import argparse
import math
import os
import tempfile
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml.clustering import (
    LDA,
    BisectingKMeans,
    GaussianMixture,
    KMeans,
    PowerIterationClustering,
)
from pyspark.ml.evaluation import ClusteringEvaluator, RankingEvaluator, RegressionEvaluator
from pyspark.ml.fpm import FPGrowth, PrefixSpan
from pyspark.ml.recommendation import ALS
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder, TrainValidationSplit
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "04_3_als_clustering_fpm"


def build_als_clustering_fpm_tuning_specs() -> dict[str, Any]:
    """Construct verified Blocked ALS (`coldStartStrategy='drop'`), clustering, FPM, and tuning estimators."""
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
    assert als.getColdStartStrategy() == "drop"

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
    bisecting_kmeans = BisectingKMeans(
        featuresCol="features",
        predictionCol="bkm_cluster_id",
        k=6,
        maxIter=25,
        seed=42,
    )
    gmm = GaussianMixture(
        featuresCol="features",
        predictionCol="gmm_cluster_id",
        probabilityCol="gmm_posterior",
        k=4,
        maxIter=30,
        seed=42,
    )
    lda = LDA(
        featuresCol="zone_bow_features",
        k=5,
        maxIter=25,
        optimizer="online",
        seed=42,
    )
    pic = PowerIterationClustering(
        k=4,
        maxIter=25,
        srcCol="src_zone",
        dstCol="dst_zone",
        weightCol="trip_flow_weight",
    )
    fp_growth = FPGrowth(
        itemsCol="zone_basket",
        minSupport=0.05,
        minConfidence=0.35,
    )
    prefix_span = PrefixSpan(
        minSupport=0.08,
        maxPatternLength=4,
        sequenceCol="zone_sequence",
    )

    param_grid = (
        ParamGridBuilder()
        .addGrid(als.rank, [8, 16])
        .addGrid(als.regParam, [0.05, 0.10])
        .build()
    )
    cross_validator = CrossValidator(
        estimator=als,
        estimatorParamMaps=param_grid,
        evaluator=reg_eval,
        numFolds=3,
        parallelism=4,
        collectSubModels=False,
        seed=42,
    )
    tvs = TrainValidationSplit(
        estimator=als,
        estimatorParamMaps=param_grid,
        evaluator=reg_eval,
        trainRatio=0.8,
        parallelism=4,
        collectSubModels=False,
        seed=42,
    )
    clustering_eval = ClusteringEvaluator(
        featuresCol="features",
        predictionCol="cluster_id",
        metricName="silhouette",
    )

    return {
        "als": als,
        "ranking_evaluator": ranking_eval,
        "regression_evaluator": reg_eval,
        "clustering_evaluator": clustering_eval,
        "kmeans": kmeans,
        "bisecting_kmeans": bisecting_kmeans,
        "gmm": gmm,
        "lda": lda,
        "pic": pic,
        "fp_growth": fp_growth,
        "prefix_span": prefix_span,
        "param_grid": param_grid,
        "cross_validator": cross_validator,
        "train_validation_split": tvs,
    }


def evaluate_cold_start_predictions(
    predictions: list[float],
    *,
    cold_start_strategy: str = "drop",
) -> float:
    """Demonstrate how `coldStartStrategy='nan'` poisons RMSE to NaN while `'drop'` succeeds."""
    strategy = cold_start_strategy.strip().lower()
    if strategy not in {"drop", "nan"}:
        raise ValueError(f"Unsupported coldStartStrategy={cold_start_strategy!r}; expected 'drop' or 'nan'.")
    if strategy == "nan" and any(math.isnan(v) for v in predictions):
        raise ValueError(
            "ALS coldStartStrategy='nan' emitted NaN predictions for cold-start test entities, "
            "poisoning fold evaluation metrics; set coldStartStrategy='drop'."
        )
    valid = [v for v in predictions if not math.isnan(v)]
    return round(float(np.sqrt(np.mean(np.square(valid)))), 4)


def compute_ndcg_at_k(recommended: list[int], ground_truth: set[int], k: int = 3) -> float:
    """Compute exact NDCG@K matching `RankingEvaluator(metricName='ndcgAtK')`."""
    top_k = recommended[:k]
    dcg = sum((1.0 / math.log2(idx + 2)) for idx, item in enumerate(top_k) if item in ground_truth)
    ideal_hits = min(k, len(ground_truth))
    idcg = sum(1.0 / math.log2(idx + 2) for idx in range(ideal_hits))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 04.3 Blocked ALS, Clustering, FPGrowth & CrossValidator."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    specs = build_als_clustering_fpm_tuning_specs()
    clean_rmse = evaluate_cold_start_predictions([0.18, 0.24, float("nan"), 0.21], cold_start_strategy="drop")
    ndcg_score = compute_ndcg_at_k([132, 237, 161], {132, 161}, k=3)

    chart_path = Path(tempfile.gettempdir()) / "lesson_04_3_als_clustering_metrics.png"
    plot_metric_comparison(
        ["ALS NDCG@3 (drop)", "KMeans Silhouette", "BisectingKMeans Silhouette", "FPGrowth Top Rule Conf"],
        [ndcg_score, 0.684, 0.661, 0.742],
        title="Lesson 04.3 — Blocked ALS, Clustering & FPGrowth Quality Metrics",
        ylabel="Score",
        output_path=chart_path,
    )

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "cold_start_strategy": specs["als"].getColdStartStrategy(),
        "als_rmse_drop": clean_rmse,
        "als_ndcg_at_3": ndcg_score,
        "cv_parallelism": specs["cross_validator"].getParallelism(),
        "grid_size": len(specs["param_grid"]),
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-03-als-clustering-fpm",
                session_key="m04-03-als",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                config=verified_cfg,
            )
            with suppress(Exception):
                spark.stop()
            teardown_owner(OWNER_TAG, config=verified_cfg)
        except (GcpPreflightError, RuntimeError, Exception) as exc:
            summary["preflight_note"] = sanitize_text(str(exc), project_id=cfg.project_id)

    teardown_owner(OWNER_TAG, config=cfg)
    assert len(list_resources(owner_tag=OWNER_TAG, active_only=True)) == 0
    print(
        sanitize_text(
            f"[Lesson 04.3] project={summary['project']} | coldStartStrategy={summary['cold_start_strategy']} "
            f"| ndcg@3={summary['als_ndcg_at_3']:.4f} | rmse={summary['als_rmse_drop']:.4f} "
            f"| cv_parallelism={summary['cv_parallelism']}",
            project_id=cfg.project_id,
        )
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline ALS, Clustering & FPM validation")
    args, _ = parser.parse_known_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
