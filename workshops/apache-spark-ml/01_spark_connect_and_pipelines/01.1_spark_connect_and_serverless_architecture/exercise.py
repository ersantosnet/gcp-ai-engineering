"""Lesson 01.1 (`exercise.py`) — Spark Connect gRPC & Public `pyspark.ml.Pipeline` Exercise.

Complete the `build_remote_penguin_pipeline` function using standard public `pyspark.ml`
stages (`StringIndexer`, `VectorAssembler`, `StandardScaler`, `LogisticRegression`) so
that it executes over a remote Managed Spark Connect session without touching any
deprecated or internal client symbols.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml import Pipeline

FEATURE_COLS: list[str] = [
    "culmen_length_mm",
    "culmen_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
]


def build_remote_penguin_pipeline(feature_cols: list[str]) -> Pipeline:
    """Construct a 4-stage public `pyspark.ml.Pipeline` for remote Spark Connect fitting.

    Required stages:
    1. `StringIndexer(inputCol="species", outputCol="label", handleInvalid="skip")`
    2. `VectorAssembler(inputCols=feature_cols, outputCol="raw_features", handleInvalid="skip")`
    3. `StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True)`
    4. `LogisticRegression(featuresCol="features", labelCol="label", maxIter=30, regParam=0.01)`
    """
    _ = (LabConfig, feature_cols)
    raise NotImplementedError(
        "TODO (Lesson 01.1): Implement build_remote_penguin_pipeline() using public "
        "pyspark.ml stages (StringIndexer -> VectorAssembler -> StandardScaler -> LogisticRegression)."
    )


def main() -> None:
    """Validate the learner pipeline builder prior to launching remote cloud compute."""
    pipeline = build_remote_penguin_pipeline(FEATURE_COLS)
    print(f"Constructed public pyspark.ml.Pipeline with {len(pipeline.getStages())} stages.")


if __name__ == "__main__":
    main()
