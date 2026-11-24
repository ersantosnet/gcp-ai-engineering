# Lesson `l03_2`: First-Party `BigQueryToolset` and Knowledge Catalog Search

> **Estimated time:** 25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery, Dataplex Knowledge Catalog

## Why This Matters

Hand-writing a separate Python wrapper for every analytical question works for fixed KPIs (`l03_1`), but breaks down when analysts need ad-hoc exploration—listing tables, inspecting column descriptions, checking Dataplex Knowledge Catalog metadata, and composing custom `SELECT` queries. Yet granting raw ad-hoc SQL without strict write protection, row limits, and byte ceilings is dangerous.

ADK 2.15 ships a first-party **`BigQueryToolset`** under the non-deprecated `google.adk.integrations.bigquery` package that gives your agent curated discovery and SQL execution tools with built-in guardrails: `WriteMode.BLOCKED`, `maximum_bytes_billed >= 10_485_760`, `max_query_result_rows`, `job_labels`, and `tool_filter`.

## Learning Objectives

1. Import `BigQueryToolset` from `google.adk.integrations.bigquery` and `BigQueryToolConfig`, `WriteMode` from `google.adk.integrations.bigquery.config` with zero deprecation warnings.
2. Enforce read-only safety and billing caps via `WriteMode.BLOCKED`, `maximum_bytes_billed=52_428_800` (50 MiB), `max_query_result_rows=20`, and `job_labels`.
3. Scope exposed capabilities using `tool_filter=["list_table_ids", "get_table_info", "execute_sql", "search_catalog"]` instead of exposing every BigQuery ML or forecasting tool by default.
4. Explain ADK's `compute_project_id` vs. `default_project_id` rule when querying `bigquery-public-data.thelook_ecommerce` billed to your own project.

## 🧠 Intuition First

- **What it does:** `BigQueryToolset` generates a curated suite of first-party ADK tools backed by lazy ADC credentials, validating every SQL job against `BigQueryToolConfig` before BigQuery executes it.
- **Why you care:** You gain schema discovery, Knowledge Catalog search (`search_catalog`), and ad-hoc `SELECT` analytics in ~15 lines of declarative config—while `WriteMode.BLOCKED` blocks every DML/DDL statement and `maximum_bytes_billed` caps scan spend automatically.
- **Knob to turn:** `tool_filter` shrinks the tool surface area (saving input schema tokens and preventing unintended tool calls), `max_query_result_rows=20` protects your context window from 10,000-row dumps, and `maximum_bytes_billed` enforces hard cost ceilings (`>= 10_485_760` bytes = exact `10 MiB`).
- **Python intuition:**
  ```python
  # illustrative
  min_bq_bytes = 10 * 1024 * 1024  # 10,485,760 (10 MiB, NOT 10_000_000!)
  lesson_cap = 50 * 1024 * 1024    # 52,428,800 (50 MiB safe analyst default)
  ```
- **Worked example:** When an analyst asks for top categories, the agent calls `search_catalog` to inspect table governance metadata (`adk_workshop.thelook_orders_copy` = `INTERNAL`) and then runs a `LIMIT`-bounded `execute_sql` query scanning `~14.5 MiB` (`< \$0.0001` on-demand). Passing `5_000_000` bytes (`< 10 MiB`) fails immediately inside Pydantic validation before any API call.
- **Go deeper:** Review tool-selection patterns in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and [`demos/adk-tools-showcase/README.md`](../../../../demos/adk-tools-showcase/README.md).

## Architecture

