# Cheatsheet 05 — MCP Transports, Google Cloud Managed MCP, and Toolbox

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 05](../lectures/05_model_context_protocol_and_managed_mcp.md) | [Architecture 05](../architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md)

Quick-reference sheet for Model Context Protocol (`2026-07-28` specification) transports in ADK `2.15.0`, Cloud Run Streamable HTTP authentication, Google Cloud Managed Remote MCP endpoints, IAM CEL conditions, and `ToolboxToolset` (`m05_model_context_protocol`).

## 1. MCP Transport Comparison (`2026-07-28` Spec + ADK `2.15.0`)

Always import camelCase `McpToolset` from `google.adk.tools.mcp_tool` (never deprecated `MCPToolset`).

| Transport Class | Import Path (`google.adk.tools.mcp_tool`) | Status | Best Use Case & Production Rule |
| :--- | :--- | :---: | :--- |
| `StdioConnectionParams` | `StdioConnectionParams(server_params=StdioServerParameters(...), timeout=30.0)` | **GA** | Local developer tools and FastMCP subprocesses (`l05_1`). Never expose raw subprocesses over a network. |
| `StreamableHTTPConnectionParams` | `StreamableHTTPConnectionParams(url=..., headers=..., timeout=30.0, terminate_on_close=True)` | **GA** | **Standard remote transport** for Cloud Run custom MCP servers (`l05_2`) and Google Cloud Managed MCP (`l05_3`). |
| `SseConnectionParams` | `SseConnectionParams(url=...)` | **Deprecated** | Legacy HTTP+SSE transport from early MCP drafts; migrate all remote servers to `StreamableHTTPConnectionParams`. |

> [!TIP]
> **Port Separation Rule:** Keep `adk web` on `http://127.0.0.1:8000` and local remote-MCP test servers (`l05_2`, `MCP_HTTP_URL`) on `http://127.0.0.1:8081/mcp` so local development never hits an address-in-use collision.

## 2. `McpToolset` and `ToolboxToolset` Key Parameters

| Parameter | Toolset | Purpose & Optimization Knob |
| :--- | :--- | :--- |
| `connection_params` | `McpToolset` | `StdioConnectionParams` or `StreamableHTTPConnectionParams` targeting the MCP server. |
| `tool_filter` | `McpToolset` | Explicit allowlist (`["list_table_ids", "get_table_info", "execute_sql_readonly"]`) or predicate to prune prompt schema bloat and block write tools client-side. |
| `tool_name_prefix` | `McpToolset` | Prefix prepended to discovered tool names (e.g., `"bq_"`) to avoid collisions across multiple MCP servers. |
| `tool_list_cache_ttl_seconds` | `McpToolset` | Caches `tools/list` discovery metadata (e.g., `300` seconds) to eliminate redundant RPC round-trips on every turn. |
| `header_provider` | `McpToolset` | Callable `(ReadonlyContext) -> dict[str, str]` injecting fresh OAuth Bearer or Cloud Run OIDC ID tokens per request. |
| `require_confirmation` | `McpToolset` | `bool` or callable gating high-impact MCP tool calls behind ADK HITL confirmation (Intermediate `l05_1`). |
| `server_url` | `ToolboxToolset` | Base URL of the MCP Toolbox for Databases server (`google.adk.tools.toolbox_toolset.ToolboxToolset`). |
| `toolset_name` / `tool_names` | `ToolboxToolset` | Loads a named toolset or specific pre-validated SQL tools declared in `tools.yaml`. |
| `bound_params` | `ToolboxToolset` | Server-side / caller-bound parameters (e.g., `{"tenant_id": ...}`) hidden from LLM argument tampering. |
| `auth_token_getters` | `ToolboxToolset` | Map of auth source names to callables returning fresh bearer tokens for authenticated SQL tools. |

## 3. Google Cloud Managed Remote MCP Endpoints Catalog

Google hosts remote Streamable HTTP MCP endpoints across core Cloud services. Every endpoint enforces Google Cloud IAM and OAuth Bearer authentication (never API keys!).

| Google Cloud Service | Managed MCP Endpoint URL | Stage | Representative Tools / Cross-Reference |
| :--- | :--- | :---: | :--- |
| **BigQuery** *(taught in `l05_3`)* | `https://bigquery.googleapis.com/mcp` | **GA** | `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql_readonly`, `execute_sql`, `get_query_results`, `get_job`, `cancel_job` |
| **Knowledge Catalog (Dataplex)** | `https://dataplex.googleapis.com/mcp` | **GA** | Catalog search, entry metadata lookup, lineage & aspect discovery. |
| **Spanner** | `https://spanner.googleapis.com/mcp` | **GA** | Instance/database inspection, read-only SQL, DDL inspection. |
| **Managed Service for Apache Spark** | `https://dataproc.googleapis.com/mcp` *(or `https://dataproc-{region}.googleapis.com/mcp`)* | **GA** | Serverless Spark batches, sessions, clusters ([Spark MCP Lab](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md)). |
| **Cloud Run** | `https://run.googleapis.com/mcp` | **GA** | Service inspection, revision listing, logs, deployment status. |
| **Cloud Storage** | `https://storage.googleapis.com/storage/mcp` | **GA** | Bucket metadata, object listing, object inspection. |
| **Cloud Observability & Ops** | `https://logging.googleapis.com/mcp`, `monitoring`, `cloudtrace`, `iam`, `sqladmin`, `compute`, `container` | **GA** | Log queries, PromQL metrics, traces, IAM checks, infrastructure metadata. |
| **Agent Retrieval (Vector Search)** | `https://vectorsearch.googleapis.com/mcp` | **Preview** | Managed vector similarity retrieval over indexed embeddings. |
| **Agent Search (Discovery Engine)** | `https://discoveryengine.googleapis.com/mcp` | **Preview** | Enterprise document search over Discovery Engine data stores. |

