# Lecture 03 — Tools, BigQuery Guardrails, Grounding, and Code Execution

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 03](../architectures/03_bigquery_grounding_and_code_execution_topology.md) | [Cheatsheet 03](../cheatsheets/03_tool_type_decision_matrix.md) | [Slide Deck 02](../slides/02_tools_state_sessions_and_artifacts_deck.md)

**Module Covered:** `m03_tools_on_google_cloud` (`l03_1_function_tools_over_bigquery`, `l03_2_bigquery_toolset`, `l03_3_agents_as_tools`, `l03_4_google_search_and_vertex_ai_search`, `l03_5_code_execution`)

## 1. Engineering Problem and Production Stakes

An LLM without governed tools is a closed-book essay writer: it cannot read yesterday's completed order totals from `bigquery-public-data.thelook_ecommerce`, cannot verify TheLook's internal return-policy exceptions, and should never be trusted to perform multi-step floating-point margin arithmetic in its head. Yet giving an agent unconstrained access to enterprise data warehouses and external HTTP endpoints introduces four acute production hazards:

1. **Unbounded Warehouse Scans and Accidental Mutations:** If an agent connects to BigQuery without read-only enforcement or byte caps, a single poorly scoped prompt (*"Join events with order_items and users to find every pattern"*) can trigger a multi-gigabyte `CROSS JOIN` or worse—attempt a `CREATE TABLE` or `DELETE` against a shared analytical dataset. On Google Cloud's on-demand BigQuery tier (\$6.25 per TiB scanned, `10 MiB` minimum per query/table), unpruned `SELECT *` queries across wide event tables turn an inexpensive prototype into a surprise monthly bill.
2. **Brittle Unauthenticated Third-Party APIs:** Earlier introductory workshops demonstrated function tools by calling unauthenticated third-party weather endpoints over the public internet. Public unauthenticated endpoints time out randomly in corporate networks, fail CI pipelines unpredictably, and teach the wrong security posture for enterprise Google Cloud workloads. Module 03 eliminates every legacy third-party weather call completely and grounds every tool directly in BigQuery, Vertex AI Search, and managed code execution.
3. **Import-Time Cloud Side Effects and Deprecated SDK Namespaces:** Two subtle bugs break ADK `2.15.0` workshops at scale. First, calling `bigquery.Client()` at module import time inside `agent.py` crashes `AgentLoader`, `adk web`, and `--offline` pytest runs whenever ADC is absent. Second, importing `BigQueryToolset` from legacy `google.adk.tools.bigquery`, calling `AgentTool(agent=...)` without `include_plugins=False`, or using deprecated `VertexAiCodeExecutor` emits `DeprecationWarning` noise that trips automated quality gates.
4. **Conflating Grounding, SQL Analytics, and Exact Math:** Teams often push unstructured PDF policies into SQL tables, ask Gemini to compute YoY growth percentages mentally, or mix built-in `google_search` blindly with custom function tools without understanding ADK's tool-composition limits.

Module 03 teaches the disciplined Google Cloud tool architecture across five progressive lessons (`l03_1` through `l03_5`), pairing each capability with verifiable cost, read-only, and offline-testing guardrails.

## 2. Core Mental Model and First Principles

In ADK `2.15.0`, tools are **typed, auditable capability boundaries** that sit between Gemini's probabilistic reasoning and Google Cloud's deterministic execution engines. Every tool in Module 03 falls into one of four architectural classes:

| Capability Class | ADK `2.15.0` Primitive | Who Writes the Logic? | Deterministic Boundary |
| :--- | :--- | :--- | :--- |
| **Deterministic Code Tools** | Python `FunctionTool` (`l03_1`) | Engineer writes parameterized Python + SQL | Type hints + Google-style docstrings + explicit `QueryJobConfig(maximum_bytes_billed=...)` |
| **Managed Cloud Toolsets** | `BigQueryToolset` (`l03_2`) | ADK exposes metadata + SQL tools | `BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed >= 10 MiB)` |
| **Composable Agent Specialists** | `AgentTool` (`l03_3`) | Focused specialist `LlmAgent` | Parent retains turn control; `include_plugins=False` prevents nested-runner warnings |
| **Grounding & Managed Runtimes** | `google_search`, `VertexAiSearchTool` (`l03_4`), `BuiltInCodeExecutor` (`l03_5`) | Vertex AI managed search & code engines | Verifiable grounding citations & sandboxed Python arithmetic inside Gemini |

