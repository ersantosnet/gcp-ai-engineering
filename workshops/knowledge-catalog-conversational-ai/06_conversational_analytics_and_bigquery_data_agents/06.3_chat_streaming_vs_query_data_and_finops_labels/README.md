# 06.3 — Chat Streaming (`v1`) vs. QueryData (`v1beta`) & FinOps Labels

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Agentic RAG](../../../../learning/13-retrieval-augmented-generation/06_agentic_rag.ipynb)

Two production mistakes repeatedly derail Conversational Analytics rollouts. First, teams try calling `DataChatService.QueryData` against BigQuery or Looker because the method name sounds lighter than streaming `Chat` — failing immediately because `QueryData` lives in **`v1beta`** (and `v1alpha`) and supports **6 operational database engines only**. Second, teams deploy dozens of Data Agents without consistent BigQuery job labels, leaving FinOps unable to separate conversational analytics spend from scheduled ETL pipelines.

This lesson wires **`DataChatServiceClient.chat` (`v1`)** server-streaming for BigQuery and Looker, extracts **Vega-Lite** visualization specifications (`ChartResult.vega_config`), stamps **`ca-bq-job: true`** and **`data-agent-id`** FinOps labels (`build_ca_job_labels`), and enforces the **`QueryData` (`v1beta`)** engine boundary (`validate_query_data_engine`).

## 🧠 Intuition First

Compare `Chat` (`v1`) and `QueryData` (`v1beta`) to a full analyst session versus a single point-lookup dispatcher:

1. **`DataChatService.Chat` (`google.cloud.geminidataanalytics`, `v1`)** is a stateful or stateless multi-step analytical stream built for **BigQuery, Looker, and Looker Studio**. A single request emits ordered `SystemMessage` chunks as the agent works: resolved `schema`, generated SQL and rows (`data`), optional Python analysis (`analysis`), declarative **Vega-Lite** chart specs (`chart.result.vega_config`), natural-language synthesis (`text`), or structured `error` frames.
2. **`DataChatService.QueryData` (`google.cloud.geminidataanalytics_v1beta`)** is a unary operational-database RPC built for **6 transactional engines only**: AlloyDB for PostgreSQL, Cloud SQL for PostgreSQL, Cloud SQL for MySQL, Spanner (GoogleSQL), Bigtable, and Firestore (MongoDB compatibility). It explicitly **excludes BigQuery, Looker, and Looker Studio**.
3. **FinOps Job Labels (`ca-bq-job: true`, `data-agent-id: <slug>`)** act like cost-center barcodes on every warehouse query. Without labels, a single poorly scoped Data Agent hides inside the project's aggregate BigQuery invoice; with labels, you attribute bytes billed, slot time, and p95 latency to each specific agent ID.

## Dual-RPC Routing & Streaming Architecture

```mermaid
flowchart LR
    REQ["Analytics Request"] --> GUARD{"Engine Classifier"}
    GUARD -->|"bigquery | looker | studio"| CHAT["DataChatServiceClient.chat (v1)"]
    GUARD -->|"alloydb | cloud_sql_pg | cloud_sql_mysql | spanner | bigtable | firestore"| QD["DataChatServiceClient.query_data (v1beta)"]
    GUARD -->|"bigquery/looker sent to QueryData"| REJ["ValueError (Fail-Closed Guard)"]
    CHAT --> S1["SystemMessage.schema"]
    CHAT --> S2["SystemMessage.data (generated_sql, big_query_job, matched_query)"]
    CHAT --> S3["SystemMessage.chart (vega_config JSON)"]
    CHAT --> S4["SystemMessage.text (grounded summary)"]
    S2 --> LBL["BigQuery Labels: ca-bq-job=true, data-agent-id=&lt;id&gt;"]
    LBL --> EVT["kc_ai_workshop.agent_events (FinOps Rollup)"]
```

## Exact `Chat` (`v1`) vs. `QueryData` (`v1beta`) Engine Matrix

The table below pins the empirically verified SDK split in `google-cloud-geminidataanalytics`.

| Backend Engine | Normalized Key | `Chat` (`v1`) | `QueryData` (`v1beta`) | `v1beta` `DatasourceReferences` Field |
| :--- | :--- | :---: | :---: | :--- |
| BigQuery | `bigquery` | Supported | **Rejected** | N/A (use `v1` `bq`) |
| Looker | `looker` | Supported | **Rejected** | N/A (use `v1` `looker`) |
| Looker Studio | `studio` | Supported | **Rejected** | N/A (use `v1` `studio`) |
| AlloyDB for PostgreSQL | `alloydb_postgresql` | No | Supported | `alloydb` (`AlloyDbReference`) |
| Cloud SQL for PostgreSQL | `cloud_sql_postgresql` | No | Supported | `cloud_sql_reference` (`CloudSqlReference`) |
| Cloud SQL for MySQL | `cloud_sql_mysql` | No | Supported | `cloud_sql_reference` (`CloudSqlReference`) |
| Spanner (GoogleSQL) | `spanner_googlesql` | No | Supported | `spanner_reference` (`SpannerReference`) |
| Bigtable | `bigtable` | No | Supported | `bigtable_reference` (`BigtableReference`) |
| Firestore (MongoDB compat) | `firestore_mongodb` | No | Supported | `firestore_reference` (`FirestoreReference`) |

