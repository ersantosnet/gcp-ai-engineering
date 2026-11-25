# Module 04: Callbacks and Guardrails (`m04_callbacks_and_guardrails`)

> **Stage 2 — TheLook E-Commerce Analyst** | **Lessons:** `l04_1`–`l04_5` | **Estimated time:** 2.5 h | **Google Cloud services:** Vertex AI, BigQuery, Cloud Logging, Cloud DLP, Knowledge Catalog

Module 04 layers deterministic, policy-enforced interceptors around the TheLook e-commerce analyst agent using ADK `2.15.0`'s lifecycle callbacks (`before_agent`, `after_agent`, `before_model`, `after_model`, `before_tool`, `after_tool`) and `EventActions`. Every guardrail executes outside the LLM's probabilistic reasoning loop so SQL mutation attempts, unmasked PII, oversized prompts, and restricted BigQuery tables are stopped or transformed deterministically before they reach the model or downstream users.

> [!IMPORTANT]
> **Repository Rule (DLP-Before-Model-Armor Ordering):** Throughout this repository, **Cloud DLP de-identification runs BEFORE Regional Model Armor** prompt/response screening and before LLM synthesis or structured logging. Raw emails, SSNs, phone numbers, and card numbers are replaced with `[INFO_TYPE]` tokens first. This ordering is a **repository engineering standard**—not a vendor requirement of the Model Armor API.

## Interceptor Pipeline Topology

```mermaid
flowchart LR
    U["User Prompt"] --> BA["before_agent_callback<br/>Cloud Logging + Maintenance Gate"]
    BA --> BM["before_model_callback<br/>Local Cache + Prompt Cap"]
    BM -->|"Cache Miss"| LLM["Gemini 3.8 Flash"]
    BM -->|"Cache Hit / Cap Block"| AA
    LLM --> AM["after_model_callback<br/>Token Usage Telemetry"]
    AM -->|"Tool Call"| BT["before_tool_callback<br/>Knowledge Catalog + SQL Allowlist"]
    BT -->|"Allowed"| TOOL["BigQuery Tool<br/>max_bytes_billed"]
    BT -->|"Blocked"| AA
    TOOL --> AT["after_tool_callback<br/>Cloud DLP PII Masking (Repo Rule)"]
    AT --> EV["EventActions<br/>skip_summarization / state_delta"]
    EV --> AA["after_agent_callback<br/>Duration + Audit Log"]
```

## Lesson Map

| Lesson | Folder | Core ADK 2.15 Concept | Google Cloud Services | Live Smoke |
| :-: | :--- | :--- | :--- | :-: |
| `l04_1` | [`l04_1_agent_lifecycle_callbacks/`](l04_1_agent_lifecycle_callbacks/README.md) | `before_agent_callback` / `after_agent_callback` short-circuiting and structured audit trails | Vertex AI, Cloud Logging | Yes |
| `l04_2` | [`l04_2_tool_guardrails/`](l04_2_tool_guardrails/README.md) | `before_tool_callback` read-only SQL allowlist + `after_tool_callback` Cloud DLP redaction | Vertex AI, BigQuery, Cloud DLP | Yes |
| `l04_3` | [`l04_3_model_callbacks_and_response_cache/`](l04_3_model_callbacks_and_response_cache/README.md) | `before_model_callback` local response cache + prompt cap + `after_model_callback` usage metrics | Vertex AI | Optional |
| `l04_4` | [`l04_4_event_actions_and_state_deltas/`](l04_4_event_actions_and_state_deltas/README.md) | `tool_context.actions.skip_summarization`, `escalate`, and atomic `event.actions.state_delta` | Vertex AI | Offline |
| `l04_5` | [`l04_5_metadata_first_guardrails_with_knowledge_catalog/`](l04_5_metadata_first_guardrails_with_knowledge_catalog/README.md) | Metadata-first `before_tool_callback` enforcing Knowledge Catalog sensitivity aspects on copied TheLook tables | Vertex AI, BigQuery, Knowledge Catalog | Yes |

## Callback Return Semantics Reference

Every ADK `2.15.0` callback uses an explicit `None`-means-proceed, non-`None`-means-override contract:

