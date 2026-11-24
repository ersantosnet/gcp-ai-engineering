# Lesson `l05_3`: Google Cloud Managed MCP (BigQuery)

> **Estimated time:** 30 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery MCP, IAM | **Preview note:** Agent Retrieval (`vectorsearch.googleapis.com/mcp`) catalog entry is Preview

## Why This Matters

Hosting and patching your own MCP server for every Google Cloud data service adds operational overhead you do not need. Google Cloud now operates **Google Cloud Managed Remote MCP Servers** (Streamable HTTP, MCP `2026-07-28`) backed by standard IAM and Cloud Audit Logs—starting with **`https://bigquery.googleapis.com/mcp`**. However, calling a managed MCP endpoint without two-layer read-only controls risks letting a prompt trigger mutating SQL or failing with HTTP 403 when `roles/mcp.toolUser` or `x-goog-user-project` is omitted.

This lesson wires the **TheLook analyst** directly to **`https://bigquery.googleapis.com/mcp`** with client-side `tool_filter` (`execute_sql_readonly`), ADC OAuth headers (never API keys), and server-side IAM CEL conditions (`tool.isReadOnly == true`).

## Learning Objectives

1. Connect ADK's `McpToolset` to Google Cloud's GA Managed BigQuery MCP endpoint (`https://bigquery.googleapis.com/mcp`) over `StreamableHTTPConnectionParams`.
2. Authenticate managed MCP requests using ADC OAuth bearer tokens (`Authorization: Bearer ...`) and `x-goog-user-project` via `header_provider` (zero API keys).
3. Enforce two-layer read-only governance combining ADK's `tool_filter` (`execute_sql_readonly`) with GCP IAM `roles/mcp.toolUser` and CEL condition `tool.isReadOnly == true && resource.service == "bigquery.googleapis.com"`.
4. Navigate the broader Google Cloud Managed MCP catalog across BigQuery, Knowledge Catalog, Spanner, Managed Spark, and Preview Agent Retrieval.

## Intuition First

- **What it does:** Instead of deploying a Cloud Run wrapper around BigQuery (`l05_2`), your agent points `StreamableHTTPConnectionParams(url="https://bigquery.googleapis.com/mcp")` straight at Google's managed MCP gateway, which enforces IAM authorization and executes BigQuery tools on your behalf.
- **Why you care:** Client-side `tool_filter` keeps the prompt focused and avoids presenting mutating tools to Gemini, while server-side IAM `tool.isReadOnly == true` guarantees that even a compromised client or prompt injection cannot run `DROP TABLE` or `DELETE`.
- **Knob to turn:** Pair `tool_filter=READONLY_BQ_MCP_TOOLS` (including `execute_sql_readonly`, excluding `execute_sql`) with IAM `roles/mcp.toolUser` + CEL condition `tool.isReadOnly == true`.
- **Python intuition:**
  ```python
  # illustrative
  readonly_cel = 'tool.isReadOnly == true && resource.service == "bigquery.googleapis.com"'
  ```
