# Module 04: State, Memory, and Enterprise Knowledge Backends

> **Estimated time:** 2.5–3.0 hours | **Level:** Advanced (L300) | **Lessons:** 5 (4 core + 1 optional Spanner lab) | **Scenario:** TheLook Analyst Stage 3

## Overview

In production deployments on Google Cloud, in-memory sessions vanish on container restart and raw conversation histories cannot hold enterprise policy corpora, semantic metrics, or real-time operational orders. Module 04 connects the **TheLook Analyst** to five managed Google Cloud state, memory, and knowledge services using ADK `2.15.0`:

1. **Agent Runtime Sessions (`VertexAiSessionService`)** for durable multi-turn session state across process restarts using `agentengine://` service URIs.
2. **Vertex AI Memory Bank (`VertexAiMemoryBankService`)** with both `preload_memory` (automatic pre-turn recall) and `load_memory` (on-demand search) for cross-session institutional memory.
3. **Vertex AI RAG Engine (`VertexAiRagRetrieval`)** grounding answers in the synthetic TheLook policy corpus (`data/thelook_policies/`).
4. **Conversational Analytics Data Agents (`DataAgentToolset`)** exposing strictly read-only natural-language analytics over TheLook tables (`enable_data_agent_modification=False`).
5. **Cloud Spanner Operational Data & Vector Search (`SpannerToolset`, optional)** combining operational order SQL reads with `gemini-embedding-2` cosine similarity search over product embeddings.

## Module Architecture

```mermaid
flowchart TB
    User["TheLook Analyst Turn"] --> Agent["ADK 2.15 LlmAgent"]
    Agent --> Sess["l04_1: VertexAiSessionService<br/>agentengine:// Durable Sessions"]
    Agent --> Mem["l04_2: VertexAiMemoryBankService<br/>preload_memory + load_memory"]
    Agent --> Rag["l04_3: VertexAiRagRetrieval<br/>data/thelook_policies/ Corpus"]
    Agent --> CA["l04_4: DataAgentToolset<br/>Read-Only Conversational Analytics"]
    Agent -.->|"Optional (D10)"| Span["l04_5: SpannerToolset<br/>SQL + gemini-embedding-2 Vector Search"]
```

## Lesson Progression

| # | Lesson | Core ADK 2.15 APIs | Google Cloud Services | Mode & Live Smoke | Time |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 4.1 | [`l04_1_agent_runtime_sessions`](l04_1_agent_runtime_sessions/README.md) | `VertexAiSessionService`, `agentengine://`, `ToolContext.state`, `get_session()` | Agent Runtime Sessions | GA · **In `live_smoke.txt`** | 30 min |
| 4.2 | [`l04_2_memory_bank`](l04_2_memory_bank/README.md) | `VertexAiMemoryBankService`, `preload_memory`, `load_memory`, `add_session_to_memory()` | Vertex AI Memory Bank | GA · **In `live_smoke.txt`** | 30 min |
| 4.3 | [`l04_3_rag_engine_grounding`](l04_3_rag_engine_grounding/README.md) | `VertexAiRagRetrieval`, `rag_resources`, `similarity_top_k`, `vector_distance_threshold` | Vertex AI RAG Engine, GCS | GA · Optional live corpus | 30 min |
| 4.4 | [`l04_4_conversational_analytics_data_agents`](l04_4_conversational_analytics_data_agents/README.md) | `DataAgentToolset`, `DataAgentToolConfig(enable_data_agent_modification=False)` | Conversational Analytics, BigQuery | GA · Optional live agent | 30 min |
| 4.5 | [`l04_5_spanner_operational_data_and_vector_search`](l04_5_spanner_operational_data_and_vector_search/README.md) | `SpannerToolset`, `SpannerToolSettings`, `SpannerVectorStoreSettings`, `Capabilities.DATA_READ` | Cloud Spanner (free trial opt-in), `gemini-embedding-2` | GA · **Optional (OFF `live_smoke.txt`)** | 35 min |

## Companion Reference Hub Artifacts

- **Deep-Dive Lecture:** [Lecture 04 — Agent Runtime Sessions, Memory Bank, RAG Engine, Data Agents & Spanner](../lectures/04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md)
- **Architecture Decision Record:** [Architecture 04 — Runtime Sessions, Memory Bank, RAG & Spanner Topology](../architectures/04_runtime_sessions_memory_bank_rag_and_spanner_topology.md)
- **Quick-Reference Cheatsheet:** [Cheatsheet 04 — Agent Runtime Service URIs & Knowledge Backends](../cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md)
- **Slide Deck:** [Deck 02 — Context, Plugins, Sandboxes & Knowledge Backends](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)
- **Synthetic Policy Corpus:** [`data/thelook_policies/`](../data/thelook_policies/thelook_return_policy.md)