### Four First-Principles Design Rules

1. **Metadata First, Column-Pruned SQL Second:** Always instruct analytical agents to inspect table schemas (`get_table_info` / `list_table_ids`, which bill `0` bytes) before running `SELECT` queries, and to project only needed columns (`sale_price`, `status`, `category`) rather than `SELECT *`.
2. **Defense-in-Depth Read-Only Enforcement:** Never rely solely on prompt instructions like *"Please do not drop tables."* Enforce `WriteMode.BLOCKED` inside `BigQueryToolConfig` **and** grant the runtime service account (`adk-basics-rt`) `roles/bigquery.dataViewer` globally with `dataEditor` scoped strictly to disposable workshop scratch datasets.
3. **Structured Error Dictionaries Over Raw Exceptions:** A Python `FunctionTool` should catch predictable validation or byte-cap errors and return `{"status": "error", "error_code": "...", "message": "..."}` rather than crashing the async generator. Returning structured errors allows Gemini to narrow its query filter cleanly within `RunConfig(max_llm_calls=12)`.
4. **Lazy Client Construction in `agent.py`:** Always leave `credentials_config=None` on `BigQueryToolset` and construct `bigquery.Client()` inside the tool function body so importing `agent.py` during `AgentLoader` verification or `--offline` pytest runs makes zero network calls.

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: BigQuery's `10 MiB` Floor and the `maximum_bytes_billed` Circuit Breaker

BigQuery on-demand analytics charges **\$6.25 per TiB** (`1 TiB = 1,048,576 MiB = 1,099,511,627,776` bytes) of column data scanned, with two critical rules every agent engineer must internalize:

- **10 MiB Minimum Billing Floor:** Even if a query scans only `120 KiB` of a small table, BigQuery rounds billable bytes up to **`10 MiB` (`10,485,760` bytes)** per referenced table. That is why `BigQueryToolConfig` in ADK `2.15.0` enforces `maximum_bytes_billed >= 10_485_760` (binary `10 * 1024 * 1024` bytes)—passing decimal `10_000_000` raises a Pydantic `ValidationError` at construction time!
- **Pre-Execution Zero-Cost Blocking:** When a submitted query's dry-run byte estimate exceeds `maximum_bytes_billed` (set to **`50 MiB = 52,428,800` bytes** across this workshop), BigQuery rejects the job **before execution** and charges **\$0.00**.

| Operational Knob | Setting in Basics (`m03`) | What Happens When Tuned Too Low / Too High |
| :--- | :--- | :--- |
| `maximum_bytes_billed` | `50 * 1024 * 1024` (`52,428,800` B) | `< 10_485_760` fails Pydantic validation; unbounded (`None`) exposes project to multi-TiB accidental scans. |
| `max_query_result_rows` | `50` | Unbounded row returns flood Gemini's input context window and spike output latency. |
| `write_mode` | `WriteMode.BLOCKED` | `WriteMode.ALLOWED` permits model-authored DDL/DML mutations on any writable dataset. |
| `bypass_multi_tools_limit` | `True` on `VertexAiSearchTool` | `False` prevents combining private enterprise search with custom BigQuery tools on one agent. |

### 4-Line Python BigQuery Cost Sizing Rule

```python
def estimate_bq_query_usd(scanned_mib: float, cap_mib: float = 50.0, rate_per_tib: float = 6.25) -> tuple[str, float]:
    if scanned_mib > cap_mib:
        return "BLOCKED", 0.0
    billed_mib = max(scanned_mib, 10.0) if scanned_mib > 0 else 0.0
    return "ALLOWED", round((billed_mib / 1_048_576.0) * rate_per_tib, 6)
```

### Worked Numerical Example: Selective TheLook Aggregate vs. Accidental `CROSS JOIN`

Let us compare five real query patterns against `bigquery-public-data.thelook_ecommerce` under our `50 MiB` (`52,428,800`-byte) guardrail at **\$6.25 / TiB**:

1. **Metadata Lookup (`get_table_info` on `order_items` and `products`):**
   - Bytes scanned: `0 MiB` (uses BigQuery metadata API) -> **\$0.000000** (`ALLOWED`).