> [!IMPORTANT]
> Even though `geminidataanalytics_v1beta.DatasourceReferences` carries shared proto fields (`bq`, `studio`, `looker`), **`DataChatService.QueryData` strictly targets the 6 operational database engines**. Always call `kc_ai_lab.ca_client.validate_query_data_engine(engine)` before constructing a `QueryDataRequest` so BigQuery and Looker route cleanly to `v1` `Chat`.

## Streaming Chunk Types & Vega-Lite Rendering

When consuming `client.chat(request=chat_req)`, iterate over incoming `geminidataanalytics.Message` responses and inspect `msg.system_message`:

1. **`schema`**: Shows which tables and columns were selected; log it to verify trap tables never entered context.
2. **`data`**: Contains `generated_sql`, `matched_query` (confirms whether a P1 `ExampleQuery` fired!), `big_query_job` (for FinOps correlation), and tabular `result`.
3. **`chart`**: Contains `result.vega_config` (a declarative Vega-Lite JSON specification convertible via `proto.Message.to_dict` or `MessageToDict` and renderable safely in Vega-Embed, Altair, or Colab without executing untrusted JavaScript).
4. **`text`**: Natural-language answer explaining the query result and business caveats.
5. **`error`**: Structured diagnostic frame when permissions, billing caps, or schema ambiguities block execution.

## FinOps Label Attribution

`kc_ai_lab.ca_client.build_ca_job_labels(data_agent_id=...)` always attaches:

- `ca-bq-job: "true"` — isolates all Conversational Analytics BigQuery jobs from batch ELT.
- `data-agent-id: "<lowercase-slug>"` — attributes scan cost per domain agent (strictly matching `^[a-z0-9][a-z0-9_-]{0,62}$`).

Inspect [`demo.sql`](./demo.sql) to see how `kc_ai_workshop.agent_events` aggregates scan cost (`bytes_billed / 1024^4 * 6.25`), query volume, and p95 latency by `data-agent-id` without letting conversational agents query restricted catalog system views.

## Hands-On Walkthrough

### Safe Vega-Lite Conversion in Python

In `google-cloud-geminidataanalytics`, `ChartResult.vega_config` wraps a protobuf `Struct` inside a `proto-plus` `MapComposite`. Avoid calling `google.protobuf.json_format.MessageToDict(vega_config._pb)` directly, because `._pb` exposes a `MessageMapContainer` without a top-level `DESCRIPTOR` attribute. Convert the parent `ChartResult` with `proto.Message.to_dict` instead:

```python
import proto

chart_dict = proto.Message.to_dict(
    sys_msg.chart.result,
    preserving_proto_field_name=True,
)
vega_lite_spec = chart_dict.get("vega_config", {})
```

### FinOps Attribution Query Pattern (`demo.sql`)

[`demo.sql`](./demo.sql) queries `kc_ai_workshop.agent_events` using GoogleSQL JSONPath syntax (`JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]')`) to group the past 7 days of conversational queries by `data-agent-id`:

| Output Column | Formula / Source | FinOps Question Answered |
| :--- | :--- | :--- |
| `data_agent_id` | `JSON_VALUE(metadata_json, '$.labels["data-agent-id"]')` | Which domain agent generated the workload? |
| `ca_bq_job` | `JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]') = 'true'` | Isolates Conversational Analytics traffic from scheduled ELT |
| `total_bytes_billed` | `SUM(COALESCE(bytes_billed, 0))` | Total billable warehouse scan volume over the 7-day window |
| `est_on_demand_cost_usd` | `SAFE_DIVIDE(total_bytes_billed, POW(1024, 4)) * 6.25` | Estimated USD spend at \$6.25/TiB on-demand pricing |
| `p95_latency_ms` | `APPROX_QUANTILES(latency_ms, 100)[OFFSET(95)]` | Tail latency for slow joins or unpartitioned table scans |
| `avg_grounding_score` | `ROUND(AVG(grounding_score), 3)` | Correlates spend spikes with answer quality |

### Troubleshooting Streaming & `QueryData` Errors

