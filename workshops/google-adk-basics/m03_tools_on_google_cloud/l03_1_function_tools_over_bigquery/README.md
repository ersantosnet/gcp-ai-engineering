# Lesson `l03_1`: Typed Function Tools over BigQuery

> **Estimated time:** 25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Giving an LLM arbitrary database credentials without parameterized SQL, table allowlists, or cost caps invites two classic production incidents: SQL injection through string-formatted filters, and runaway BigQuery full-table scans that bill unexpectedly high bytes. Legacy examples also frequently demonstrate tools against flaky third-party weather endpoints that fail behind corporate proxies and teach nothing about Google Cloud security boundaries.

This lesson replaces toy weather calls with two production-style Python function tools querying `bigquery-public-data.thelook_ecommerce`: `query_thelook_category_revenue` (using parameterized `@row_limit` SQL + `QueryJobConfig(maximum_bytes_billed=...)`) and `get_thelook_table_schema` (protected by `ALLOWED_TABLES`). Both instantiate `bigquery.Client()` lazily inside the function call so loading `agent.py` never requires network access or ADC at import time.

## Learning Objectives

1. Expose plain typed Python functions directly in `LlmAgent(tools=[...])` so ADK auto-generates JSON Schema declarations from type hints and docstrings.
2. Enforce BigQuery cost and security guardrails inside custom tools: `maximum_bytes_billed >= 10_485_760`, `bigquery.ScalarQueryParameter`, and an explicit `ALLOWED_TABLES` allowlist.
3. Return structured error dictionaries (`{"status": "error", ...}`) so the model reports validation failures transparently instead of crashing the runner loop.
4. Keep `bigquery.Client()` lazy (inside tool functions, never at module top level) so `NestedAgentLoader` and `--offline` `FakeBigQueryClient` substitution stay clean.

## 🧠 Intuition First

- **What it does:** ADK wraps every plain Python callable in `tools=[...]` into a `FunctionTool`, inspecting its signature and docstring to tell Gemini the exact argument types, defaults, and constraints.
- **Why you care:** Putting input bounds (`1 <= limit <= 20`, `max_bytes_billed >= 10_485_760`), SQL parameterization (`@row_limit`), and table allowlists inside deterministic Python code means security and cost limits never depend on prompt compliance alone.
- **Knob to turn:** `DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024` (50 MiB) gives ample headroom for column-pruned TheLook aggregates (`~12–15 MiB`) while stopping accidental cross-joins (`~250 MiB`) before BigQuery charges a single cent.
- **Python intuition:**
  ```python
  # illustrative
  bq_on_demand_usd = (bytes_billed / (1024 ** 4)) * 6.25  # $6.25 per TiB
  ```
- **Worked example:** BigQuery on-demand pricing is \$6.25/TiB with a `10 MiB` (`10_485_760` bytes) minimum per table referenced. Our column-pruned `order_items` + `products` revenue query scans `~14.5 MiB` (`\$0.000083` per run—less than one-hundredth of a cent). Blocking a `250 MiB` `CROSS JOIN` with `maximum_bytes_billed=50_000_000` aborts at dry-run time with \$0.00 billed.
- **Go deeper:** Review function-calling schemas in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and explore more tool patterns in [`demos/adk-tools-showcase/README.md`](../../../../demos/adk-tools-showcase/README.md).

## Architecture

