# Lesson 09.2 — Managed BigQuery MCP, Agent Skills & BigQuery Agent Analytics

**Module:** [Module 09 — Agentic BigQuery, Managed MCP & Enterprise Intelligence Capstone](../README.md)
**Industry Vertical:** Cross-Industry Agent Platform Engineering (`agent_events`, `support_tickets`, `v_ecommerce_products`, `INFORMATION_SCHEMA.JOBS`)
**Runtime Contract:** Google-Hosted Managed BigQuery MCP (`https://bigquery.googleapis.com/mcp`, Streamable HTTP via `StreamableHTTPConnectionParams`), `google-adk==2.15.0` (`McpToolset`, `BigQueryAgentAnalyticsPlugin`), Open Agent Skills (`bigquery-basics`, `bigquery-ai-ml`), Gemini CLI, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 09](../../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) · [ADR 09](../../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) · [Cheatsheet 07](../../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Every AI assistant, IDE, and custom multi-agent orchestrator needs a standard, zero-infrastructure protocol to inspect schemas and execute bounded analytics over BigQuery—plus high-throughput observability to debug multi-turn agent failures in production. Google Cloud's Managed MCP ecosystem and BigQuery Agent Analytics solve both halves of this operational gap:

1. **Google-Hosted Managed BigQuery MCP (`https://bigquery.googleapis.com/mcp`):** Eliminates bespoke database connector boilerplate over `Streamable HTTP` with OAuth 2.0 scope `https://www.googleapis.com/auth/bigquery` and least-privilege IAM (`roles/mcp.toolUser`, `roles/bigquery.jobUser`, `roles/bigquery.dataViewer`). Restricting `McpToolset(tool_filter=...)` to read-only tools (`execute_sql_readonly`) while blocking `execute_sql` via IAM deny policies guarantees prompt injections cannot run `DROP` or `DELETE`.
2. **Companion Migration & Data Transfer MCP Servers + MCP Toolbox:** Extends agentic automation cleanly across legacy SQL translation/lineage audits (`reference/migration/mcp`), managed ingestion transfers (`reference/datatransfer/mcp`), and self-hosted parameterized SQL toolboxes (`pre-built-tools-with-mcp-toolbox`).
3. **Agent Skills, Gemini CLI & BigQuery Agent Analytics:** Pairs open Agent Skills (`bigquery-basics`, `bigquery-ai-ml`) and Gemini CLI workflows with `BigQueryAgentAnalyticsPlugin`, which streams every ADK prompt, tool call, latency metric, and error asynchronously over the **BigQuery Storage Write API (gRPC)** into `agent_events` without adding synchronous latency to agent turns.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Configure `google.adk.tools.mcp_tool.McpToolset` over `StreamableHTTPConnectionParams` targeting `https://bigquery.googleapis.com/mcp` with a strict read-only `tool_filter` excluding `execute_sql`.
2. Architect around Managed BigQuery MCP hard platform limits (`3`-minute query timeout, `3,000`-row inline result cap, no Google Drive external tables, and no GQL inside `execute_sql_readonly`).
3. Select cleanly among Core BigQuery MCP, Migration MCP, Data Transfer MCP, MCP Toolbox for Databases, and open Agent Skills (`bigquery-basics`, `bigquery-ai-ml`) with Gemini CLI.
4. Instrument ADK 2.x agents with `BigQueryAgentAnalyticsPlugin` streaming asynchronously to `bq_ai_workshop.agent_events`, and query causal traces, latency percentiles, and `AI.GENERATE` error root-cause summaries directly in GoogleSQL.

## 🧠 Intuition First

### MCP Inline Row Budget vs. LLM Context Efficiency

- **What it does:** Constrains every agent SQL query routed through `execute_sql_readonly` to aggregate inside BigQuery (`GROUP BY`, `LIMIT <= 25`) well below Managed MCP's `3,000`-row / `3`-minute hard ceiling while bounding byte scans via `maximum_bytes_billed >= 50 MiB`.
- **Why you care:** Pulling `3,000` raw table rows across MCP into an LLM context window consumes `~180,000` input tokens, inflates latency, degrades needle-in-a-haystack accuracy, and still truncates anything past row `3,000`. Pushing aggregation into BigQuery slots shrinks tool payload size by `100x`.
- **Knob to turn:** Enforce `LIMIT 25` and `GROUP BY` in agent SQL prompts, pass `READONLY_MCP_TOOLS` to `McpToolset(tool_filter=...)`, and stream full telemetry asynchronously via `BigQueryAgentAnalyticsPlugin` into `agent_events`.
- **Formula:**

$$T_{\text{ctx}} = \min(R_{\text{query}}, 3000) \cdot \bar{\tau}_{\text{row}}$$

- **Python intuition:**

```python
# Compare raw MCP dump (3,000 rows x 60 tokens) vs. SQL-aggregated rollup (25 rows x 60 tokens)
tokens_raw_dump = min(50_000, 3_000) * 60   # 180,000 tokens (truncated + costly)
tokens_aggregated = min(25, 3_000) * 60     # 1,500 tokens (120x smaller, complete rollup)
assert tokens_aggregated * 100 < tokens_raw_dump
```

- **Worked example:** Suppose an incident-response agent asks BigQuery for slow tool calls over a `50,000`-row `agent_events` table. A naive `SELECT *` hits Managed MCP's `3,000`-row truncation cap and dumps `180,000` tokens into Gemini. Pushing `GROUP BY agent, event_type` with `APPROX_QUANTILES` and `LIMIT 25` into BigQuery returns exact warehouse-wide p95 latency in `1,500` tokens under `2` seconds.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [MCP & A2A Protocol (`16/05`)](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [Observability with OpenTelemetry (`18/04`)](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) · [Agent & Trajectory Evals (`14/04`)](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb)

## Architecture & Managed MCP Control Plane

```mermaid
flowchart LR
    subgraph Clients["1. Agent & Developer Clients"]
        ADK["ADK 2.x Agent - McpToolset plus StreamableHTTPConnectionParams"]
        CLI["Gemini CLI plus Agent Skills - bigquery-basics and bigquery-ai-ml"]
        TB["MCP Toolbox for Databases - Pinned Parameterized Tools"]
    end

    subgraph HostedMCP["2. Google-Hosted Managed MCP Servers"]
        CORE["Core BigQuery MCP - https://bigquery.googleapis.com/mcp"]
        MIG["Migration MCP - SQL Translation, DDL Suggestions and Lineage"]
        DTS["Data Transfer MCP - Transfer Sources, Configs, Runs and Logs"]
    end

    subgraph Observability["3. BigQuery Engine & Agent Analytics"]
        BQ["BigQuery US - Read-Only SQL <= 3 min and <= 3,000 rows"]
        SW["Storage Write API gRPC - BigQueryAgentAnalyticsPlugin"]
        AE["bq_ai_workshop.agent_events Telemetry Table"]
    end

    ADK -->|"OAuth bigquery + tool_filter"| CORE
    CLI --> CORE
    TB --> BQ
    CORE -->|"execute_sql_readonly"| BQ
    MIG --> BQ
    DTS --> BQ
    ADK -.->|"Async non-blocking"| SW
    SW --> AE
```

### Core BigQuery MCP Server (`https://bigquery.googleapis.com/mcp`)

| MCP Tool | Access Mode | Read-Only Allowlist | Operational Purpose & Reference |
| :--- | :---: | :---: | :--- |
| `list_dataset_ids` | Read-only | Included | Enumerate datasets in caller project — [`list_dataset_ids`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/list_dataset_ids) |
| `get_dataset_info` | Read-only | Included | Inspect dataset location (`US`) and labels — [`get_dataset_info`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_dataset_info) |
| `list_table_ids` | Read-only | Included | Enumerate tables and views in a dataset — [`list_table_ids`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/list_table_ids) |
| `get_table_info` | Read-only | Included | Retrieve schema, partitioning, and clustering metadata — [`get_table_info`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_table_info) |
| `execute_sql_readonly` | Read-only | Included | Primary query tool (`3`-min timeout, `3,000`-row cap, no Drive, no GQL, blocks DDL/DML/Python UDFs) — [`execute_sql_readonly`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql_readonly) |
| `get_query_results` | Read-only | Included | Fetch paginated results of completed jobs — [`get_query_results`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_query_results) |
| `get_job` | Read-only | Included | Inspect job state and bytes billed — [`get_job`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_job) |
| `cancel_job` | Job control | Conditional | Cancel runaway jobs owned by caller — [`cancel_job`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/cancel_job) |
| `execute_sql` | **Read-Write** | **Denied** | Sole mutating MCP tool; exclude from `tool_filter` and block via IAM deny policy — [`execute_sql`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql) |

### Companion Managed MCP Servers (Migration & Data Transfer)

Platform agents automating warehouse migrations or scheduled ingestion connect to two companion managed MCP servers:

| Server Surface | Tool Category | Official Tool References |
| :--- | :--- | :--- |
| **BigQuery Migration MCP** ([Guide](https://docs.cloud.google.com/bigquery/docs/use-bigquery-migration-mcp) · [Overview](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp)) | Interactive & Batch SQL Translation | [`translate_query`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_query), [`get_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/get_translation), [`explain_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/explain_translation), [`translate_batch_queries`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_batch_queries), [`fetch_batch_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_batch_translation), [`translate_metadata`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_metadata) |
| **BigQuery Migration MCP** | DDL Optimization & Lineage | [`generate_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/generate_ddl_suggestion), [`fetch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_ddl_suggestion), [`generate_batch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/generate_batch_ddl_suggestion), [`fetch_batch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_batch_ddl_suggestion), [`trace_lineage`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/trace_lineage), [`get_lineage`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/get_lineage) |
| **BigQuery Data Transfer MCP** ([Guide](https://docs.cloud.google.com/bigquery/docs/use-transfer-service-mcp) · [Overview](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp)) | Sources & Credential Checks | [`list_data_sources`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_data_sources), [`get_data_source`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_data_source), [`check_valid_creds`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/check_valid_creds) |
| **BigQuery Data Transfer MCP** | Transfer Config Lifecycle | [`list_transfer_configs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_configs), [`get_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_transfer_config), [`create_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/create_transfer_config), [`update_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/update_transfer_config), [`delete_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/delete_transfer_config) |
| **BigQuery Data Transfer MCP** | Run Execution & Diagnostics | [`start_manual_transfer_runs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/start_manual_transfer_runs), [`list_transfer_runs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_runs), [`get_transfer_run`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_transfer_run), [`delete_transfer_run`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/delete_transfer_run), [`list_transfer_logs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_logs) |

### Open Agent Skills, Gemini CLI & BigQuery Agent Analytics

Beyond Managed MCP servers, Google Cloud standardizes two complementary developer and telemetry workflows:

1. **Open Agent Skills (`agentskills.io`):** Install vetted instruction packs into coding agents and Gemini CLI using `npx skills add google/skills --skill bigquery-basics` (covering `bq` CLI, client libraries, Terraform IaC, IAM, and MCP) and `npx skills add google/skills --skill bigquery-ai-ml` (covering `AI.GENERATE`, `AI.FORECAST`, and `AI.DETECT_ANOMALIES`).
2. **MCP Toolbox for Databases:** When an organization requires pinned, centrally reviewed parameterized SQL tools beyond generic `execute_sql_readonly`, deploy MCP Toolbox with YAML-defined BigQuery tools that enforce strict schema validation and IAM separation.
3. **BigQuery Agent Analytics (`BigQueryAgentAnalyticsPlugin`):** Attach the ADK plugin to stream multi-turn user requests, tool calls, token counts, latency attributes, and errors asynchronously via the **BigQuery Storage Write API (gRPC)** into `bq_ai_workshop.agent_events`. Engineers then reconstruct causal session traces and run `AI.GENERATE` root-cause error clustering directly in GoogleSQL.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Unrestricted `execute_sql` Exposure** | Leaving `tool_filter=None` on `McpToolset` for an external-facing analyst agent | Prompt injection attempts `DROP TABLE` or `DELETE`; always pass explicit read-only `tool_filter` excluding `execute_sql` AND attach an IAM deny policy. |
| **GQL or Drive Query via MCP** | Submitting ISO GQL `GRAPH_TABLE` or Google Drive external table SQL to `execute_sql_readonly` | Hard Hosted MCP limitation; route GQL GraphRAG queries through a guarded Python `FunctionTool` backed by `bq_ai_lab.sql_runner`. |
| **`3,000`-Row Truncation or `3`-Min Timeout** | Returning raw unaggregated fact tables over MCP | Always push `GROUP BY`, filters, and `LIMIT <= 25` into BigQuery SQL before returning rows to the LLM. |
| **Synchronous Logging Blocking Agent Latency** | Writing telemetry rows via synchronous `INSERT INTO agent_events` on every tool call | Attach `BigQueryAgentAnalyticsPlugin` to stream events asynchronously over the BigQuery Storage Write API (gRPC). |
| **Missing `roles/mcp.toolUser` IAM** | Granting only `roles/bigquery.dataViewer` to an MCP agent principal | Fails with `403` on `mcp.tools.call`; grant `roles/mcp.toolUser`, `roles/bigquery.jobUser`, and `roles/bigquery.dataViewer`. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook covering `McpToolset` + `StreamableHTTPConnectionParams`, read-only `tool_filter` audit, `BigQueryAgentAnalyticsPlugin` configuration, `agent_events` telemetry SQL, compact `dpi=100` latency chart, and Break-It MCP policy checks |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed telemetry view) covering `agent_events` session latency rollups, error attribution, `INFORMATION_SCHEMA.JOBS` byte audits, and MCP-safe bounded queries |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, and guarded live execution verifying `McpToolset`, `BigQueryAgentAnalyticsPlugin`, and `agent_events` queries |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to write an `agent_events` per-agent error-rate and `AI.GENERATE` root-cause summary view (`solution_` prefixed) |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until read-only `McpToolset` builder and `agent_events` analytics TODOs are completed |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed views so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution asserting `execute_sql` exclusion from `McpToolset`, `BigQueryAgentAnalyticsPlugin` wiring, and live telemetry SQL validation |

```bash
# 1. Inspect Managed MCP config, tool_filter, and SQL guardrails offline (zero credentials)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.2_managed_bigquery_mcp_agent_skills_and_analytics/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.2_managed_bigquery_mcp_agent_skills_and_analytics/demo.py \
  --sql-dry-run

# 3. Execute live against BigQuery with >= 50 MiB byte guardrail
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.2_managed_bigquery_mcp_agent_skills_and_analytics/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Hosted BigQuery MCP Guide | [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp) |
| BigQuery MCP Reference | [BigQuery MCP Tool Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/mcp) |
| Migration MCP Guide | [Use the BigQuery Migration MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-migration-mcp) |
| Data Transfer MCP Guide | [Use the BigQuery Data Transfer MCP Server](https://docs.cloud.google.com/bigquery/docs/use-transfer-service-mcp) |
| MCP Toolbox for Databases | [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox) |
| Open Agent Skills | [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview) |
| Gemini CLI Integration | [Develop BigQuery Workflows with Gemini CLI](https://docs.cloud.google.com/bigquery/docs/develop-with-gemini-cli) |
| BigQuery Agent Analytics | [BigQuery Agent Analytics Telemetry & SDK](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics) |
