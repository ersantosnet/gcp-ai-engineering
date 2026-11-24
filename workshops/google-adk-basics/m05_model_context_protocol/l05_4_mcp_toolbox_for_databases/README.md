# Lesson `l05_4`: MCP Toolbox for Databases

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Giving an analyst agent free-form SQL generation (`execute_sql` or `execute_sql_readonly`) is powerful for exploratory work, but regulated finance and merchandising teams often prohibit LLM-authored SQL entirely because one missing `WHERE` filter or unapproved join can distort KPI definitions or scan terabytes.

**MCP Toolbox for Databases** paired with ADK 2.15's **`ToolboxToolset`** solves this cleanly: data engineers commit audited, parameterized SQL statements inside `tools.yaml`, and the LLM passes **only typed parameter values** (such as `row_limit: 3`)—never raw SQL text.

## Learning Objectives

1. Author a declarative `tools.yaml` manifest defining a BigQuery `source`, a parameterized `bigquery-sql` tool (`@row_limit`), and a named `toolset` (`thelook_analytics`).
2. Connect an `LlmAgent` to MCP Toolbox for Databases via `from google.adk.tools.toolbox_toolset import ToolboxToolset`.
3. Verify offline manifest integrity (`sources`, `tools`, `toolsets`, `@parameter` binding, zero mutating DDL/DML) before deploying Toolbox servers.
4. Choose accurately among `BigQueryToolset` (`l03_2`), Managed BigQuery MCP (`l05_3`), and `ToolboxToolset` (`l05_4`).

## Intuition First

- **What it does:** MCP Toolbox runs as a lightweight sidecar or Cloud Run binary (`127.0.0.1:5000` locally) that reads `tools.yaml`, exposes each SQL template as a strongly typed MCP tool, manages connection pooling, and binds `@row_limit` safely at execution time.
- **Why you care:** The model cannot invent table joins, bypass `WHERE oi.status = 'Complete'`, or inject SQL—every query matches the DBA-approved definition of TheLook Net Revenue byte for byte.
- **Knob to turn:** Bind fixed tenant or environment filters with `ToolboxToolset(..., bound_params={"region": "US"})` so the LLM never even sees security-critical query predicates.
- **Python intuition:**
  ```python
  # illustrative
  toolbox_toolset = ToolboxToolset(server_url="http://127.0.0.1:5000", toolset_name="thelook_analytics")
  ```
