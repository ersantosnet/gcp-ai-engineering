# Cheatsheet 03 — Tool Type Decision Matrix and BigQuery Guardrails

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 03](../lectures/03_tools_and_grounding_on_google_cloud.md) | [Architecture 03](../architectures/03_bigquery_grounding_and_code_execution_topology.md)

Choose the right ADK `2.15.0` tool abstraction on the first try, configure read-only BigQuery cost guardrails accurately, and avoid deprecated import paths (`m03`, `m04`, `m05`).

## 1. ADK `2.15.0` Tool Selection Decision Matrix

| Tool Abstraction | Canonical ADK `2.15.0` Import Path | Best Use Case | Primary Guardrail / Knob | Lesson |
| :--- | :--- | :--- | :--- | :---: |
| **Python `FunctionTool`** | `google.adk.tools.FunctionTool` *(or plain function)* | Domain-specific business logic, parameterized BigQuery KPI helpers, structured error dicts. | Strict type hints, clear docstrings, explicit `QueryJobConfig(maximum_bytes_billed=...)`. | `l03_1` |
| **`BigQueryToolset`** | `google.adk.integrations.bigquery.BigQueryToolset` | Exploratory schema discovery (`get_table_info`) and SQL analytics over BigQuery datasets. | `WriteMode.BLOCKED`, `maximum_bytes_billed >= 10_485_760`, `max_query_result_rows=50`. | `l03_2` |
| **`AgentTool`** | `google.adk.tools.AgentTool` | Wrapping a focused specialist `LlmAgent` as a callable tool while retaining parent control. | Pass `include_plugins=False` in `2.15.0` to avoid nested-runner deprecation warnings. | `l03_3` |
| **`google_search`** | `google.adk.tools.google_search` | Live public web grounding for external market benchmarks and recent news. | Subject to built-in tool composition limits; inspect grounding metadata citations. | `l03_4` |
| **`VertexAiSearchTool`** | `google.adk.tools.VertexAiSearchTool` | Enterprise grounding over private Discovery Engine data stores (e.g., TheLook policies). | Set `data_store_id=...` and `bypass_multi_tools_limit=True` when pairing with other tools. | `l03_4` |
| **`BuiltInCodeExecutor`** | `google.adk.code_executors.BuiltInCodeExecutor` | Exact Python arithmetic, pandas aggregations, and statistical checks inside Gemini runtime. | Attached via `LlmAgent(code_executor=...)`; zero local host execution risk. | `l03_5` |
| **`load_artifacts`** | `google.adk.tools.load_artifacts` | Loading session-scoped versioned files stored via `GcsArtifactService` into model context. | Pair with `App(plugins=[SaveFilesAsArtifactsPlugin()])` for automatic user uploads. | `l04_4` |
| **`GCSToolset`** | `google.adk.integrations.gcs.GCSToolset` | General-purpose Cloud Storage bucket inspection, listing, and blob reading across buckets. | Scope bucket IAM (`roles/storage.objectViewer` / `objectUser`) to workshop buckets only. | `l04_4` |
| **`McpToolset`** | `google.adk.tools.mcp_tool.McpToolset` | Connecting to local Stdio FastMCP, Cloud Run Streamable HTTP, or Google Cloud Managed MCP. | `tool_filter=[...]`, `tool_list_cache_ttl_seconds=300`, OAuth/ID-token `header_provider`. | `l05_1`–`l05_3` |
| **`ToolboxToolset`** | `google.adk.tools.toolbox_toolset.ToolboxToolset` | Pre-approved, DBA-governed parameterized SQL templates hosted by MCP Toolbox for Databases. | `toolset_name=...` and `bound_params={...}` prevent arbitrary model-generated SQL. | `l05_4` |

## 2. `BigQueryToolConfig` Verified Guardrails (`google.adk.integrations.bigquery.config`)

`BigQueryToolConfig` enforces strict Pydantic validation (`extra='forbid'`). Violating any rule below raises a `ValidationError` at construction time before any BigQuery job is submitted.

| Field | Accepted Values / Constraint | Recommended Workshop Default | Why It Matters |
| :--- | :--- | :--- | :--- |
| `write_mode` | `WriteMode.BLOCKED`, `PROTECTED`, `ALLOWED` | `WriteMode.BLOCKED` | Blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, and `CREATE` statements client-side. |
| `maximum_bytes_billed` | `int >= 10_485_760` (`10 MiB` exact binary floor) | `50 * 1024 * 1024` (`52_428_800`) | Prevents runaway scans (`CROSS JOIN`); decimal `10_000_000` fails validation! |
| `max_query_result_rows` | `int >= 1` | `50` | Keeps tool responses compact so large result sets never blow up the prompt window. |
| `compute_project_id` | GCP project ID billed for query jobs | `os.getenv("GOOGLE_CLOUD_PROJECT") or None` | Required when querying `bigquery-public-data.thelook_ecommerce` under your project quota. |
| `default_project_id` | Must match `compute_project_id` if both set | `None` | Setting a different `default_project_id` raises `ValueError` in `2.15.0`! |
| `default_dataset_id` | Dataset ID string or `None` | `None` | Leave unset when explicitly qualifying `bigquery-public-data.thelook_ecommerce.*`. |
| `location` | `"US"`, `"EU"`, or region | `"US"` | Matches `thelook_ecommerce` multi-region location (`US`). |
| `application_name` | Non-empty string with **no spaces** | `"adk_basics_thelook"` | Added to BigQuery client user-agent for audit visibility; spaces fail validation. |
| `job_labels` | `dict[str, str]`, max `20` keys | `{"workshop": "google-adk"}` | Keys must **not** start with reserved `"adk-bigquery-"` prefix. |
| `kms_key_name` | Cloud KMS key resource path or `None` | `None` | Optional CMEK encryption for destination tables when write modes are enabled. |

