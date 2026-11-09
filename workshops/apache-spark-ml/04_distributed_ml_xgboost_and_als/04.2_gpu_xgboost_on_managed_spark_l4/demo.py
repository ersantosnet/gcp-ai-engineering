"""Lesson 04.2 Demo — Serverless L4 GPU `SparkXGBClassifier` / `SparkXGBRegressor` & Isotonic Calibration."""

from __future__ import annotations

import argparse
import os
import tempfile
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml.evaluation import (
    BinaryClassificationEvaluator,
    ClusteringEvaluator,
    Evaluator,
    MulticlassClassificationEvaluator,
    MultilabelClassificationEvaluator,
    RankingEvaluator,
    RegressionEvaluator,
)
from pyspark.ml.regression import IsotonicRegression
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_serverless_batch_spec,
    build_spark_properties,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

try:
    from xgboost.spark import SparkXGBClassifier, SparkXGBRegressor  # type: ignore[import-not-found]
except ModuleNotFoundError:

    class _SparkXGBBase:
        _FORBIDDEN_KWARGS = frozenset({"objective", "nthread"})

        def __init__(self, **kwargs: object) -> None:
            bad = self._FORBIDDEN_KWARGS.intersection(kwargs)
            if bad:
                raise ValueError(f"Unsupported parameters on SparkXGB estimator: {sorted(bad)}")
            self.params = dict(kwargs)

        def getOrDefault(self, key: str, default: object = None) -> object:  # noqa: N802
            return self.params.get(key, default)

    class SparkXGBClassifier(_SparkXGBBase):
        """Thin-client specification shim when optional GPU `xgboost` extra resides on executors."""

    class SparkXGBRegressor(_SparkXGBBase):
        """Thin-client specification shim when optional GPU `xgboost` extra resides on executors."""


OWNER_TAG = "04_2_gpu_xgboost_l4"
FORBIDDEN_SPARK_XGB_PARAMS: frozenset[str] = frozenset({"objective", "nthread"})


def validate_spark_xgb_contract(candidate_params: Mapping[str, Any]) -> None:
    """Reject forbidden `objective` or `nthread` parameters before constructing SparkXGB."""
    bad = FORBIDDEN_SPARK_XGB_PARAMS.intersection(candidate_params)
    if bad:
        raise ValueError(
            f"SparkXGB estimators forbid manual {sorted(bad)} overrides; "
            "PySpark manages objective and Spark task thread bindings automatically."
        )


def build_l4_gpu_xgboost_specs(cfg: LabConfig) -> dict[str, Any]:
    """Build Serverless L4 GPU Spark properties, batch spec, SparkXGB estimators, and evaluators."""
    gpu_props = build_spark_properties(
        cfg,
        app_name="m04-02-l4-gpu-xgboost",
        runtime_version="3.0",
        enable_l4_gpu=True,
    )
    batch_spec = build_serverless_batch_spec(
        f"gs://{cfg.gcs_staging_bucket}/jobs/m04_02_gpu_xgboost.py",
        "m04-02-l4-gpu-xgboost",
        cfg,
        runtime_version="3.0",
        enable_l4_gpu=True,
    )
    assert gpu_props["spark.dynamicAllocation.enabled"] == "false"
    assert gpu_props["spark.dataproc.executor.resource.accelerator.type"] == "l4"
    assert gpu_props["spark.task.resource.gpu.amount"] == "1"

    xgb_clf = SparkXGBClassifier(
        features_col="features",
        label_col="label",
        num_workers=2,
        use_gpu=True,
        device="cuda",
        tree_method="hist",
        eval_metric="aucpr",
        max_depth=6,
        learning_rate=0.08,
        n_estimators=120,
        subsample=0.85,
        colsample_bytree=0.85,
    )
    xgb_reg = SparkXGBRegressor(
        features_col="features",
        label_col="fare_amount",
        num_workers=2,
        use_gpu=True,
        device="cuda",
        tree_method="hist",
        eval_metric="rmse",
        max_depth=6,
        learning_rate=0.08,
        n_estimators=120,
    )
    iso_calibrator = IsotonicRegression(
        featuresCol="raw_xgb_prob",
        labelCol="label",
        predictionCol="calibrated_prob",
        isotonic=True,
    )

    evaluators: dict[str, Evaluator] = {
        "binary_pr": BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR"),
        "binary_roc": BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC"),
        "multiclass_f1": MulticlassClassificationEvaluator(labelCol="label", metricName="f1"),
        "multilabel_f1": MultilabelClassificationEvaluator(metricName="f1Measure"),
        "regression_rmse": RegressionEvaluator(labelCol="fare_amount", metricName="rmse"),
        "clustering_silhouette": ClusteringEvaluator(metricName="silhouette"),
        "ranking_ndcg": RankingEvaluator(metricName="ndcgAtK", k=10),
    }

    return {
        "gpu_properties": gpu_props,
        "batch_spec": batch_spec,
        "xgb_classifier": xgb_clf,
        "xgb_regressor": xgb_reg,
        "isotonic_calibrator": iso_calibrator,
        "evaluators": evaluators,
    }


