"""Lesson 07.2 (`demo.py`) — Vertex AI Pipelines (`kfp`), `DataprocPySparkBatchOp` & Model Registry.

Demonstrates:
1. Step-0 GCP preflight & 10-bin Population Stability Index (PSI) drift computation.
2. Enforcing the Google Cloud Dataproc Serverless `batch_id` regex contract
   (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`) via `validate_batch_id` and `sanitize_batch_id`.
3. Building a 4-stage Kubeflow Pipelines (`kfp.dsl`) DAG orchestrating
   `DataprocPySparkBatchOp` on Serverless Spark runtime `3.0` (`Spark 4.2`).
4. Evaluating Champion vs. Challenger Pareto criteria (ROC-AUC gain >= +0.005 and
   RMSE non-degradation) before promoting via `google.cloud.aiplatform.Model.upload`.
5. Stage 5 Break-It at Scale: catching an invalid underscored candidate identifier
   with `validate_batch_id`, repairing it via `sanitize_batch_id`, and tearing down
   all tracked resources via `teardown_owner`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import Any

from google.cloud import aiplatform
from spark_ml_lab import (
    LabConfig,
    build_serverless_batch_spec,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    record_resource,
    sanitize_batch_id,
    sanitize_text,
    teardown_owner,
    validate_batch_id,
    verify_gcp_preflight,
)

try:
    import kfp
    from google_cloud_pipeline_components.v1.dataproc import DataprocPySparkBatchOp
    from kfp import compiler, dsl
except ImportError:
    class _DslFallback:
        """Self-contained KFP v2 DSL fallback when `kfp` is not installed in the local venv."""

        @staticmethod
        def component(func: Any = None, **_kwargs: Any) -> Any:
            if func is None:
                return lambda f: f
            return func

        @staticmethod
        def pipeline(name: str = "", description: str = "") -> Any:
            def _decorator(func: Any) -> Any:
                func._pipeline_name = name
                func._pipeline_description = description
                return func

            return _decorator

    class _CompilerFallback:
        """Self-contained KFP v2 compiler fallback writing a deterministic pipeline YAML/JSON spec."""

        def compile(
            self,
            pipeline_func: Any,
            package_path: str,
            pipeline_parameters: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            params = dict(pipeline_parameters or {})
            dag_manifest = pipeline_func(**params)
            Path(package_path).write_text(json.dumps(dag_manifest, indent=2), encoding="utf-8")
            return dag_manifest

    class _KfpFallback:
        dsl = _DslFallback()
        compiler = _CompilerFallback()

    class DataprocPySparkBatchOp:  # type: ignore[no-redef]
        """Self-contained representation of `google_cloud_pipeline_components.v1.dataproc.DataprocPySparkBatchOp`."""

        def __init__(
            self,
            *,
            project: str,
            location: str,
            batch_id: str,
            main_python_file_uri: str,
            runtime_config_version: str = "3.0",
            runtime_config_properties: dict[str, str] | None = None,
            args: list[str] | None = None,
        ) -> None:
            self.project = project
            self.location = location
            self.batch_id = validate_batch_id(batch_id)
            self.main_python_file_uri = main_python_file_uri
            self.runtime_config_version = runtime_config_version
            self.runtime_config_properties = dict(runtime_config_properties or {})
            self.args = list(args or [])

        def to_dict(self) -> dict[str, Any]:
            return {
                "component": "DataprocPySparkBatchOp",
                "project": self.project,
                "location": self.location,
                "batch_id": self.batch_id,
                "main_python_file_uri": self.main_python_file_uri,
                "runtime_config_version": self.runtime_config_version,
                "runtime_config_properties": self.runtime_config_properties,
                "args": self.args,
            }

    kfp = _KfpFallback()  # type: ignore[assignment]
    dsl = kfp.dsl  # type: ignore[assignment]
    compiler = kfp.compiler  # type: ignore[assignment]

OWNER_TAG = "07_2_demo"

BASELINE_DECILE_DIST: list[float] = [0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10]
DRIFTED_SERVING_DIST: list[float] = [0.02, 0.03, 0.05, 0.07, 0.09, 0.11, 0.13, 0.15, 0.17, 0.18]


def compute_psi_score(
    baseline_bins: list[float],
    serving_bins: list[float],
    *,
    epsilon: float = 1e-6,
) -> float:
    """Compute symmetric 10-bin Population Stability Index (PSI)."""
    if len(baseline_bins) != len(serving_bins) or not baseline_bins:
        raise ValueError("baseline_bins and serving_bins must have identical non-zero length.")
    total = 0.0
    for p_val, q_val in zip(baseline_bins, serving_bins, strict=True):
        p_safe = max(float(p_val), epsilon)
        q_safe = max(float(q_val), epsilon)
        total += (p_safe - q_safe) * math.log(p_safe / q_safe)
    return round(total, 6)


def evaluate_champion_challenger_pareto(
    *,
    champion_auc: float,
    champion_rmse: float,
    challenger_auc: float,
    challenger_rmse: float,
    min_auc_gain: float = 0.005,
) -> dict[str, Any]:
    """Evaluate multi-metric Pareto promotion gate (ROC-AUC gain and RMSE non-degradation)."""
    auc_gain = round(float(challenger_auc) - float(champion_auc), 6)
    rmse_delta = round(float(challenger_rmse) - float(champion_rmse), 6)
    promote = (auc_gain >= float(min_auc_gain)) and (float(challenger_rmse) <= float(champion_rmse))
    return {
        "champion_auc": round(float(champion_auc), 4),
        "challenger_auc": round(float(challenger_auc), 4),
        "auc_gain": auc_gain,
        "champion_rmse": round(float(champion_rmse), 4),
        "challenger_rmse": round(float(challenger_rmse), 4),
        "rmse_delta": rmse_delta,
        "min_auc_gain": float(min_auc_gain),
        "promote_challenger": bool(promote),
    }


def build_kfp_retraining_dag_spec(
    cfg: LabConfig,
    *,
    raw_batch_name: str = "spark-ml-07-2-retrain-batch",
    psi_threshold: float = 0.25,
) -> dict[str, Any]:
    """Build the 4-stage KFP v2 `@dsl.pipeline` retraining specification."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    try:
        batch_id = validate_batch_id(raw_batch_name)
    except ValueError:
        batch_id = sanitize_batch_id(raw_batch_name)
    staging_bucket = cfg.gcs_staging_bucket or f"{cfg.project_id}-spark-staging"
    main_python_uri = f"gs://{staging_bucket}/pipelines/07_2/spark_retrain_challenger.py"

    batch_spec = build_serverless_batch_spec(
        main_python_uri,
        batch_id=batch_id,
        args=[
            f"--catalog={cfg.biglake_catalog}",
            f"--dataset={cfg.bq_dataset}",
            "--target-col=high_tip",
        ],
        runtime_version="3.0",
        config=cfg,
    )

    dataproc_op = DataprocPySparkBatchOp(
        project=cfg.project_id,
        location=cfg.location,
        batch_id=batch_id,
        main_python_file_uri=main_python_uri,
        runtime_config_version="3.0",
        runtime_config_properties=batch_spec["batch"]["runtime_config"]["properties"],
        args=batch_spec["batch"]["pyspark_batch"]["args"],
    )

    psi_score = compute_psi_score(BASELINE_DECILE_DIST, DRIFTED_SERVING_DIST)
    pareto = evaluate_champion_challenger_pareto(
        champion_auc=0.8420,
        champion_rmse=0.3410,
        challenger_auc=0.8695,
        challenger_rmse=0.3180,
        min_auc_gain=0.005,
    )

    model_upload_spec = {
        "sdk_method": f"{aiplatform.__name__}.Model.upload",
        "display_name": "nyc-taxi-high-tip-spark-classifier",
        "artifact_uri": f"gs://{staging_bucket}/models/{batch_id}/",
        "serving_container_image_uri": "us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest",
        "is_default_version": pareto["promote_challenger"],
        "version_aliases": ["champion", "spark-4-2-ml"],
    }

    @dsl.pipeline(
        name="spark-ml-07-2-drift-triggered-retraining",
        description="Lesson 07.2 KFP v2 pipeline orchestrating DataprocPySparkBatchOp and Model.upload",
    )
    def _retraining_pipeline(
        project_id: str = cfg.project_id,
        location: str = cfg.location,
    ) -> dict[str, Any]:
        return {
            "pipeline_name": "spark-ml-07-2-drift-triggered-retraining",
            "project_id": project_id,
            "location": location,
            "stages": [
                "1_compute_psi_drift_gate",
                "2_dataproc_pyspark_batch_op",
                "3_champion_challenger_pareto_gate",
                "4_vertex_model_registry_upload",
            ],
        }

    return {
        "pipeline_name": getattr(
            _retraining_pipeline,
            "_pipeline_name",
            "spark-ml-07-2-drift-triggered-retraining",
        ),
        "batch_id": batch_id,
        "psi_score": psi_score,
        "psi_threshold": float(psi_threshold),
        "retraining_triggered": psi_score >= float(psi_threshold),
        "dataproc_component": "DataprocPySparkBatchOp",
        "dataproc_batch_spec": batch_spec,
        "dataproc_op_project": getattr(dataproc_op, "project", cfg.project_id),
        "pareto_evaluation": pareto,
        "model_registry_upload": model_upload_spec,
    }


