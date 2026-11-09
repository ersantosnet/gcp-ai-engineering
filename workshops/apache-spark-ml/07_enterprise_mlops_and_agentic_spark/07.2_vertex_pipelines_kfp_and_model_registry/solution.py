"""Lesson 07.2 (`solution.py`) — Reference Solution for Vertex AI Pipelines (`kfp`) & Model Registry."""

from __future__ import annotations

import argparse
import importlib.util
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from google.cloud import aiplatform
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    record_resource,
    sanitize_batch_id,
    sanitize_text,
    teardown_owner,
    validate_batch_id,
    verify_gcp_preflight,
)

_DEMO_PATH = Path(__file__).resolve().parent / "demo.py"
_DEMO_SPEC = importlib.util.spec_from_file_location("lesson_07_2_demo", _DEMO_PATH)
assert _DEMO_SPEC is not None and _DEMO_SPEC.loader is not None
_DEMO_MOD = importlib.util.module_from_spec(_DEMO_SPEC)
_DEMO_SPEC.loader.exec_module(_DEMO_MOD)

DataprocPySparkBatchOp = _DEMO_MOD.DataprocPySparkBatchOp
build_kfp_retraining_dag_spec = _DEMO_MOD.build_kfp_retraining_dag_spec
compute_psi_score = _DEMO_MOD.compute_psi_score
evaluate_champion_challenger_pareto = _DEMO_MOD.evaluate_champion_challenger_pareto
kfp = _DEMO_MOD.kfp

OWNER_TAG = "07_2_solution"

__all__ = [
    "DataprocPySparkBatchOp",
    "aiplatform",
    "build_kfp_retraining_dag_spec",
    "compute_psi_score",
    "evaluate_champion_challenger_pareto",
    "kfp",
]


def main() -> None:
    """Run Lesson 07.2 reference solution verifying KFP v2 `DataprocPySparkBatchOp` & `Model.upload`."""
    parser = argparse.ArgumentParser(description="Lesson 07.2 Vertex Pipelines & Model Registry Solution")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP calls")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    try:
        cfg = verify_gcp_preflight()
    except (RuntimeError, Exception):
        cfg = LabConfig.from_env()
        if not cfg.project_id:
            cfg = LabConfig(project_id="my-project-id")
        dry_run = True

    dag_spec: dict[str, Any] = build_kfp_retraining_dag_spec(
        cfg,
        raw_batch_name="spark-ml-07-2-retrain-batch",
        psi_threshold=0.25,
    )
    assert dag_spec["batch_id"] == validate_batch_id("spark-ml-07-2-retrain-batch")
    assert dag_spec["retraining_triggered"] is True
    assert dag_spec["dataproc_component"] == "DataprocPySparkBatchOp"
    assert dag_spec["pareto_evaluation"]["promote_challenger"] is True
    assert "Model.upload" in dag_spec["model_registry_upload"]["sdk_method"]

    bad_candidate_id = "bad_underscore_id"
    repaired_id = validate_batch_id(sanitize_batch_id(bad_candidate_id))
    assert repaired_id.startswith("bad-underscore-id") and "_" not in repaired_id

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-2-kfp-pipelines-solution",
                session_key="m07-l07-2-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    try:
        record_resource(
            kind="dataproc_batch",
            resource_id=dag_spec["batch_id"],
            owner_tag=OWNER_TAG,
            metadata={"project_id": cfg.project_id, "location": cfg.location},
        )
        clean_uri = sanitize_text(
            dag_spec["model_registry_upload"]["artifact_uri"],
            project_id=cfg.project_id,
        )
        print(
            f"[Lesson 07.2 Solution] Verified {dag_spec['dataproc_component']} "
            f"(batch_id={dag_spec['batch_id']!r}, psi={dag_spec['psi_score']:.4f}) -> "
            f"{dag_spec['model_registry_upload']['sdk_method']} ({clean_uri}) "
            f"| promote={dag_spec['pareto_evaluation']['promote_challenger']}"
        )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg, dry_run=dry_run)
        if dry_run:
            teardown_owner(OWNER_TAG, config=LabConfig(project_id="my-project-id"), dry_run=False)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
