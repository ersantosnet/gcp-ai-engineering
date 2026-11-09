"""Lesson 04.4 Exercise — Legacy `pyspark.mllib` Serverless Batch to Spark 4.x `pyspark.ml` Migration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml import Pipeline


def build_mllib_to_ml_migration_spec(
    cfg: LabConfig,
    *,
    batch_id: str = "m04-04-legacy-mllib-batch",
) -> dict[str, Any | Pipeline]:
    """TODO: Build Serverless Batch spec (`submit_serverless_batch`) for legacy `pyspark.mllib` and `pyspark.ml` `Pipeline`.

    Requirements:
    1. Call `build_serverless_batch_spec` for the non-Connect legacy `pyspark.mllib` baseline job
       executed via `submit_serverless_batch`.
    2. Build an aligned `pyspark.ml.Pipeline` (`VectorAssembler` -> `StandardScaler` -> `LogisticRegression`).
    """
    raise NotImplementedError(
        "TODO: Implement build_mllib_to_ml_migration_spec for submit_serverless_batch mllib "
        "and ManagedSparkSession pyspark.ml Pipeline."
    )


def verify_mllib_to_dataframe_ml_parity(
    mllib_weights: list[float],
    ml_weights: list[float],
    *,
    rtol: float = 1e-4,
    atol: float = 1e-4,
) -> dict[str, Any]:
    """TODO: Verify numerical parity between `pyspark.mllib` and `pyspark.ml` weights using `numpy.allclose`."""
    raise NotImplementedError(
        "TODO: Implement verify_mllib_to_dataframe_ml_parity using numpy.allclose."
    )


def main() -> None:
    cfg = LabConfig(project_id="my-project-id")
    spec = build_mllib_to_ml_migration_spec(cfg)
    print(f"Configured mllib-to-ml migration spec with {len(spec)} components.")


if __name__ == "__main__":
    main()