## Cost Guardrails & Storage Hygiene

- **Regional vs. Global Endpoint Split:** Gemini 3.x / 4 models and `gemini-embedding-2` run on the `global` endpoint while Agent Runtime Sessions, Memory Bank, RAG Engine, and Spanner run in your concrete region (`GOOGLE_CLOUD_REGION=us-central1`).
- **Hidden Storage Billing:** Idle Agent Runtime compute is not billed, but persisted Sessions and Memory Bank records incur **\$0.30/GiB-month** until purged. Stage 6 of `demo.py` and `infra/teardown.py` purge both session/memory records and ephemeral Reasoning Engines recorded under each lesson's `owner_tag`.
- **Optional Spanner Guardrail:** `l04_5` stays disabled by default (`enable_spanner = false` in `infra/variables.tf`) and is explicitly excluded from `tests/live_smoke.txt`.

## Running Module 04 Locally

```bash
# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/demo.py --offline
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_2_memory_bank/demo.py --offline
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/demo.py --offline
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/demo.py --offline
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/demo.py --offline

# Interactive browser exploration (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Choosing the Right State, Memory, or Knowledge Backend

| Requirement | Recommended Service & ADK Class | Latency / Freshness | Persistence Scope | Cost Driver |
| :--- | :--- | :--- | :--- | :--- |
| Multi-turn conversation continuity across container restarts | Agent Runtime Sessions (`VertexAiSessionService`, `agentengine://`) | Low (~50–150 ms) | Per-session + `user:` / `app:` state | `\$0.30/GiB-month` storage (purge on teardown) |
| Long-term facts, preferences, and user profiles across sessions | Vertex AI Memory Bank (`VertexAiMemoryBankService`, `preload_memory` / `load_memory`) | Pre-turn auto-inject or on-demand search | Per-`(app_name, user_id)` isolated memory store | `\$0.30/GiB-month` storage + extraction tokens |
| Grounding against curated policy PDFs and Markdown SOPs | Vertex AI RAG Engine (`VertexAiRagRetrieval`) | Sub-second vector + semantic retrieval | Shared regional `ragCorpora/*` corpus | Corpus indexing + retrieval calls |
| Natural-language analytical KPIs over governed BigQuery tables | Conversational Analytics (`DataAgentToolset`, `enable_data_agent_modification=False`) | Query-dependent | Read-only semantic data agent definitions | BigQuery bytes scanned + model tokens |
| Strongly consistent operational lookups + product vector similarity | Cloud Spanner (`SpannerToolset` + `SpannerVectorStoreSettings`) | Single-digit ms operational SQL + exact/ANN cosine search | Regional operational database (opt-in free trial) | Free-trial instance (`\$0`) or provisioned processing units |

## Common Pitfalls Caught in Module 04

- **Stale `Session` object trap (`l04_1`):** Reading `session.state` from the object returned by `create_session()` misses tool-written `state_delta` updates; always re-fetch via `await session_service.get_session(...)`.
- **Memory isolation & tool choice (`l04_2`):** `preload_memory` injects context before every LLM call (higher token cost, lower miss rate), whereas `load_memory` lets the model decide when to query Memory Bank. Memories are strictly isolated per `user_id`.
- **Overly strict distance thresholds (`l04_3`):** Setting `vector_distance_threshold` too close to `0.0` (e.g., `0.01`) drops valid policy passages; tune thresholds against representative queries.
- **Unintended Data Agent mutations (`l04_4`):** Always pin `DataAgentToolConfig(enable_data_agent_modification=False)` for analyst agents so `create_data_agent`, `update_data_agent`, and `delete_data_agent` are excluded from the tool surface.
- **Spanner cost safety (`l04_5`):** Keep `enable_spanner = false` in Terraform unless you explicitly opt into a `FREE_INSTANCE` trial, and never add `l04_5` to automated CI live smoke lists.

## Module Readiness Checklist

- [ ] Verified `l04_1` rehydrates `user:` session filters across fresh `Runner` instances via `get_session()`.
- [ ] Confirmed `l04_2` indexes Session 1 into Memory Bank, recalls facts in Session 2, and enforces user isolation in Break-It.
- [ ] Tested `l04_3` grounded retrieval over `data/thelook_policies/` and strict distance threshold filtering.
- [ ] Confirmed `l04_4` `DataAgentToolset` exposes strictly read-only tools when `enable_data_agent_modification=False`.
- [ ] Verified `l04_5` read-only Spanner settings and `gemini-embedding-2` cosine similarity search offline (and kept Spanner off `live_smoke.txt`).

## Go Deeper

- [Memory and State Primer](../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Retrieval-Augmented Generation Track](../../../learning/13-retrieval-augmented-generation/README.md)
- [Embeddings and Vector Search Track](../../../learning/08-embeddings/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