def main() -> None:
    """Execute Lesson 07.2 end-to-end with KFP v2 `DataprocPySparkBatchOp` and `Model.upload`."""
    parser = argparse.ArgumentParser(description="Lesson 07.2 Vertex Pipelines & Model Registry Demo")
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

    dag_spec = build_kfp_retraining_dag_spec(cfg)
    print(
        f"[Stage 1] Preflight & PSI Drift Gate -> project={cfg.masked_project_id} "
        f"| psi_score={dag_spec['psi_score']:.4f} (threshold={dag_spec['psi_threshold']:.2f}) "
        f"| trigger={dag_spec['retraining_triggered']} | dry_run={dry_run}"
    )

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-2-kfp-pipelines-demo",
                session_key="m07-l07-2-demo",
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
        print(
            f"[Stage 2-3] KFP v2 @dsl.pipeline({dag_spec['pipeline_name']!r}) -> "
            f"{dag_spec['dataproc_component']}(batch_id={dag_spec['batch_id']!r}, runtime='3.0')"
        )

        pareto = dag_spec["pareto_evaluation"]
        upload = dag_spec["model_registry_upload"]
        print(
            f"[Stage 4] Pareto Gate -> champion_auc={pareto['champion_auc']:.4f} vs "
            f"challenger_auc={pareto['challenger_auc']:.4f} (+{pareto['auc_gain']:.4f}), "
            f"rmse={pareto['challenger_rmse']:.4f} <= {pareto['champion_rmse']:.4f} "
            f"| promote={pareto['promote_challenger']} via {upload['sdk_method']}"
        )

        # Stage 5 — Break-It at Scale: underscored candidate batch name rejected by validate_batch_id
        bad_candidate_id = "bad_underscore_id"
        try:
            _ = validate_batch_id(bad_candidate_id)
            raise AssertionError("Expected underscored batch identifier to raise ValueError")
        except ValueError as exc:
            repaired_candidate = sanitize_batch_id(bad_candidate_id)
            clean_err = sanitize_text(
                str(exc).replace("batch_id=", "candidate="),
                project_id=cfg.project_id,
            )
            print(
                f"[Stage 5] Expected Break-It caught -> ValueError: {clean_err} "
                f"| sanitized={repaired_candidate!r}"
            )

        chart_path = Path(tempfile.gettempdir()) / "lesson_07_2_champion_challenger.png"
        plot_metric_comparison(
            ["Champion ROC-AUC", "Challenger ROC-AUC", "Champion RMSE", "Challenger RMSE"],
            [
                pareto["champion_auc"],
                pareto["challenger_auc"],
                pareto["champion_rmse"],
                pareto["challenger_rmse"],
            ],
            title="Lesson 07.2 — KFP Challenger vs Champion Pareto Gate",
            ylabel="Metric Score",
            output_path=chart_path,
        )
        print(f"[Stage 6] Saved headless diagnostic chart -> {chart_path.name}")
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        summary = teardown_owner(OWNER_TAG, config=cfg, dry_run=dry_run)
        if dry_run:
            teardown_owner(OWNER_TAG, config=LabConfig(project_id="my-project-id"), dry_run=False)
        remaining = list_resources(owner_tag=OWNER_TAG, active_only=True)
        print(
            f"[Stage 7-8] Teardown owner={OWNER_TAG} -> "
            f"terminated={len(summary['terminated'])} | remaining={len(remaining)}"
        )


if __name__ == "__main__":
    main()
