# ADR 04 — Agent Runtime Sessions, Memory Bank, RAG Engine, Data Agents, and Spanner

- **Module Alignment:** `m04_state_memory_and_knowledge` (`l04_1_agent_runtime_sessions`, `l04_2_memory_bank`, `l04_3_rag_engine_grounding`, `l04_4_conversational_analytics_data_agents`, `l04_5_spanner_operational_data_and_vector_search`)
- **Companions:** [Lecture 04](../lectures/04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md) | [Cheatsheet 04](../cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md) | [Deck 02](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)

## 1. Architectural Context and Scope

Enterprise analytics agents require four distinct persistence and grounding planes that cannot be collapsed into a single database or prompt window: short-term conversational state, cross-session personalized memory, unstructured policy retrieval, and governed structured-data access. Module 04 wires the **TheLook Governed Data Agent** to five managed Google Cloud backends via ADK `2.15.0`'s unified `ServiceRegistry`:

1. **Managed short-term sessions (`l04_1`):** `VertexAiSessionService` (`agentengine://` URI) stores turn events and scoped state dictionaries in regional Vertex AI Agent Runtime (`GOOGLE_CLOUD_REGION=us-central1`) with automatic concurrency control.
2. **Long-term semantic memory & typed user profiles (`l04_2`):** `VertexAiMemoryBankService` extracts structured facts asynchronously via `GenerateMemories` and exposes them via `PreloadMemoryTool`, `LoadMemoryTool`, and `VertexAiLoadProfilesTool` (`google.adk.tools.vertex_ai_load_profiles_tool`) or ambient `InstructionProvider` preloading.
3. **Policy grounding (`l04_3`):** `VertexAiRagRetrieval` retrieves top-k chunks from synthetic TheLook policy Markdown documents uploaded to GCS and indexed into a Vertex AI RAG corpus (`similarity_top_k`, `vector_distance_threshold`).
4. **Governed natural-language analytics (`l04_4`):** `DataAgentToolset` (`google.adk.tools.data_agent`) connects to BigQuery Conversational Analytics with read-only `DataAgentToolConfig(enable_data_agent_modification=False, max_query_result_rows=50)`.
5. **Optional operational + vector search (`l04_5`, D10):** Read-only `SpannerToolset` configured with `SpannerToolSettings` and `SpannerVectorStoreSettings` (`google.adk.tools.spanner.settings`, `Capabilities.DATA_READ`) plus `gemini-embedding-2` (`global`) cosine similarity search. Explicitly kept opt-in (`enable_spanner = false`) and excluded from `tests/live_smoke.txt`.

## 2. Primary System Topology

```mermaid
flowchart TD
    AGENT["TheLook Governed Data Agent<br/>(ADK 2.15.0 on Agent Runtime, us-central1)"]

    subgraph StatePlane["1. Session & Memory Plane (agentengine://)"]
        SESS["VertexAiSessionService<br/>Short-Term Turn History & State"]
        MEM["VertexAiMemoryBankService<br/>PreloadMemoryTool · LoadMemoryTool<br/>VertexAiLoadProfilesTool"]
    end

    subgraph KnowledgePlane["2. Unstructured & Analytical Grounding"]
        RAG["VertexAiRagRetrieval (rag://)<br/>TheLook Return & SLA Policy Corpus<br/>(GCS -> Vertex AI RAG Engine)"]
        DATA["DataAgentToolset<br/>(Conversational Analytics -> BigQuery)<br/>enable_data_agent_modification=False<br/>max_query_result_rows=50"]
    end

    subgraph OptionalOps["3. Optional Operational & Vector Plane (l04_5, Off Live Smoke)"]
        SPAN["SpannerToolset (Capabilities.DATA_READ)<br/>SpannerToolSettings + SpannerVectorStoreSettings<br/>gemini-embedding-2 (global, $0.15/1M)"]
    end

    AGENT <--> SESS
    AGENT <--> MEM
    AGENT --> RAG
    AGENT --> DATA
    AGENT -.->|"Optional D10"| SPAN
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant User as Regional Analyst
    participant Agent as ADK Agent (Agent Runtime)
    participant Sess as VertexAiSessionService
    participant Mem as VertexAiMemoryBankService
    participant Rag as VertexAiRagRetrieval
    participant DA as DataAgentToolset (BigQuery)

    User->>Agent: Ask Q4 refund impact for EMEA VIP cohort
    Agent->>Sess: Rehydrate session events & state (agentengine://)
    Agent->>Mem: PreloadMemoryTool + VertexAiLoadProfilesTool (tenant-scoped)
    Mem-->>Agent: Analyst profile (currency=EUR, region=EMEA)
    Agent->>Rag: Retrieve TheLook return-window policy chunks (top_k=5)
    Rag-->>Agent: Grounded SLA & refund policy excerpts
    Agent->>DA: ask_data_agent (read-only, max_query_result_rows=50)
    DA-->>Agent: Verified BigQuery KPI slice (no DDL/DML permitted)
    Agent-->>User: Grounded answer (event.is_final_response())
    Agent->>Mem: Async GenerateMemories extracts durable analyst preference
    Agent->>Sess: Persist updated session events
```