```mermaid
flowchart LR
    Agent["LlmAgent: thelook_bigquery_function_agent"] --> Fn1["query_thelook_category_revenue<br/>(limit 1..20, max_bytes >= 10 MiB, @row_limit)"]
    Agent --> Fn2["get_thelook_table_schema<br/>(ALLOWED_TABLES allowlist)"]
    Fn1 --> BQ["BigQuery: bigquery-public-data.thelook_ecommerce<br/>(location=US, lazy Client)"]
    Fn2 --> BQ
    BQ --> Rows["Structured JSON Dict<br/>({status: ok, rows: [...]})"]
    Rows --> Agent
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_structured_contracts/l02_2_input_schema_validation/agent.py
+++ m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/agent.py
@@ -1,42 +1,82 @@
-"""Full-duplex input_schema and output_schema validation for TheLook analyst requests."""
+"""Typed Python function tools querying bigquery-public-data.thelook_ecommerce."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from pydantic import BaseModel, Field
+from google.cloud import bigquery
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
+ALLOWED_TABLES = frozenset({"orders", "order_items", "products", "users"})
+MIN_BYTES_BILLED = 10_485_760  # 10 MiB BigQuery on-demand minimum
+DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024
 
 
-class TheLookQueryRequest(BaseModel):
-    """Strict inbound request contract validated before any LLM call executes."""
+def query_thelook_category_revenue(
+    limit: int = 5,
+    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
+) -> dict[str, Any]:
+    """Query top TheLook product categories by completed revenue with a byte cap.
 
-    category: str = Field(..., min_length=2, description="TheLook product category to analyze.")
-    lookback_days: int = Field(default=30, ge=1, le=365, description="Rolling analysis window in days.")
-    include_returns: bool = Field(default=True, description="Include returned items in risk commentary.")
+    Args:
+        limit: Maximum number of top categories to return (1 to 20).
+        max_bytes_billed: Hard BigQuery billing cap in bytes (minimum 10,485,760).
+    """
+    if not 1 <= limit <= 20:
+        return {"status": "error", "error": "limit must be between 1 and 20."}
+    if max_bytes_billed < MIN_BYTES_BILLED:
+        return {"status": "error", "error": f"max_bytes_billed must be >= {MIN_BYTES_BILLED}."}
+
+    sql = f"""
+        SELECT
+            p.category,
+            COUNT(DISTINCT oi.order_id) AS orders,
+            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
+        FROM `{THELOOK_DATASET}.order_items` AS oi
+        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
+        WHERE oi.status = 'Complete'
+        GROUP BY p.category
+        ORDER BY revenue_usd DESC
+        LIMIT @row_limit
+    """
+    job_config = bigquery.QueryJobConfig(
+        maximum_bytes_billed=max_bytes_billed,
+        query_parameters=[bigquery.ScalarQueryParameter("row_limit", "INT64", limit)],
+    )
+    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
+    rows = [dict(row) for row in client.query(sql, job_config=job_config).result()]
+    return {"status": "ok", "dataset": THELOOK_DATASET, "rows": rows}
 
 
-class TheLookQueryBrief(BaseModel):
-    """Strict outbound brief contract persisted into session state."""
-
-    category: str = Field(..., description="Validated TheLook product category.")
-    window_days: int = Field(..., ge=1, le=365, description="Applied rolling window in days.")
-    recommended_metric: str = Field(..., description="Primary KPI to compute for this request.")
-    guardrail_note: str = Field(..., description="Query cost or governance reminder.")
+def get_thelook_table_schema(table_name: str = "orders") -> dict[str, Any]:
+    """Inspect column names and types for an allowlisted TheLook public table."""
+    cleaned = table_name.strip().lower()
+    if cleaned not in ALLOWED_TABLES:
+        return {
+            "status": "error",
+            "error": f"Table '{table_name}' is not allowlisted.",
+            "allowed": sorted(ALLOWED_TABLES),
+        }
+    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
+    table = client.get_table(f"{THELOOK_DATASET}.{cleaned}")
+    return {
+        "status": "ok",
+        "table": f"{THELOOK_DATASET}.{cleaned}",
+        "columns": [{"name": f.name, "type": f.field_type} for f in table.schema],
+    }
 
 
 root_agent = LlmAgent(
-    name="thelook_contract_analyst",
+    name="thelook_bigquery_function_agent",
     model=DEFAULT_MODEL,
-    description="Validates structured TheLookQueryRequest JSON and emits a typed TheLookQueryBrief.",
+    description="TheLook analyst equipped with typed, byte-capped BigQuery Python function tools.",
     instruction=(
-        "You are a typed TheLook analytics planner. Read the validated JSON request "
-        "(category, lookback_days, include_returns) and return a TheLookQueryBrief JSON "
-        "object recommending the primary KPI and a BigQuery maximum_bytes_billed guardrail."
+        "You are the TheLook e-commerce analyst. Use `query_thelook_category_revenue` "
+        "and `get_thelook_table_schema` to answer revenue and schema questions over "
+        "bigquery-public-data.thelook_ecommerce. Report tool errors transparently."
     ),
-    input_schema=TheLookQueryRequest,
-    output_schema=TheLookQueryBrief,
-    output_key="thelook_query_brief",
+    tools=[query_thelook_category_revenue, get_thelook_table_schema],
 )
```
<!-- adk-lesson-diff:end -->

