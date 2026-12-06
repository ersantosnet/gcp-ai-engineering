# 08.3 — Compiled Workflow DAG, Data Agent & BigQuery Toolsets

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Tools & Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

Relying purely on an LLM prompt to enforce *"first discover certified metadata, second execute read-only SQL, third synthesize citations"* fails under noisy inputs and multi-turn pressure: the model skips discovery when it feels confident or tries to mutate a Data Agent when a question goes beyond scope. **Google ADK `2.15.0`** replaces ad-hoc prompting—and legacy wrapper classes (`SequentialAgent`, `ParallelAgent`, `LoopAgent`)—with a **compiled `Workflow` DAG** (`google.adk.workflow.Workflow`) paired with strictly read-only **`DataAgentToolset`** and **`BigQueryToolset`** integrations.

In this lesson you verify the exact ADK `2.15.0` import paths (including the two most common migration pitfalls), wire `LlmAgent` stages directly into a compiled `Workflow` graph, and inspect the exact read-only tools and BigQuery Agent Skills exposed at runtime.

## 🧠 Intuition First

Think of a **compiled `Workflow` DAG** as an airport security checkpoint sequence rather than a polite hallway sign:

- **Direct `LlmAgent` edges (no `AgentNode` wrapper):** In `google.adk.workflow`, you connect `START` directly to `LlmAgent` (or `FunctionNode`) instances using explicit `(source, target)` tuples in `edges=[...]`. Unlike older prototype specs, **`AgentNode` does not exist** in `google.adk.workflow` in ADK `2.15.0`; attempting `from google.adk.workflow import AgentNode` raises `ImportError`.
- **Two distinct read-only analytics toolsets:**
  - **`DataAgentToolset`** (`google.adk.tools.data_agent` — note there is **no** `google.adk.integrations.data_agent`!) talks to published Conversational Analytics Data Agents. Setting `DataAgentToolConfig(enable_data_agent_modification=False)` strips all agent-creation/editing tools and exposes **exactly `3` read-only tools**: `list_accessible_data_agents`, `get_data_agent_info`, and `ask_data_agent`.
  - **`BigQueryToolset`** (`google.adk.integrations.bigquery` — **never** the deprecated `google.adk.tools.bigquery`!) executes ad-hoc analytical queries under `BigQueryToolConfig(write_mode=WriteMode.BLOCKED)` from `google.adk.integrations.bigquery.config`, alongside first-class helpers `search_tool.search_catalog`, `data_insights_tool.ask_data_insights`, and `get_bigquery_skill`.

### Verified ADK `2.15.0` Import Matrix

Memorizing these exact paths avoids subtle `ImportError` and deprecation regressions across upgrades.

| Capability | Canonical ADK `2.15.0` Import | Prohibited / Non-Existent Path | Mandatory Read-Only Setting |
| :--- | :--- | :--- | :--- |
| **Compiled Graph Orchestration** | `from google.adk.workflow import START, Workflow, FunctionNode` | Legacy sequential/parallel/loop wrappers; `AgentNode` (absent) | Explicit acyclic `edges=[...]` |
| **Conversational Analytics** | `from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset` | `google.adk.integrations.data_agent` (absent) | `enable_data_agent_modification=False` |
| **BigQuery Toolset** | `from google.adk.integrations.bigquery import BigQueryToolset` | `google.adk.tools.bigquery` (deprecated) | `WriteMode.BLOCKED` |
| **BigQuery Config** | `from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode` | Default unbounded bytes | `maximum_bytes_billed >= 52_428_800` |
| **Catalog & Insights Helpers** | `search_tool.search_catalog`, `data_insights_tool.ask_data_insights` | Raw `INFORMATION_SCHEMA` SQL | Scoped project/dataset filters |
| **BigQuery Domain Skills** | `get_bigquery_skill("bigquery-ai-ml")` / `("bigquery-graph")` | Hand-copied stale SQL manuals | Loaded cleanly as ADK `Skill` objects |

## Architecture: Compiled 3-Stage `Workflow` DAG

```mermaid
flowchart LR
    S(("START")) --> D["LlmAgent: discover_and_ground (OKF v0.2 + MCP Allowlist)"]
    D --> A["LlmAgent: governed_sql_analyst (before/after callbacks)"]
    A --> Y["LlmAgent: citation_synthesizer (Glossary + FQN citations)"]
    A -->|"enable_data_agent_modification=False (3 tools)"| DA["DataAgentToolset (list, get_info, ask_data_agent)"]
    A -->|"WriteMode.BLOCKED + >=50 MiB cap (11 tools)"| BQ["BigQueryToolset (execute_sql, search_catalog, ask_data_insights, ...)"]
    A -.->|"get_bigquery_skill()"| SK["ADK Skills: bigquery-ai-ml | bigquery-graph"]
```

