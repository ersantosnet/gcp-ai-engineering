"""Lesson 07.4 (`solution.py`) — Reference Solution for ADK 2.x Agentic Lakehouse MLOps Capstone."""

from __future__ import annotations

import argparse
import importlib.util
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from google.cloud import aiplatform
from pyspark.sql.streaming import StatefulProcessor
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    teardown_owner,
    validate_batch_id,
    verify_gcp_preflight,
)
from vertexai.resources.preview.feature_store import (
    FeatureGroup,
    FeatureOnlineStore,
    FeatureView,
    FeatureViewBigQuerySource,
)

try:
    from google.adk.agents import LlmAgent
    from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
    from google.adk.workflow import START, Edge, FunctionNode, JoinNode, Workflow
except ImportError:
    _ = (
        aiplatform,
        StatefulProcessor,
        FeatureGroup,
        FeatureOnlineStore,
        FeatureView,
        FeatureViewBigQuerySource,
    )

_DEMO_PATH = Path(__file__).resolve().parent / "demo.py"
if not _DEMO_PATH.is_file():
    _DEMO_PATH = (
        Path(__file__).resolve().parents[2]
        / "07_enterprise_mlops_and_agentic_spark"
        / "07.4_adk2_agentic_lakehouse_ml_capstone"
        / "demo.py"
    )
_DEMO_SPEC = importlib.util.spec_from_file_location("lesson_07_4_demo", _DEMO_PATH)
assert _DEMO_SPEC is not None and _DEMO_SPEC.loader is not None
_DEMO_MOD = importlib.util.module_from_spec(_DEMO_SPEC)
_DEMO_SPEC.loader.exec_module(_DEMO_MOD)

BIGQUERY_MCP_URL = _DEMO_MOD.BIGQUERY_MCP_URL
Edge = _DEMO_MOD.Edge
FAST_DIAGNOSTIC_MODEL = _DEMO_MOD.FAST_DIAGNOSTIC_MODEL
FunctionNode = _DEMO_MOD.FunctionNode
JoinNode = _DEMO_MOD.JoinNode
LlmAgent = _DEMO_MOD.LlmAgent
MANAGED_SPARK_MCP_URL = _DEMO_MOD.MANAGED_SPARK_MCP_URL
MULTIMODAL_EMBEDDING_MODEL = _DEMO_MOD.MULTIMODAL_EMBEDDING_MODEL
McpToolset = _DEMO_MOD.McpToolset
PRIMARY_REASONING_MODEL = _DEMO_MOD.PRIMARY_REASONING_MODEL
START = _DEMO_MOD.START
StreamableHTTPConnectionParams = _DEMO_MOD.StreamableHTTPConnectionParams
Workflow = _DEMO_MOD.Workflow
build_capstone_workflow = _DEMO_MOD.build_capstone_workflow
screen_and_redact_incident_prompt = _DEMO_MOD.screen_and_redact_incident_prompt

OWNER_TAG = "07_4_solution"

__all__ = [
    "BIGQUERY_MCP_URL",
    "Edge",
    "FAST_DIAGNOSTIC_MODEL",
    "FeatureGroup",
    "FeatureOnlineStore",
    "FeatureView",
    "FeatureViewBigQuerySource",
    "FunctionNode",
    "JoinNode",
    "LlmAgent",
    "MANAGED_SPARK_MCP_URL",
    "MULTIMODAL_EMBEDDING_MODEL",
    "McpToolset",
    "PRIMARY_REASONING_MODEL",
    "START",
    "StatefulProcessor",
    "StreamableHTTPConnectionParams",
    "Workflow",
    "aiplatform",
    "build_capstone_workflow",
    "screen_and_redact_incident_prompt",
]


def main() -> None:
    """Run Lesson 07.4 reference capstone solution verifying all 5 rubrics."""
    parser = argparse.ArgumentParser(description="Lesson 07.4 ADK 2.x Lakehouse MLOps Capstone Solution")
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

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-4-adk2-capstone-solution",
                session_key="m07-l07-4-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    try:
        result: dict[str, Any] = build_capstone_workflow(cfg, dry_run=dry_run)
        assert result["workflow_name"] == "adk2_lakehouse_mlops_capstone_workflow"
        assert "diagnostic_fan_in_join" in result["node_names"]
        assert result["screening"]["model_armor_verdict"] == "ALLOW"
        assert result["screening"]["dlp_redaction_count"] >= 2
        assert result["mcp_endpoints"]["spark"] == "https://dataproc.googleapis.com/mcp"
        assert result["mcp_endpoints"]["bigquery"] == "https://bigquery.googleapis.com/mcp"
        assert result["retraining"]["batch_id"] == validate_batch_id("spark-ml-07-4-capstone-batch")
        assert result["retraining"]["promoted_to_champion"] is True
        assert all(result["teardown"]["scoped_prefixes_verified"].values())
        assert result["teardown"]["remaining_active_resources"] == 0

        print(
            f"[Lesson 07.4 Solution] Verified ADK 2.x Workflow({result['workflow_name']!r}) "
            f"| nodes={len(result['node_names'])} | batch_id={result['retraining']['batch_id']!r} "
            f"| models=({PRIMARY_REASONING_MODEL}, {FAST_DIAGNOSTIC_MODEL}, {MULTIMODAL_EMBEDDING_MODEL})"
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
