# Architecture 03 — BigQuery Grounding and Code Execution Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 03](../lectures/03_tools_and_grounding_on_google_cloud.md) | [Cheatsheet 03](../cheatsheets/03_tool_type_decision_matrix.md)

## 1. Architectural Context and Design Mandate

Module 03 (`m03_tools_on_google_cloud`, Lessons `l03_1`–`l03_5`) connects the **TheLook Analyst** agent to real enterprise data, grounding indexes, and deterministic Python calculation—replacing brittle unauthenticated third-party weather endpoints with governed Google Cloud services.

Four production architecture constraints govern every tool integration in Module 03:
1. **Read-Only BigQuery Cost Safety:** Every SQL tool (`FunctionTool` in `l03_1` and `BigQueryToolset` in `l03_2`) enforces read-only execution (`WriteMode.BLOCKED`), caps rows (`max_query_result_rows=50`), and enforces `maximum_bytes_billed >= 10_485_760` (`10 MiB` exact binary floor; `50 MiB` workshop default) so accidental `CROSS JOIN` scans fail before billing.
2. **Canonical ADK `2.15.0` Namespaces (Zero Deprecations):** Import `BigQueryToolset` from `google.adk.integrations.bigquery` and `BigQueryToolConfig` / `WriteMode` from `google.adk.integrations.bigquery.config` (never `google.adk.tools.bigquery`), pass `include_plugins=False` on `AgentTool`, and use `BuiltInCodeExecutor` (never deprecated `VertexAiCodeExecutor`).
3. **Import-Time Purity:** Leave `credentials_config=None` on `BigQueryToolset` and construct `bigquery.Client()` lazily inside Python tools so `AgentLoader` and `--offline` tests never make cloud calls at module import time.
4. **Right Tool for Grounding vs. Computation:** Separate SQL retrieval (`BigQueryToolset`), public web search (`google_search`), private policy search (`VertexAiSearchTool`), and exact arithmetic (`BuiltInCodeExecutor`).

## 2. Primary System Topology

```mermaid
flowchart TB
    ROOT["Root Agent: TheLook Executive Analyst<br/>(gemini-3.8-flash)"]

    subgraph B1["Branch 1: Structured Warehouse Analytics (l03_1, l03_2)"]
        FT["FunctionTool<br/>(Parameterized KPI Helpers + Error Dicts)"]
        BQT["BigQueryToolset<br/>(WriteMode.BLOCKED, 50 MiB Cap, <= 50 Rows)"]
        BQ[("BigQuery Public Dataset<br/>bigquery-public-data.thelook_ecommerce")]
        FT --> BQ
        BQT --> BQ
    end

    subgraph B2["Branch 2: Specialist Delegation (l03_3)"]
        AT["AgentTool(include_plugins=False)"]
        SPEC["SQL Specialist LlmAgent"]
        AT --> SPEC --> BQT
    end

    subgraph B3["Branch 3: Web & Enterprise Grounding (l03_4)"]
        GS["google_search<br/>(Public Web Benchmarks)"]
        VAIS["VertexAiSearchTool<br/>(bypass_multi_tools_limit=True)"]
        DS[("Discovery Engine Store<br/>thelook-policies-ds (Opt-In)")]
        VAIS --> DS
    end

    subgraph B4["Branch 4: Exact Calculation (l03_5)"]
        CE["BuiltInCodeExecutor<br/>(Vertex AI Managed Python Runtime)"]
    end

    ROOT --> FT
    ROOT --> BQT
    ROOT --> AT
    ROOT --> GS
    ROOT --> VAIS
    ROOT --> CE
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant User as Analyst Prompt
    participant Root as LlmAgent (TheLook Analyst)
    participant BQT as BigQueryToolset Guardrail
    participant BQ as BigQuery Engine (US)
    participant Exec as BuiltInCodeExecutor

    User->>Root: Compare top 5 categories by completed revenue and YoY growth
    Root->>BQT: get_table_info(order_items, products)
    BQT->>BQ: Metadata API lookup (0 bytes billed)
    BQ-->>Root: Column schemas (sale_price, category, status, created_at)
    Root->>BQT: execute_sql("SELECT p.category, SUM(oi.sale_price) ...")
    BQT->>BQT: Verify WriteMode.BLOCKED & maximum_bytes_billed (50 MiB)
    alt Estimated Scan > 50 MiB (Break-It CROSS JOIN)
        BQT->>BQ: Submit job with maximum_bytes_billed=52428800
        BQ-->>BQT: 400 Query exceeded limit for bytes billed ($0.00 charged)
        BQT-->>Root: Structured error payload
    else Estimated Scan <= 50 MiB (14.5 MiB Selective Join)
        BQT->>BQ: Execute column-pruned aggregate (max 50 rows)
        BQ-->>Root: 5 category rows (~$0.00009 billed)
        Root->>Exec: Run Python growth-rate and margin share script
        Exec-->>Root: Deterministic numerical outputs
        Root-->>User: Grounded executive table with exact figures
    end
```

