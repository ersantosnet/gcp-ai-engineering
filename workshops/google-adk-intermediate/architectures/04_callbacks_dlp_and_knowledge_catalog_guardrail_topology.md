# Architecture 04: Callbacks, Cloud DLP, and Knowledge Catalog Guardrails (`m04_callbacks_and_guardrails`)

Architecture Decision Record (ADR) for Module 04 (`l04_1`–`l04_5`), specifying the ordered eight-callback interception pipeline, Knowledge Catalog metadata-first table sensitivity gates on copied TheLook tables, read-only SQL allowlists, Cloud DLP post-tool de-identification, local response caching, structured Cloud Logging, and `EventActions`.

- **Module covered:** `m04_callbacks_and_guardrails/` (`l04_1`–`l04_5`)
- **Companion material:** [Lecture 04](../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) | [Cheatsheet 03](../cheatsheets/03_callbacks_return_semantics_and_guardrails.md) | [Architectures Index](./README.md)

> [!IMPORTANT]
> **Repository Architecture Rule (DLP-Before-Model-Armor):** In this repository, **Cloud DLP PII redaction executes inside `after_tool_callback` BEFORE downstream Model Armor screening or LLM synthesis**, ensuring raw emails, phones, SSNs, and payment identifiers are masked before safety classification or audit logging. This ordering is an explicit **repository engineering standard**, not a requirement of the Model Armor API.

## 1. Context and Scope

Prompt instructions such as *"never query restricted PII tables or run DELETE statements"* are advisory, not enforceable security boundaries. In Stage 2 of the **TheLook analyst** workload, an LLM that generates mutating SQL, queries a customer PII table, or echoes raw email addresses into traces violates enterprise governance.

Module 04 enforces five deterministic, code-level interception layers around `LlmAgent`:

1. **Lifecycle Telemetry and Maintenance Short-Circuit (`l04_1`):** `before_agent_callback` / `after_agent_callback` log sanitized JSON audit entries to Cloud Logging (`adk_thelook_lifecycle`) and short-circuit immediately when `state["maintenance_mode"]` is active.
2. **SQL Allowlist and Cloud DLP Redaction (`l04_2`):** `before_tool_callback` blocks mutating DDL/DML and foreign datasets; `after_tool_callback` invokes Cloud DLP template `adk-thelook-pii-deid` to mask PII infoTypes before the LLM reads tool rows.
3. **Local Response Cache and Prompt Guard (`l04_3`):** `before_model_callback` enforces `MAX_PROMPT_CHARS = 2000` and serves exact SLA/health queries with `0` tokens billed; `after_model_callback` captures real `usage_metadata`.
4. **Runtime `EventActions` (`l04_4`):** Tools use `tool_context.actions.skip_summarization = True` and atomic `state_delta` writes to eliminate unnecessary synthesis round-trips.
5. **Metadata-First Governance (`l04_5`):** `before_tool_callback` reads the Knowledge Catalog `adk-data-sensitivity` aspect on copied TheLook tables in `adk_workshop` (`thelook_orders_copy` vs. `thelook_users_copy`) and blocks `RESTRICTED_PII` tables in milliseconds before BigQuery executes.

## 2. System Topology

```mermaid
flowchart LR
    REQ["User Prompt"] --> BA["before_agent_callback (l04_1)<br/>Maintenance short-circuit + start timer"]
    BA -->|"None (continue)"| BM["before_model_callback (l04_3)<br/>Prompt length cap + local response cache"]
    BM -->|"Cache hit -> LlmResponse"| AA["after_agent_callback (l04_1)<br/>Cloud Logging struct + duration"]
    BM -->|"Cache miss -> None"| LLM["Vertex AI Gemini<br/>gemini-3.8-flash"]
    LLM --> AM["after_model_callback (l04_3)<br/>Token usage telemetry"]
    AM -->|"FunctionCall"| BT["before_tool_callback (l04_2 + l04_5)<br/>1. Knowledge Catalog aspect check<br/>2. Read-only SQL & dataset allowlist"]

    subgraph CATALOG["Knowledge Catalog (Global Aspect Type)"]
        KC["adk-data-sensitivity<br/>thelook_orders_copy: INTERNAL<br/>thelook_users_copy: RESTRICTED_PII"]
    end

    BT -.->|"get_entry(view=ALL)"| KC
    BT -->|"Blocked -> dict"| LLM
    BT -->|"Allowed -> None"| BQ["BigQuery Read-Only Query<br/>maximum_bytes_billed cap"]
    BQ --> AT["after_tool_callback (l04_2)<br/>Cloud DLP deidentify_content<br/>(Repo DLP-Before-Model-Armor Rule)"]

    subgraph DLP_PLANE["Sensitive Data Protection"]
        TMPL["adk-thelook-pii-deid<br/>replace_with_info_type_config"]
    end

    AT -.->|"Mask PII -> [EMAIL_ADDRESS]"| TMPL
    AT -->|"Sanitized dict"| LLM
    LLM -->|"Final Content"| AA
    AA -->|"log_struct()"| CLOG["Google Cloud Logging<br/>adk_thelook_lifecycle"]
```