## 4. Auth and IAM Guardrails for Google Cloud Managed MCP

1. **Mandatory OAuth Headers (Never API Keys):** Every call to `*.googleapis.com/mcp` requires:
   - `Authorization: Bearer <adc_oauth_access_token>` (from `google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])`)
   - `x-goog-user-project: <quota_and_billing_project_id>`
2. **Dual IAM Gate (`roles/mcp.toolUser` + Service Role):** The calling user or runtime SA must hold **both** `roles/mcp.toolUser` (authorizes MCP protocol calls) **and** the underlying service role (e.g., `roles/bigquery.jobUser` + `roles/bigquery.dataViewer`).
3. **IAM CEL Read-Only Condition (`prevent-read-write-tool-use`):** Restrict `roles/mcp.toolUser` bindings with an IAM condition so write tools like `execute_sql` are denied server-side even if an agent removes `tool_filter`:
   ```cel
   resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true
   ```
   Additional CEL attributes include `tool.name` (e.g., `tool.name == "execute_sql_readonly"`) and VPC Service Controls attributes (`mcp.is_mcp`, `mcp.tool.is_read_only`).

## 5. Copy-Pasteable Cloud Run ID-Token and Managed BigQuery MCP Recipes

```python
import os
import google.auth
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

# Pattern A: Cloud Run Remote MCP Server (OIDC ID Token on HTTPS; local 127.0.0.1:8081/mcp)
MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")

def cloud_run_id_token_headers(_ctx) -> dict[str, str]:
    if not MCP_HTTP_URL.startswith("https://"):
        return {}
    audience = MCP_HTTP_URL.rstrip("/").removesuffix("/mcp")
    token = id_token.fetch_id_token(Request(), audience)
    return {"Authorization": f"Bearer {token}"}

cloud_run_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MCP_HTTP_URL,
        timeout=30.0,
    ),
    header_provider=cloud_run_id_token_headers,
    tool_list_cache_ttl_seconds=300,
)

# Pattern B: Google Cloud Managed BigQuery MCP (OAuth Access Token + Read-Only Filter)
def gcp_mcp_oauth_headers(_ctx) -> dict[str, str]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not creds.valid:
        creds.refresh(Request())
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": os.environ["GOOGLE_CLOUD_PROJECT"],
    }

managed_bq_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://bigquery.googleapis.com/mcp",
        timeout=30.0,
    ),
    header_provider=gcp_mcp_oauth_headers,
    tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"],
    tool_list_cache_ttl_seconds=300,
)
```

## 6. Copy-Pasteable `ToolboxToolset` Recipe (`l05_4`)

Use MCP Toolbox for Databases (`ToolboxToolset`) when database administrators want to expose only reviewed, parameterized SQL templates rather than arbitrary free-form SQL:

```python
import os
from google.adk.tools.toolbox_toolset import ToolboxToolset

thelook_toolbox = ToolboxToolset(
    server_url=os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000"),
    toolset_name="thelook_analytics",
    bound_params={
        "row_limit": 20,
    },
)
```

## 7. MCP Troubleshooting and Security Quick Matrix

| Error / Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `HTTP 403 Permission Denied` on `bigquery.googleapis.com/mcp` | Missing `roles/mcp.toolUser` or missing `x-goog-user-project` header. | Grant `roles/mcp.toolUser` + `roles/bigquery.jobUser` and return both `Authorization` and `x-goog-user-project` in `header_provider`. |
| `HTTP 401` calling private Cloud Run MCP server | Sent OAuth access token instead of Cloud Run audience OIDC ID token. | Use `google.oauth2.id_token.fetch_id_token(Request(), cloud_run_url)`. |
| High turn latency (`+150–250 ms/turn`) | Re-fetching `tools/list` on every model turn (`tool_list_cache_ttl_seconds=0`). | Set `tool_list_cache_ttl_seconds=300` on `McpToolset`. |
| Prompt token bloat across MCP tools | Exposing dozens of unused tools from a remote MCP server. | Restrict `tool_filter=[...]` to only the 3–5 read-only tools required. |
| `DeprecationWarning: MCPToolset` or SSE warnings | Using legacy uppercase `MCPToolset` or `SseConnectionParams`. | Switch to camelCase `McpToolset` and `StreamableHTTPConnectionParams`. |
| Port `8000` conflict during local testing | Running local remote MCP server on the same port as `adk web`. | Bind `adk web` to `127.0.0.1:8000` and local MCP HTTP server (`MCP_HTTP_URL`) to `127.0.0.1:8081`. |

## Official References

- [ADK MCP Tools (McpToolset) Guide](https://adk.dev/tools-custom/mcp-tools/)
- [ADK Advanced MCP Patterns](https://adk.dev/tools-custom/mcp-tools/advanced/)
- [Hosting Remote MCP Servers on Cloud Run](https://docs.cloud.google.com/run/docs/host-mcp-servers)
- [Google Cloud Managed MCP Servers Overview](https://docs.cloud.google.com/mcp/overview)
- [Controlling Google Cloud MCP Access with IAM](https://docs.cloud.google.com/mcp/control-mcp-use-iam)
- [Preventing Write Tool Use via MCP IAM Conditions](https://docs.cloud.google.com/mcp/prevent-read-write-tool-use)
- [Using the Google Cloud Managed BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [ADK MCP Toolbox for Databases (ToolboxToolset)](https://adk.dev/integrations/mcp-toolbox-for-databases/)
- [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28)
