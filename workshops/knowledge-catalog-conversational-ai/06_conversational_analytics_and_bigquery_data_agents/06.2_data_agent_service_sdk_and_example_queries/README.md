# 06.2 — DataAgentService SDK (`v1`) & Parameterized Example Queries

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Structured Outputs & Function Calling](../../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb)

Creating BigQuery Data Agents by clicking through the Cloud Console breaks down as soon as two teams edit the same KPI definition or promote changes from staging to production. Console clicks leave no Git diff, no automated SQL guardrail check, and no record of which temporary agents still exist in your project.

This lesson treats Data Agent definitions as **context-as-code** using **`google-cloud-geminidataanalytics` (`v1`)**: `DataAgentServiceClient`, `CreateDataAgentRequest`, `GetDataAgentRequest`, `DeleteDataAgentRequest`, `DatasourceReferences`, `BigQueryTableReferences`, **`ExampleQuery`** with typed **`QueryParameter`** entries, **`GlossaryTerm`**, and **`Context.SchemaRelationship`** (nested directly under `Context`). Every live create/get/delete lifecycle step is recorded atomically in `kc_ai_lab.ledger` so teardown stays owner-scoped and deterministic.

## 🧠 Intuition First

Think of a persistent `DataAgent` like a Terraform-managed API contract rather than a chat prompt saved in a sticky note:

1. **Inline context** (sending system instructions and table lists inside every chat call) works for rapid experiments, yet duplicates definitions across apps and drifts as soon as one service updates a metric.
2. **A persistent `DataAgent` (`DataAgentServiceClient`)** separates authoring (`staging_context`) from serving (`published_context`), keeping the last stable snapshot (`last_published_context`) for rollback.
3. **Structured proto fields beat raw prose:** Putting SQL templates into `ExampleQuery` (`sql_query`, `natural_language_question`, `parameters`), definitions into `GlossaryTerm` (`display_name`, `description`, `labels`), and explicit join keys into `Context.SchemaRelationship` lets the Conversational Analytics runtime validate types at build time and rank evidence deterministically at query time.

A subtle SDK detail catches many engineers on their first migration: `SchemaRelationship` is **not** a top-level class on `google.cloud.geminidataanalytics`. It is nested under `Context` (`geminidataanalytics.Context.SchemaRelationship`), with join endpoints expressed through `Context.SchemaRelationship.SchemaPaths(table_fqn=..., paths=[...])`. Likewise, `v1` uses `ExampleQuery` and `QueryParameter` — never rely on guessed class names from blog posts without inspecting `_meta.fields`.

## Lifecycle & Proto Composition

```mermaid
flowchart LR
    SPEC["Context-as-Code Spec (Git)"] --> VALID["Local Guards: sql_guard + <=20 Sources + 50 MiB Floor"]
    VALID --> PROTO["geminidataanalytics.DataAgent (v1)"]
    PROTO --> CTX["DataAnalyticsAgent.published_context"]
    CTX --> DS["DatasourceReferences.bq (BigQueryTableReferences)"]
    CTX --> EQ["example_queries: ExampleQuery + QueryParameter"]
    CTX --> GT["glossary_terms: GlossaryTerm"]
    CTX --> SR["schema_relationships: Context.SchemaRelationship"]
    CTX --> OP["options: ConversationOptions (big_query_max_billed_bytes)"]
    PROTO --> CREATE["DataAgentServiceClient.create_data_agent"]
    CREATE --> LEDGER["kc_ai_lab.ledger.record_resource (ACTIVE)"]
    LEDGER --> GET["get_data_agent (Verify Round-Trip)"]
    GET --> DEL["finally: delete_data_agent + mark DELETED"]
```

## Verified `google-cloud-geminidataanalytics` (`v1`) Proto Map

Each proto field below matches the installed `google-cloud-geminidataanalytics` (`v1`) surface used by `kc_ai_lab.ca_client`.

| Proto Class (`v1`) | Key Verified Fields | Role in Context-as-Code |
| :--- | :--- | :--- |
| `DataAgent` | `name`, `display_name`, `description`, `labels`, `data_analytics_agent`, `kms_key`, `bigquery_agent_analytics_enabled`, `bigquery_agent_analytics_table` | Top-level resource under `projects/{project}/locations/{location}/dataAgents/{id}` |
| `DataAnalyticsAgent` | `staging_context`, `published_context`, `last_published_context` | Separates draft authoring from production traffic |
| `Context` | `system_instruction`, `datasource_references`, `options`, `example_queries`, `looker_golden_queries`, `glossary_terms`, `schema_relationships`, `user_functions` | Full semantic contract bound to the agent |
| `DatasourceReferences` | `bq`, `studio`, `looker` | Analytical datasource selector (`v1` omits operational DB refs) |
| `ExampleQuery` | `sql_query`, `natural_language_question`, `parameters` | P1 verified SQL template matched against user intent |
| `QueryParameter` | `name`, `description`, `data_type` (`STRING`, `DATE`, `INT64`, etc.) | Typed `@param` slot declaration inside `ExampleQuery` |
| `GlossaryTerm` | `display_name`, `description`, `labels` | P2 canonical business definition synced from `data/glossary_seed.json` |
| `Context.SchemaRelationship` | `left_schema_paths`, `right_schema_paths`, `sources`, `confidence_score` | Explicit cross-table join keys (`table_fqn` + column `paths`) |

