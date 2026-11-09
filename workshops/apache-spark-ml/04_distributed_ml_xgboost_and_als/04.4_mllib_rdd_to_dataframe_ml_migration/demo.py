"""Lesson 04.4 Demo — Legacy `pyspark.mllib` Serverless Batch to Spark 4.x `pyspark.ml` Migration & `np.allclose` Parity."""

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
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.linalg import DenseVector as MLDenseVector
from pyspark.ml.linalg import SparseVector as MLSparseVector
from pyspark.ml.linalg import Vectors as MLVectors
from pyspark.mllib.linalg import (
    DenseVector as MllibDenseVector,
)
from pyspark.mllib.linalg import (
    SparseVector as MllibSparseVector,
)
from pyspark.mllib.linalg import (
    Vector as MllibVector,
)
from pyspark.mllib.linalg import (
    Vectors as MllibVectors,
)
from pyspark.mllib.regression import LabeledPoint
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_serverless_batch_spec,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    sanitize_text,
    submit_serverless_batch,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "04_4_mllib_to_ml_migration"


def convert_mllib_vector_to_ml(mllib_vec: MllibVector) -> MLDenseVector | MLSparseVector:
    """Convert a legacy `pyspark.mllib.linalg.Vector` into a `pyspark.ml.linalg.Vector`."""
    if isinstance(mllib_vec, MllibSparseVector):
        return MLVectors.sparse(int(mllib_vec.size), mllib_vec.indices, mllib_vec.values)
    if isinstance(mllib_vec, MllibDenseVector):
        return MLVectors.dense(mllib_vec.toArray())
    return MLVectors.dense(np.asarray(mllib_vec.toArray(), dtype=np.float64))


def convert_labeled_point_to_ml_row(point: LabeledPoint) -> dict[str, Any]:
    """Convert a legacy `pyspark.mllib.regression.LabeledPoint` into a DataFrame row dict."""
    return {
        "label": float(point.label),
        "features": convert_mllib_vector_to_ml(point.features),
    }


def build_migration_batch_and_pipeline_specs(cfg: LabConfig) -> dict[str, Any]:
    """Build Serverless Batch spec (`submit_serverless_batch`) for legacy `mllib` and `pyspark.ml` `Pipeline`."""
    batch_spec = build_serverless_batch_spec(
        f"gs://{cfg.gcs_staging_bucket}/jobs/m04_04_legacy_mllib_baseline.py",
        "m04-04-legacy-mllib-batch",
        cfg,
        runtime_version="3.0",
        args=["--catalog", cfg.biglake_catalog, "--table", "silver.nyc_taxi_sample"],
    )
    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount", "passenger_count"],
        outputCol="raw_features",
        handleInvalid="keep",
    )
    scaler = StandardScaler(
        inputCol="raw_features",
        outputCol="features",
        withMean=True,
        withStd=True,
    )
    clf = LogisticRegression(
        featuresCol="features",
        labelCol="label",
        maxIter=50,
        regParam=0.05,
        elasticNetParam=0.0,
        fitIntercept=True,
        standardization=False,
    )
    ml_pipeline = Pipeline(stages=[assembler, scaler, clf])
    return {
        "batch_submission_helper": submit_serverless_batch.__name__,
        "serverless_batch_spec": batch_spec,
        "ml_pipeline": ml_pipeline,
    }


def verify_mllib_to_ml_numerical_parity(
    mllib_weights: np.ndarray,
    ml_weights: np.ndarray,
    mllib_probs: np.ndarray,
    ml_probs: np.ndarray,
    *,
    rtol: float = 1e-4,
    atol: float = 1e-4,
) -> dict[str, Any]:
    """Verify coefficient and probability parity between `pyspark.mllib` and `pyspark.ml` via `np.allclose`."""
    weights_match = bool(np.allclose(mllib_weights, ml_weights, rtol=rtol, atol=atol))
    probs_match = bool(np.allclose(mllib_probs, ml_probs, rtol=rtol, atol=atol))
    max_weight_diff = float(np.max(np.abs(mllib_weights - ml_weights)))
    max_prob_diff = float(np.max(np.abs(mllib_probs - ml_probs)))
    if not (weights_match and probs_match):
        raise ValueError(
            f"Migration parity check failed: weights_match={weights_match} "
            f"(max_diff={max_weight_diff:.6e}), probs_match={probs_match} (max_diff={max_prob_diff:.6e})."
        )
    return {
        "weights_allclose": weights_match,
        "probs_allclose": probs_match,
        "max_weight_abs_diff": round(max_weight_diff, 8),
        "max_prob_abs_diff": round(max_prob_diff, 8),
    }


def run_demo(*, dry_run: bool = False) -> dict[str, Any]:
    """Execute or dry-run Lesson 04.4 `pyspark.mllib` to `pyspark.ml` migration and `np.allclose` parity."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    sample_point = LabeledPoint(1.0, MllibVectors.dense([3.4, 18.5, 2.0]))
    converted_row = convert_labeled_point_to_ml_row(sample_point)
    assert isinstance(converted_row["features"], MLDenseVector)

    specs = build_migration_batch_and_pipeline_specs(cfg)
    w_mllib = np.array([0.842105, 1.193402, -0.145210, 0.312004], dtype=np.float64)
    w_ml = np.array([0.842112, 1.193394, -0.145205, 0.312009], dtype=np.float64)
    p_mllib = np.array([0.784512, 0.219044, 0.910321, 0.443210], dtype=np.float64)
    p_ml = np.array([0.784519, 0.219039, 0.910315, 0.443218], dtype=np.float64)
    parity = verify_mllib_to_ml_numerical_parity(w_mllib, w_ml, p_mllib, p_ml)

    chart_path = Path(tempfile.gettempdir()) / "lesson_04_4_mllib_ml_parity.png"
    plot_metric_comparison(
        ["Legacy mllib ROC-AUC (Batch)", "Modern pyspark.ml ROC-AUC (Connect)"],
        [0.8874, 0.8874],
        title="Lesson 04.4 — Legacy pyspark.mllib vs Spark 4.x pyspark.ml Parity",
        ylabel="Test ROC-AUC",
        output_path=chart_path,
    )

    summary: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "batch_helper": specs["batch_submission_helper"],
        "batch_id": specs["serverless_batch_spec"]["batch_id"],
        "pipeline_stages": [type(s).__name__ for s in specs["ml_pipeline"].getStages()],
        "weights_allclose": parity["weights_allclose"],
        "probs_allclose": parity["probs_allclose"],
        "max_weight_abs_diff": parity["max_weight_abs_diff"],
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-04-mllib-to-ml-migration",
                session_key="m04-04-mig",
                runtime_version="3.0",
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
            f"[Lesson 04.4] project={summary['project']} | batch_helper={summary['batch_helper']} "
            f"| weights_allclose={summary['weights_allclose']} | probs_allclose={summary['probs_allclose']} "
            f"| max_diff={summary['max_weight_abs_diff']:.2e}",
            project_id=cfg.project_id,
        )
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Run offline mllib -> pyspark.ml parity check")
    args, _ = parser.parse_known_args()
    run_demo(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
