"""Lesson 04.1 Exercise — Distributed Linear Models (OWL-QN / GLM IRLS), PLANET Trees & Weibull AFT Survival."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml.classification import GBTClassifier, LogisticRegression
    from pyspark.ml.regression import AFTSurvivalRegression, GeneralizedLinearRegression


def build_distributed_glm_tree_survival_specs(
    cfg: LabConfig,
    *,
    max_bins: int = 32,
) -> dict[str, LogisticRegression | GeneralizedLinearRegression | AFTSurvivalRegression | GBTClassifier]:
    """TODO: Build Spark 4.x OWL-QN LogisticRegression, Gamma GLM, Weibull AFT, and PLANET GBT estimators.

    Requirements:
    1. Configure `LogisticRegression(elasticNetParam=0.5, regParam=0.05, standardization=True)`.
    2. Configure `GeneralizedLinearRegression(family="gamma", link="log", regParam=0.02)`.
    3. Configure `AFTSurvivalRegression(censorCol="censor", quantileProbabilities=[0.25, 0.5, 0.75])`.
    4. Configure `GBTClassifier(maxBins=max_bins, maxDepth=5, maxIter=40)`.
    """
    raise NotImplementedError(
        "TODO: Implement build_distributed_glm_tree_survival_specs returning LogisticRegression, "
        "GeneralizedLinearRegression, AFTSurvivalRegression, and GBTClassifier."
    )


def evaluate_censored_aft_and_glm_metrics(
    linear_predictor: float,
    scale_sigma: float,
    quantile_probs: tuple[float, ...] = (0.25, 0.5, 0.75),
) -> dict[str, Any]:
    """TODO: Compute Weibull AFT survival median and quantile durations and validate positive targets."""
    raise NotImplementedError(
        "TODO: Implement evaluate_censored_aft_and_glm_metrics for Weibull AFT quantile calculation."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    specs = build_distributed_glm_tree_survival_specs(cfg)
    print(f"Configured {len(specs)} distributed classical ML estimators.")


if __name__ == "__main__":
    main()


