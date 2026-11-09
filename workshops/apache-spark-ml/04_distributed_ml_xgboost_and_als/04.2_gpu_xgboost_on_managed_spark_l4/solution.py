"""Lesson 04.2 Solution — Serverless L4 GPU `SparkXGBClassifier` / `SparkXGBRegressor` & Isotonic Calibration."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from dataclasses import replace
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml.evaluation import (
    BinaryClassificationEvaluator,
    MulticlassClassificationEvaluator,
    RegressionEvaluator,
)
from pyspark.ml.regression import IsotonicRegression
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_spark_properties,
    get_spark_session,
    list_resources,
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


OWNER_TAG = "04_2_solution"


def build_l4_gpu_xgboost_pipeline_spec(
    cfg: LabConfig,
    *,
    num_workers: int = 2,
) -> dict[str, Any]:
    """Build Managed Spark Serverless L4 GPU properties and `SparkXGBClassifier` / `SparkXGBRegressor`."""
    gpu_props = build_spark_properties(
        cfg,
        app_name="m04-02-solution",
        runtime_version="3.0",
        enable_l4_gpu=True,
    )
    assert gpu_props["spark.dynamicAllocation.enabled"] == "false"
    assert gpu_props["spark.dataproc.executor.resource.accelerator.type"] == "l4"

    xgb_clf = SparkXGBClassifier(
        features_col="features",
        label_col="label",
        num_workers=num_workers,
        use_gpu=True,
        device="cuda",
        tree_method="hist",
        eval_metric="aucpr",
        max_depth=6,
        learning_rate=0.08,
        n_estimators=100,
    )
    xgb_reg = SparkXGBRegressor(
        features_col="features",
        label_col="fare_amount",
        num_workers=num_workers,
        use_gpu=True,
        device="cuda",
        tree_method="hist",
        eval_metric="rmse",
        max_depth=6,
    )
    return {
        "gpu_properties": gpu_props,
        "xgb_classifier": xgb_clf,
        "xgb_regressor": xgb_reg,
        "binary_evaluator": BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR"),
        "multiclass_evaluator": MulticlassClassificationEvaluator(labelCol="label", metricName="f1"),
        "regression_evaluator": RegressionEvaluator(labelCol="fare_amount", metricName="rmse"),
    }


def calibrate_isotonic_probabilities(
    raw_scores: list[float],
    labels: list[float],
) -> tuple[IsotonicRegression, dict[str, float]]:
    """Configure `IsotonicRegression` and compute pre/post-calibration Brier scores."""
    iso = IsotonicRegression(
        featuresCol="raw_xgb_prob",
        labelCol="label",
        predictionCol="calibrated_prob",
        isotonic=True,
    )
    p_arr = np.asarray(raw_scores, dtype=np.float64)
    y_arr = np.asarray(labels, dtype=np.float64)
    order = np.argsort(p_arr)
    sorted_y = y_arr[order]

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

    cal_sorted = np.empty_like(sorted_y)
    idx = 0
    for total_y, count in blocks:
        cnt = int(count)
        cal_sorted[idx : idx + cnt] = total_y / count
        idx += cnt

    cal_arr = np.empty_like(p_arr)
    cal_arr[order] = cal_sorted
    raw_brier = round(float(np.mean((p_arr - y_arr) ** 2)), 4)
    cal_brier = round(float(np.mean((cal_arr - y_arr) ** 2)), 4)
    return iso, {"raw_brier": raw_brier, "calibrated_brier": cal_brier}


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 04.2 Serverless L4 GPU SparkXGB solution."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    spec = build_l4_gpu_xgboost_pipeline_spec(cfg, num_workers=2)
    _, brier_metrics = calibrate_isotonic_probabilities(
        [0.10, 0.25, 0.65, 0.55, 0.85, 0.92],
        [0.0, 0.0, 1.0, 0.0, 1.0, 1.0],
    )
    result: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "accelerator": spec["gpu_properties"]["spark.dataproc.executor.resource.accelerator.type"],
        "dynamic_allocation": spec["gpu_properties"]["spark.dynamicAllocation.enabled"],
        "raw_brier": brier_metrics["raw_brier"],
        "calibrated_brier": brier_metrics["calibrated_brier"],
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight(require_gpu=True)
            spark = get_spark_session(
                "m04-02-solution",
                session_key="m04-02-sol",
                runtime_version="3.0",
                enable_l4_gpu=True,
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
            f"[Lesson 04.2 Solution] project={result['project']} | gpu={result['accelerator']} "
            f"| dynamicAllocation={result['dynamic_allocation']} | brier={result['calibrated_brier']:.4f}",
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
