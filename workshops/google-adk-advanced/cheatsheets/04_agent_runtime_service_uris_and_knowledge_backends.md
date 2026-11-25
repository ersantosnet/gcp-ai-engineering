# Cheatsheet 04 — Agent Runtime Service URIs and Knowledge Backends

- **Module Alignment:** `m04_state_memory_and_knowledge` (`l04_1`–`l04_5`)
- **Companions:** [Lecture 04](../lectures/04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md) | [ADR 04](../architectures/04_runtime_sessions_memory_bank_rag_and_spanner_topology.md) | [Cheatsheets Index](./README.md)

## 1. Verified ADK `2.15.0` `ServiceRegistry` URI Schemes

`adk web`, `adk api_server`, and `get_fast_api_app(...)` resolve session, artifact, and memory backends dynamically via `get_service_registry()`:

| Service Category | Registered URI Schemes (`2.15.0`) | Example URI | Production Role |
| :--- | :--- | :--- | :--- |
| **Sessions** | `agentengine://`, `memory://`, `sqlite://`, `postgresql://`, `mysql://` | `agentengine://projects/PROJECT_ID/locations/us-central1/reasoningEngines/ENGINE_ID` | Durable multi-turn conversation logs and `ResumabilityConfig` checkpoints |
| **Artifacts** | `gs://`, `file://`, `memory://` | `gs://your-project-adk-advanced` | Versioned binary files, plots, and `> 500 KB` analytics offloads |
| **Memory** | `agentengine://`, `rag://`, `sqlite://`, `memory://` | `agentengine://projects/PROJECT_ID/locations/us-central1/reasoningEngines/ENGINE_ID` | Cross-session semantic memory and typed analyst profiles |

Custom services can also be registered programmatically via `services.py` (`get_service_registry().register_session_service("custom", factory)`) or declaratively in `services.yaml`.

## 2. `VertexAiSessionService` & `VertexAiMemoryBankService` (`l04_1`–`l04_2`)

| ADK `2.15.0` Symbol | Exact Import Path | Key Constructor & Usage Rule |
| :--- | :--- | :--- |
| `VertexAiSessionService` | `google.adk.sessions` | `VertexAiSessionService(project=..., location="us-central1", agent_engine_id=...)`; always re-fetch via `await get_session(...)` after writes |
| `VertexAiMemoryBankService` | `google.adk.memory` | `VertexAiMemoryBankService(project=..., location="us-central1", agent_engine_id=...)`; triggers async `GenerateMemories` extraction |
| `PreloadMemoryTool` / `preload_memory` | `google.adk.tools.preload_memory_tool` | Automatically injects relevant cross-session memories into model context before each turn |
| `LoadMemoryTool` / `load_memory` | `google.adk.tools.load_memory_tool` | On-demand model-invoked tool; avoids preloading noise on unrelated queries |
| `VertexAiLoadProfilesTool` | `google.adk.tools.vertex_ai_load_profiles_tool` | **Exact `2.15.0` path** (NOT `google.adk.memory.vertex_ai_memory_bank_service`); loads structured user profiles (`memory_service=...`) |

```python
from google.adk.agents import LlmAgent
from google.adk.memory import VertexAiMemoryBankService
from google.adk.sessions import VertexAiSessionService
from google.adk.tools.load_memory_tool import load_memory
from google.adk.tools.preload_memory_tool import preload_memory
from google.adk.tools.vertex_ai_load_profiles_tool import VertexAiLoadProfilesTool

session_service = VertexAiSessionService(
    project=project_id,
    location="us-central1",
    agent_engine_id=engine_id,
)
memory_service = VertexAiMemoryBankService(
    project=project_id,
    location="us-central1",
    agent_engine_id=engine_id,
)

# Ambient preloading via InstructionProvider OR explicit profile tool:
analyst_agent = LlmAgent(
    name="thelook_memory_analyst",
    model="gemini-3.8-flash",
    tools=[preload_memory, load_memory, VertexAiLoadProfilesTool(memory_service=memory_service)],
)
```

## 3. Enterprise Knowledge Backends Matrix (`l04_3`–`l04_5`)