```mermaid
flowchart LR
    Agent["LlmAgent: thelook_bigquery_toolset_agent"] --> TS["BigQueryToolset<br/>(tool_filter: 4 read-only tools)"]
    TS --> Cfg["BigQueryToolConfig<br/>(WriteMode.BLOCKED, 50 MiB cap, max 20 rows)"]
    Cfg --> Cat["search_catalog<br/>(Dataplex Knowledge Catalog)"]
    Cfg --> Meta["list_table_ids / get_table_info<br/>(TheLook Metadata)"]
    Cfg --> SQL["execute_sql<br/>(Read-Only SELECT on location=US)"]
    SQL --> BQ["BigQuery: bigquery-public-data.thelook_ecommerce"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/agent.py
+++ m03_tools_on_google_cloud/l03_2_bigquery_toolset/agent.py
@@ -1,82 +1,44 @@
-"""Typed Python function tools querying bigquery-public-data.thelook_ecommerce."""
+"""TheLook analyst powered by ADK 2.15 BigQueryToolset with read-only and byte guardrails."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.cloud import bigquery
+from google.adk.integrations.bigquery import BigQueryToolset
+from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
-ALLOWED_TABLES = frozenset({"orders", "order_items", "products", "users"})
-MIN_BYTES_BILLED = 10_485_760  # 10 MiB BigQuery on-demand minimum
-DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024
 
+bq_tool_config = BigQueryToolConfig(
+    write_mode=WriteMode.BLOCKED,
+    maximum_bytes_billed=52_428_800,  # 50 MiB (>= 10_485_760 10 MiB minimum)
+    max_query_result_rows=20,
+    application_name="thelook_analyst_basics",
+    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
+    location="US",
+    job_labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_2"},
+)
 
-def query_thelook_category_revenue(
-    limit: int = 5,
-    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
-) -> dict[str, Any]:
-    """Query top TheLook product categories by completed revenue with a byte cap.
-
-    Args:
-        limit: Maximum number of top categories to return (1 to 20).
-        max_bytes_billed: Hard BigQuery billing cap in bytes (minimum 10,485,760).
-    """
-    if not 1 <= limit <= 20:
-        return {"status": "error", "error": "limit must be between 1 and 20."}
-    if max_bytes_billed < MIN_BYTES_BILLED:
-        return {"status": "error", "error": f"max_bytes_billed must be >= {MIN_BYTES_BILLED}."}
-
-    sql = f"""
-        SELECT
-            p.category,
-            COUNT(DISTINCT oi.order_id) AS orders,
-            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
-        FROM `{THELOOK_DATASET}.order_items` AS oi
-        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
-        WHERE oi.status = 'Complete'
-        GROUP BY p.category
-        ORDER BY revenue_usd DESC
-        LIMIT @row_limit
-    """
-    job_config = bigquery.QueryJobConfig(
-        maximum_bytes_billed=max_bytes_billed,
-        query_parameters=[bigquery.ScalarQueryParameter("row_limit", "INT64", limit)],
-    )
-    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
-    rows = [dict(row) for row in client.query(sql, job_config=job_config).result()]
-    return {"status": "ok", "dataset": THELOOK_DATASET, "rows": rows}
-
-
-def get_thelook_table_schema(table_name: str = "orders") -> dict[str, Any]:
-    """Inspect column names and types for an allowlisted TheLook public table."""
-    cleaned = table_name.strip().lower()
-    if cleaned not in ALLOWED_TABLES:
-        return {
-            "status": "error",
-            "error": f"Table '{table_name}' is not allowlisted.",
-            "allowed": sorted(ALLOWED_TABLES),
-        }
-    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
-    table = client.get_table(f"{THELOOK_DATASET}.{cleaned}")
-    return {
-        "status": "ok",
-        "table": f"{THELOOK_DATASET}.{cleaned}",
-        "columns": [{"name": f.name, "type": f.field_type} for f in table.schema],
-    }
-
+bigquery_toolset = BigQueryToolset(
+    bigquery_tool_config=bq_tool_config,
+    tool_filter=[
+        "list_table_ids",
+        "get_table_info",
+        "execute_sql",
+        "search_catalog",
+    ],
+)
 
 root_agent = LlmAgent(
-    name="thelook_bigquery_function_agent",
+    name="thelook_bigquery_toolset_agent",
     model=DEFAULT_MODEL,
-    description="TheLook analyst equipped with typed, byte-capped BigQuery Python function tools.",
+    description="Read-only TheLook analyst using ADK's built-in BigQueryToolset and Knowledge Catalog search.",
     instruction=(
-        "You are the TheLook e-commerce analyst. Use `query_thelook_category_revenue` "
-        "and `get_thelook_table_schema` to answer revenue and schema questions over "
-        "bigquery-public-data.thelook_ecommerce. Report tool errors transparently."
+        "You are the TheLook e-commerce analyst with read-only BigQueryToolset access. "
+        "Inspect table schemas or catalog entries before writing SELECT queries against "
+        "`bigquery-public-data.thelook_ecommerce`, keep queries concise with LIMIT, and "
+        "never attempt DML or DDL writes."
     ),
-    tools=[query_thelook_category_revenue, get_thelook_table_schema],
+    tools=[bigquery_toolset],
 )
```
<!-- adk-lesson-diff:end -->