## Explicit Join Relationships & `kc_ai_workshop` Mapping

In `kc_ai_workshop`, column names match cleanly across certified tables, yet explicit `Context.SchemaRelationship` edges prevent the model from inventing lossy joins through uncertified staging tables:

1. `hc_encounters.encounter_id` -> `hc_readmission_flags.encounter_id` (1:1 readmission flag join)
2. `hc_encounters.provider_id` -> `hc_provider_dim.provider_id` (N:1 department and network region lookup)
3. `fintech_loan_ledger.acct_id` -> `fintech_acct_balances.acct_id` (N:1 account tier and EOD balance lookup)
4. `thelook_orders_copy.product_id` -> `thelook_products_copy.product_id` (documented lineage join; prefer pre-joined `retail_fct_orders_certified` for KPIs)

## Ledger-Tracked Lifecycle Safety

Every live `DataAgent` created by workshop scripts uses an AIP-122 lowercase hyphen ID (`kc-ai-agent-<suffix>`), registers its full resource name in `kc_ai_lab.ledger` immediately on creation, and deletes the temporary agent inside a `finally:` block so failed smoke tests never leave orphaned cloud resources.

```python
# Context-as-code prompt budget estimation (approximate characters-to-tokens ratio)
approx_tokens = (len(system_instruction) + sum(len(q.sql_query) for q in example_queries)) // 4
```

Remember the two-step deletion model on `DataAgentService`: `delete_data_agent` transitions an agent through soft-delete (`delete_time` / `purge_time`) according to service retention policy. Pass unique run-scoped IDs when executing repeated automated lifecycle tests so soft-deleted IDs do not collide.

## Hands-On Walkthrough

### Context-as-Code Promotion Workflow

Keep Data Agent authoring aligned with standard software delivery so semantic edits pass automated checks before touching business users:

1. **Edit spec in Git:** Update P1 `ExampleQuery` SQL, `QueryParameter` metadata, `GlossaryTerm` descriptions, or `Context.SchemaRelationship` keys in Python or YAML.
2. **Validate locally (`--dry-run`):** Construct the real `geminidataanalytics.CreateDataAgentRequest` (`v1`), verify every SQL snippet through `sql_guard`, and inspect the serialized JSON diff (`proto.Message.to_dict(..., preserving_proto_field_name=True)`).
3. **Stage first (`staging_context`):** Deploy changes to `staging_context` on your persistent agent and run your golden evaluation questions (Module 09) before copying into `published_context`.
4. **Track ephemeral resources:** For CI smoke runs, generate an AIP-122 suffix (`kc-ai-demo-<hex8>`), log the resource in `kc_ai_lab.ledger`, verify `get_data_agent`, and remove the agent inside `finally:`.

### Minimal `v1` Context-as-Code Snippet

```python
from google.cloud import geminidataanalytics
from google.protobuf import wrappers_pb2
from kc_ai_lab.ca_client import build_example_query, build_schema_relationship

example = build_example_query(
    "What is Net Realized Margin by category for a region?",
    "SELECT category, SUM((sale_price - unit_cost) * quantity) AS margin_usd "
    "FROM `kc_ai_workshop.retail_fct_orders_certified` "
    "WHERE region = @region AND status NOT IN ('Cancelled', 'Returned') GROUP BY category",
    parameters=[{"name": "region", "description": "Sales region", "data_type": "STRING"}],
)
join_edge = build_schema_relationship(
    "my-proj.kc_ai_workshop.fintech_loan_ledger",
    "acct_id",
    "my-proj.kc_ai_workshop.fintech_acct_balances",
    "acct_id",
)
options = geminidataanalytics.ConversationOptions(
    datasource=geminidataanalytics.DatasourceOptions(
        big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=104_857_600)
    )
)
```

### IAM Roles for Live `DataAgentServiceClient` Calls

| Persona | Recommended IAM Scope | Purpose |
| :--- | :--- | :--- |
| **Agent Author / CI SA** | Data Agent creator/editor + `roles/bigquery.metadataViewer` | Create, update, inspect, and delete `DataAgent` resources |
| **End-User Analyst** | Data Agent user + `roles/bigquery.jobUser` + dataset `dataViewer` | Ask questions against `published_context` using per-user BigQuery permissions |
| **Auditor / FinOps** | Read-only Data Agent viewer + telemetry table viewer | Inspect published specs, labels, and BigQuery scan attribution |

