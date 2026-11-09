"""Lesson 01.2 (`exercise.py`) — Sparse/Dense Crossover & Catalyst Vector Conversion Exercise.

Implement `compute_sparse_crossover_and_vectors` to calculate the exact `DenseVector` vs
`SparseVector` payload crossover and construct `Vectors.dense` / `Vectors.sparse` and
`Matrices.dense` / `Matrices.sparse` representations.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spark_ml_lab import LabConfig

if TYPE_CHECKING:
    from pyspark.ml.linalg import SparseVector


def compute_sparse_crossover_and_vectors(
    dim: int,
    non_zero_indices: list[int],
    non_zero_values: list[float],
) -> tuple[int, int, SparseVector]:
    """Compute `(dense_bytes, sparse_bytes, sparse_vec)` for dimension `dim`.

    Formulas:
    - `dense_bytes = 8 * dim`
    - `sparse_bytes = 12 * len(non_zero_indices) + 4`
    - `sparse_vec = Vectors.sparse(dim, non_zero_indices, non_zero_values)`
    """
    _ = (LabConfig, dim, non_zero_indices, non_zero_values)
    raise NotImplementedError(
        "TODO (Lesson 01.2): Implement compute_sparse_crossover_and_vectors() to compute "
        "exact DenseVector/SparseVector payload bytes and return a SparseVector."
    )


def main() -> None:
    """Validate the learner's sparse crossover helper prior to launching cloud compute."""
    dense_b, sparse_b, sv = compute_sparse_crossover_and_vectors(1024, [0, 17, 512], [1.5, -2.0, 4.25])
    print(f"dense_bytes={dense_b} | sparse_bytes={sparse_b} | vector_size={sv.size}")


if __name__ == "__main__":
    main()