## 4. Component, IAM, and Service Contract Table

| Component | Exact ADK `2.15.0` Import & URI Scheme | Key Parameters & IAM Roles |
| :--- | :--- | :--- |
| **Session Service** | `VertexAiSessionService(project, location, agent_engine_id)` (`google.adk.sessions`, `agentengine://`) | Regional (`us-central1`); billed at `3M` reads or `1M` writes per `\$0.085` vCPU-hr plus `\$0.30/GiB-month` storage until purged |
| **Memory Bank Service** | `VertexAiMemoryBankService(project, location, agent_engine_id)` (`google.adk.memory`, `agentengine://`) | Pairs with `PreloadMemoryTool` (`google.adk.tools.preload_memory_tool`), `LoadMemoryTool` (`google.adk.tools.load_memory_tool`), and `VertexAiLoadProfilesTool` (`google.adk.tools.vertex_ai_load_profiles_tool`) |
| **RAG Retrieval** | `VertexAiRagRetrieval` (`google.adk.tools.retrieval`, `rag://`) | Keyword args: `name`, `description`, `rag_corpora`, `rag_resources`, `similarity_top_k`, `vector_distance_threshold`; source docs staged in UBLA+PAP bucket `rag_policies/` |
| **Data Agent Toolset** | `DataAgentToolset` + `DataAgentToolConfig` (`google.adk.tools.data_agent`) | Always exposes `list_accessible_data_agents`, `get_data_agent_info`, `ask_data_agent`; enforce `enable_data_agent_modification=False` and `max_query_result_rows=50`; requires `roles/cloudaicompanion.user` + BQ read roles |
| **Optional Spanner (`l04_5`)** | `SpannerToolset` (`google.adk.tools.spanner`) + `SpannerToolSettings` & `SpannerVectorStoreSettings` (`google.adk.tools.spanner.settings`) | Enforce `Capabilities.DATA_READ`, `QueryResultMode.DICT_LIST`, `vector_store_similarity_search` over `gemini-embedding-2` (`global`); uses `FREE_INSTANCE` trial by default when `enable_spanner=true` |
| **Service Registry** | `get_service_registry()` (`services.py` / `services.yaml`) | Registered schemes: Sessions (`agentengine://`, `memory://`, `sqlite://`, `postgresql://`, `mysql://`), Artifacts (`gs://`, `file://`, `memory://`), Memory (`agentengine://`, `rag://`, `sqlite://`, `memory://`) |

## 5. Trade-Offs and Anti-Patterns

| Backend | Best Fit | Avoid Using For |
| :--- | :--- | :--- |
| **`VertexAiSessionService`** | Active multi-turn conversation logs and invocation checkpoints (`ResumabilityConfig`) | Cross-session long-term user profiles or semantic search over months of conversations |
| **`VertexAiMemoryBankService`** | Persistent user preferences, analyst personas, and cross-session semantic facts | Storing raw large SQL result sets or authoritative legal/SLA policy documents |
| **`VertexAiRagRetrieval`** | Unstructured policy manuals, SOPs, and versioned PDF/Markdown corpora | Real-time transactional order status or SQL aggregations |
| **`DataAgentToolset`** | Governed natural-language SQL over curated BigQuery datasets with verified business context | Sub-100 ms OLTP point lookups (use Spanner) or uncurated ad-hoc schema DDL |
| **`SpannerToolset` (Optional)** | Sub-100 ms operational order lookups combined with cosine vector search | Default workshop CI smoke runs (kept opt-in to protect free-trial quota) |