- Introduces two domain-safe BigQuery Python function tools (`query_thelook_category_revenue` and `get_thelook_table_schema`) over `bigquery-public-data.thelook_ecommerce`.
- Uses `bigquery.QueryJobConfig(maximum_bytes_billed=...)` and `bigquery.ScalarQueryParameter("row_limit", "INT64", limit)` to prevent runaway scans and SQL injection.
- Instantiates `bigquery.Client` lazily inside each tool so `agent.py` imports cleanly with zero cloud calls; `demo.py` injects `FakeBigQueryClient` strictly when `--offline` is active.

## Code Walkthrough

### 1. Parameterized, Byte-Capped BigQuery Function Tool (`agent.py`)

Clear parameter type annotations and docstrings let ADK generate an accurate tool schema automatically, while explicit `if` guards return structured error payloads without needing `try`/`except` inside `agent.py`:

```python
from google.adk.agents import LlmAgent
from google.cloud import bigquery


def query_thelook_category_revenue(
    limit: int = 5,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    if not 1 <= limit <= 20:
        return {"status": "error", "error": "limit must be between 1 and 20."}
    if max_bytes_billed < MIN_BYTES_BILLED:
        return {"status": "error", "error": f"max_bytes_billed must be >= {MIN_BYTES_BILLED}."}
    # ... parameterized QueryJobConfig(maximum_bytes_billed=max_bytes_billed) ...
```

### 2. Clean Live vs. `--offline` Separation (`demo.py`)

`agent.py` has zero knowledge of offline fakes. In `demo.py`, `build_target(cfg, offline)` returns `lesson_agent.root_agent` untouched in live mode, and swaps in `FakeBigQueryClient`-backed tool callables strictly when `offline=True`:

```python
def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    if not offline:
        return lesson_agent.root_agent
    # Under --offline only: bind FakeBigQueryClient with matching tool names
```

## Run It

```bash
# Live default (queries public bigquery-public-data.thelook_ecommerce billed to your project in US)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/demo.py

# Deterministic offline CI mode (uses adk_lab.fakes.FakeBigQueryClient, zero cloud calls)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) tests three safety boundaries in sequence:

1. **Sub-10 MiB byte cap (`max_bytes_billed=1000`):** Rejected locally by `query_thelook_category_revenue` with `{"status": "error", ...}` before touching BigQuery.
2. **Non-allowlisted table (`get_thelook_table_schema("secret_payroll")`):** Rejected cleanly by `ALLOWED_TABLES`.
3. **Runaway `CROSS JOIN` (`250 MB` scan vs `50 MB` cap):** `FakeBigQueryClient.query(..., maximum_bytes_billed=50_000_000)` raises `ValueError`, mirroring BigQuery's dry-run byte-cap abort.

## Cost and Cleanup

- **BigQuery Guardrail:** `DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024` (50 MiB) caps every query; the live TheLook query scans `~14.5 MiB` (< \$0.0001 on-demand, well inside BigQuery's 1 TiB/month free tier).
- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` (`2` LLM calls on `gemini-3.8-flash` at \$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.03 live, \$0.00 offline).
- **Cleanup:** Read-only public BigQuery query creates zero tables or cloud resources. Check ledger status via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `validate_query_guardrails(limit, max_bytes_billed) -> dict[str, Any]`: enforce `1 <= limit <= 20` and `max_bytes_billed >= 10_485_760`.
2. `build_thelook_function_agent(tool_fn) -> LlmAgent`: register `tool_fn` on a TheLook analyst `LlmAgent`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l02_2`: Input Schema Validation and Full-Duplex Contracts](../../m02_structured_contracts/l02_2_input_schema_validation/README.md)
- **Next Lesson:** [Lesson `l03_2`: First-Party `BigQueryToolset` and Knowledge Catalog Search](../l03_2_bigquery_toolset/README.md)
- **Module Overview:** [Module 03 — Tools on Google Cloud](../README.md)

## Official Documentation

- [ADK Custom Tools Overview](https://adk.dev/tools-custom/)
- [ADK Custom Function Tools](https://adk.dev/tools-custom/function-tools/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
- [Query a Public Dataset in BigQuery](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console)

## Go Deeper

- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