Run [`demo.py`](./demo.py) offline first to serialize the complete `CreateDataAgentRequest` proto and validate the ledger state machine against a temporary directory.

```bash
# 1. Print the context-as-code DataAgent plan (offline)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.2_data_agent_service_sdk_and_example_queries/demo.py --print-plan

# 2. Construct & round-trip verify all v1 protos + temp-ledger lifecycle (offline)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.2_data_agent_service_sdk_and_example_queries/demo.py --dry-run

# 3. Live create -> get -> delete DataAgent round-trip with ledger tracking (requires ADC)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.2_data_agent_service_sdk_and_example_queries/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough showing proto JSON export (`proto.Message.to_dict`) and glossary synchronization from `data/glossary_seed.json`.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `glossary_seed_to_terms(glossary_seed, *, category_id=None)` — transform `data/glossary_seed.json` entries into `list[dict[str, Any]]` matching `geminidataanalytics.GlossaryTerm` (`display_name`, `description`, `labels`).
2. `build_domain_create_request(project_id, location, data_agent_id, *, dataset, table_ids, example_queries, glossary_terms, relationships, max_bytes_billed)` — validate AIP-122 ID syntax, attach `Context.SchemaRelationship` and `DatasourceOptions`, and return a `geminidataanalytics.CreateDataAgentRequest`.
3. `export_agent_context_as_code(request)` — convert a `CreateDataAgentRequest` into a deterministic, JSON-serializable dictionary suitable for Git diffs and CI reviews.

Check your work against [`solution.py`](./solution.py) with `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Top-level `SchemaRelationship` import** | Access `geminidataanalytics.SchemaRelationship` | `AttributeError` | Always import `geminidataanalytics.Context.SchemaRelationship` or call `build_schema_relationship` |
| **Invalid `data_agent_id`** | Pass uppercase or underscores (`Retail_Agent_1`) | Fails `AIP122_ID_RE` / BigQuery label regex validation | Enforce `^[a-z][a-z0-9-]{0,62}$` before calling `create_data_agent` |
| **Soft-deleted ID collision** | Recreate the exact same `data_agent_id` right after delete | `AlreadyExists` during soft-delete retention window | Use deterministic environment IDs for long-lived prod agents and unique suffixes for CI smoke runs |
| **Orphaned test agents** | Exception thrown between `create_data_agent` and `delete_data_agent` | Stale agent lingers in `locations/global/dataAgents` | Wrap `get_data_agent` / smoke checks in `try ... finally` and persist state in `kc_ai_lab.ledger` |
| **Unknown `GlossaryTerm` field** | Pass `synonyms=[...]` directly to `GlossaryTerm(...)` | `ValueError: Unknown field for GlossaryTerm` | Fold synonyms into `GlossaryTerm.labels` (verified field) and keep descriptions crisp |
| **Operational DB ref in `v1`** | Pass `alloydb=` to `geminidataanalytics.DatasourceReferences` | `ValueError: Unknown field` in `v1` | Keep `v1` `DataAgent` bound to `bq`, `looker`, or `studio`; see Lesson 06.3 for `v1beta` `QueryData` |

## Key Takeaways

- **Context belongs in Git:** Construct `DataAgent`, `ExampleQuery`, `QueryParameter`, `GlossaryTerm`, and `Context.SchemaRelationship` via Python SDK code and review diffs like application code.
- **Verify exact `v1` proto fields:** `Context.SchemaRelationship` is nested under `Context`, and `GlossaryTerm` accepts `display_name`, `description`, and `labels` (not `synonyms`).
- **Always ledger-track live resources:** Pair `record_resource` with `finally:` deletion and `mark_resource_status(..., "DELETED")` so CI and learner sandboxes stay clean.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Data Relationships | [Data Relationships](https://docs.cloud.google.com/knowledge-catalog/docs/data-relationships) |
| Knowledge Catalog — Curate Context Sets | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Knowledge Catalog — About Aspects | [About Aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) |
| Conversational Analytics — Build Agent (Python SDK) | [Build a Data Agent with the Python SDK](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk) |
| Conversational Analytics — Build Agent (HTTP) | [Build a Data Agent with HTTP](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-http) |
| Conversational Analytics — Connect BigQuery | [Connect to BigQuery](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-bigquery) |
| Conversational Analytics — Connect Looker | [Connect to Looker](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-looker) |
| Conversational Analytics — Authored Context (BigQuery) | [Author BigQuery Data Agent Context](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq) |
| Conversational Analytics — REST `dataAgents` Reference | [projects.locations.dataAgents (v1)](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/reference/rest/v1/projects.locations.dataAgents) |
| Conversational Analytics — Retention & Deletion | [Data Retention and Deletion](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