2. **Column-Pruned Single-Table KPI (`SELECT status, COUNT(*) FROM orders GROUP BY 1`):**
   - Raw column bytes ~`3.2 MiB`, rounded to BigQuery's `10.0 MiB` minimum billing floor.
   - Cost: `(10.0 / 1,048,576) * \$6.25 = \$0.000060` (`ALLOWED`).
3. **Selective TheLook Category Revenue Join (`orders` + `order_items` + `products`, pruned columns):**
   - Bytes scanned: `14.5 MiB` (well inside the `50 MiB` guardrail).
   - Cost: `(14.5 / 1,048,576) * \$6.25 = \$0.000086` (`ALLOWED` — less than one hundredth of a cent!).
4. **Unpruned `SELECT *` Across Wide `events` + `order_items` + `products`:**
   - Bytes estimated: `86.0 MiB` (`> 50 MiB` cap) -> **BLOCKED pre-execution (\$0.00 charged)**.
5. **Stage 5 Break-It Accidental `CROSS JOIN` (`250.0 MiB` estimated):**
   - Without cap: `(250.0 / 1,048,576) * \$6.25 = \$0.00149` (and on production multi-TB clickstream tables, an equivalent mistake scans `25 TiB` = **\$156.25 per mistaken turn**!).
   - With `maximum_bytes_billed=52_428_800`: **BLOCKED pre-execution (\$0.00 charged)**, returning an actionable error payload so the agent rewrites its query with explicit join keys and `WHERE` filters.

![Module 03 BigQueryToolset Cost Guardrails](../assets/03_bigquery_bytes_billed_and_tool_selection_profile.png)

*Figure 3.1: Log-scale comparison of BigQuery scan footprints on `thelook_ecommerce` against BigQuery's `10 MiB` minimum billing floor (dotted line) and the workshop's `50 MiB` `maximum_bytes_billed` guardrail (dashed red line).*

### TheLook Public Dataset Schema Pruning Guide (`bigquery-public-data.thelook_ecommerce`)

Knowing which columns to project keeps every Module 03 and Stage 1 Capstone query well beneath the `50 MiB` cap:

| Table | Approximate Row Scale | High-Value Pruned Columns | Columns to Avoid (`SELECT *` Trap) |
| :--- | :---: | :--- | :--- |
| `orders` | `~125k` rows | `order_id`, `user_id`, `status`, `created_at`, `num_of_item` | Full timestamp audit sweeps without `WHERE status = 'Complete'` |
| `order_items` | `~180k` rows | `order_id`, `product_id`, `status`, `sale_price`, `created_at` | Joining without `product_id` / `order_id` predicates (`CROSS JOIN`) |
| `products` | `~29k` rows | `id`, `category`, `brand`, `department`, `cost`, `retail_price` | Long text `name` / `sku` scans when aggregating by `category` |
| `users` | `~100k` rows | `id`, `country`, `traffic_source`, `created_at` | `email`, `street_address`, `postal_code` (PII hygiene — never pull into prompts) |
| `events` | `~2.4M` rows | Avoid unless explicitly filtered by `event_type` and `created_at` | Unpruned joins across `events` exceed `50 MiB` immediately |

## 4. ADK 2.15.0 Internals and API Surface

### 4.1 Canonical `BigQueryToolset` Import Path (`CL-170`)

ADK `2.15.0` relocated BigQuery integrations under `google.adk.integrations.bigquery`. Importing from legacy `google.adk.tools.bigquery` emits a `DeprecationWarning` and fails Gate 6:

- **Canonical Toolset & Creds:** `from google.adk.integrations.bigquery import BigQueryToolset, BigQueryCredentialsConfig`
- **Canonical Config & Enum:** `from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode`

### 4.2 Exact `BigQueryToolConfig` Pydantic Validators (`config.py`)

Direct inspection of `google/adk/integrations/bigquery/config.py` in ADK `2.15.0` verified six strict validators (`extra='forbid'`):

