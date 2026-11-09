"""Lesson 02.3 Exercise — Leakage-Free BigQuery Storage API Feature Selection & PCA."""

from __future__ import annotations

from typing import Any


def build_bq_feature_selection_pipeline(
    *,
    variance_threshold: float = 0.0,
    top_k_features: int = 3,
    pca_k: int = 2,
) -> list[Any]:
    """TODO: Construct the Lesson 02.3 feature selection & PCA pipeline stages.

    Requirements:
    1. Discretize `order_count_d` into 4 quantile buckets (`QuantileDiscretizer`,
       `handleInvalid="keep"`).
    2. Hash `["status", "order_quartile"]` with `FeatureHasher(numFeatures=32)` and compute
       cross terms with `Interaction`.
    3. Filter zero-variance dimensions using `VarianceThresholdSelector(varianceThreshold=...)`.
    4. Select the top `top_k_features` continuous features against categorical `label` using
       `UnivariateFeatureSelector` (plus `ChiSqSelector` on binned features).
    5. Project selected features onto `pca_k` orthogonal components via `PCA(k=pca_k)`.
    """
    raise NotImplementedError(
        "TODO: Implement build_bq_feature_selection_pipeline using QuantileDiscretizer, "
        "FeatureHasher, Interaction, VarianceThresholdSelector, UnivariateFeatureSelector, "
        "ChiSqSelector, and PCA."
    )


def build_spark_stored_procedure_ddl(
    project_id: str,
    dataset_id: str,
    connection_name: str,
) -> str:
    """TODO: Return a BigQuery `CREATE OR REPLACE PROCEDURE` DDL string with `OPTIONS(engine='SPARK')`."""
    raise NotImplementedError(
        "TODO: Implement build_spark_stored_procedure_ddl with engine='SPARK' and zero "
        "NUMERIC/BIGNUMERIC procedure parameters."
    )


def main() -> None:
    stages = build_bq_feature_selection_pipeline(variance_threshold=0.0, top_k_features=3, pca_k=2)
    ddl = build_spark_stored_procedure_ddl(
        "my-project-id",
        "spark_ml_workshop",
        "spark-lakehouse-conn",
    )
    print(f"Configured {len(stages)} stages and {len(ddl)} bytes of Spark Stored Procedure DDL.")


if __name__ == "__main__":
    main()
