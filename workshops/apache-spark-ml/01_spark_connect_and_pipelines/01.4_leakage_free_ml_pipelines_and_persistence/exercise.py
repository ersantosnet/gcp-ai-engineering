"""Lesson 01.4 (`exercise.py`) — Leakage-Free `pyspark.ml.Pipeline` & GCS Persistence Exercise.

Implement `build_leakage_free_feature_pipeline` combining `Imputer`, `StringIndexer`,
`TargetEncoder`, `VectorAssembler`, `RobustScaler`, `StandardScaler`, and
`LogisticRegression` into a single `Pipeline` fitted strictly after `train_df` / `test_df`
(`randomSplit`) partitioning.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml import Pipeline


def build_leakage_free_feature_pipeline(num_cols: list[str]) -> Pipeline:
    """Construct a leakage-free `pyspark.ml.Pipeline` over `num_cols` and categorical `island`.

    Required stages:
    1. `Imputer(strategy="median", inputCols=num_cols, outputCols=[f"{c}_imp" for c in num_cols])`
    2. `StringIndexer(inputCol="island", outputCol="island_idx", handleInvalid="keep")`
    3. `TargetEncoder(inputCols=["island_idx"], outputCols=["island_te"], labelCol="binary_label", targetType="binary", smoothing=5.0)`
    4. `VectorAssembler(inputCols=[*[f"{c}_imp" for c in num_cols], "island_te"], outputCol="raw_features", handleInvalid="keep")`
    5. `RobustScaler(inputCol="raw_features", outputCol="robust_features")`
    6. `StandardScaler(inputCol="robust_features", outputCol="features", withMean=True, withStd=True)`
    7. `LogisticRegression(featuresCol="features", labelCol="binary_label", maxIter=30, regParam=0.02)`
    """
    _ = (LabConfig, num_cols)
    raise NotImplementedError(
        "TODO (Lesson 01.4): Implement build_leakage_free_feature_pipeline() combining "
        "Imputer, StringIndexer, TargetEncoder, VectorAssembler, RobustScaler, StandardScaler, "
        "and LogisticRegression."
    )


def main() -> None:
    """Validate the learner's leakage-free Pipeline builder prior to launching cloud compute."""
    pipeline = build_leakage_free_feature_pipeline(
        ["culmen_length_mm", "culmen_depth_mm", "flipper_length_mm", "body_mass_g"]
    )
    print(f"Constructed leakage-free Pipeline with {len(pipeline.getStages())} stages.")


if __name__ == "__main__":
    main()
