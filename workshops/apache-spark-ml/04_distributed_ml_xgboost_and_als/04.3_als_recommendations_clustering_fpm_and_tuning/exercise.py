"""Lesson 04.3 Exercise — Blocked `ALS(coldStartStrategy="drop")`, Clustering, `FPGrowth` & `CrossValidator`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml.clustering import KMeans
    from pyspark.ml.evaluation import RankingEvaluator
    from pyspark.ml.fpm import FPGrowth
    from pyspark.ml.recommendation import ALS
    from pyspark.ml.tuning import CrossValidator


def build_blocked_als_and_tuning_spec(
    cfg: LabConfig,
    *,
    parallelism: int = 4,
) -> dict[str, ALS | RankingEvaluator | KMeans | FPGrowth | CrossValidator]:
    """TODO: Build Blocked `ALS(coldStartStrategy='drop')`, `RankingEvaluator`, `KMeans`, `FPGrowth`, and `CrossValidator`.

    Requirements:
    1. Configure `ALS(coldStartStrategy="drop", implicitPrefs=True, numUserBlocks=16, numItemBlocks=16)`.
    2. Configure `RankingEvaluator(metricName="ndcgAtK", k=10)`.
    3. Configure `KMeans(k=6, initMode="k-means||")` and `FPGrowth(minSupport=0.05, minConfidence=0.35)`.
    4. Configure `CrossValidator(parallelism=parallelism, collectSubModels=False)`.
    """
    raise NotImplementedError(
        "TODO: Implement build_blocked_als_and_tuning_spec with ALS(coldStartStrategy='drop'), "
        "RankingEvaluator, KMeans, FPGrowth, and CrossValidator."
    )


def evaluate_ranking_and_clustering_metrics(
    recommended: list[int],
    ground_truth: set[int],
    *,
    k: int = 3,
) -> dict[str, Any]:
    """TODO: Compute NDCG@K and precision@K for top-K ALS recommendations."""
    raise NotImplementedError(
        "TODO: Implement evaluate_ranking_and_clustering_metrics for ALS top-K ranking evaluation."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    spec = build_blocked_als_and_tuning_spec(cfg)
    print(f"Configured {len(spec)} recommendation, clustering, FPM, and tuning components.")


if __name__ == "__main__":
    main()
