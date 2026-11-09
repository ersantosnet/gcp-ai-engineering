"""Lesson 07.4 (`exercise.py`) — Starter Exercise for ADK 2.x Agentic Lakehouse MLOps Capstone.

Complete the TODO in `build_capstone_workflow` to assemble the 5-rubric Google ADK 2.x
`Workflow` (`FunctionNode`, parallel `LlmAgent` branches, `JoinNode`) integrating:
1. Cloud DLP PII redaction + Model Armor prompt-injection screening.
2. Public Google Cloud Hosted MCP toolsets (`https://dataproc.googleapis.com/mcp` and
   `https://bigquery.googleapis.com/mcp`) with `gemini-3.8-flash`, `gemini-3.5-flash-lite`,
   and `gemini-embedding-2`.
3. Spark 4.2 `StatefulProcessor` (`transformWithState`) + `FeatureOnlineStore` parity check
   and KFP v2 `DataprocPySparkBatchOp` retraining (`batch_id="spark-ml-07-4-capstone-batch"`).
4. Scoped session state (`user:`, `app:`, `temp:`) and deterministic `teardown_owner`.
"""

from __future__ import annotations

import os
from typing import Any

from spark_ml_lab import LabConfig


def build_capstone_workflow(
    cfg: LabConfig,
    *,
    incident_prompt: str = (
        "Operator alice@example.com (+1-415-555-0199): PSI drift 0.3142 detected on "
        "gold.streaming_taxi_features for high_tip classifier."
    ),
    dry_run: bool = True,
) -> dict[str, Any]:
    """Assemble and execute the Lesson 07.4 ADK 2.x Lakehouse MLOps Capstone `Workflow`."""
    _ = (cfg, incident_prompt, dry_run)
    raise NotImplementedError(
        "TODO (Lesson 07.4 Capstone): Construct the Google ADK 2.x Workflow graph "
        "(FunctionNode, parallel LlmAgent branches, JoinNode) with Cloud DLP + Model Armor "
        "screening, public Hosted MCP diagnostics, KFP DataprocPySparkBatchOp retraining, "
        "and scoped state teardown."
    )


def main() -> None:
    """Run Lesson 07.4 starter capstone exercise."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    cfg = LabConfig.from_env()
    result = build_capstone_workflow(cfg, dry_run=True)
    print(f"Capstone workflow result: {result}")


if __name__ == "__main__":
    main()
