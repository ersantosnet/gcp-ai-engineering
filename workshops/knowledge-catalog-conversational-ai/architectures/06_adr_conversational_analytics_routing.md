# ADR-06 — Conversational Analytics Routing (`Chat` `v1` vs. `QueryData` `v1beta`)

**Status:** Accepted · **Module:** `06_conversational_analytics_and_bigquery_data_agents`

## Context

`google-cloud-geminidataanalytics==0.13.7` splits its API surface across versions and engines: top-level `geminidataanalytics` defaults to `v1` (`DataAgentServiceClient`, `DataChatServiceClient.chat`, `DatasourceReferences` for `bq`, `studio`, `looker`), whereas `query_data` (`QueryDataRequest`, `QueryDataContext`, `QueryDataResponse`) and operational database references live in `v1beta`/`v1alpha`. Calling `QueryData` against BigQuery or Looker is invalid.

## Decision

1. **Fail-Fast Engine Dispatch (`kc_ai_lab/ca_client.py`):** Require `DataChatServiceClient.chat` (`v1`) for BigQuery, Looker, and Looker Studio (`validate_chat_datasources`). Restrict `DataChatService.QueryData` (`v1beta`) strictly to the **6 operational database engines** (`alloydb_postgresql`, `cloud_sql_postgresql`, `cloud_sql_mysql`, `spanner_googlesql`, `bigtable`, `firestore_mongodb`) via `validate_query_data_engine()`, raising `ValueError` on `bigquery`, `bq`, `looker`, or `studio`.
2. **3-Tier Context Priority:** Author Data Agent context in priority order: `P1` verified parameterized `ExampleQuery` (`sql_query`, `natural_language_question`, `parameters: QueryParameter`) -> `P2` `GlossaryTerm` & Knowledge Catalog aspects -> `P3` system instructions. Construct join hints with nested `Context.SchemaRelationship`.
3. **Source Count & Cost Attribution:** Warn above **`20` sources** and reject above **`100`** (`validate_agent_source_count`); enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB`); attach `ca-bq-job: "true"` and `data-agent-id` via `build_ca_job_labels()`.

## Consequences

- **Positive:** Eliminates runtime API-version mismatches, keeps Data Agent prompt windows compact, and makes Conversational Analytics spend cleanly queryable in Cloud Billing.
- **Trade-off:** Cross-warehouse + operational-DB architectures must maintain two distinct RPC call paths behind an orchestrating ADK agent.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