## 3. ADK `2.15.0` Import and Deprecation Trap Reference

| Do Not Use (Deprecated or Warning-Prone) | Use Instead in ADK `2.15.0` | Verification Impact |
| :--- | :--- | :--- |
| `from google.adk.tools.bigquery import BigQueryToolset` | `from google.adk.integrations.bigquery import BigQueryToolset` | Eliminates `DeprecationWarning` in `tools/verify_workshop.py` Gate 6. |
| `from google.adk.tools.bigquery.config import BigQueryToolConfig` | `from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode` | Matches `2.15.0` canonical integration namespace. |
| `AgentTool(agent=specialist)` *(default `include_plugins=True`)* | `AgentTool(agent=specialist, include_plugins=False)` | Avoids upstream `runners.py:376` `DeprecationWarning` inside `_NestedRunner`. |
| `from google.adk.code_executors import VertexAiCodeExecutor` | `from google.adk.code_executors import BuiltInCodeExecutor` | `VertexAiCodeExecutor` is deprecated in `2.15.0` (use Sandboxes in Advanced `l03_4`). |
| `from google.adk.tools.mcp_tool import MCPToolset` | `from google.adk.tools.mcp_tool import McpToolset` | CamelCase `McpToolset` is the canonical `2.15.0` symbol. |
| Instantiating `bigquery.Client()` at import time in `agent.py` | Pass `credentials_config=None` or construct client lazily inside tool function | Allows `AgentLoader` / `adk web` to load `agent.py` offline without ADC errors. |

## 4. Copy-Pasteable Read-Only `BigQueryToolset` and `AgentTool` Recipe

```python
import os
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools import AgentTool

bq_toolset = BigQueryToolset(
    credentials_config=None,  # Lazy ADC resolution at tool invocation time
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=50 * 1024 * 1024,  # 50 MiB guardrail (>= 10 MiB floor)
        max_query_result_rows=50,
        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
        location="US",
        application_name="adk_basics_thelook",
        job_labels={"workshop": "google-adk", "stage": "basics"},
    ),
)

sql_specialist = LlmAgent(
    name="thelook_sql_specialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Runs guarded read-only SQL queries on bigquery-public-data.thelook_ecommerce.",
    instruction="Select only required columns and aggregate rows in BigQuery before replying.",
    tools=[bq_toolset],
)

root_agent = LlmAgent(
    name="thelook_executive_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Delegate SQL lookups to thelook_sql_specialist and summarize findings clearly.",
    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
)
```

## 5. Structured `FunctionTool` Error Contract (Never Raise Raw Exceptions)

When a Python `FunctionTool` encounters a missing filter, an invalid date, or a BigQuery `maximum_bytes_billed` rejection, return a concise structured dictionary rather than letting an unhandled exception terminate the invocation. That lets Gemini self-correct cleanly or report an exact diagnostic to the user:

```python
from typing import Any

def top_categories_by_revenue(limit: int = 5, max_bytes_billed: int = 52_428_800) -> dict[str, Any]:
    """Return top TheLook product categories ranked by completed order revenue.

    Args:
        limit: Number of categories to return (1 to 20).
        max_bytes_billed: BigQuery safety cap in bytes (minimum 10_485_760).
    """
    if not 1 <= limit <= 20:
        return {"status": "error", "error_code": "INVALID_LIMIT", "message": "limit must be between 1 and 20."}
    if max_bytes_billed < 10_485_760:
        return {"status": "error", "error_code": "CAP_BELOW_FLOOR", "message": "Use at least 10,485,760 bytes (10 MiB)."}
    # Instantiate google.cloud.bigquery.Client() lazily here (never at module import time)
    return {"status": "ok", "limit": limit, "rows": []}
```

## 6. Grounding Tool Composition and BigQuery Cost Guardrail Reference

| Scenario / Query Pattern | Expected Scan / Behavior | Guardrail Setting |
| :--- | :--- | :--- |
| `get_table_info` / `list_table_ids` | `0` bytes billed (metadata API) | Free schema discovery before writing SQL. |
| Column-pruned `thelook_ecommerce` KPI | `10–15 MiB` (billed at `10 MiB` min -> ~\$0.00007–\$0.00009 at \$6.25/TiB) | Allowed under `50 MiB` cap (`52_428_800` bytes). |
| Accidental `CROSS JOIN` / unpruned scan | `>= 80–250 MiB` | Blocked pre-execution by `maximum_bytes_billed=52_428_800` (\$0.00 billed). |
| `google_search` + custom Python tools | Built-in search cannot be freely mixed with custom function tools on one agent | Isolate `google_search` inside a dedicated specialist wrapped with `AgentTool`. |
| `VertexAiSearchTool` + BigQuery tools | Enterprise grounding over private Discovery Engine data store | Set `bypass_multi_tools_limit=True` on `VertexAiSearchTool` or isolate via `AgentTool`. |
| `BuiltInCodeExecutor` analytics | Runs deterministic Python inside Vertex AI Gemini runtime | Attach via `LlmAgent(code_executor=BuiltInCodeExecutor())` for exact margins and ratios. |

## Official References

- [ADK Custom Tools Overview](https://adk.dev/tools-custom/)
- [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/)
- [ADK BigQuery Integration and BigQueryToolset](https://adk.dev/integrations/bigquery/)
- [BigQuery Public Datasets Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console)
- [BigQuery Cost Control Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
- [ADK Tool and Schema Limitations](https://adk.dev/tools/limitations/)
- [ADK Google Search Tool Integration](https://adk.dev/integrations/google-search/)
- [ADK Vertex AI Search (Agent Search) Integration](https://adk.dev/integrations/agent-search/)
- [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/)