1. **`ValueError` citing `DataChatService.Chat (v1)`:** Your caller passed `bigquery`, `looker`, or `studio` into `validate_query_data_engine`. Switch to `get_data_chat_client(cfg, use_v1beta_for_query_data=False)`.
2. **Empty `vega_specs` list on a `Chat` turn:** The agent returns a `ChartMessage` only when the prompt requests visualization or produces multi-row categorical/time-series output.
3. **Query aborted by billing cap:** The BigQuery query exceeded `big_query_max_billed_bytes`; add partition filters (`order_date >= @start_date`) to your P1 `ExampleQuery` before raising the cap.

### Commands

```bash
# 1. Print streaming Chat (v1), QueryData (v1beta), and FinOps label plan (offline)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.3_chat_streaming_vs_query_data_and_finops_labels/demo.py --print-plan

# 2. Verify all 6 QueryData engines, BigQuery/Looker rejection, Vega-Lite schema, and demo.sql (offline)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.3_chat_streaming_vs_query_data_and_finops_labels/demo.py --dry-run

# 3. Execute a live v1 Chat stream against kc_ai_workshop.retail_fct_orders_certified (requires ADC)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.3_chat_streaming_vs_query_data_and_finops_labels/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough including streaming chunk parsing and Vega-Lite spec inspection.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `route_analytics_rpc(engine)` — return `"chat_v1"` for `bigquery`/`looker`/`studio`, `"query_data_v1beta"` for the 6 operational DB engines via `validate_query_data_engine`, and raise `ValueError` for unknown engines.
2. `build_operational_query_data_request(project_id, location, *, engine, prompt, resource_spec)` — validate `engine` with `validate_query_data_engine` and return a real `geminidataanalytics_v1beta.QueryDataRequest` for `alloydb_postgresql` or `spanner_googlesql`.
3. `extract_stream_summary(messages)` — aggregate `geminidataanalytics.Message` frames into `{"texts": [...], "generated_sql": [...], "vega_specs": [...], "errors": [...]}`.

Compare against [`solution.py`](./solution.py) and run `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **BigQuery sent to `QueryData`** | Call `validate_query_data_engine("bigquery")` | Raises `ValueError` citing `DataChatService.Chat (v1)` | Route all `bigquery`, `looker`, and `studio` calls through `get_data_chat_client(cfg)` (`v1`) |
| **Looker sent to `QueryData`** | Call `validate_query_data_engine("looker")` | Raises `ValueError` | Use `v1` `Chat` with `DatasourceReferences.looker` |
| **Importing `query_data` from `v1`** | Check `hasattr(geminidataanalytics, "QueryDataRequest")` | `False` (`AttributeError` on access) | Pass `use_v1beta_for_query_data=True` to `get_data_chat_client` for operational DBs only |
| **Invalid BigQuery label chars** | Pass `data_agent_id="Finance Agent!"` | `build_ca_job_labels` raises `ValueError` | Sanitize agent IDs to lowercase `[a-z0-9_-]` (`<= 63` chars) |
| **Unattributed scan spike** | Omit `ca-bq-job` / `data-agent-id` labels | Spend disappears into project-level compute pool | Enforce `build_ca_job_labels` in shared client factories and alert on per-agent daily bytes |
| **Direct system-view queries** | Let conversational agent probe project job-history metadata views | `sql_guard` blocks with `INFORMATION_SCHEMA_BLOCKED` | Export FinOps summaries into governed `agent_events` or a dedicated admin-only billing dataset |
| **Unsafe chart rendering** | Feed raw model output into `innerHTML` | XSS vector | Render strictly validated declarative Vega-Lite JSON (`vega_config`) with `vega-embed` |

## Key Takeaways

- **Strict SDK split:** `DataChatService.Chat` (`v1`) handles BigQuery, Looker, and Looker Studio; `DataChatService.QueryData` (`v1beta`) handles only the 6 operational database engines.
- **Inspect `matched_query` and `vega_config`:** Streaming `SystemMessage` chunks let you verify P1 template hits and safely render declarative Vega-Lite charts.
- **Stamp every query for FinOps:** Attach `ca-bq-job: true` and `data-agent-id` labels to attribute bytes billed and enforce per-agent budgets.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Retrieve Data Context | [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Knowledge Catalog — About Context | [About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Conversational Analytics — Authored Context (Databases) | [Author Context for Operational Databases](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-databases) |
| Conversational Analytics — Render Visualization | [Render Visualizations (Vega-Lite)](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-visualization) |
| Conversational Analytics — Render Looker Data | [Render Looker Data](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data) |
| Conversational Analytics — Manage Costs | [Manage Costs](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs) |
| Conversational Analytics — State Management | [Manage Conversation State](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management) |
| Conversational Analytics — REST `Message` Reference | [Message (v1)](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/reference/rest/v1/Message) |
| Conversational Analytics — Troubleshoot Errors | [Troubleshoot Conversational Analytics Errors](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
