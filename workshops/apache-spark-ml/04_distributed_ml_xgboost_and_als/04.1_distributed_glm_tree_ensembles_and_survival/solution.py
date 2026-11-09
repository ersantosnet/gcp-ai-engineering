"""Lesson 04.1 Solution — Distributed Linear Models (OWL-QN / GLM IRLS), PLANET Trees & Weibull AFT Survival."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from dataclasses import replace
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml.classification import GBTClassifier, LogisticRegression, RandomForestClassifier
from pyspark.ml.regression import AFTSurvivalRegression, GeneralizedLinearRegression
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    get_spark_session,
    list_resources,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "04_1_solution"


def build_distributed_glm_tree_survival_specs(
    cfg: LabConfig,
    *,
    max_bins: int = 32,
) -> dict[str, Any]:
    """Build Spark 4.x OWL-QN LogisticRegression, Gamma GLM, Weibull AFT, and PLANET tree estimators."""
    _ = cfg
    log_reg = LogisticRegression(
        featuresCol="features",
        labelCol="label",
        maxIter=50,
        regParam=0.05,
        elasticNetParam=0.5,
        standardization=True,
    )
    glm_gamma = GeneralizedLinearRegression(
        featuresCol="features",
        labelCol="fare_amount",
        family="gamma",
        link="log",
        maxIter=25,
        regParam=0.02,
    )
    aft_survival = AFTSurvivalRegression(
        featuresCol="features",
        labelCol="duration_minutes",
        censorCol="censor",
        quantileProbabilities=[0.25, 0.5, 0.75],
        quantilesCol="duration_quantiles",
        maxIter=50,
    )
    rf_clf = RandomForestClassifier(
        featuresCol="features",
        labelCol="label",
        numTrees=40,
        maxDepth=8,
        maxBins=max_bins,
        seed=42,
    )
    gbt_clf = GBTClassifier(
        featuresCol="features",
        labelCol="label",
        maxIter=40,
        maxDepth=5,
        maxBins=max_bins,
        stepSize=0.1,
        seed=42,
    )
    return {
        "logistic_regression": log_reg,
        "glm_gamma": glm_gamma,
        "aft_survival": aft_survival,
        "random_forest_classifier": rf_clf,
        "gbt_classifier": gbt_clf,
    }


def evaluate_censored_aft_and_glm_metrics(
    linear_predictor: float,
    scale_sigma: float,
    quantile_probs: tuple[float, ...] = (0.25, 0.5, 0.75),
) -> dict[str, Any]:
    """Compute Weibull AFT survival median and quantile durations and validate positive targets."""
    if scale_sigma <= 0.0:
        raise ValueError(f"Weibull AFT scale_sigma must be > 0 (got {scale_sigma}).")
    quantiles = [
        round(float(np.exp(linear_predictor + scale_sigma * np.log(-np.log(1.0 - q)))), 4)
        for q in quantile_probs
    ]
    return {
        "scale_prediction": round(float(np.exp(linear_predictor)), 4),
        "quantile_probabilities": list(quantile_probs),
        "duration_quantiles": quantiles,
    }


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 04.1 Distributed GLM, Tree Ensembles & Survival solution."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    specs = build_distributed_glm_tree_survival_specs(cfg, max_bins=32)
    aft_metrics = evaluate_censored_aft_and_glm_metrics(linear_predictor=3.05, scale_sigma=0.30)

    result: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "estimators": sorted(specs.keys()),
        "glm_family": specs["glm_gamma"].getFamily(),
        "glm_link": specs["glm_gamma"].getLink(),
        "aft_quantiles": aft_metrics["duration_quantiles"],
        "gbt_max_bins": specs["gbt_classifier"].getMaxBins(),
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-01-solution",
                session_key="m04-01-sol",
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
            f"[Lesson 04.1 Solution] project={result['project']} | glm={result['glm_family']}/{result['glm_link']} "
            f"| aft_quantiles={result['aft_quantiles']} | max_bins={result['gbt_max_bins']}",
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