## 3. Runtime Sequence (Knowledge Catalog Block vs. Allowed Query + Cloud DLP)

```mermaid
sequenceDiagram
    participant User as Analyst
    participant Agent as LlmAgent + Callbacks
    participant KC as Knowledge Catalog API
    participant BQ as BigQuery
    participant DLP as Cloud DLP (adk-thelook-pii-deid)
    participant Log as Cloud Logging

    User->>Agent: Preview adk_workshop.thelook_users_copy
    Agent->>KC: before_tool: get_entry(thelook_users_copy, view=ALL)
    KC-->>Agent: aspect classification=RESTRICTED_PII, pii_columns=email,first_name,last_name
    Note over Agent: Short-circuit before BigQuery! Zero bytes scanned.
    Agent-->>User: Blocked by Knowledge Catalog sensitivity policy

    User->>Agent: Query adk_workshop.thelook_orders_copy
    Agent->>KC: before_tool: get_entry(thelook_orders_copy, view=ALL)
    KC-->>Agent: aspect classification=INTERNAL, pii_columns=''
    Agent->>BQ: SELECT ... FROM adk_workshop.thelook_orders_copy
    BQ-->>Agent: rows + ops-lead@thelook-example.com
    Agent->>DLP: after_tool: deidentify_content(template=adk-thelook-pii-deid)
    DLP-->>Agent: rows + [EMAIL_ADDRESS] (Repo DLP-First Rule)
    Agent->>Log: after_agent: log_struct(event='agent_end', duration_sec=...)
    Agent-->>User: Synthesized KPI answer with zero raw PII
```

## 4. Control-Plane, Data-Plane, and IAM Mapping

| Layer | Component | Resource Provisioned in `infra/main.tf` | Least-Privilege IAM Role |
| :--- | :--- | :--- | :--- |
| **Control Plane** | Knowledge Catalog (`dataplex.googleapis.com`) | `google_dataplex_aspect_type.data_sensitivity` (`adk-data-sensitivity`, `location = "global"`) | `roles/dataplex.metadataReader` (runtime read); `roles/dataplex.catalogEditor` (bootstrap attachment) |
| **Data Governance** | Sensitive Data Protection (`dlp.googleapis.com`) | `google_data_loss_prevention_deidentify_template.thelook_pii` (`adk-thelook-pii-deid`) | `roles/dlp.user` |
| **Data Plane** | BigQuery (`bigquery.googleapis.com`) | `adk_workshop.thelook_orders_copy` and `adk_workshop.thelook_users_copy` (500 rows each, 7-day expiry) | `roles/bigquery.jobUser` + `roles/bigquery.dataEditor` (bootstrap copy) |
| **Audit Plane** | Cloud Logging (`logging.googleapis.com`) | Structured log stream `adk_thelook_lifecycle` (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) | `roles/logging.logWriter` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Why copy two TheLook tables** | Copy 500-row slices into `<project>.adk_workshop` with 7-day table expiration (`infra/bootstrap.py`) | Trying to attach aspects to `bigquery-public-data.thelook_ecommerce` | Public datasets are externally owned read-only assets; project-owned aspects require project-owned table entries. |
| **Global aspect type location** | `location = "global"` on `adk-data-sensitivity` | Regional aspect type in `us-central1` attached to multi-region `US` BQ tables | Multi-region `US` BigQuery catalog entries live under `locations/us`; global aspect types attach across all locations without mismatch errors. |
| **Local cache vs. Vertex cache** | Use `before_model_callback` local cache only for deterministic SLA/FAQ answers (`0` tokens) | Calling a Python dict cache "Vertex context caching" | Vertex AI explicit context caching (`ContextCacheConfig`, covered in `google-adk-advanced`) caches server-side KV prefixes for `90%` input discounts on long shared context. |
| **`skip_summarization` testing** | Verify `event.actions.skip_summarization is True` and follow with a state-read turn if text is asserted | Asserting `extract_final_text()` on a skipped turn | Setting `skip_summarization = True` halts immediately after `FunctionResponse` (1 LLM turn), leaving text empty on that turn. |

## 6. Verification and Break-It Contract