| Field | Exact ADK `2.15.0` Validator Rule | Workshop Safe Value |
| :--- | :--- | :--- |
| `write_mode` | `WriteMode.BLOCKED`, `PROTECTED`, or `ALLOWED` | `WriteMode.BLOCKED` |
| `maximum_bytes_billed` | Must be `>= 10_485_760` (`10 * 1024 * 1024` bytes) or `None` | `50 * 1024 * 1024` (`52_428_800`) |
| `max_query_result_rows` | Positive integer capping rows returned into model context | `50` |
| `compute_project_id` vs `default_project_id` | If **both** are set, they **must be equal** (`config.py:228-243` raises `ValueError` otherwise!) | Set `compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None`; leave `default_project_id=None` |
| `application_name` | Non-empty string containing **no whitespace** | `"adk_basics_thelook"` |
| `job_labels` | Max `20` entries; keys **cannot** start with `"adk-bigquery-"` | `{"workshop": "google-adk", "stage": "basics"}` |

### 4.3 `AgentTool` and ADK `2.15.0` `_NestedRunner` Warning (`CL-173`)

When a root `LlmAgent` invokes a specialist via `AgentTool(agent=sql_specialist)`, ADK instantiates an internal `_NestedRunner`. In `google-adk 2.15.0` (`agent_tool.py:301-305`), leaving default `include_plugins=True` passes `plugins=` into `Runner(...)`, triggering an upstream `runners.py:376: DeprecationWarning`. Always construct:

```python
AgentTool(agent=sql_specialist, include_plugins=False)
```

Additional `AgentTool` capabilities verified in `2.15.0`:
- `skip_summarization=True` surfaces the specialist's final response directly to the caller without paying for a second parent summarization turn.
- `propagate_grounding_metadata=True` forwards Vertex AI Search or Google Search citations from a grounding specialist up to the parent response event.

### 4.4 Grounding Tools and Code Execution (`l03_4` & `l03_5`)

- **`google_search`** (`from google.adk.tools import google_search`): Grounded in live public web search. Because Gemini restricts mixing built-in web search with arbitrary custom Python tools on a single agent turn, wrap `google_search` inside a dedicated specialist exposed via `AgentTool` when combining public web benchmarks with BigQuery tools.
- **`VertexAiSearchTool`** (`from google.adk.tools import VertexAiSearchTool`): Connects to a private Discovery Engine data store (`data_store_id="projects/.../dataStores/thelook-policies-ds"`) indexing the synthetic TheLook return, shipping, and VIP policies in `data/thelook_policies/`. Setting `bypass_multi_tools_limit=True` permits pairing private enterprise search alongside BigQuery tools.
- **`BuiltInCodeExecutor`** (`from google.adk.code_executors import BuiltInCodeExecutor`): Executes Python code natively inside Vertex AI's managed Gemini runtime for deterministic math, percentages, and data validation. Note (`Conflict 14`): `VertexAiCodeExecutor` is **deprecated** in ADK `2.15.0` and must never be imported; for stateful isolated container sandboxes over large files, advance to `google-adk-advanced` (`l03_4` `AgentEngineSandboxCodeExecutor` and `CloudRunSandboxCodeExecutor`).

## 5. Google Cloud Reference Architecture and Dataflow

```mermaid
flowchart TB
    USER["Merchandising Analyst Prompt"] --> ROOT["Root LlmAgent: TheLook Analyst<br/>(gemini-3.8-flash)"]

    subgraph SQL_PLANE["Structured Data Tools (l03_1, l03_2, l03_3)"]
        FT["Custom FunctionTool<br/>(Parameterized KPI + Error Dicts)"]
        BQT["BigQueryToolset<br/>(WriteMode.BLOCKED, 50 MiB Cap, <= 50 Rows)"]
        AT["AgentTool(include_plugins=False)<br/>(SQL Specialist LlmAgent)"]
        BQ[("BigQuery Public Dataset<br/>bigquery-public-data.thelook_ecommerce")]
        FT --> BQ
        BQT --> BQ
        AT --> BQT
    end

    subgraph GROUND_PLANE["Grounding & Computation (l03_4, l03_5)"]
        GS["google_search Specialist<br/>(Public Retail Benchmarks)"]
        VAIS["VertexAiSearchTool<br/>(thelook-policies-ds, Opt-In)"]
        CODE["BuiltInCodeExecutor<br/>(Exact Python Margin & YoY Math)"]
    end

    ROOT --> FT
    ROOT --> BQT
    ROOT --> AT
    ROOT --> GS
    ROOT --> VAIS
    ROOT --> CODE
```