| Callback Hook | Signature | Return `None` | Return Non-`None` Value |
| :--- | :--- | :--- | :--- |
| `before_agent_callback` | `(callback_context) -> types.Content \| None` | Run agent normally | Short-circuit entire agent turn with returned `Content` |
| `after_agent_callback` | `(callback_context) -> types.Content \| None` | Keep agent output | Append or override final agent output |
| `before_model_callback` | `(callback_context, llm_request) -> LlmResponse \| None` | Send request to Gemini | Short-circuit LLM call (local cache hit or prompt block) |
| `after_model_callback` | `(callback_context, llm_response) -> LlmResponse \| None` | Keep model response | Replace model response before tool dispatch or user output |
| `before_tool_callback` | `(tool, args, tool_context) -> dict \| None` | Execute underlying tool | Skip tool execution and return the `dict` as the tool response |
| `after_tool_callback` | `(tool, args, tool_context, tool_response) -> dict \| None` | Keep raw tool dict | Replace tool dict with redacted or transformed payload |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [`../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md`](../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md)
- **Architecture ADR:** [`../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md`](../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md)
- **Quick Reference Cheatsheet:** [`../cheatsheets/03_callbacks_return_semantics_and_guardrails.md`](../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)
- **Instructor Slide Deck:** [`../slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md`](../slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md)
- **Infrastructure & Seeding:** [`../infra/README.md`](../infra/README.md) and [`../infra/seed_thelook.py`](../infra/seed_thelook.py)

## Quickstart Commands

```bash
# Run any Module 04 lesson offline (zero cloud calls, deterministic expectations)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py --offline

# Preview the copied TheLook tables and Knowledge Catalog aspects required for live l04_5
python3 workshops/google-adk-intermediate/infra/seed_thelook.py --dry-run

# Launch interactive ADK web UI on loopback only
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Module Completion Checklist

- [ ] Structured `agent_start` and `agent_end` logs emit with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and zero unmasked project IDs (`l04_1`).
- [ ] Mutating SQL verbs and non-allowlisted datasets are blocked before BigQuery executes, and synthetic contact emails are replaced with `[EMAIL_ADDRESS]` via Cloud DLP (`l04_2`).
- [ ] Local `before_model_callback` response caching short-circuits known FAQ prompts with `0` tokens while distinguishing itself from Vertex AI server-side context caching (`l04_3`).
- [ ] `skip_summarization=True` returns structured tool output in one LLM turn and commits `event.actions.state_delta` cleanly (`l04_4`).
- [ ] Knowledge Catalog sensitivity aspects block `adk_workshop.thelook_users_copy` (`RESTRICTED_PII` / `CONFIDENTIAL_PII`) and allow `adk_workshop.thelook_orders_copy` (`INTERNAL`) before BigQuery runs (`l04_5`).

## Common Guardrail Pitfalls and Fixes

| Pitfall | Production Failure Mode | Verified ADK 2.15 Fix |
| :--- | :--- | :--- |
| Relying on prompt instructions for SQL safety | Prompt injection or exploratory queries still issue mutating verbs or read private schemas | Block mutating SQL and check dataset allowlists deterministically in `before_tool_callback` (`l04_2`) |
| Calling Model Armor before masking raw PII | Raw customer emails or SSNs enter safety classifier telemetry logs | Apply the repository rule: run Cloud DLP in `after_tool_callback` before Model Armor screening (`l04_2`) |
| Confusing local cache with Vertex Context Caching | Local exact-match cache returns static answers (`0` tokens); Vertex Context Caching discounts shared prefix tokens server-side | Use `before_model_callback` only for exact static answers (`l04_3`) and `ContextCacheConfig` for shared prefixes |
| Calling `extract_final_text()` on a `skip_summarization=True` turn | Turn ends on a `function_response` event without a `text` part | Read structured data from `collect_tool_responses(events)` or follow with a confirmation turn (`l04_4`) |
| Attaching custom Knowledge Catalog aspects to public tables | `bigquery-public-data.thelook_ecommerce` is externally owned and read-only | Copy two 500-row 7-day-expiring tables into `adk_workshop` via `infra/seed_thelook.py` (`l04_5`) |

## Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/)
- [ADK Safety and Guardrails](https://adk.dev/safety/)
- [ADK Logging and Observability](https://adk.dev/observability/logging/)
- [Cloud Sensitive Data Protection — De-Identify Data](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Google Cloud Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
