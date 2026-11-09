"""Lesson 04.2 Exercise — Serverless L4 GPU `SparkXGBClassifier` / `SparkXGBRegressor` & Isotonic Calibration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml.regression import IsotonicRegression


def build_l4_gpu_xgboost_pipeline_spec(
    cfg: LabConfig,
    *,
    num_workers: int = 2,
) -> dict[str, Any]:
    """TODO: Build Managed Spark Serverless L4 GPU properties and `SparkXGBClassifier` spec.

    Requirements:
    1. Call `build_spark_properties(cfg, runtime_version="3.0", enable_l4_gpu=True)`.
    2. Verify `spark.dynamicAllocation.enabled == "false"` and
       `spark.dataproc.executor.resource.accelerator.type == "l4"`.
    3. Instantiate `SparkXGBClassifier(tree_method="hist", device="cuda", use_gpu=True, num_workers=num_workers)`
       without passing forbidden `objective` or `nthread` keyword arguments.
    """
    raise NotImplementedError(
        "TODO: Implement build_l4_gpu_xgboost_pipeline_spec with enable_l4_gpu=True and SparkXGBClassifier."
    )


def calibrate_isotonic_probabilities(
    raw_scores: list[float],
    labels: list[float],
) -> tuple[IsotonicRegression, dict[str, float]]:
    """TODO: Configure `IsotonicRegression` and compute pre/post-calibration Brier scores."""
    raise NotImplementedError(
        "TODO: Implement calibrate_isotonic_probabilities using IsotonicRegression and PAVA."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    spec = build_l4_gpu_xgboost_pipeline_spec(cfg)
    print(f"Configured L4 GPU SparkXGB spec with {len(spec)} entries.")


if __name__ == "__main__":
    main()