### Guarded BigQuery Execution and Cost-Cap Sequence (`l03_2`)

```mermaid
sequenceDiagram
    participant User as Analyst
    participant Agent as TheLook LlmAgent
    participant BQT as BigQueryToolset
    participant BQ as BigQuery Service (US)

    User->>Agent: Top 5 product categories by completed revenue
    Agent->>BQT: get_table_info("bigquery-public-data.thelook_ecommerce.order_items")
    BQT->>BQ: Metadata API request (0 bytes billed)
    BQ-->>Agent: Schema (order_id, product_id, status, sale_price)
    Agent->>BQT: execute_sql("SELECT p.category, SUM(oi.sale_price) ...")
    BQT->>BQT: Check WriteMode.BLOCKED (rejects DML/DDL)
    BQT->>BQ: Submit job with maximum_bytes_billed=52428800, max_rows=50
    alt Query Exceeds 50 MiB Cap (Stage 5 Break-It CROSS JOIN)
        BQ-->>BQT: 400 Query exceeded limit for bytes billed ($0.00 charged)
        BQT-->>Agent: Error response dict (agent narrows query or reports cap)
    else Selective Query Within Cap (14.5 MiB)
        BQ-->>BQT: 5 aggregated rows (~$0.00009 billed)
        BQT-->>Agent: Grounded JSON result rows
        Agent-->>User: Ranked category revenue table with verified figures
    end
```

### Module 03 Lesson Progression Map

| Lesson Directory | Legacy Source | Core API & GCP Service | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l03_1_function_tools_over_bigquery` | `tools_00_functiontool` | Typed Python `FunctionTool`, lazy `bigquery.Client()`, structured error dict | Out-of-range limit & invalid byte cap caught cleanly |
| `l03_2_bigquery_toolset` | *(new)* | `BigQueryToolset` (`integrations.bigquery`), `WriteMode.BLOCKED`, `50 MiB` cap | `maximum_bytes_billed=5_000_000` (`< 10 MiB`) `ValidationError` + DML block |
| `l03_3_agents_as_tools` | `tools_01_agenttool` | `AgentTool(agent=..., include_plugins=False)` specialist composition | Unreachable filter handled via structured specialist error |
| `l03_4_google_search_and_vertex_ai_search` | `tools_02_builtin_search` | `google_search` vs `VertexAiSearchTool(bypass_multi_tools_limit=True)` | Mixing built-in search & custom tools without isolation |
| `l03_5_code_execution` | `tools_03_code_execution` | `BuiltInCodeExecutor` exact Python calculation over retail figures | Verifying exact decimal margin vs. approximate prose rounding |

## 6. Annotated Production Code Walkthrough

### 6.1 Typed `FunctionTool` Over BigQuery with Lazy Client Initialization (`l03_1`)

Notice two critical hygiene habits: (1) `google.cloud.bigquery` is imported and instantiated **inside** the tool function so `AgentLoader` succeeds offline, and (2) invalid inputs return clean JSON error dictionaries rather than raising raw exceptions:

```python
import os
from typing import Any
from google.adk.agents import LlmAgent

DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024  # 50 MiB guardrail

def get_top_thelook_categories(limit: int = 5, max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED) -> dict[str, Any]:
    """Query bigquery-public-data.thelook_ecommerce for top revenue categories.

    Args:
        limit: Number of product categories to return (1 to 20).
        max_bytes_billed: Hard BigQuery scan cap in bytes (minimum 10,485,760).
    """
    if not 1 <= limit <= 20:
        return {"status": "error", "error_code": "INVALID_LIMIT", "message": "limit must be between 1 and 20."}
    if max_bytes_billed < 10_485_760:
        return {"status": "error", "error_code": "CAP_BELOW_FLOOR", "message": "Minimum BigQuery cap is 10,485,760 bytes (10 MiB)."}

    from google.cloud import bigquery  # Lazy import keeps agent.py import-pure offline

    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    client = bigquery.Client(project=project_id)
    sql = """
        SELECT p.category, COUNT(*) AS completed_items, ROUND(SUM(oi.sale_price), 2) AS revenue_usd
        FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
        JOIN `bigquery-public-data.thelook_ecommerce.products` AS p ON oi.product_id = p.id
        WHERE oi.status = 'Complete'
        GROUP BY p.category
        ORDER BY revenue_usd DESC
        LIMIT @row_limit
    """
    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=max_bytes_billed,
        query_parameters=[bigquery.ScalarQueryParameter("row_limit", "INT64", limit)],
    )
    rows = [dict(row) for row in client.query(sql, job_config=job_config, location="US").result()]
    return {"status": "ok", "row_count": len(rows), "rows": rows}

