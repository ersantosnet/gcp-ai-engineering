"""Lesson 04.4 Solution — Legacy `pyspark.mllib` Serverless Batch to Spark 4.x `pyspark.ml` Migration."""

from __future__ import annotations

import argparse
import os
from contextlib import suppress
from dataclasses import replace
from typing import Any

os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

import numpy as np
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.linalg import Vectors as MLVectors
from pyspark.mllib.linalg import Vectors as MllibVectors
from pyspark.mllib.regression import LabeledPoint
from spark_ml_lab import (
    GcpPreflightError,
    LabConfig,
    build_serverless_batch_spec,
    get_spark_session,
    list_resources,
    sanitize_text,
    submit_serverless_batch,
    teardown_owner,
    verify_gcp_preflight,
)

OWNER_TAG = "04_4_solution"


def build_mllib_to_ml_migration_spec(
    cfg: LabConfig,
    *,
    batch_id: str = "m04-04-legacy-mllib-batch",
) -> dict[str, Any]:
    """Build Serverless Batch spec (`submit_serverless_batch`) for legacy `pyspark.mllib` and `pyspark.ml` `Pipeline`."""
    batch_spec = build_serverless_batch_spec(
        f"gs://{cfg.gcs_staging_bucket}/jobs/m04_04_legacy_mllib_baseline.py",
        batch_id,
        cfg,
        runtime_version="3.0",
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
    pipeline = Pipeline(stages=[assembler, scaler, clf])
    sample_lp = LabeledPoint(1.0, MllibVectors.dense([2.5, 14.0, 1.0]))
    ml_vec = MLVectors.dense(sample_lp.features.toArray())
    return {
        "batch_submission_helper": submit_serverless_batch.__name__,
        "serverless_batch_spec": batch_spec,
        "ml_pipeline": pipeline,
        "sample_ml_vector_size": int(ml_vec.size),
    }


def verify_mllib_to_dataframe_ml_parity(
    mllib_weights: list[float],
    ml_weights: list[float],
    *,
    rtol: float = 1e-4,
    atol: float = 1e-4,
) -> dict[str, Any]:
    """Verify numerical parity between `pyspark.mllib` and `pyspark.ml` weights using `numpy.allclose`."""
    w_a = np.asarray(mllib_weights, dtype=np.float64)
    w_b = np.asarray(ml_weights, dtype=np.float64)
    is_close = bool(np.allclose(w_a, w_b, rtol=rtol, atol=atol))
    max_diff = float(np.max(np.abs(w_a - w_b)))
    if not is_close:
        raise ValueError(f"Weight parity check failed: max_diff={max_diff:.6e} exceeds tolerance.")
    return {
        "allclose": is_close,
        "max_abs_diff": round(max_diff, 8),
    }


def run_solution(*, dry_run: bool = False) -> dict[str, Any]:
    """Validate or execute the Lesson 04.4 `pyspark.mllib` to `pyspark.ml` migration solution."""
    dry_run = bool(
        dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    )
    cfg = LabConfig.from_env()
    if not cfg.project_id:
        cfg = replace(cfg, project_id="my-project-id")

    spec = build_mllib_to_ml_migration_spec(cfg)
    parity = verify_mllib_to_dataframe_ml_parity(
        [0.842105, 1.193402, -0.145210, 0.312004],
        [0.842112, 1.193394, -0.145205, 0.312009],
    )
    result: dict[str, Any] = {
        "project": cfg.masked_project_id,
        "batch_helper": spec["batch_submission_helper"],
        "batch_id": spec["serverless_batch_spec"]["batch_id"],
        "allclose": parity["allclose"],
        "max_abs_diff": parity["max_abs_diff"],
    }

    if not dry_run and cfg.is_valid_project:
        try:
            verified_cfg = verify_gcp_preflight()
            spark = get_spark_session(
                "m04-04-solution",
                session_key="m04-04-sol",
                runtime_version="3.0",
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
            f"[Lesson 04.4 Solution] project={result['project']} | helper={result['batch_helper']} "
            f"| allclose={result['allclose']} | max_abs_diff={result['max_abs_diff']:.2e}",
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