## 4. Service-to-Module and Component Contract Matrix

| Tool / Component | ADK `2.15.0` Import Path | Guardrail / Config Knob | GCP Service & Billing Unit | Lesson |
| :--- | :--- | :--- | :--- | :---: |
| **Custom `FunctionTool`** | Plain Python function / `google.adk.tools.FunctionTool` | Explicit `QueryJobConfig(maximum_bytes_billed=52_428_800)` + structured error dict | BigQuery on-demand (\$6.25/TiB, `10 MiB` min) | `l03_1` |
| **`BigQueryToolset`** | `google.adk.integrations.bigquery` | `WriteMode.BLOCKED`, `maximum_bytes_billed >= 10_485_760`, `max_query_result_rows=50`, `compute_project_id` | BigQuery + Knowledge Catalog metadata | `l03_2` |
| **`AgentTool`** | `google.adk.tools.AgentTool` | `include_plugins=False` (avoids `runners.py:376` warning), `skip_summarization` | Vertex AI Gemini + specialist tools | `l03_3` |
| **`google_search`** | `google.adk.tools.google_search` | Isolate inside dedicated specialist `AgentTool` when mixing with function tools | Vertex AI Search Grounding | `l03_4` |
| **`VertexAiSearchTool`** | `google.adk.tools.VertexAiSearchTool` | `data_store_id`, `bypass_multi_tools_limit=True` | Discovery Engine (`enable_vertex_ai_search`) | `l03_4` |
| **`BuiltInCodeExecutor`** | `google.adk.code_executors.BuiltInCodeExecutor` | Attached on `LlmAgent(code_executor=...)`; zero host shell access | Vertex AI managed Gemini code runtime | `l03_5` |

## 5. Architectural Trade-Offs and Anti-Patterns

- **Trade-Off — `FunctionTool` vs. `BigQueryToolset`:** Custom `FunctionTool`s lock down SQL to pre-audited query templates (ideal for strict production dashboards), while `BigQueryToolset` empowers ad-hoc schema discovery (`list_table_ids`, `get_table_info`) and exploratory SQL under `WriteMode.BLOCKED` and byte caps.
- **Trade-Off — `AgentTool` vs. `transfer_to_agent`:** `AgentTool` keeps the parent agent in control of every turn and final tone (ideal for modular tool specialists in Basics `l03_3`); full conversational hand-off via `transfer_to_agent` is introduced in Intermediate `l03_1`.
- **Trade-Off — `BuiltInCodeExecutor` vs. Agent Sandboxes:** `BuiltInCodeExecutor` handles lightweight stateless Python arithmetic inside the model turn with zero extra infra; stateful container sandboxes over large files belong in Advanced `l03_4` (`AgentEngineSandboxCodeExecutor` / `CloudRunSandboxCodeExecutor`).
- **Anti-Pattern 1 — Decimal `10_000_000` Byte Cap:** `BigQueryToolConfig` enforces binary `10 MiB` (`10_485_760` bytes); passing `10_000_000` fails Pydantic validation immediately.
- **Anti-Pattern 2 — Setting Mismatched `default_project_id`:** Setting `default_project_id="bigquery-public-data"` alongside `compute_project_id=my_project` raises `ValueError`; leave `default_project_id=None` and qualify table names in SQL.
- **Anti-Pattern 3 — Deprecated Imports:** Importing `google.adk.tools.bigquery` or `VertexAiCodeExecutor` triggers `DeprecationWarning` and fails Gate 6.
- **Anti-Pattern 4 — Unauthenticated Public APIs:** Calling unauthenticated external weather APIs causes flaky CI failures and teaches unsafe outbound egress.

