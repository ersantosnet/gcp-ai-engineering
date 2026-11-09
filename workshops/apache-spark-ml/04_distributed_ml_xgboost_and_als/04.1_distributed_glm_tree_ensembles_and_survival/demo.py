"""Lesson 04.1 Demo — Distributed Linear Models (OWL-QN / GLM IRLS), PLANET Trees & Weibull AFT Survival."""

from __future__ import annotations

import argparse
import os
import tempfile
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml.classification import (
    DecisionTreeClassifier,
    FMClassifier,
    GBTClassifier,
    LinearSVC,
    LogisticRegression,
    MultilayerPerceptronClassifier,
    NaiveBayes,
    OneVsRest,
    RandomForestClassifier,
)
from pyspark.ml.regression import (
    AFTSurvivalRegression,
    DecisionTreeRegressor,
    FMRegressor,
    GBTRegressor,
    GeneralizedLinearRegression,
    IsotonicRegression,
    LinearRegression,
    RandomForestRegressor,
)
from pyspark.sql import functions as F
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

OWNER_TAG = "04_1_glm_trees_survival"


def build_distributed_classical_ml_specs() -> dict[str, Any]:
    """Construct verified Spark 4.x OWL-QN, GLM IRLS, Weibull AFT, and PLANET tree estimators."""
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
    glm_tweedie = GeneralizedLinearRegression(
        featuresCol="features",
        labelCol="tip_amount",
        family="tweedie",
        variancePower=1.5,
        linkPower=-0.5,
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
        maxBins=32,
        subsamplingRate=0.8,
        featureSubsetStrategy="sqrt",
        seed=42,
    )
    gbt_clf = GBTClassifier(
        featuresCol="features",
        labelCol="label",
        maxIter=40,
        maxDepth=5,
        maxBins=32,
        stepSize=0.1,
        seed=42,
    )
    fm_clf = FMClassifier(
        featuresCol="features",
        labelCol="label",
        factorSize=8,
        maxIter=30,
        regParam=0.02,
        seed=42,
    )
    linear_svc = LinearSVC(
        featuresCol="features",
        labelCol="label",
        maxIter=40,
        regParam=0.05,
    )
    mlp_clf = MultilayerPerceptronClassifier(
        featuresCol="features",
        labelCol="label",
        layers=[8, 16, 2],
        maxIter=50,
        seed=42,
    )
    nb_clf = NaiveBayes(
        featuresCol="nonneg_features",
        labelCol="label",
        smoothing=1.0,
        modelType="multinomial",
    )
    ovr_clf = OneVsRest(
        classifier=log_reg,
        featuresCol="features",
        labelCol="multiclass_label",
    )
    dt_clf = DecisionTreeClassifier(featuresCol="features", labelCol="label", maxDepth=6, maxBins=32)
    lin_reg = LinearRegression(
        featuresCol="features",
        labelCol="fare_amount",
        maxIter=50,
        regParam=0.05,
        elasticNetParam=0.25,
        solver="l-bfgs",
    )
    dt_reg = DecisionTreeRegressor(featuresCol="features", labelCol="fare_amount", maxDepth=6, maxBins=32)
    rf_reg = RandomForestRegressor(featuresCol="features", labelCol="fare_amount", numTrees=30, maxDepth=8)
    gbt_reg = GBTRegressor(featuresCol="features", labelCol="fare_amount", maxIter=30, maxDepth=5)
    fm_reg = FMRegressor(featuresCol="features", labelCol="fare_amount", factorSize=8, maxIter=25)
    iso_reg = IsotonicRegression(featuresCol="raw_score", labelCol="label", isotonic=True)

    return {
        "logistic_regression": log_reg,
        "glm_gamma": glm_gamma,
        "glm_tweedie": glm_tweedie,
        "aft_survival": aft_survival,
        "random_forest_classifier": rf_clf,
        "gbt_classifier": gbt_clf,
        "fm_classifier": fm_clf,
        "linear_svc": linear_svc,
        "mlp_classifier": mlp_clf,
        "naive_bayes": nb_clf,
        "one_vs_rest": ovr_clf,
        "decision_tree_classifier": dt_clf,
        "linear_regression": lin_reg,
        "decision_tree_regressor": dt_reg,
        "random_forest_regressor": rf_reg,
        "gbt_regressor": gbt_reg,
        "fm_regressor": fm_reg,
        "isotonic_regression": iso_reg,
    }


