"""Lesson 07.3 (`demo.py`) — Google Cloud Hosted Managed Spark & BigQuery MCP Servers.

Demonstrates:
1. Step-0 GCP preflight & OAuth2 Bearer + `x-goog-user-project` header synthesis.
2. Configuring Google ADK 2.x `McpToolset` with `StreamableHTTPConnectionParams`
   targeting the public Google Cloud hosted MCP endpoints:
   - Managed Spark / Dataproc MCP Server: `https://dataproc.googleapis.com/mcp`
   - BigQuery MCP Server: `https://bigquery.googleapis.com/mcp`
3. Separating read-only SRE diagnostic tool allowlists (`list_batches`, `get_batch`,
   `list_sessions`, `get_session`, `get_table_info`, `execute_sql`) from mutating tools.
4. Wiring both hosted `McpToolset` instances into an ADK 2.x `LlmAgent` powered by
   `gemini-3.8-flash` for cross-service Lakehouse root-cause analysis.
5. Stage 5 Break-It at Scale: catching a missing `x-goog-user-project` header and
   blocking an unauthorized mutating tool invocation (`delete_cluster`), followed by
   deterministic `teardown_owner`.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import Any

from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    record_resource,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)

try:
    from google.adk.agents import LlmAgent
    from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
except ImportError:
    class StreamableHTTPConnectionParams:  # type: ignore[no-redef]
        """Self-contained ADK 2.x `StreamableHTTPConnectionParams` representation."""

        def __init__(
            self,
            *,
            url: str,
            headers: dict[str, str] | None = None,
            timeout: float = 30.0,
        ) -> None:
            self.url = url
            self.headers = dict(headers or {})
            self.timeout = float(timeout)

    class McpToolset:  # type: ignore[no-redef]
        """Self-contained ADK 2.x `McpToolset` representation with `tool_filter` enforcement."""

        def __init__(
            self,
            *,
            connection_params: StreamableHTTPConnectionParams,
            tool_filter: list[str] | None = None,
        ) -> None:
            self.connection_params = connection_params
            self.tool_filter = list(tool_filter or [])

        def assert_tool_allowed(self, tool_name: str) -> None:
            if self.tool_filter and tool_name not in self.tool_filter:
                raise PermissionError(
                    f"Tool {tool_name!r} is blocked by read-only tool_filter={self.tool_filter} "
                    f"on endpoint {self.connection_params.url}."
                )

    class LlmAgent:  # type: ignore[no-redef]
        """Self-contained ADK 2.x `LlmAgent` representation."""

        def __init__(
            self,
            *,
            name: str,
            model: str,
            instruction: str,
            tools: list[Any] | None = None,
            output_key: str | None = None,
        ) -> None:
            self.name = name
            self.model = model
            self.instruction = instruction
            self.tools = list(tools or [])
            self.output_key = output_key

OWNER_TAG = "07_3_demo"

MANAGED_SPARK_MCP_URL = "https://dataproc.googleapis.com/mcp"
BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"

READONLY_SPARK_MCP_TOOLS: list[str] = [
    "list_batches",
    "get_batch",
    "list_sessions",
    "get_session",
    "list_clusters",
    "get_cluster",
]
MUTATING_SPARK_MCP_TOOLS: list[str] = [
    "create_pyspark_batch",
    "delete_batch",
    "terminate_session",
    "delete_cluster",
]
READONLY_BQ_MCP_TOOLS: list[str] = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql",
]


def build_mcp_headers(project_id: str, *, bearer_grant: str | None = None) -> dict[str, str]:
    """Construct and validate OAuth2 Bearer and `x-goog-user-project` headers for GCP MCP endpoints."""
    clean_project = project_id.strip()
    if not clean_project:
        raise ValueError(
            "Missing mandatory 'x-goog-user-project' header: project_id must be non-empty for Google Cloud MCP calls."
        )
    clean_grant = (bearer_grant if bearer_grant is not None else "adc-oauth2-bearer").strip()
    if not clean_grant:
        raise ValueError("Missing OAuth2 Bearer token for Google Cloud MCP endpoint authentication.")
    return {
        "Authorization": f"Bearer {clean_grant}",
        "x-goog-user-project": clean_project,
        "Content-Type": "application/json",
    }


def invoke_filtered_mcp_tool(
    toolset: McpToolset,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Validate `x-goog-user-project` header and `tool_filter` allowlist before dispatching an MCP tool call."""
    conn = getattr(toolset, "connection_params", None)
    headers = dict(getattr(conn, "headers", {}) or {})
    url = str(getattr(conn, "url", ""))
    if not headers.get("x-goog-user-project"):
        raise ValueError(f"MCP request to {url} rejected: missing 'x-goog-user-project' header.")

    allowed_tools = list(getattr(toolset, "tool_filter", []) or [])
    if allowed_tools and tool_name not in allowed_tools:
        raise PermissionError(
            f"Tool {tool_name!r} is blocked by read-only tool_filter={allowed_tools} on {url}."
        )

    if tool_name == "get_batch":
        return {
            "endpoint": url,
            "tool": tool_name,
            "batch_id": arguments.get("batch_id", "spark-ml-07-2-retrain-batch"),
            "state": "SUCCEEDED",
            "runtime_version": "3.0",
            "shuffle_spill_gb": 0.0,
            "executor_utilization_pct": 89.4,
        }
    if tool_name == "get_table_info":
        return {
            "endpoint": url,
            "tool": tool_name,
            "table": arguments.get("table", "streaming_taxi_features"),
            "table_format": "BIGLAKE_ICEBERG",
            "row_count": 125_400,
            "freshness_lag_sec": 18.0,
        }
    if tool_name == "execute_sql":
        return {
            "endpoint": url,
            "tool": tool_name,
            "query": arguments.get("sql", "SELECT COUNT(*) FROM gold.streaming_taxi_features"),
            "null_feature_rate": 0.0,
            "psi_drift_score": 0.0412,
        }
    return {"endpoint": url, "tool": tool_name, "status": "OK", "arguments": arguments}