**Prohibited Anti-Patterns:**
- Importing `VertexAiLoadProfilesTool` from `google.adk.memory.vertex_ai_memory_bank_service` (wrong path in `2.15.0` — import from `google.adk.tools.vertex_ai_load_profiles_tool`).
- Importing nonexistent `SpannerToolConfig` (ADK `2.15.0` defines `SpannerToolSettings` and `SpannerVectorStoreSettings` in `google.adk.tools.spanner.settings`).
- Leaving `enable_data_agent_modification=True` on analyst-facing agents or omitting tenant scoping (`user_id`) in Memory Bank lookups.
- Leaving `VertexAiSessionService` and `VertexAiMemoryBankService` data unpurged after deleting a Reasoning Engine (incurs silent `\$0.30/GiB-month` storage drift).

## 6. Security, Org-Policy, and Cost Guardrails

- **Strict tenant isolation:** Scope every `VertexAiSessionService` and `VertexAiMemoryBankService` call by verified authenticated `user_id` (tested in `l04_2` Break-It to prevent cross-tenant memory leakage).
- **Read-only data boundaries:** Lock `DataAgentToolConfig(enable_data_agent_modification=False, max_query_result_rows=50)` and `SpannerToolSettings(capabilities=[Capabilities.DATA_READ])`; pass `GOOGLE_CLOUD_PROJECT` as `projectId` (`L3`) whenever invoking managed BigQuery MCP tools alongside Data Agents.
- **Hidden storage teardown (`\$0.30/GiB-month`):** `adk_lab.teardown` explicitly deletes session documents and Memory Bank entries before removing Reasoning Engines, preventing unpurged storage drift (`\$54/month` after 12 months on a 5,000-user fleet vs. `\$4.50/month` steady-state with rolling purge).
- **Spanner D10 safety gate:** `enable_spanner` defaults to `false` in `infra/variables.tf` and `l04_5` stays excluded from `tests/live_smoke.txt`.

### Canonical ADK `2.15.0` Knowledge Backend Wiring

```python
from google.adk.memory import VertexAiMemoryBankService
from google.adk.sessions import VertexAiSessionService
from google.adk.tools.data_agent import DataAgentToolset
from google.adk.tools.data_agent.config import DataAgentToolConfig
from google.adk.tools.preload_memory_tool import preload_memory
from google.adk.tools.retrieval import VertexAiRagRetrieval
from google.adk.tools.spanner import SpannerToolset
from google.adk.tools.spanner.settings import Capabilities, QueryResultMode, SpannerToolSettings
from google.adk.tools.vertex_ai_load_profiles_tool import VertexAiLoadProfilesTool

session_service = VertexAiSessionService(project=project_id, location="us-central1", agent_engine_id=engine_id)
memory_service = VertexAiMemoryBankService(project=project_id, location="us-central1", agent_engine_id=engine_id)
profiles_tool = VertexAiLoadProfilesTool(memory_service=memory_service)

data_agent_tools = DataAgentToolset(
    data_agent_tool_config=DataAgentToolConfig(
        enable_data_agent_modification=False,
        max_query_result_rows=50,
    )
)

# Optional D10 Spanner read-only settings (keep enable_spanner=false for live smoke)
spanner_tools = SpannerToolset(
    spanner_tool_settings=SpannerToolSettings(
        capabilities=[Capabilities.DATA_READ],
        query_result_mode=QueryResultMode.DICT_LIST,
    )
)
```

### Failure Modes and Diagnostics

| Symptom | Root Cause | Remediation |
| :--- | :--- | :--- |
| `ImportError` on `VertexAiLoadProfilesTool` | Imported from `google.adk.memory` | Import from `google.adk.tools.vertex_ai_load_profiles_tool` |
| `ImportError` on `SpannerToolConfig` | Wrong symbol name in `2.15.0` | Use `SpannerToolSettings` / `SpannerVectorStoreSettings` from `google.adk.tools.spanner.settings` |
| Monthly Vertex storage bill rises after teardown | Engine deleted without purging sessions/memories | Run `infra/teardown.py` which purges Sessions & Memory Bank (`\$0.30/GiB-month`) first |

## 7. Official Documentation References

- [Agent Runtime Sessions with ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk)
- [ADK Memory Guide](https://adk.dev/sessions/memory/)
- [Vertex AI Memory Bank ADK Quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/adk-quickstart)
- [Vertex AI Memory Bank User Profiles](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles)
- [Vertex AI RAG Engine Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview)
- [ADK Data Agent Toolset Integration](https://adk.dev/integrations/data-agent/)
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [ADK Spanner Integration](https://adk.dev/integrations/spanner/)
- [Vertex AI Gemini Embedding 2 Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/embedding-2)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