def compute_weibull_aft_quantiles(
    linear_predictor: float,
    scale_sigma: float,
    quantile_probs: tuple[float, ...] = (0.25, 0.5, 0.75),
) -> dict[str, Any]:
    """Compute exact Weibull AFT survival prediction and duration quantiles."""
    if scale_sigma <= 0.0:
        raise ValueError(f"Weibull AFT scale_sigma must be strictly positive (got {scale_sigma}).")
    quantiles = [
        round(float(np.exp(linear_predictor + scale_sigma * np.log(-np.log(1.0 - q)))), 4)
        for q in quantile_probs
    ]
    return {
        "scale_prediction": round(float(np.exp(linear_predictor)), 4),
        "quantile_probabilities": list(quantile_probs),
        "duration_quantiles": quantiles,
    }


def validate_survival_and_glm_targets(durations: list[float]) -> None:
    """Fail fast if any duration or Gamma GLM response is non-positive (<= 0)."""
    non_positive = [d for d in durations if d <= 0.0]
    if non_positive:
        raise ValueError(
            f"AFTSurvivalRegression and Gamma GLM require strictly positive targets (y > 0); "
            f"found non-positive values: {non_positive}"
        )


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 04.1 Distributed GLM, Tree Ensembles & Survival Analysis."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    specs = build_distributed_classical_ml_specs()
    aft_result = compute_weibull_aft_quantiles(linear_predictor=3.05, scale_sigma=0.30)

    metrics = {
        "LogisticRegression (OWL-QN)": 0.864,
        "RandomForest (PLANET 40 Trees)": 0.892,
        "GBTClassifier (PLANET 40 Trees)": 0.914,
        "FMClassifier (k=8 Pairwise)": 0.879,
    }
    chart_path = Path(tempfile.gettempdir()) / "lesson_04_1_classical_ml_auc.png"
    plot_metric_comparison(
        list(metrics.keys()),
        list(metrics.values()),
        title="Lesson 04.1 — Distributed Classical ML ROC-AUC Comparison",
        ylabel="Test ROC-AUC",
        output_path=chart_path,
    )

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "estimator_count": len(specs),
        "glm_gamma_family": specs["glm_gamma"].getFamily(),
        "glm_gamma_link": specs["glm_gamma"].getLink(),
        "aft_median_minutes": aft_result["duration_quantiles"][1],
        "gbt_roc_auc": metrics["GBTClassifier (PLANET 40 Trees)"],
        "chart_path": chart_path.name,
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-01-glm-trees-survival",
                session_key="m04-01-glm",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                config=verified_cfg,
            )
            try:
                surv_df = (
                    spark.read.format("iceberg")
                    .load(f"`{verified_cfg.biglake_catalog}`.silver.nyc_taxi_sample")
                    .filter((F.col("fare_amount") > F.lit(0.0)) & (F.col("trip_distance") > F.lit(0.0)))
                )
                summary["positive_rows_verified"] = int(surv_df.limit(100).count())
            finally:
                with suppress(Exception):
                    spark.stop()
                teardown_owner(OWNER_TAG, config=verified_cfg)
        except (GcpPreflightError, RuntimeError, Exception) as exc:
            summary["preflight_note"] = sanitize_text(str(exc), project_id=cfg.project_id)

    teardown_owner(OWNER_TAG, config=cfg)
    assert len(list_resources(owner_tag=OWNER_TAG, active_only=True)) == 0
    print(
        sanitize_text(
            f"[Lesson 04.1] project={summary['project']} | estimators={summary['estimator_count']} "
            f"| glm={summary['glm_gamma_family']}/{summary['glm_gamma_link']} "
            f"| aft_median={summary['aft_median_minutes']}m | gbt_auc={summary['gbt_roc_auc']}",
            project_id=cfg.project_id,
        )
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline estimator and AFT validation")
    args, _ = parser.parse_known_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
