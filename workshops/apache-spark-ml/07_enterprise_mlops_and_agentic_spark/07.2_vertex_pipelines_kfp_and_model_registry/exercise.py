"""Lesson 07.2 (`exercise.py`) — Starter Exercise for Vertex AI Pipelines (`kfp`) & Model Registry.

Complete the TODO in `build_kfp_retraining_dag_spec` to:
1. Validate the Serverless for Apache Spark `batch_id` (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`).
2. Compute the 10-bin Population Stability Index (PSI) across baseline and serving windows.
3. Configure the KFP v2 `@dsl.pipeline` spec orchestrating `DataprocPySparkBatchOp` and
   `google.cloud.aiplatform.Model.upload` gated by Champion-Challenger Pareto metrics.
"""

from __future__ import annotations

import os
from typing import Any

from spark_ml_lab import LabConfig


def build_kfp_retraining_dag_spec(
    cfg: LabConfig,
    *,
    raw_batch_name: str = "spark-ml-07-2-retrain-batch",
    psi_threshold: float = 0.25,
) -> dict[str, Any]:
    """Build the KFP v2 retraining pipeline specification with `DataprocPySparkBatchOp`."""
    _ = (cfg, raw_batch_name, psi_threshold)
    raise NotImplementedError(
        "TODO (Lesson 07.2): Validate the hyphenated batch_id via validate_batch_id / "
        "sanitize_batch_id, compute 10-bin PSI drift, and return the KFP v2 "
        "DataprocPySparkBatchOp + aiplatform.Model.upload retraining DAG specification."
    )


def main() -> None:
    """Run Lesson 07.2 starter exercise."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    cfg = LabConfig.from_env()
    spec = build_kfp_retraining_dag_spec(cfg)
    print(f"Configured KFP v2 retraining DAG spec: {spec}")


if __name__ == "__main__":
    main()