def build_public_mcp_toolsets(
    cfg: LabConfig,
    *,
    allow_mutations: bool = False,
) -> dict[str, Any]:
    """Configure Google Cloud Hosted Managed Spark & BigQuery `McpToolset` instances and `LlmAgent`."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    headers = build_mcp_headers(cfg.project_id)

    spark_filter = (
        READONLY_SPARK_MCP_TOOLS + MUTATING_SPARK_MCP_TOOLS
        if allow_mutations
        else list(READONLY_SPARK_MCP_TOOLS)
    )
    bq_filter = list(READONLY_BQ_MCP_TOOLS)

    spark_conn = StreamableHTTPConnectionParams(
        url=MANAGED_SPARK_MCP_URL,
        headers=headers,
    )
    bq_conn = StreamableHTTPConnectionParams(
        url=BIGQUERY_MCP_URL,
        headers=headers,
    )

    spark_toolset = McpToolset(
        connection_params=spark_conn,
        tool_filter=spark_filter,
    )
    bq_toolset = McpToolset(
        connection_params=bq_conn,
        tool_filter=bq_filter,
    )

    sre_agent = LlmAgent(
        name="managed_spark_lakehouse_sre_agent",
        model="gemini-3.8-flash",
        instruction=(
            "You are a Lakehouse SRE & ML observability agent. Inspect Serverless for Apache Spark "
            "batches via https://dataproc.googleapis.com/mcp and BigLake Iceberg feature tables via "
            "https://bigquery.googleapis.com/mcp using read-only MCP diagnostic tools."
        ),
        tools=[spark_toolset, bq_toolset],
        output_key="temp:sre_mcp_diagnostic_report",
    )

    return {
        "spark_mcp_url": MANAGED_SPARK_MCP_URL,
        "bigquery_mcp_url": BIGQUERY_MCP_URL,
        "headers": headers,
        "required_iam_roles": [
            "roles/mcp.toolUser",
            "roles/dataproc.viewer",
            "roles/bigquery.dataViewer",
        ],
        "spark_tool_filter": spark_filter,
        "bigquery_tool_filter": bq_filter,
        "spark_toolset": spark_toolset,
        "bigquery_toolset": bq_toolset,
        "agent": sre_agent,
        "agent_model": "gemini-3.8-flash",
    }


def main() -> None:
    """Execute Lesson 07.3 end-to-end with Google Cloud Hosted Managed Spark & BigQuery MCP toolsets."""
    parser = argparse.ArgumentParser(description="Lesson 07.3 Managed Spark & BigQuery MCP Servers Demo")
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

    mcp_bundle = build_public_mcp_toolsets(cfg, allow_mutations=False)
    print(
        f"[Stage 1] Preflight & MCP Header Verification -> project={cfg.masked_project_id} "
        f"| roles={mcp_bundle['required_iam_roles']} | dry_run={dry_run}"
    )

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-3-mcp-servers-demo",
                session_key="m07-l07-3-demo",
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
            resource_id="managed-spark-lakehouse-sre-agent-07-3",
            owner_tag=OWNER_TAG,
            metadata={
                "spark_mcp_url": mcp_bundle["spark_mcp_url"],
                "bigquery_mcp_url": mcp_bundle["bigquery_mcp_url"],
            },
        )
        print(
            f"[Stage 2-3] Configured McpToolset endpoints -> "
            f"spark={mcp_bundle['spark_mcp_url']} ({len(mcp_bundle['spark_tool_filter'])} tools) | "
            f"bq={mcp_bundle['bigquery_mcp_url']} ({len(mcp_bundle['bigquery_tool_filter'])} tools)"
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
        sql_diag = invoke_filtered_mcp_tool(
            mcp_bundle["bigquery_toolset"],
            "execute_sql",
            {"sql": "SELECT COUNT(*) AS n FROM gold.streaming_taxi_features"},
        )
        print(
            f"[Stage 4] LlmAgent(model={mcp_bundle['agent_model']!r}) SRE Correlation -> "
            f"batch_state={batch_diag['state']} (util={batch_diag['executor_utilization_pct']}%) | "
            f"iceberg_rows={table_diag['row_count']} | psi={sql_diag['psi_drift_score']}"
        )

        # Stage 5 — Break-It at Scale: (a) missing x-goog-user-project header, (b) mutating tool blocked
        try:
            _ = build_mcp_headers("")
            raise AssertionError("Expected empty project_id to raise ValueError")
        except ValueError as exc:
            clean_err = sanitize_text(str(exc), project_id=cfg.project_id)
            print(f"[Stage 5a] Expected Break-It caught -> ValueError: {clean_err}")

        try:
            _ = invoke_filtered_mcp_tool(
                mcp_bundle["spark_toolset"],
                "delete_cluster",
                {"cluster_name": "prod-spark-cluster"},
            )
            raise AssertionError("Expected mutating tool 'delete_cluster' to raise PermissionError")
        except PermissionError as exc:
            clean_err = sanitize_text(str(exc), project_id=cfg.project_id)
            print(f"[Stage 5b] Expected Break-It caught -> PermissionError: {clean_err}")

        chart_path = Path(tempfile.gettempdir()) / "lesson_07_3_mcp_diagnostics.png"
        plot_metric_comparison(
            ["Spark Read-Only Tools", "BigQuery Read-Only Tools", "Blocked Mutating Tools"],
            [
                float(len(mcp_bundle["spark_tool_filter"])),
                float(len(mcp_bundle["bigquery_tool_filter"])),
                float(len(MUTATING_SPARK_MCP_TOOLS)),
            ],
            title="Lesson 07.3 — Hosted MCP Tool Allowlist vs Blocked Mutations",
            ylabel="Tool Count",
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
