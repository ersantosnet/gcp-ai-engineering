"""Lesson 01.3 (`exercise.py`) — Single-Pass `Summarizer` & Distributed Hypothesis Testing Exercise.

Implement `build_single_pass_summary_and_gaussian` using `pyspark.ml.stat.Summarizer`
(`SummaryBuilder`) and `pyspark.ml.stat.MultivariateGaussian`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml.stat import MultivariateGaussian, SummaryBuilder


def build_single_pass_summary_and_gaussian(
    mean_vals: list[float],
    var_vals: list[float],
) -> tuple[SummaryBuilder, MultivariateGaussian]:
    """Return a single-pass `SummaryBuilder` and a 2-D diagonal `MultivariateGaussian`.

    Requirements:
    1. Construct `builder = Summarizer.metrics("mean", "variance", "std", "count", "numNonZeros")`.
    2. Construct `mvg = MultivariateGaussian(mean=Vectors.dense(mean_vals[:2]), cov=DenseMatrix(2, 2, [var_vals[0], 0.0, 0.0, var_vals[1]]))`.
    """
    _ = (LabConfig, mean_vals, var_vals)
    raise NotImplementedError(
        "TODO (Lesson 01.3): Implement build_single_pass_summary_and_gaussian() using "
        "Summarizer.metrics(...) and MultivariateGaussian(mean, cov)."
    )


def main() -> None:
    """Validate the learner's statistical builder prior to launching cloud compute."""
    builder, mvg = build_single_pass_summary_and_gaussian([43.9, 17.1], [29.8, 3.9])
    print(f"SummaryBuilder={type(builder).__name__} | mean={mvg.mean} | cov=({mvg.cov.numRows}x{mvg.cov.numCols})")


if __name__ == "__main__":
    main()