- **Worked example:** Querying top 3 TheLook categories via `execute_sql_readonly` scans ~10 MiB (`\$0.00006` on BigQuery on-demand at `\$6.25/TiB`) with zero Cloud Run server maintenance and full Cloud Audit Logs tracing every MCP tool call.
- **Go deeper:** Review protocol governance in [MCP and A2A](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) and [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
flowchart LR
    A["thelook_managed_bq_mcp_analyst<br/>(tool_filter: execute_sql_readonly)"] --> HP["gcp_mcp_auth_headers<br/>(ADC Bearer + x-goog-user-project)"]
    HP --> GW["Google Cloud Managed MCP<br/>https://bigquery.googleapis.com/mcp"]
    GW --> IAM["IAM Enforcement<br/>roles/mcp.toolUser +<br/>tool.isReadOnly == true"]
    IAM --> BQ["BigQuery Public Dataset<br/>bigquery-public-data.thelook_ecommerce"]
```

### Google Cloud Managed Remote MCP Catalog

| Google Cloud Service | Public Managed MCP Endpoint | Launch Stage | Primary IAM Roles | Companion Workshop / Deep Dive |
| :--- | :--- | :---: | :--- | :--- |
| **BigQuery** *(worked example)* | `https://bigquery.googleapis.com/mcp` | **GA** | `roles/mcp.toolUser`, `roles/bigquery.dataViewer`, `roles/bigquery.jobUser` | This lesson (`l05_3`) |
| **Knowledge Catalog (Dataplex)** | `https://dataplex.googleapis.com/mcp` | **GA** | `roles/mcp.toolUser`, `roles/dataplex.viewer` | [Google ADK Intermediate](../../../google-adk-intermediate/README.md) (`m04` governance) |
| **Cloud Spanner** | `https://spanner.googleapis.com/mcp` | **GA** | `roles/mcp.toolUser`, `roles/spanner.databaseReader` | [Google ADK Advanced](../../../google-adk-advanced/README.md) (`l04_5`, optional) |
| **Managed Service for Apache Spark (Dataproc)** | `https://dataproc.googleapis.com/mcp` | **GA** | `roles/mcp.toolUser`, `roles/dataproc.viewer` | [`apache-spark-ml` Lesson 07.3](../../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md) and [Capstone 07.4](../../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/README.md) |
| **Agent Retrieval (Vector Search)** | `https://vectorsearch.googleapis.com/mcp` | **Preview** | `roles/mcp.toolUser`, `roles/aiplatform.user` | Preview catalog reference |

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/agent.py
+++ m05_model_context_protocol/l05_3_google_cloud_managed_mcp/agent.py
@@ -1,3 +1,3 @@
-"""TheLook analyst connecting to a Streamable HTTP MCP server with Cloud Run ID-token auth."""
+"""TheLook analyst connected to Google Cloud's Managed BigQuery MCP server (read-only)."""
 
 from __future__ import annotations
@@ -10,36 +10,53 @@
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")
+BILLING_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "<your-gcp-project-id>")
+BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
+READONLY_BQ_MCP_TOOLS: list[str] = [
+    "list_dataset_ids",
+    "get_dataset_info",
+    "list_table_ids",
+    "get_table_info",
+    "execute_sql_readonly",
+]
 
 
-def cloud_run_id_token_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
-    """Attach an OIDC ID token for HTTPS Cloud Run endpoints or a session header locally."""
-    if MCP_HTTP_URL.startswith("https://"):
-        from google.auth.transport.requests import Request
-        from google.oauth2 import id_token
+def gcp_mcp_auth_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
+    """Attach ADC OAuth bearer token and quota project header for Google Cloud Managed MCP."""
+    _ = readonly_context
+    import google.auth
+    from google.auth.transport.requests import Request
 