root_agent = LlmAgent(
    name="thelook_function_tool_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Use get_top_thelook_categories to answer category revenue questions accurately.",
    tools=[get_top_thelook_categories],
)
```

### 6.2 `BigQueryToolset` + `AgentTool(include_plugins=False)` (`l03_2` & `l03_3`)

```python
import os
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools import AgentTool

bq_toolset = BigQueryToolset(
    credentials_config=None,  # Resolves ADC lazily on first tool invocation
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=50 * 1024 * 1024,
        max_query_result_rows=50,
        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
        location="US",
        application_name="adk_basics_thelook",
        job_labels={"workshop": "google-adk", "lesson": "l03_2"},
    ),
)

sql_specialist = LlmAgent(
    name="thelook_sql_specialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Inspects schemas and runs read-only SQL over bigquery-public-data.thelook_ecommerce.",
    instruction="Call get_table_info first, prune columns strictly, and never run SELECT *.",
    tools=[bq_toolset],
)

root_agent = LlmAgent(
    name="thelook_specialist_coordinator",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Delegate warehouse SQL queries to thelook_sql_specialist and summarize findings.",
    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
)
```

### 6.3 Enterprise Grounding and Deterministic Code Execution (`l03_4` & `l03_5`)

```python
import os
from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor
from google.adk.tools import VertexAiSearchTool

# Opt-in enterprise search over synthetic TheLook policies (data/thelook_policies/)
def build_policy_agent(data_store_id: str) -> LlmAgent:
    search_tool = VertexAiSearchTool(
        data_store_id=data_store_id,
        bypass_multi_tools_limit=True,
    )
    return LlmAgent(
        name="thelook_policy_grounder",
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        instruction="Answer return and VIP shipping policy questions strictly from Vertex AI Search citations.",
        tools=[search_tool],
    )

# Exact Python computation inside Vertex AI Gemini runtime (never deprecated VertexAiCodeExecutor)
code_analyst = LlmAgent(
    name="thelook_quantitative_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Write and run Python to compute exact YoY growth rates, gross margins, and basket ratios.",
    code_executor=BuiltInCodeExecutor(),
)
```

### 6.4 Offline Substitution Boundary Inside `demo.py` (Never Inside `agent.py`)

To keep `agent.py` strictly production-pure while allowing zero-cost CI runs under `--offline`, `l03_1`–`l03_3` swap in `adk_lab.fakes.FakeBigQueryClient` exclusively inside `demo.py`'s `build_target(cfg, offline)`:

```python
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models

def build_offline_bq_tool(offline: bool):
    """Instantiate FakeBigQueryClient strictly when --offline is active."""
    # FakeBigQueryClient raises RuntimeError if constructed without offline mode!
    fake_bq = FakeBigQueryClient(offline=offline)

    def query_thelook_offline(sql: str) -> dict:
        """Run a deterministic offline TheLook query with [offline] labeling."""
        return fake_bq.query(sql, max_bytes_billed=50 * 1024 * 1024)

    return query_thelook_offline
