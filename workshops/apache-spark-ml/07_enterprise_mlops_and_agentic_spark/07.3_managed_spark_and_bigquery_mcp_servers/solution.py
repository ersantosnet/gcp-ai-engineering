"""Lesson 07.3 (`solution.py`) — Reference Solution for Managed Spark & BigQuery MCP Servers."""

from __future__ import annotations

import argparse
import importlib.util
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    record_resource,
    teardown_owner,
    verify_gcp_preflight,
)

_DEMO_PATH = Path(__file__).resolve().parent / "demo.py"
_DEMO_SPEC = importlib.util.spec_from_file_location("lesson_07_3_demo", _DEMO_PATH)
assert _DEMO_SPEC is not None and _DEMO_SPEC.loader is not None
_DEMO_MOD = importlib.util.module_from_spec(_DEMO_SPEC)
_DEMO_SPEC.loader.exec_module(_DEMO_MOD)

BIGQUERY_MCP_URL = _DEMO_MOD.BIGQUERY_MCP_URL
LlmAgent = _DEMO_MOD.LlmAgent
MANAGED_SPARK_MCP_URL = _DEMO_MOD.MANAGED_SPARK_MCP_URL
McpToolset = _DEMO_MOD.McpToolset
StreamableHTTPConnectionParams = _DEMO_MOD.StreamableHTTPConnectionParams
build_mcp_headers = _DEMO_MOD.build_mcp_headers
build_public_mcp_toolsets = _DEMO_MOD.build_public_mcp_toolsets
invoke_filtered_mcp_tool = _DEMO_MOD.invoke_filtered_mcp_tool

OWNER_TAG = "07_3_solution"

__all__ = [
    "BIGQUERY_MCP_URL",
    "LlmAgent",
    "MANAGED_SPARK_MCP_URL",
    "McpToolset",
    "StreamableHTTPConnectionParams",
    "build_mcp_headers",
    "build_public_mcp_toolsets",
    "invoke_filtered_mcp_tool",
]


def main() -> None:
    """Run Lesson 07.3 reference solution verifying public Google Cloud Hosted MCP toolsets."""
    parser = argparse.ArgumentParser(description="Lesson 07.3 Managed Spark & BigQuery MCP Solution")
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

    mcp_bundle: dict[str, Any] = build_public_mcp_toolsets(cfg, allow_mutations=False)
    assert mcp_bundle["spark_mcp_url"] == "https://dataproc.googleapis.com/mcp"
    assert mcp_bundle["bigquery_mcp_url"] == "https://bigquery.googleapis.com/mcp"
    assert mcp_bundle["headers"]["x-goog-user-project"] == cfg.project_id
    assert "delete_cluster" not in mcp_bundle["spark_tool_filter"]
    assert mcp_bundle["agent_model"] == "gemini-3.8-flash"

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-3-mcp-servers-solution",
                session_key="m07-l07-3-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    try:
        record_resource(
            kind="mcp_agent_session",
            resource_id="managed-spark-lakehouse-sre-agent-07-3-sol",
            owner_tag=OWNER_TAG,
            metadata={
                "spark_mcp_url": mcp_bundle["spark_mcp_url"],
                "bigquery_mcp_url": mcp_bundle["bigquery_mcp_url"],
            },
        )
        batch_diag = invoke_filtered_mcp_tool(
            mcp_bundle["spark_toolset"],
            "get_batch",
            {"batch_id": "spark-ml-07-2-retrain-batch"},
        )
        table_diag = invoke_filtered_mcp_tool(
            mcp_bundle["bigquery_toolset"],
            "get_table_info",
            {"dataset": cfg.bq_dataset, "table": "streaming_taxi_features"},
        )
        assert batch_diag["state"] == "SUCCEEDED"
        assert table_diag["table_format"] == "BIGLAKE_ICEBERG"

        print(
            f"[Lesson 07.3 Solution] Verified McpToolset ({mcp_bundle['spark_mcp_url']} & "
            f"{mcp_bundle['bigquery_mcp_url']}) -> LlmAgent(model={mcp_bundle['agent_model']!r}) "
            f"| batch_state={batch_diag['state']} | table_format={table_diag['table_format']}"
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