1. **`l04_1`:** Verifies structured audit logs, `last_run_duration_sec`, and `lifecycle_log_count == 1`; Stage 5 enables `maintenance_mode=True` and proves `0` LLM calls execute.
2. **`l04_2`:** Verifies `DELETE FROM finance_private.payroll` is blocked in `before_tool_callback` (`tools_blocked=["query_thelook_orders"]`) and `ops-lead@thelook-example.com` becomes `[EMAIL_ADDRESS]` (`dlp_masked=True`, zero raw email in final output).
3. **`l04_3`:** Verifies Turn 1 (`"thelook sla"`) hits local cache (`local_cache_hits == 1`, 0 LLM calls), Turn 2 misses and records `last_token_metrics` (`cached_content_token_count == 0` offline), and Stage 5 blocks a 2,500-char prompt.
4. **`l04_4`:** Verifies `skip_summarization=True` stops after 1 LLM turn while committing `state_delta`, and Stage 5 confirms `escalate=True` on `escalate_kpi_anomaly`.
5. **`l04_5`:** Verifies `thelook_users_copy` is blocked before BigQuery (`catalog_blocked=True`) while `thelook_orders_copy` executes cleanly.

## 7. Guardrail Latency Profile, Fail-Closed Policy, and Stage 3 Evolution

Ordering cheap metadata and lexical checks before billable BigQuery and Cloud DLP calls keeps blocked requests under `15 ms` while guaranteeing zero raw PII reaches model prompts or logs.

| Guardrail Layer | Execution Stage | Typical Latency | Fail-Closed Behavior |
| :--- | :--- | :---: | :--- |
| **Maintenance short-circuit** (`l04_1`) | `before_agent_callback` | `< 1 ms` | Immediately returns maintenance `Content` (`0` LLM calls, `0` tool calls) |
| **Prompt cap & local cache** (`l04_3`) | `before_model_callback` | `< 2 ms` | Blocks `> 2,000`-char prompts or returns cached SLA `LlmResponse` (`0` tokens billed) |
| **Read-only SQL allowlist** (`l04_2`) | `before_tool_callback` | `~3 ms` | Blocks DDL/DML verbs and non-allowlisted datasets before BigQuery executes |
| **Knowledge Catalog aspect check** (`l04_5`) | `before_tool_callback` | `~12 ms` | Blocks `RESTRICTED_PII` / `CONFIDENTIAL_PII` tables (`thelook_users_copy`) before any BigQuery scan |
| **Cloud DLP redaction** (`l04_2`) | `after_tool_callback` | `~75 ms` | Replaces detected PII infoTypes (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`) with `[INFO_TYPE]` tags before LLM synthesis (repository DLP-before-Model-Armor rule) |
| **Structured Cloud Logging** (`l04_1`) | `before/after_agent_callback` | `~20 ms` | Logs masked audit metadata (`event`, `agent`, `invocation_id`, `duration_sec`) with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |

### Progression from Stage 2 Callbacks to Stage 3 Governance

- **Stage 2 (`google-adk-intermediate`):** Attaches per-agent `before/after` callbacks on `LlmAgent` for Cloud Logging, Knowledge Catalog metadata checks, SQL allowlists, and Cloud DLP PII redaction.
- **Stage 3 (`google-adk-advanced`):** Promotes reusable guardrails into `BasePlugin` subclasses on `App(plugins=[...])`, layers Regional Model Armor (`ModelArmorPlugin`) **after** Cloud DLP de-identification per this repository's ordering rule, and adds BigQuery Agent Analytics (`agent_events`) plus the Governance Studio (`127.0.0.1:8086`).

### Knowledge Catalog Entry Path and Module 04 Verification Commands

Live Knowledge Catalog lookups in `l04_5` resolve BigQuery tables in multi-region `US` using the canonical entry name format:

```text
projects/<project_id>/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/<project_id>/datasets/adk_workshop/tables/<table_name>
```

Because `adk-data-sensitivity` is provisioned at `location = "global"` in `infra/main.tf`, `CatalogServiceClient().get_entry(..., view=EntryView.ALL)` reads the aspect cleanly for both `thelook_orders_copy` (`classification = "INTERNAL"`) and `thelook_users_copy` (`classification = "RESTRICTED_PII"`, `pii_columns = "email,first_name,last_name"`).

```bash
# Verify all five Module 04 guardrail and callback lessons offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py --offline
```

## Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [ADK Observability and Logging](https://adk.dev/observability/logging/)
- [De-Identifying Sensitive Data with Cloud DLP](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Knowledge Catalog: Add Metadata Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart)
- [Knowledge Catalog: Enrich Entries with Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