- **Worked example:** Locking `top_categories_by_revenue` to a column-pruned join on `order_items` and `products` fixes query scan size at ~14.5 MiB (`\$0.00009` per call) and guarantees identical KPI definitions across every executive report.
- **Go deeper:** Review typed tool contracts in [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and [MCP and A2A](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Question<br/>(Top 3 categories by revenue)"] --> A["thelook_toolbox_analyst<br/>(ToolboxToolset)"]
    A -->|"Typed JSON args:<br/>row_limit=3 (no raw SQL)"| TB["MCP Toolbox Server<br/>127.0.0.1:5000<br/>tools.yaml (thelook_analytics)"]
    TB -->|"Parameterized BigQuery SQL<br/>LIMIT @row_limit"| BQ["bigquery-public-data.<br/>thelook_ecommerce"]
    BQ --> TB --> A --> OUT["Consistent KPI Ranking"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_model_context_protocol/l05_3_google_cloud_managed_mcp/agent.py
+++ m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/agent.py
@@ -1,3 +1,3 @@
-"""TheLook analyst connected to Google Cloud's Managed BigQuery MCP server (read-only)."""
+"""TheLook analyst loading DBA-approved SQL templates via ADK ToolboxToolset."""
 
 from __future__ import annotations
@@ -6,57 +6,23 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.readonly_context import ReadonlyContext
-from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
+from google.adk.tools.toolbox_toolset import ToolboxToolset
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-BILLING_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "<your-gcp-project-id>")
-BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
-READONLY_BQ_MCP_TOOLS: list[str] = [
-    "list_dataset_ids",
-    "get_dataset_info",
-    "list_table_ids",
-    "get_table_info",
-    "execute_sql_readonly",
-]
+TOOLBOX_URL = os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000")
 
-
-def gcp_mcp_auth_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
-    """Attach ADC OAuth bearer token and quota project header for Google Cloud Managed MCP."""
-    _ = readonly_context
-    import google.auth
-    from google.auth.transport.requests import Request
-
-    creds, detected_project = google.auth.default(
-        scopes=["https://www.googleapis.com/auth/cloud-platform"]
-    )
-    creds.refresh(Request())
-    project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or detected_project or ""
-    return {
-        "Authorization": f"Bearer {creds.token}",
-        "x-goog-user-project": project_id,
-    }
-
-
-bigquery_mcp_toolset = McpToolset(
-    connection_params=StreamableHTTPConnectionParams(
-        url=BIGQUERY_MCP_URL,
-        timeout=30.0,
-    ),
-    header_provider=gcp_mcp_auth_headers,
-    tool_filter=READONLY_BQ_MCP_TOOLS,
+toolbox_toolset = ToolboxToolset(
+    server_url=TOOLBOX_URL,
+    toolset_name="thelook_analytics",
 )
 
 root_agent = LlmAgent(
-    name="thelook_managed_bq_mcp_analyst",
+    name="thelook_toolbox_analyst",
     model=DEFAULT_MODEL,
-    description="Read-only TheLook analyst using Google Cloud's Managed BigQuery MCP endpoint.",
+    description="TheLook SQL-template analyst using MCP Toolbox for Databases.",
     instruction=(
-        "You are the TheLook analyst connected to Google Cloud's managed BigQuery MCP server.\n"
-        "Query only `bigquery-public-data.thelook_ecommerce` using read-only MCP tools "
-        "(`list_table_ids`, `get_table_info`, `execute_sql_readonly`) and keep queries concise "
-        "with `LIMIT 5`.\n"
-        f"Always pass `projectId=\"{BILLING_PROJECT}\"` to `execute_sql_readonly` "
-        "(never `bigquery-public-data`)."
+        "You are the TheLook SQL-template analyst.\n"
+        "Invoke the pre-approved MCP Toolbox tools from toolset `thelook_analytics` "
+        "using typed parameters only (never write raw SQL yourself)."
     ),
-    tools=[bigquery_mcp_toolset],
+    tools=[toolbox_toolset],
 )
```
<!-- adk-lesson-diff:end -->

- Replaces free-form `McpToolset` queries against `https://bigquery.googleapis.com/mcp` (`l05_3`) with **`ToolboxToolset(server_url=TOOLBOX_URL, toolset_name="thelook_analytics")`**.
- Moves SQL authoring completely out of Python and prompts into the version-controlled `tools.yaml` manifest.

## Code Walkthrough

`tools.yaml` declares the BigQuery source, the audited parameterized `top_categories_by_revenue` SQL query, and the `thelook_analytics` toolset:

```yaml
sources:
  thelook-bq:
    kind: bigquery
    project: ${GOOGLE_CLOUD_PROJECT}
    location: US

tools:
  top_categories_by_revenue:
    kind: bigquery-sql
    source: thelook-bq
    description: Return top TheLook product categories ranked by completed order revenue.
    parameters:
      - name: row_limit
        type: integer
        description: Maximum number of categories to return (1-20).
    statement: |
      SELECT
        p.category,
        COUNT(DISTINCT oi.order_id) AS orders,
        ROUND(SUM(oi.sale_price), 2) AS revenue_usd
      FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
      JOIN `bigquery-public-data.thelook_ecommerce.products` AS p ON oi.product_id = p.id
      WHERE oi.status = 'Complete'
      GROUP BY p.category
      ORDER BY revenue_usd DESC
      LIMIT @row_limit;

toolsets:
  thelook_analytics:
    - top_categories_by_revenue
```

`agent.py` stays clean and declarative (`ToolboxToolset` delegates lazily, so `AgentLoader` succeeds offline with zero running Toolbox server):

```python
TOOLBOX_URL = os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000")

toolbox_toolset = ToolboxToolset(
    server_url=TOOLBOX_URL,
    toolset_name="thelook_analytics",
)

root_agent = LlmAgent(
    name="thelook_toolbox_analyst",
    model=DEFAULT_MODEL,
    description="TheLook SQL-template analyst using MCP Toolbox for Databases.",
    instruction=(
        "You are the TheLook SQL-template analyst.\n"
        "Invoke the pre-approved MCP Toolbox tools from toolset `thelook_analytics` "
        "using typed parameters only (never write raw SQL yourself)."
    ),
    tools=[toolbox_toolset],
)
```

In `demo.py`, `--offline` mode parses and validates `tools.yaml` with `yaml.safe_load` and runs an offline clone of `root_agent` whose `top_categories_by_revenue(row_limit)` function executes against `FakeBigQueryClient`.

## Run It

```bash
# Terminal 1 (optional local live test): launch MCP Toolbox binary on 127.0.0.1:5000
toolbox --tools-file workshops/google-adk-basics/m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/tools.yaml --address 127.0.0.1 --port 5000

# Terminal 2 (live default against running Toolbox server)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/demo.py

# Deterministic offline CI mode (validates tools.yaml + FakeBigQueryClient)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/demo.py --offline

# Interactive ADK Web UI (loopback :8000, zero conflict with Toolbox :5000)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies that `tools.yaml` binds `LIMIT @row_limit` via BigQuery query parameters (never `{row_limit}` string interpolation) and rejects out-of-range limits (`row_limit=999 > 20`) plus any mutating DDL/DML keywords.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output); the audited query scans ~14.5 MiB (`\$0.00009`).
- **Cloud footprint:** Zero persistent cloud resources created locally; stop any local `toolbox` process with `Ctrl+C`.

## Exercise

Open `exercise.py` and implement `validate_toolbox_manifest(manifest_path)` to enforce non-empty `sources`/`tools`/`toolsets`, `@` parameterized SQL, zero `{...}` interpolation, and zero mutating DDL/DML.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l05_3`: Google Cloud Managed MCP (BigQuery)](../l05_3_google_cloud_managed_mcp/README.md)
- **Next:** [Lesson `l06_1`: Declarative YAML Agents](../../m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/README.md)
- **Module Home:** [Module 05 — Model Context Protocol (MCP)](../README.md)

## Official Documentation

- [ADK MCP Toolbox for Databases (ToolboxToolset)](https://adk.dev/integrations/mcp-toolbox-for-databases/)
- [BigQuery Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox)

## Go Deeper

- [MCP and A2A Notebook](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Tools and Function Calling Notebook](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