## Exact Verified Tool Surfaces

### 1. `DataAgentToolset` (`enable_data_agent_modification=False`)

With `DataAgentToolConfig(enable_data_agent_modification=False)` (also the secure default in ADK `2.15.0`, which we always pass **explicitly** so audits and code reviews cannot miss intent), `await toolset.get_tools()` returns three read-only tools:

1. `list_accessible_data_agents` — enumerates published Data Agents the caller's IAM identity may access.
2. `get_data_agent_info` — retrieves system instructions, published context, and datasource summary.
3. `ask_data_agent` — routes multi-turn analytical questions through `DataChatService.Chat` (`v1`) for BigQuery and Looker (never `QueryData`).

### 2. `BigQueryToolset` (`WriteMode.BLOCKED`)

With `BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=cfg.max_bytes_billed, job_labels=...)`, `BigQueryToolset` blocks every DDL/DML statement (`WriteMode.BLOCKED`) while exposing `11` read-only analytical tools:

- **Schema & Job Discovery:** `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `get_job_info`
- **Knowledge Catalog & Insights:** `search_catalog` (`search_tool.search_catalog`), `ask_data_insights` (`data_insights_tool.ask_data_insights`)
- **Read-Only SQL & Built-in Analytics:** `execute_sql`, `forecast`, `analyze_contribution`, `detect_anomalies`

You can also inspect reusable curated BigQuery skills via `get_bigquery_skill`:

```python
from google.adk.integrations.bigquery import (
    BigQueryToolset,
    data_insights_tool,
    get_bigquery_skill,
    search_tool,
)
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

bq_toolset = BigQueryToolset(
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=104_857_600,  # 100 MiB (>= 50 MiB floor)
    )
)
ai_ml_skill = get_bigquery_skill("bigquery-ai-ml")
```

### 3. Composing `LlmAgent` Directly in `Workflow`

Compare [`adk_agents/conversational_analyst/agent.py`](../../adk_agents/conversational_analyst/agent.py) (standalone read-only analyst) with [`adk_agents/capstone_workflow/agent.py`](../../adk_agents/capstone_workflow/agent.py) (3-stage compiled `Workflow`):

```python
from google.adk.workflow import START, Workflow

workflow = Workflow(
    name="governed_analytics_workflow",
    edges=[
        (START, discover_stage),
        (discover_stage, analyze_stage),
        (analyze_stage, synthesize_stage),
    ],
)
```

> [!NOTE]
> **Deterministic `FunctionNode` Stages:** Whenever a stage needs zero LLM reasoning—for example enforcing a cost-floor check or loading an OKF `v0.2` bundle—you can place a `FunctionNode` directly inside `edges=[...]` alongside `LlmAgent` nodes, saving tokens and removing non-determinism.

### 4. Routing Policy: `DataAgentToolset` vs. `BigQueryToolset`

When both toolsets are mounted on the same analyst node (as in [`adk_agents/conversational_analyst/agent.py`](../../adk_agents/conversational_analyst/agent.py) and [`adk_agents/capstone_workflow/agent.py`](../../adk_agents/capstone_workflow/agent.py)), give the model unambiguous routing rules so repeated executive questions reuse curated Data Agent context:

| Question Shape | Primary Toolset | Exact Underlying Tool | Why |
| :--- | :--- | :--- | :--- |
| **Shared business KPI** (*"Net Realized Margin by region"*) | `DataAgentToolset` | `ask_data_agent` | Reuses published P1 `@param` `ExampleQuery` templates and `Context.SchemaRelationship` keys via `DataChatService.Chat` (`v1`) |
| **Agent catalog check** (*"Which domain agents exist?"*) | `DataAgentToolset` | `list_accessible_data_agents` / `get_data_agent_info` | Discovers curated domain boundaries without scanning tables |
| **Cross-domain catalog lookup** | `BigQueryToolset` | `search_catalog` (`search_tool.search_catalog`) | Queries Knowledge Catalog semantics directly instead of `INFORMATION_SCHEMA` |
| **Guided dataset exploration** | `BigQueryToolset` | `ask_data_insights` (`data_insights_tool.ask_data_insights`) | Returns grounded exploratory SQL & insights scoped to `table_references` |
| **Time-series / anomaly SQL** | `BigQueryToolset` | `forecast`, `analyze_contribution`, `detect_anomalies` | Invokes native BigQuery ML functions under `WriteMode.BLOCKED` |
| **Ad-hoc verified read SQL** | `BigQueryToolset` | `execute_sql` | Runs read-only GoogleSQL bounded by `maximum_bytes_billed >= 50 MiB` and `ca-bq-job` labels |

### 5. Verifying `BigQueryToolConfig` Safety Defaults

Always pass `write_mode=WriteMode.BLOCKED`, `maximum_bytes_billed=cfg.max_bytes_billed`, and `job_labels=build_ca_job_labels(...)` explicitly rather than relying on implicit defaults. Doing so guarantees two independent controls: ADK rejects any DDL/DML statement client-side before sending a job, and BigQuery cancels any read query whose estimated scan exceeds your byte cap before billing occurs.

## Hands-On Walkthrough

```bash
# 1. Print compiled Workflow edges, read-only tool names & BigQuery skills (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.3_compiled_workflow_dag_data_agent_and_bigquery_toolsets/demo.py --print-plan