-        audience = MCP_HTTP_URL.removesuffix("/mcp")
-        token = id_token.fetch_id_token(Request(), audience)
-        return {"Authorization": f"Bearer {token}"}
-    return {"X-ADK-Session-Id": readonly_context.session.id}
+    creds, detected_project = google.auth.default(
+        scopes=["https://www.googleapis.com/auth/cloud-platform"]
+    )
+    creds.refresh(Request())
+    project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or detected_project or ""
+    return {
+        "Authorization": f"Bearer {creds.token}",
+        "x-goog-user-project": project_id,
+    }
 
 
-toolset = McpToolset(
+bigquery_mcp_toolset = McpToolset(
     connection_params=StreamableHTTPConnectionParams(
-        url=MCP_HTTP_URL,
-        timeout=15.0,
+        url=BIGQUERY_MCP_URL,
+        timeout=30.0,
     ),
-    header_provider=cloud_run_id_token_headers,
+    header_provider=gcp_mcp_auth_headers,
+    tool_filter=READONLY_BQ_MCP_TOOLS,
 )
 
 root_agent = LlmAgent(
-    name="thelook_cloud_run_mcp_analyst",
+    name="thelook_managed_bq_mcp_analyst",
     model=DEFAULT_MODEL,
-    description="TheLook analyst calling a remote Streamable HTTP MCP endpoint.",
+    description="Read-only TheLook analyst using Google Cloud's Managed BigQuery MCP endpoint.",
     instruction=(
-        "You are the TheLook regional KPI analyst connected over Streamable HTTP MCP.\n"
-        "Call the remote MCP tool to retrieve regional revenue summaries and report "
-        "completed order volume and top categories clearly."
+        "You are the TheLook analyst connected to Google Cloud's managed BigQuery MCP server.\n"
+        "Query only `bigquery-public-data.thelook_ecommerce` using read-only MCP tools "
+        "(`list_table_ids`, `get_table_info`, `execute_sql_readonly`) and keep queries concise "
+        "with `LIMIT 5`.\n"
+        f"Always pass `projectId=\"{BILLING_PROJECT}\"` to `execute_sql_readonly` "
+        "(never `bigquery-public-data`)."
     ),
-    tools=[toolset],
+    tools=[bigquery_mcp_toolset],
 )
```
<!-- adk-lesson-diff:end -->

- Points `StreamableHTTPConnectionParams` directly to `https://bigquery.googleapis.com/mcp` instead of a self-hosted Cloud Run server (`l05_2`).
- Replaces Cloud Run ID-token auth with `gcp_mcp_auth_headers` emitting ADC OAuth `Authorization: Bearer ...` and `x-goog-user-project`.
- Adds explicit client-side `tool_filter=READONLY_BQ_MCP_TOOLS` restricting the agent to `execute_sql_readonly` and metadata inspection tools.

## Code Walkthrough

`agent.py` keeps ADC token refresh lazy inside `gcp_mcp_auth_headers` so `AgentLoader` imports cleanly without network calls:

```python
BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
READONLY_BQ_MCP_TOOLS: list[str] = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
]


def gcp_mcp_auth_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
    """Attach ADC OAuth bearer token and quota project header for Google Cloud Managed MCP."""
    _ = readonly_context
    import google.auth
    from google.auth.transport.requests import Request

    creds, detected_project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    creds.refresh(Request())
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or detected_project or ""
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": project_id,
    }


bigquery_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=BIGQUERY_MCP_URL,
        timeout=30.0,
    ),
    header_provider=gcp_mcp_auth_headers,
    tool_filter=READONLY_BQ_MCP_TOOLS,
)
```

## Run It

```bash
# Live default (connects to https://bigquery.googleapis.com/mcp; requires roles/mcp.toolUser)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/demo.py

# Deterministic offline CI mode (FakeBigQueryClient + ScriptedLlm, zero cloud calls)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies that:

1. Mutating SQL (`DELETE FROM orders WHERE order_id = 1001`) raises `PermissionError` under the read-only guardrail.
2. Mutating `execute_sql` is excluded from `READONLY_BQ_MCP_TOOLS`, and omitting `x-goog-user-project` or `roles/mcp.toolUser` triggers HTTP 403 at Google Cloud's MCP gateway (API keys are rejected).

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output); read-only `LIMIT 3` queries scan ~10 MiB (`< \$0.0001`).
- **Cloud footprint:** Zero persistent resources created; `demo.py` closes `bigquery_mcp_toolset` in `finally:`.
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `build_readonly_bq_mcp_toolset(header_provider)` and `build_readonly_iam_condition()`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l05_2`: Remote MCP on Cloud Run (Streamable HTTP)](../l05_2_remote_mcp_on_cloud_run/README.md)
- **Next:** [Lesson `l05_4`: MCP Toolbox for Databases](../l05_4_mcp_toolbox_for_databases/README.md)
- **Module Home:** [Module 05 — Model Context Protocol (MCP)](../README.md)

## Official Documentation

- [Google Cloud Managed MCP Servers Overview](https://docs.cloud.google.com/mcp/overview)
- [Controlling Google Cloud MCP Access with IAM](https://docs.cloud.google.com/mcp/control-mcp-use-iam)
- [Preventing Write Tool Use via MCP IAM Conditions](https://docs.cloud.google.com/mcp/prevent-read-write-tool-use)
- [BigQuery Managed MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)
- [Using the Google Cloud Managed BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [Using the Managed Service for Apache Spark MCP Server](https://docs.cloud.google.com/managed-spark/docs/guides/use-dataproc-mcp)

## Go Deeper

- [MCP and A2A Notebook](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Human-in-the-Loop and Permissions Notebook](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- **See Also:** [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