## 6. Security, Org-Policy, and Cost Guardrails

- **Least-Privilege BigQuery IAM:** The keyless `adk-basics-rt` service account holds `roles/bigquery.jobUser` and `roles/bigquery.dataViewer` globally, with `roles/bigquery.dataEditor` scoped strictly to the 7-day expiring `adk_workshop` and `agent_analytics` datasets.
- **Pre-Execution Cost Cap:** `maximum_bytes_billed=50 * 1024 * 1024` blocks unpruned `SELECT *` or accidental `CROSS JOIN` queries (`250 MiB`) before BigQuery charges a single cent.
- **Opt-In Enterprise Search Cost Control:** `enable_vertex_ai_search` defaults to `false` in `infra/variables.tf` so learners do not incur Discovery Engine indexing costs unless explicitly enabled.
- **No Unhandled Tool Exceptions:** Returning structured error dictionaries prevents stack-trace leakage and lets Gemini recover safely within `RunConfig(max_llm_calls=12)`.

## 7. Reference Toolset Guardrail Contract and Verification Criteria

The reference Module 03 configuration combines lazy ADC resolution, binary `10 MiB`-compliant byte caps, and zero-deprecation `AgentTool` wrapping:

```python
import os
from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools import AgentTool

bq_toolset = BigQueryToolset(
    credentials_config=None,
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=50 * 1024 * 1024,  # 50 MiB (>= 10,485,760 B floor)
        max_query_result_rows=50,
        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
        location="US",
        application_name="adk_basics_thelook",
        job_labels={"workshop": "google-adk", "module": "m03"},
    ),
)

sql_specialist = LlmAgent(
    name="thelook_sql_specialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Executes read-only column-pruned SQL against thelook_ecommerce.",
    instruction="Use get_table_info first, then run column-pruned SELECT queries only.",
    tools=[bq_toolset],
)

calc_analyst = LlmAgent(
    name="thelook_analytics_root",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Delegate SQL queries to thelook_sql_specialist and verify math in Python.",
    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
    code_executor=BuiltInCodeExecutor(),
)
```

### Module 03 Acceptance Assertions

- Zero imports from deprecated `google.adk.tools.bigquery` or `VertexAiCodeExecutor` across all five lessons (`l03_1`–`l03_5`).
- Stage 5 Break-It proves `BigQueryToolConfig(maximum_bytes_billed=5_000_000)` raises Pydantic `ValidationError` and unpruned `250 MiB` queries are rejected before execution.
- `AgentLoader` loads all five lessons cleanly offline because no BigQuery client is constructed at module import time.
- Zero unauthenticated third-party weather API calls remain anywhere in `workshops/google-adk-basics/`.

## 8. Official Documentation References

- [ADK Custom Tools Overview](https://adk.dev/tools-custom/)
- [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/)
- [ADK BigQuery Integration and BigQueryToolset](https://adk.dev/integrations/bigquery/)
- [BigQuery Cost Control Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
- [ADK Grounding Overview](https://adk.dev/grounding/)
- [ADK Vertex AI Search (Agent Search) Integration](https://adk.dev/integrations/agent-search/)
- [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/)
- [ADK Tool and Schema Limitations](https://adk.dev/tools/limitations/)