# 2. Instantiate real Workflow, DataAgentToolset, BigQueryToolset & Skills offline
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.3_compiled_workflow_dag_data_agent_and_bigquery_toolsets/demo.py --dry-run

# 3. Verify live GCP pre-flight (bigquery + geminidataanalytics + dataplex)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.3_compiled_workflow_dag_data_agent_and_bigquery_toolsets/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) to inspect the async `get_tools()` catalogs, `Workflow` edge list, and `conversational_analyst` agent configuration interactively.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `build_readonly_data_agent_toolset()` — return a `DataAgentToolset` configured with `DataAgentToolConfig(enable_data_agent_modification=False)`.
2. `build_readonly_bigquery_toolset(cfg)` — enforce `cfg.max_bytes_billed >= MIN_BYTES_BILLED`, attach FinOps labels via `build_ca_job_labels(data_agent_id="kc-ai-bq-analyst")`, and return `BigQueryToolset` with `WriteMode.BLOCKED`.
3. `build_analytics_workflow(cfg)` — compose three `LlmAgent` nodes (`discover`, `analyze`, `synthesize`) directly inside a real `google.adk.workflow.Workflow` with edges `(START, discover)`, `(discover, analyze)`, `(analyze, synthesize)`.

Compare against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Importing `AgentNode`** | `from google.adk.workflow import AgentNode` | `ImportError` (`AgentNode` absent in ADK `2.15.0`) | Pass `LlmAgent` instances directly in `Workflow(edges=[...])` |
| **Wrong Data Agent module** | `import google.adk.integrations.data_agent` | `ModuleNotFoundError` | Always import from `google.adk.tools.data_agent` |
| **Deprecated BigQuery import** | Import from legacy `tools.bigquery` namespace | Fails repository AST hygiene & breaks upgrades | Import strictly from `google.adk.integrations.bigquery` |
| **Agent modification enabled** | Set `enable_data_agent_modification=True` on analyst | Analyst gains create/update/delete Data Agent tools | Pin `enable_data_agent_modification=False` and assert in unit/grader tests |
| **Unbounded BigQuery scan** | Omit `maximum_bytes_billed` in `BigQueryToolConfig` | Runaway cross-join bills full dataset bytes | Pass `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor) and attach `ca-bq-job` labels |
| **Reusing attached `LlmAgent`** | Place identical module-level `LlmAgent` inside two `Workflow`s | Parent-binding conflict at graph compilation | Construct fresh `LlmAgent` instances inside factory functions |

## Key Takeaways

- **Compile orchestration graphs:** ADK `2.15.0` `Workflow` connects `START` directly to `LlmAgent` (and `FunctionNode`) instances with explicit edges—never legacy wrapper agents and never `AgentNode`.
- **Pin canonical namespaces:** Use `google.adk.tools.data_agent` (`enable_data_agent_modification=False`, `3` tools) and `google.adk.integrations.bigquery` (`WriteMode.BLOCKED`, `11` tools, plus `search_catalog`, `ask_data_insights`, and `get_bigquery_skill`).
- **Keep write privileges out of analyst toolsets:** Combine `WriteMode.BLOCKED`, `maximum_bytes_billed >= 50 MiB`, and `ca-bq-job` job labels at construction time.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — About Data Context | [About Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Knowledge Catalog — Retrieve Data Context | [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Knowledge Catalog — Search Data Assets | [Search for Data Assets](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets) |
| Knowledge Catalog — Structured Data Insights | [Data Insights for Structured Data](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) |
| Conversational Analytics — Build Agent (SDK) | [Build a Data Agent with Python SDK](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk) |
| Google ADK — Workflows | [ADK Workflow Documentation](https://adk.dev/) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