- Replaces custom Python SQL functions with ADK 2.15's built-in `BigQueryToolset` imported from the non-deprecated `google.adk.integrations.bigquery` path.
- Configures `BigQueryToolConfig` with `WriteMode.BLOCKED`, `maximum_bytes_billed=52_428_800`, `max_query_result_rows=20`, `compute_project_id`, `location="US"`, and lowercase `job_labels`.
- Restricts exposed tools via `tool_filter` to `list_table_ids`, `get_table_info`, `execute_sql`, and `search_catalog`.

## Code Walkthrough

### 1. Non-Deprecated `BigQueryToolset` Configuration (`agent.py`)

Notice three critical ADK 2.15 details inside `agent.py`:

1. Import from `google.adk.integrations.bigquery` (never deprecated `google.adk.tools.bigquery`).
2. Leave `default_project_id` unset when `compute_project_id` targets your billing project while querying `bigquery-public-data`; ADK raises `ValueError` if `default_project_id != compute_project_id`.
3. Leave `credentials_config=None` so ADC resolves lazily at call time with zero import-time network calls.

```python
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

bq_tool_config = BigQueryToolConfig(
    write_mode=WriteMode.BLOCKED,
    maximum_bytes_billed=52_428_800,  # 50 MiB (>= 10_485_760 10 MiB minimum)
    max_query_result_rows=20,
    application_name="thelook_analyst_basics",
    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
    location="US",
    job_labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_2"},
)

bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=bq_tool_config,
    tool_filter=[
        "list_table_ids",
        "get_table_info",
        "execute_sql",
        "search_catalog",
    ],
)
```

## Run It

```bash
# Live default (Vertex AI + BigQueryToolset against public TheLook dataset in US)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/demo.py

# Deterministic offline CI mode (FakeBigQueryClient + FakeKnowledgeCatalogClient, zero cloud calls)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) validates two non-negotiable BigQuery safety gates:

1. **Sub-10 MiB cap (`maximum_bytes_billed=5_000_000`):** `BigQueryToolConfig` immediately raises `ValidationError` because ADK enforces `maximum_bytes_billed >= 10_485_760` (exact `10 MiB`, not decimal `10_000_000`).
2. **Mutating DML under `WriteMode.BLOCKED` (`DELETE FROM orders WHERE order_id = 1001`):** Rejected before execution (`PermissionError` in offline `FakeBigQueryClient`; dry-run statement-type rejection on live BigQuery).

## Cost and Cleanup

- **BigQuery Guardrails:** `maximum_bytes_billed = 50 MiB` (`52_428_800` bytes), `max_query_result_rows = 20`, and `WriteMode.BLOCKED`. All jobs are tagged with `job_labels` (`workshop=google-adk`, `module=m03`, `lesson=l03_2`) for BigQuery billing attribution.
- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` (`3` calls on `gemini-3.8-flash` at \$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.03 live, \$0.00 offline).
- **Cleanup:** Read-only queries create zero cloud tables or persistent state. Check ledger state via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `build_readonly_bq_config(max_bytes_mb=50, max_rows=20) -> BigQueryToolConfig`: validate `max_bytes_mb >= 10` and configure `WriteMode.BLOCKED`.
2. `build_filtered_bq_toolset(config) -> BigQueryToolset`: filter to `["list_table_ids", "get_table_info", "execute_sql", "search_catalog"]`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/exercise.py

# Reference solution verification (deterministic offline check, zero DeprecationWarnings)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l03_1`: Typed Function Tools over BigQuery](../l03_1_function_tools_over_bigquery/README.md)
- **Next Lesson:** [Lesson `l03_3`: Agents as Tools (`AgentTool`)](../l03_3_agents_as_tools/README.md)
- **Module Overview:** [Module 03 — Tools on Google Cloud](../README.md)

## Official Documentation

- [ADK BigQuery Integration (`BigQueryToolset`)](https://adk.dev/integrations/bigquery/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
- [Query a Public Dataset in BigQuery](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console)

## Go Deeper

- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