| Toolset / Retrieval Class | Exact ADK `2.15.0` Import | Key Configuration Settings | Required IAM / Guardrails |
| :--- | :--- | :--- | :--- |
| **`VertexAiRagRetrieval`** (`l04_3`) | `google.adk.tools.retrieval` | `name`, `description`, `rag_corpora`, `rag_resources`, `similarity_top_k=5`, `vector_distance_threshold=0.5` | `roles/aiplatform.user`; stage source docs in UBLA+PAP GCS bucket (`rag_policies/`) |
| **`DataAgentToolset`** (`l04_4`) | `google.adk.tools.data_agent` + `DataAgentToolConfig` (`google.adk.tools.data_agent.config`) | Always exposes `list_accessible_data_agents`, `get_data_agent_info`, `ask_data_agent`; set `enable_data_agent_modification=False`, `max_query_result_rows=50` | `roles/cloudaicompanion.user` + BigQuery read roles; read-only enforced |
| **`SpannerToolset`** *(Optional `l04_5`, D10)* | `google.adk.tools.spanner` + `SpannerToolSettings`, `SpannerVectorStoreSettings` (`google.adk.tools.spanner.settings`) | **NOT `SpannerToolConfig`!** Set `capabilities=[Capabilities.DATA_READ]`, `query_result_mode=QueryResultMode.DICT_LIST`, `vector_store_similarity_search` with `gemini-embedding-2` (`global`) | Keep `enable_spanner=false` in Terraform and **off `tests/live_smoke.txt`**; `FREE_INSTANCE` trial default when enabled |

## 4. `DataAgentToolset` & Optional `SpannerToolset` Recipes

```python
from google.adk.tools.data_agent import DataAgentToolset
from google.adk.tools.data_agent.config import DataAgentToolConfig
from google.adk.tools.retrieval import VertexAiRagRetrieval
from google.adk.tools.spanner import SpannerToolset
from google.adk.tools.spanner.settings import (
    Capabilities,
    QueryResultMode,
    SpannerToolSettings,
    SpannerVectorStoreSettings,
)

# 1. Vertex AI RAG Engine grounding over TheLook policy docs
policy_rag = VertexAiRagRetrieval(
    name="thelook_policy_retrieval",
    description="Retrieve authoritative TheLook refund, SLA, and compliance policies.",
    rag_corpora=[f"projects/{project_id}/locations/us-central1/ragCorpora/{corpus_id}"],
    similarity_top_k=5,
    vector_distance_threshold=0.5,
)

# 2. Read-only Conversational Analytics Data Agent over BigQuery
data_agent_tools = DataAgentToolset(
    data_agent_tool_config=DataAgentToolConfig(
        enable_data_agent_modification=False,
        max_query_result_rows=50,
        location="us-central1",
    )
)

# 3. Optional D10 Spanner read-only + gemini-embedding-2 vector search
spanner_tools = SpannerToolset(
    spanner_tool_settings=SpannerToolSettings(
        capabilities=[Capabilities.DATA_READ],
        query_result_mode=QueryResultMode.DICT_LIST,
        vector_store_settings=SpannerVectorStoreSettings(
            project_id=project_id,
            instance_id="adk-thelook-ops",
            database_id="thelook_orders",
            table_name="product_embeddings",
            content_column="description",
            embedding_column="embedding",
            vector_length=768,
            vertex_ai_embedding_model_name="gemini-embedding-2",
        ),
    )
)
```

## 5. Storage Economics & Hygiene Guardrails

| Operational Parameter | Verified Rate (`pricing.json`, `2026-11-24`) | Actionable Rule |
| :--- | :--- | :--- |
| **Sessions & Memory Bank storage** | `\$0.30 / GiB-month` | Persists after Reasoning Engine deletion; run `infra/teardown.py` to purge explicitly |
| **Session reads / writes** | `3,000,000` reads or `1,000,000` writes per `\$0.085` vCPU-hr | Batch or preload profiles once per session rather than polling every tool call |
| **`gemini-embedding-2`** | `\$0.15 / 1M` input tokens (`global` endpoint) | Embed offline or on ingestion; avoid re-embedding static catalogs per user query |
| **Managed BigQuery MCP (`L3`)** | BigQuery on-demand billing (`>= 10 MB` floor) | Pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