```

Because every class in `adk_lab.fakes` raises an explicit error when called without `--offline`, no production code path can accidentally leak fake data into live GCP runs.

## 7. Failure Modes, Forensics, and Break-It Diagnostics

| Failure Mode | Stage 5 Break-It Trigger | Observed Error / Signal | Exact Production Fix |
| :--- | :--- | :--- | :--- |
| **Decimal `10_000_000` Byte Cap** | `BigQueryToolConfig(maximum_bytes_billed=5_000_000)` or `10_000_000` | `ValidationError: max_bytes_billed must be set >=10485760` | Use binary MiB multiples (`>= 10 * 1024 * 1024`; default `50 * 1024 * 1024`). |
| **Mismatched `default_project_id`** | Setting `default_project_id="bigquery-public-data"` + `compute_project_id=my_project` | `ValueError` inside `BigQueryToolConfig` validator (`config.py:228-243`) | Leave `default_project_id=None` and qualify `bigquery-public-data.thelook_ecommerce.*` in SQL. |
| **Deprecated `google.adk.tools.bigquery`** | Legacy import path | `DeprecationWarning` fails Gate 6 | Import from `google.adk.integrations.bigquery` and `.config`. |
| **Nested Runner Plugin Warning** | `AgentTool(agent=specialist)` without `include_plugins=False` | `runners.py:376: DeprecationWarning` on `2.15.0` | Pass `include_plugins=False` on `AgentTool`. |
| **Runaway `CROSS JOIN` (`250 MiB`)** | Unbounded Cartesian join query | BigQuery `400 Query exceeded limit for bytes billed` (\$0.00 charged) | Enforce `maximum_bytes_billed=52_428_800` and column pruning. |
| **DML Injection Attempt** | Prompt asks agent to `DROP TABLE` or `INSERT` | Blocked client-side by `WriteMode.BLOCKED` | Keep `WriteMode.BLOCKED` + read-only IAM roles. |
| **Import-Time ADC Crash** | Calling `bigquery.Client()` at module top level in `agent.py` | `DefaultCredentialsError` breaks `AgentLoader` and offline pytest | Instantiate clients lazily inside tool functions and keep `credentials_config=None`. |

### 7.2 Forensic Inspection: Grounding Metadata and Blocked BigQuery Logs

When diagnosing a Module 03 failure in `adk web` or Stage 4 event logs, inspect two exact payloads:

1. **Blocked BigQuery Dry-Run Response (`l03_2` Stage 5 Break-It):**
   ```json
   {
     "status": "ERROR",
     "error_details": "400 Query exceeded limit for bytes billed: 52428800. 262144000 or higher required.",
     "bytes_billed": 0,
     "estimated_cost_usd": 0.0
   }
   ```
   Confirm `bytes_billed` is strictly `0`—proving BigQuery aborted the query before scanning disk.
2. **Grounding Citation Inspection (`l03_4` `google_search` / `VertexAiSearchTool`):**
   ```python
   # Inspect citations attached to the final Event without exposing raw secrets
   meta = getattr(event, "grounding_metadata", None)
   chunks = getattr(meta, "grounding_chunks", []) if meta else []
   for chunk in chunks:
       title = getattr(getattr(chunk, "web", None), "title", None) or getattr(
           getattr(chunk, "retrieved_context", None), "title", "policy_doc"
       )
       print(f"Grounded source: {title}")
   ```
   Always verify at least one retrieved policy chunk or web citation appears when evaluating `l03_4` grounding accuracy.

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Choosing the Right Module 03 Tool

| Analytical Task | Recommended Tool | Why Not the Alternative? |
| :--- | :--- | :--- |
| Fixed, audited KPI queries (strict SQL parameters) | Python `FunctionTool` (`l03_1`) | Eliminates SQL syntax errors and guarantees parameterized queries. |
| Ad-hoc schema exploration & flexible SQL analytics | `BigQueryToolset` (`l03_2`) | Built-in `list_table_ids`, `get_table_info`, `WriteMode.BLOCKED`, and byte caps. |
| Reusable sub-agent workflow under parent control | `AgentTool(include_plugins=False)` (`l03_3`) | Preserves parent tone/ownership while isolating specialist prompts and tools. |
| External industry benchmarks & current news | `google_search` (`l03_4`) | Live public index with web citations (isolate in specialist `AgentTool`). |
| Private company policies & PDF handbooks | `VertexAiSearchTool` (`l03_4`) | Indexed private Discovery Engine store with IAM access control. |
| Exact percentages, margins, compound growth math | `BuiltInCodeExecutor` (`l03_5`) | Deterministic Python execution beats LLM token-by-token mental math. |

### Security and Cost Controls

1. **Zero Unauthenticated Egress:** Replace all external unauthenticated weather toy APIs with authenticated Google Cloud APIs (`thelook_ecommerce`, Discovery Engine) and deterministic `adk_lab.fakes` under `--offline`.
2. **Dual Read-Only Protection:** Combine client-side `WriteMode.BLOCKED` with keyless runtime SA IAM (`roles/bigquery.jobUser` + `roles/bigquery.dataViewer`).
3. **Opt-In Indexing Spend:** `enable_vertex_ai_search` defaults to `false` in `workshops/google-adk-basics/infra/variables.tf` so learners incur zero Discovery Engine charges unless explicitly opting in.
4. **Offline Substitution Discipline:** Offline `FakeBigQueryClient` substitution happens strictly inside `demo.py`'s `build_target(cfg, offline)`—never inside `agent.py`.

## 9. Self-Check Review Questions and Official References

**Q1.** Why does `BigQueryToolConfig(maximum_bytes_billed=10_000_000)` fail validation in ADK `2.15.0` even though BigQuery's minimum billing threshold is often described casually as "10 MB"?

<details>
<summary>Worked Solution</summary>

BigQuery bills in binary mebibytes (`10 MiB = 10 * 1024 * 1024 = 10,485,760` bytes), not decimal `10,000,000` bytes. `BigQueryToolConfig` enforces `maximum_bytes_billed >= 10_485_760` and raises a Pydantic `ValidationError` for any lower positive integer.
</details>

**Q2.** You query `bigquery-public-data.thelook_ecommerce` from your project `my-project-id` and set both `compute_project_id="my-project-id"` and `default_project_id="bigquery-public-data"` on `BigQueryToolConfig`. What happens and how do you fix it?

<details>
<summary>Worked Solution</summary>

ADK `2.15.0` (`config.py:228-243`) raises a `ValueError` whenever `default_project_id` and `compute_project_id` are both set to different values. Fix it by setting `compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None`, leaving `default_project_id=None`, and referencing fully qualified `bigquery-public-data.thelook_ecommerce.<table>` names in SQL.
</details>

**Q3.** What warning occurs if you construct `AgentTool(agent=sql_specialist)` with default arguments in ADK `2.15.0`, and what one keyword argument eliminates it cleanly?

<details>
<summary>Worked Solution</summary>

Default `include_plugins=True` causes ADK `2.15.0`'s internal `_NestedRunner` to pass `plugins=` into `Runner(...)`, emitting `runners.py:376: DeprecationWarning`. Pass `AgentTool(agent=sql_specialist, include_plugins=False)` to keep runs warning-free.
</details>

**Q4.** How much does BigQuery charge when a `250 MiB` `CROSS JOIN` query is rejected by `maximum_bytes_billed=52_428_800`?

<details>
<summary>Worked Solution</summary>

**\$0.00.** BigQuery evaluates the query plan's estimated bytes scanned before execution and aborts the job with HTTP `400` without scanning data or charging the project.
</details>

**Q5.** Why does Module 03 teach `BuiltInCodeExecutor` instead of `VertexAiCodeExecutor`, and where do stateful container sandboxes live in this track?

<details>
<summary>Worked Solution</summary>

`VertexAiCodeExecutor` is deprecated in ADK `2.15.0` (and fails Gate 6 deprecation checks). `BuiltInCodeExecutor` executes deterministic Python natively inside Vertex AI Gemini for lightweight analytics, while stateful isolated sandboxes (`AgentEngineSandboxCodeExecutor` and `CloudRunSandboxCodeExecutor`) are taught in `google-adk-advanced` Lesson `l03_4`.
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK & Google Cloud Docs:**
  - [ADK Custom Tools Overview](https://adk.dev/tools-custom/)
  - [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/)
  - [ADK BigQuery Integration and BigQueryToolset](https://adk.dev/integrations/bigquery/)
  - [BigQuery Public Datasets Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console)
  - [BigQuery Cost Control Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
  - [ADK Grounding Overview](https://adk.dev/grounding/)
  - [ADK Google Search Grounding Guide](https://adk.dev/grounding/google_search_grounding/)
  - [ADK Google Search Tool Integration](https://adk.dev/integrations/google-search/)
  - [ADK Vertex AI Search (Agent Search) Integration](https://adk.dev/integrations/agent-search/)
  - [Vertex AI Grounding with Google Search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-google-search)
  - [Vertex AI Grounding with Vertex AI Search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-vertex-ai-search)
  - [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 03 — BigQuery Grounding and Code Execution Topology](../architectures/03_bigquery_grounding_and_code_execution_topology.md)
  - [Cheatsheet 03 — Tool Type Decision Matrix](../cheatsheets/03_tool_type_decision_matrix.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
  - [Retrieval-Augmented Generation](../../../learning/13-retrieval-augmented-generation/README.md)