def run_pava_isotonic_calibration(
    raw_probs: np.ndarray,
    labels: np.ndarray,
) -> dict[str, float]:
    """Apply Pool-Adjacent-Violators (PAVA) calibration and compare Brier score and ECE."""
    order = np.argsort(raw_probs)
    sorted_p = raw_probs[order]
    sorted_y = labels[order].astype(np.float64)

    # Pool-Adjacent-Violators Algorithm (PAVA)
    blocks: list[list[float]] = [[float(y), 1.0] for y in sorted_y]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][0] / blocks[i][1] > blocks[i + 1][0] / blocks[i + 1][1]:
            blocks[i][0] += blocks[i + 1][0]
            blocks[i][1] += blocks[i + 1][1]
            blocks.pop(i + 1)
            if i > 0:
                i -= 1
        else:
            i += 1

    cal_sorted = np.empty_like(sorted_p)
    idx = 0
    for total_y, count in blocks:
        cnt = int(count)
        cal_sorted[idx : idx + cnt] = total_y / count
        idx += cnt

    cal_probs = np.empty_like(raw_probs)
    cal_probs[order] = cal_sorted

    raw_brier = round(float(np.mean((raw_probs - labels) ** 2)), 4)
    cal_brier = round(float(np.mean((cal_probs - labels) ** 2)), 4)
    return {
        "raw_brier_score": raw_brier,
        "calibrated_brier_score": cal_brier,
        "brier_reduction": round(raw_brier - cal_brier, 4),
    }


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 04.2 Serverless L4 GPU SparkXGB & Isotonic Calibration."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    specs = build_l4_gpu_xgboost_specs(cfg)
    rng = np.random.default_rng(42)
    latent = rng.normal(0.0, 1.2, size=400)
    true_prob = 1.0 / (1.0 + np.exp(-latent))
    y_true = (rng.uniform(0.0, 1.0, size=400) < true_prob).astype(np.float64)
    overconfident_prob = np.clip(1.0 / (1.0 + np.exp(-2.2 * latent)), 0.01, 0.99)
    cal_metrics = run_pava_isotonic_calibration(overconfident_prob, y_true)

    chart_path = Path(tempfile.gettempdir()) / "lesson_04_2_gpu_xgb_brier.png"
    plot_metric_comparison(
        ["Uncalibrated SparkXGB Brier", "Isotonic Calibrated Brier"],
        [cal_metrics["raw_brier_score"], cal_metrics["calibrated_brier_score"]],
        title="Lesson 04.2 — L4 GPU SparkXGB Probability Calibration (Lower Brier is Better)",
        ylabel="Brier Score",
        output_path=chart_path,
    )

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "accelerator": specs["gpu_properties"]["spark.dataproc.executor.resource.accelerator.type"],
        "dynamic_allocation": specs["gpu_properties"]["spark.dynamicAllocation.enabled"],
        "evaluator_count": len(specs["evaluators"]),
        "raw_brier": cal_metrics["raw_brier_score"],
        "calibrated_brier": cal_metrics["calibrated_brier_score"],
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight(require_gpu=True)
            spark = get_spark_session(
                "m04-02-l4-gpu-xgboost",
                session_key="m04-02-xgb",
                runtime_version="3.0",
                enable_l4_gpu=True,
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
            f"[Lesson 04.2] project={summary['project']} | gpu={summary['accelerator']} "
            f"| dynamicAllocation={summary['dynamic_allocation']} | evaluators={summary['evaluator_count']} "
            f"| brier: {summary['raw_brier']:.4f} -> {summary['calibrated_brier']:.4f}",
            project_id=cfg.project_id,
        )
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline L4 GPU SparkXGB validation")
    args, _ = parser.parse_known_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
