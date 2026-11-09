# Lesson 07.3 — Google Cloud Hosted Managed Spark & BigQuery MCP Servers

[![Open in BigQuery Studio](https://img.shields.io/badge/Open_in-BigQuery_Studio-4285F4?logo=googlebigquery&logoColor=white)](https://console.cloud.google.com/bigquery)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/erisantos/gcp-ai-engineering/blob/main/workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/07.3_managed_spark_and_bigquery_mcp_servers.ipynb)
[![Open in Colab Enterprise](https://img.shields.io/badge/Open_in-Colab_Enterprise-4285F4?logo=googlecloud&logoColor=white)](https://console.cloud.google.com/vertex-ai/colab/notebooks)
[![Open in Vertex AI Workbench](https://img.shields.io/badge/Open_in-Vertex_AI_Workbench-4285F4?logo=googlecloud&logoColor=white)](https://console.cloud.google.com/vertex-ai/workbench/instances)
[![View on GitHub](https://img.shields.io/badge/View_on-GitHub-181717?logo=github&logoColor=white)](https://github.com/erisantos/gcp-ai-engineering/blob/main/workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/07.3_managed_spark_and_bigquery_mcp_servers.ipynb)

> **Module 07 References**: [Lecture Notes (`lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md`)](../../lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md) | [Reference Architecture (`architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md`)](../../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md) | [Module 07 Index (`../README.md`)](../README.md)

## Learning Objectives

1. **Connect to Public Google Cloud Hosted MCP Endpoints**: Configure `McpToolset` with `StreamableHTTPConnectionParams` targeting the official Google Cloud Managed Service for Apache Spark MCP Server (`https://dataproc.googleapis.com/mcp`) and BigQuery MCP Server (`https://bigquery.googleapis.com/mcp`).
2. **Enforce OAuth2 Bearer & Quota Project Headers**: Populate `Authorization: Bearer <token>` from Application Default Credentials (`google.auth.default`) alongside the mandatory `x-goog-user-project` quota attribution header.
3. **Isolate Read-Only Diagnostic Tools from Mutating Operations**: Apply explicit `tool_filter` allowlists and least-privilege IAM roles (`roles/mcp.toolUser`, `roles/dataproc.viewer`, `roles/bigquery.dataViewer`) so SRE diagnostic agents cannot terminate clusters or drop tables without human approval.
4. **Construct a Grounded Lakehouse SRE `LlmAgent`**: Wire both hosted `McpToolset` instances into a Google ADK 2.x `LlmAgent` powered by `gemini-3.8-flash` to correlate Spark batch execution metrics with BigLake Iceberg / BigQuery table health.

## Lesson Files

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`07.3_managed_spark_and_bigquery_mcp_servers.ipynb`](07.3_managed_spark_and_bigquery_mcp_servers.ipynb) | Interactive 8-stage workshop notebook with pre-executed outputs | 5 runtimes (Colab, Colab Enterprise, Workbench, BigQuery Studio, Local) |
| [`demo.py`](demo.py) | Standalone end-to-end demonstration of `McpToolset`, `StreamableHTTPConnectionParams`, and `LlmAgent` diagnostics | `python3 demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Starter stub for configuring public Google Cloud MCP toolsets and read-only filters (`NotImplementedError`) | `python3 exercise.py` (exits non-zero until completed) |
| [`solution.py`](solution.py) | Complete reference solution passing all public MCP URL, header, tool-filter, and `LlmAgent` assertions | `python3 solution.py --dry-run` |

## Architecture: Google Cloud Hosted MCP Control Plane for Spark & BigQuery

```mermaid
flowchart TB
    subgraph Agent["Google ADK 2.x SRE Agent (gemini-3.8-flash)"]
        LLM["LlmAgent<br/>name = 'managed_spark_lakehouse_sre_agent'"]
        SparkMCP["McpToolset (Read-Only Filter)<br/>StreamableHTTPConnectionParams<br/>url = 'https://dataproc.googleapis.com/mcp'"]
        BQMCP["McpToolset (Read-Only Filter)<br/>StreamableHTTPConnectionParams<br/>url = 'https://bigquery.googleapis.com/mcp'"]
        LLM --> SparkMCP
        LLM --> BQMCP
    end

    subgraph Auth["Google Cloud IAM & Quota Boundary"]
        Headers["HTTP Headers<br/>Authorization: Bearer &lt;OAuth2 Token&gt;<br/>x-goog-user-project: &lt;Project ID&gt;"]
        IAM["IAM Roles<br/>roles/mcp.toolUser<br/>roles/dataproc.viewer<br/>roles/bigquery.dataViewer"]
        SparkMCP --> Headers
        BQMCP --> Headers
        Headers --> IAM
    end

    subgraph GCP["Public Google Cloud Hosted MCP Endpoints"]
        DP["Managed Spark MCP Server<br/>https://dataproc.googleapis.com/mcp<br/>(list_batches, get_batch, list_sessions, get_session)"]
        BQ["BigQuery MCP Server<br/>https://bigquery.googleapis.com/mcp<br/>(list_dataset_ids, get_table_info, execute_sql)"]
        IAM --> DP
        IAM --> BQ
    end
```

## Public Google Cloud Hosted MCP Server Endpoints vs. Local IDE Wrappers

Production agents deployed on Vertex AI Agent Engine, Cloud Run, or GKE must connect to **public Google Cloud hosted Streamable HTTP MCP endpoints** rather than local workstation stdio wrappers:

| Service | Public Hosted Streamable HTTP MCP URL | Required API Service | Read-Only Diagnostic Tool Allowlist | Mutating Tools (Gated by HITL Approval) |
| :--- | :--- | :--- | :--- | :--- |
| **Managed Service for Apache Spark (Dataproc)** | `https://dataproc.googleapis.com/mcp` | `dataproc.googleapis.com` | `list_batches`, `get_batch`, `list_sessions`, `get_session`, `list_clusters`, `get_cluster` | `create_pyspark_batch`, `delete_batch`, `terminate_session`, `delete_cluster` |
| **BigQuery & BigLake Lakehouse** | `https://bigquery.googleapis.com/mcp` | `bigquery.googleapis.com` | `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql` | `execute_ddl`, `drop_table` |

> **Portability Invariant**: Always bind `McpToolset` to the canonical public HTTPS endpoints (`https://dataproc.googleapis.com/mcp` and `https://bigquery.googleapis.com/mcp`). Never hardcode local IDE stdio plugin server names in portable Python code or notebooks.

## Configuring `McpToolset` with `StreamableHTTPConnectionParams`

In Google ADK 2.x (`google.adk.tools.mcp_tool`), `McpToolset` accepts a `StreamableHTTPConnectionParams` object containing the public endpoint URL and request headers, plus an explicit `tool_filter` list:

```python
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

MANAGED_SPARK_MCP_URL = "https://dataproc.googleapis.com/mcp"
BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"

headers = {
    "Authorization": f"Bearer {access_token}",
    "x-goog-user-project": project_id,
}

spark_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MANAGED_SPARK_MCP_URL,
        headers=headers,
    ),
    tool_filter=["list_batches", "get_batch", "list_sessions", "get_session"],
)

bigquery_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=BIGQUERY_MCP_URL,
        headers=headers,
    ),
    tool_filter=["list_dataset_ids", "get_dataset_info", "list_table_ids", "get_table_info", "execute_sql"],
)

sre_agent = LlmAgent(
    name="managed_spark_lakehouse_sre_agent",
    model="gemini-3.8-flash",
    instruction="Diagnose Serverless Spark batch telemetry and BigLake Iceberg feature tables using read-only MCP tools.",
    tools=[spark_mcp_toolset, bigquery_mcp_toolset],
)
```

## IAM & Header Requirements (`x-goog-user-project` & `roles/mcp.toolUser`)

Every request sent to a Google Cloud hosted MCP server traverses the Google Front End (GFE) and Cloud IAM policy enforcement point:

1. **OAuth2 Bearer Token (`Authorization: Bearer <token>`)**: Minted from Application Default Credentials (`google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])`).
2. **Quota & Billing Attribution Header (`x-goog-user-project`)**: Identifies the Google Cloud consumer project billed for MCP tool calls and BigQuery query slots. Omitting `x-goog-user-project` when using user ADC or cross-project service accounts causes a `403 PERMISSION_DENIED` or quota rejection.
3. **IAM Role Bindings**:
   - `roles/mcp.toolUser` grants permission to invoke tools exposed by Google Cloud MCP endpoints.
   - `roles/dataproc.viewer` grants read-only inspection of Serverless Spark batches and interactive sessions.
   - `roles/bigquery.dataViewer` and `roles/bigquery.jobUser` grant read-only query and schema inspection on BigLake Iceberg tables.

## Stage 5 Break-It Scenarios: Missing `x-goog-user-project` & Blocked Mutating Tool Call

In Stage 5 of `demo.py` and the interactive notebook, we test two common enterprise failure modes:

1. **Omitting `x-goog-user-project`**: Calling `build_mcp_headers(project_id="")` raises a deterministic `ValueError` before any network request is dispatched.
2. **Invoking an Unapproved Mutating Tool (`delete_cluster`)**: Attempting to invoke `delete_cluster` against the read-only diagnostic `McpToolset` raises a `PermissionError` because `delete_cluster` is excluded from the `tool_filter` allowlist.

## 8-Stage Interactive Notebook & CLI Walkthrough

| Stage | Notebook / Script Section | Core APIs Exercised | Verification Assertion |
| :---: | :--- | :--- | :--- |
| **1** | Step-0 Environment & Hosted MCP Preflight | `verify_gcp_preflight`, `LlmAgent`, `McpToolset`, `StreamableHTTPConnectionParams` | Public endpoints `https://dataproc.googleapis.com/mcp` and `https://bigquery.googleapis.com/mcp` selected |
| **2** | OAuth2 Bearer & `x-goog-user-project` Header Synthesis | `build_mcp_headers(cfg.project_id)` | Both `Authorization: Bearer ...` and `x-goog-user-project` headers present |
| **3** | Configuring Read-Only `McpToolset` Instances | `McpToolset(connection_params=StreamableHTTPConnectionParams(...), tool_filter=...)` | Read-only tool filters enforced for both Managed Spark (6 tools) and BigQuery (5 tools) |
| **4** | Cross-Service Lakehouse SRE Diagnostics | `LlmAgent(model="gemini-3.8-flash")`, `invoke_filtered_mcp_tool` | Correlates `get_batch` telemetry with `get_table_info` and `execute_sql` on BigLake Iceberg |
| **5** | Break-It at Scale: Missing Header & Blocked Mutation | `build_mcp_headers("")`, `invoke_filtered_mcp_tool(..., "delete_cluster", ...)` | Deterministic `ValueError` and `PermissionError` caught and sanitized |
| **6** | Headless Diagnostic Visualization | `plot_metric_comparison` (`Agg` backend) | Allowed read-only vs. blocked mutating tools chart saved to `nb_07_3_mcp_diagnostics.png` |
| **7** | Reference Solution Verification | `solution.main()` | All public Hosted MCP URL, header, tool-filter, and `LlmAgent` assertions pass |
| **8** | Scoped Resource Ledger Teardown | `teardown_owner(OWNER_TAG)`, `list_resources` | `0` active orphan resources remaining in `.spark_ml_lab_state.json` |

## Zero-Trust Governance Checklist for Google Cloud Hosted MCP Servers

When connecting Google ADK 2.x agents to Google Cloud Hosted MCP endpoints in production:

1. **Always Use Canonical Public Streamable HTTP Endpoints**:
   - Configure `StreamableHTTPConnectionParams(url="https://dataproc.googleapis.com/mcp", headers=...)` for Managed Service for Apache Spark and `StreamableHTTPConnectionParams(url="https://bigquery.googleapis.com/mcp", headers=...)` for BigQuery.
   - Never rely on workstation-only local stdio wrappers in deployed Cloud Run, GKE, or Vertex AI Agent Engine workloads.
2. **Defense-in-Depth Tool Filtering (`tool_filter` + Cloud IAM)**:
   - Client-side `tool_filter` prevents the LLM from even seeing mutating tool schemas (`delete_cluster`, `delete_batch`, `terminate_session`) in its context window during diagnostic turns.
   - Server-side Cloud IAM (`roles/dataproc.viewer`, `roles/bigquery.dataViewer`, `roles/mcp.toolUser`) enforces a hard cryptographic boundary at the Google Front End even if a client-side filter were misconfigured.
3. **Token Refresh & Quota Attribution**:
   - Refresh short-lived OAuth2 access tokens on each session initialization using `google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])`.
   - Always attach `x-goog-user-project` matching the target Lakehouse billing project so BigQuery slot consumption and Dataproc API quota are attributed accurately.

## Running the Lesson Locally

```bash
# 1. Run the complete demonstration in dry-run mode
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/demo.py --dry-run

# 2. Run the reference solution
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/solution.py --dry-run
```

## Official Documentation References

- [Google Cloud Hosted MCP Servers Overview](https://cloud.google.com/docs/ai-ml)
- [Managed Service for Apache Spark — MCP Server Tools Reference (`dataproc.googleapis.com/mcp`)](https://cloud.google.com/dataproc-serverless/docs)
- [BigQuery MCP Server Reference (`bigquery.googleapis.com/mcp`)](https://cloud.google.com/bigquery/docs)
- [Google ADK 2.x — `McpToolset` & `StreamableHTTPConnectionParams` Guide](https://adk.dev/mcp/)
