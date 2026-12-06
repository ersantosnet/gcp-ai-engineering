# Cheatsheet 06 — Conversational Analytics API & Gemini Enterprise

## `google-cloud-geminidataanalytics` (`0.13.7`) Version Split

| Symbol / Feature | Package Version | Notes |
| :--- | :---: | :--- |
| `DataAgentServiceClient` | **`v1`** (default) | `create_data_agent`, `get`, `list`, `update`, `delete` |
| `DataChatServiceClient.chat` | **`v1`** (default) | Multi-turn streaming for **BigQuery, Looker, Looker Studio** |
| `ExampleQuery` + `QueryParameter` | **`v1`** (default) | Fields: `natural_language_question`, `sql_query`, `parameters` *(no `VerifiedQuery`!)* |
| `Context.SchemaRelationship` | **`v1`** (default) | Nested on `Context`, not top-level |
| `DataChatServiceClient.query_data` | **`v1beta` / `v1alpha`** | **6 operational DB engines ONLY** (AlloyDB PG, Cloud SQL PG, Cloud SQL MySQL, Spanner GoogleSQL, Bigtable, Firestore MongoDB-compat). **Rejects BigQuery & Looker!** |

## 3-Tier Context Priority & Sizing

1. **`P1`:** Verified parameterized `ExampleQuery` SQL.
2. **`P2`:** Business Glossaries & Knowledge Catalog aspects.
3. **`P3`:** System instructions.

- **Sources per Data Agent:** **`<= 20` recommended**; **`100` datasets / `100` projects** hard cap.
- **Required BigQuery FinOps labels:** `ca-bq-job: "true"` and `data-agent-id: "<id>"`.
- **Canonical docs prefix:** `https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/`.

## Gemini Enterprise Auth, Policies & Quotas

| Surface / Control | Verified Contract |
| :--- | :--- |
| `Enable Knowledge Catalog` | **App-level Assistant toggle** (Preview) — *not* a separate data store |
| **1P Data Cloud MCP connectors** | Per-user **IAM or `OAuth 2.1`** |
| **3P connectors & A2A `Authorization`** | **`OAuth 2.0`** (+ `X-Serverless-Authorization` OIDC for Cloud Run) |
| **Dual-AlloyDB caveat** | Console 1P = per-user IAM trimming; API `v1alpha` = shared-SA `AUTH_MODE_SERVICE_ACCOUNT` |
| Org Policy allowlist | `constraints/discoveryengine.managed.allowedDataSources`: `bigquery_mcp`, `spanner`, `cloudsql`, `alloydb`, `custom_mcp` |
| Regional alignment | `global -> us-central1`; `eu -> europe-west1` |
| A2A publish CLI | `agents-cli publish gemini --gemini-app-id` (`agents-cli >= 1.15.0`, A2A `v0.3`) |
| Direct-A2A warning | Direct calls (`GET /v1/card`, `POST /v1/message:send\|stream`) **bypass Agent Gateway policies** |
| Agent Gallery daily creation quota | `Standard = 1` · `Plus = 10` · `Frontline = 0` |
| `CheckGroundingClient` | **Strictly keyword-only (`*`)**; `citation_threshold=0.6`, `max_facts=200`, `4,096`-token cap |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
