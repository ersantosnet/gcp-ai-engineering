# Lecture 04 — Agent Runtime Sessions, Memory Bank, RAG Engine, Data Agents, and Spanner

- **Module Alignment:** `m04_state_memory_and_knowledge`
- **Lessons Covered:** `l04_1_agent_runtime_sessions`, `l04_2_memory_bank`, `l04_3_rag_engine_grounding`, `l04_4_conversational_analytics_data_agents`, `l04_5_spanner_operational_data_and_vector_search` *(Optional, D10)*
- **Google Cloud Services:** Vertex AI Agent Runtime Sessions & Memory Bank (`GOOGLE_CLOUD_REGION=us-central1`), Vertex AI RAG Engine, Cloud Storage, BigQuery Conversational Analytics (Data Agents), Optional Cloud Spanner (`FREE_INSTANCE` default) + `gemini-embedding-2` (`GOOGLE_CLOUD_LOCATION=global`)
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 04](../architectures/04_runtime_sessions_memory_bank_rag_and_spanner_topology.md) | [Cheatsheet 04](../cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md) | [Deck 02](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)

## 1. Engineering Problem & Production Stakes

A stateless agent that forgets an analyst's region every Monday morning, hallucinates refund windows from outdated training memory, or runs uncurated `SELECT *` queries against raw production schemas cannot survive enterprise scrutiny. As **TheLook Governed Data Agent** scales across hundreds of regional merchandisers and finance analysts, four concrete persistence and grounding failure modes emerge:

1. **Conflating Ephemeral Session Logs with Long-Term User Memory:** Local SQLite files (`sessions.db`) break under horizontally scaled Cloud Run or Agent Runtime replicas, while stuffing months of raw conversation transcripts into a single session quickly hits context limits and mixes transient SQL errors with durable analyst preferences (`"Always show EMEA revenue in EUR and exclude canceled returns"`). Worse, missing tenant isolation (`user_id` scoping) risks leaking Analyst A's private forecast assumptions into Analyst B's session.
2. **Unpurged Cloud Storage Drift After Ephemeral Workshops & Environments:** Vertex AI Agent Runtime does not bill idle compute between turns, giving teams a false sense of zero idle spend. However, **Sessions and Memory Bank storage incur `\$0.30/GiB-month` indefinitely until explicitly purged**. Deleting a Reasoning Engine without purging its backing sessions and memories leaves silent recurring storage bills that compound linearly month after month.
3. **Ungrounded Policies, Hallucinated SQL Joins, and Over-Privileged Data Tools:** Retail KPIs depend on two completely different knowledge sources: unstructured policy manuals (return windows, VIP tier SLAs) and governed analytical tables (`bigquery-public-data.thelook_ecommerce`). Relying on raw LLM prompt recall invents non-existent return policies; granting write-capable Conversational Analytics or Spanner permissions exposes tables to unintended schema or data modification.

Module 04 builds a clean four-plane persistence and knowledge architecture on ADK `2.15.0`: `VertexAiSessionService` (`agentengine://`), `VertexAiMemoryBankService` (semantic memories + typed user profiles), `VertexAiRagRetrieval` (policy grounding), read-only `DataAgentToolset` (Conversational Analytics over BigQuery), and optional read-only `SpannerToolset` + `gemini-embedding-2` vector search (`l04_5`, kept opt-in and off `tests/live_smoke.txt`).

## 2. Core Mental Model & First Principles

### Principle 1: Four Orthogonal Planes of State and Knowledge

Never force one storage backend to do all four jobs. Each plane has a distinct retention horizon, query access pattern, and consistency contract:

| Plane | Scope & Lifetime | Access Pattern | Google Cloud / ADK `2.15.0` Backend |
| :--- | :--- | :--- | :--- |
| **1. Short-Term Session State** | Single conversation (`minutes–days`) | Ordered event append + key/value state dict + `ResumabilityConfig` checkpoints | `VertexAiSessionService` (`agentengine://`) |
| **2. Long-Term Memory & Profiles** | Cross-session per `user_id` (`weeks–months`) | Async `GenerateMemories` extraction + semantic recall + structured user profile lookup | `VertexAiMemoryBankService` + `PreloadMemoryTool` / `LoadMemoryTool` / `VertexAiLoadProfilesTool` |
| **3. Unstructured Policy Grounding** | Shared org corpus (`versioned docs`) | Hybrid/vector top-k chunk retrieval with distance threshold | `VertexAiRagRetrieval` (`rag://`) over GCS `rag_policies/*.md` |
| **4. Governed Structured & Vector Data** | Enterprise warehouse & OLTP (`live tables`) | Read-only NL-to-SQL Data Agents (BQ) + sub-100 ms OLTP & cosine vector search (Spanner) | `DataAgentToolset` (`enable_data_agent_modification=False`) + optional `SpannerToolset` (`Capabilities.DATA_READ`) |

### Principle 2: Preload vs. On-Demand Memory Retrieval

ADK `2.15.0` provides three complementary Memory Bank retrieval patterns:
- **Ambient Preloading (`PreloadMemoryTool` / `preload_memory` or async `InstructionProvider`):** Automatically retrieves relevant memories and typed user profiles *before* the model generates Turn 1, saving an entire tool-calling LLM round-trip when every turn benefits from user context (currency, region, reporting cadence).
- **On-Demand Lookup (`LoadMemoryTool` / `load_memory`):** Exposes memory search as an explicit model-invoked tool so simple self-contained queries avoid unnecessary retrieval latency and prompt noise.
- **Typed Profile Retrieval (`VertexAiLoadProfilesTool`):** Fetches structured user profile facets deterministically — always imported from **`google.adk.tools.vertex_ai_load_profiles_tool`** in ADK `2.15.0` (never from `google.adk.memory.vertex_ai_memory_bank_service`).

### Principle 3: Least-Privilege Read-Only Data Boundaries & Service URI Decoupling

Both `DataAgentToolset` and `SpannerToolset` must lock down write paths in analyst-facing agents:
- `DataAgentToolConfig(enable_data_agent_modification=False, max_query_result_rows=50)` guarantees the agent can call `list_accessible_data_agents`, `get_data_agent_info`, and `ask_data_agent` without ever mutating agent definitions or flooding context windows with 100,000-row dumps.
- `SpannerToolSettings(capabilities=[Capabilities.DATA_READ], query_result_mode=QueryResultMode.DICT_LIST)` enforces strictly read-only SQL and vector similarity queries (`vector_store_similarity_search`).
- Meanwhile, ADK `2.15.0`'s `ServiceRegistry` (`get_service_registry()`, `services.py`, `services.yaml`) lets the exact same `agent.py` run against `memory://` or `sqlite://` locally and `agentengine://` + `gs://` + `rag://` in Vertex AI without changing one line of agent logic.

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Storage Drift vs. Ledger-Purged Steady State

Unlike compute, persistent session and memory storage accumulates monotonically if old sessions are never pruned. For a fleet of $U$ active users generating $g$ GiB of new Sessions + Memory Bank data per month at Google Cloud's `\$0.30/GiB-month` storage rate (`adk_lab/pricing.json`, retrieved `2026-11-24`), month-$m$ recurring storage cost without purging grows linearly as $m \times g \times 0.30$, whereas a 30-day rolling purge caps recurring spend at $1 \times g \times 0.30$:

```python
def monthly_storage_usd(active_gib: float, rate_per_gib_mo: float = 0.30) -> float:
    """Compute monthly Agent Runtime Sessions + Memory Bank storage spend in USD."""
    return active_gib * rate_per_gib_mo
```

For retrieval precision/recall mathematics and BigQuery/RAG hybrid grounding fundamentals, review [`learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb`](../../../learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb) and [`learning/16-agents-and-tool-use/03_memory_and_state.ipynb`](../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

### Worked Numerical Calculation (500-User Cohort, 5,000-User Fleet Drift & Spanner Contrast)

1. **Steady-State `500`-Analyst TheLook Cohort (`1` Month Active Window):**
   - Sessions: `500` users × `2 MiB` active sessions/user = **`1.00 GiB`**.
   - Memory Bank: `500` users × `1 MiB` extracted memories + typed profiles/user = **`0.50 GiB`**.
   - Combined monthly storage spend: `(1.00 + 0.50) GiB * \$0.30/GiB-month` = **`\$0.45/month`**.
   - Read/write compute efficiency (`pricing.json`): `3,000,000` session reads or `1,000,000` session writes consume just `1` Agent Compute vCPU-hr (`\$0.085`). Even `300,000` monthly reads + `100,000` writes add only `\$0.017/month` in compute!
2. **Enterprise `5,000`-User Fleet Over `12` Months (`+15.0 GiB/month` New Data):**
   - **Unpurged drift (no teardown / TTL):** Month 1 = `\$4.50/mo`, Month 6 = `\$27.00/mo`, Month 12 = `180 GiB * \$0.30` = **`\$54.00/month`** recurring (`\$351.00` cumulative year-1 storage for stale sessions nobody reads).
   - **Ledger-purged 30-day rolling window (`15.0 GiB` steady state):** Fixed **`\$4.50/month`** (`\$54.00/year` total — **`84.6%` lower annual storage spend**).
3. **Optional Spanner (`l04_5`, D10) Cost Contrast:**
   - Spanner `FREE_INSTANCE` (90-day trial, default when `enable_spanner = true`): **`\$0.00/month`** compute during trial.
   - Spanner `PROVISIONED` (`100` processing units = `0.1` node in `us-central1`, ~`\$0.09/hr`): **`~\$65.70/month`** if left running 24/7 — the exact reason `enable_spanner` defaults to `false` in `infra/variables.tf` and `l04_5` stays strictly off `tests/live_smoke.txt`!
   - `gemini-embedding-2` (`global` endpoint, `\$0.15/1M` input tokens): embedding `10,000` product descriptions (`100` tokens each = `1M` tokens) costs **`\$0.15`** once at ingestion.

![Module 04: Sessions and Memory Bank Storage Economics and Knowledge Backend Latency vs Precision](../assets/04_knowledge_backends_latency_and_storage_economics.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 Verified `ServiceRegistry` URI Schemes (`get_service_registry()`)

| Service Type | Verified ADK `2.15.0` Schemes | Custom Registration |
| :--- | :--- | :--- |
| **Sessions** | `agentengine://`, `memory://`, `mysql://`, `postgresql://`, `sqlite://` | `services.py` (`register_session_service`) or `services.yaml` |
| **Artifacts** | `file://`, `gs://`, `memory://` | `services.py` (`register_artifact_service`) or `services.yaml` |
| **Memory** | `agentengine://`, `memory://`, `rag://`, `sqlite://` | `services.py` (`register_memory_service`) or `services.yaml` |

### 4.2 Managed Session & Memory Bank Classes (`l04_1`–`l04_2`)

| Class / Singleton | Verified ADK `2.15.0` Import Path | Constructor & Behavior |
| :--- | :--- | :--- |
| `VertexAiSessionService` | `google.adk.sessions` | `(project, location="us-central1", agent_engine_id=...)`; always re-fetch updated state via `await get_session(...)` |
| `VertexAiMemoryBankService` | `google.adk.memory` | `(project, location="us-central1", agent_engine_id=...)`; call `add_session_to_memory(session)` to trigger async `GenerateMemories` |
| `PreloadMemoryTool` / `preload_memory` | `google.adk.tools.preload_memory_tool` | Injects cross-session memories into request context automatically before LLM invocation |
| `LoadMemoryTool` / `load_memory` | `google.adk.tools.load_memory_tool` | Model-callable memory query tool for selective recall |
| `VertexAiLoadProfilesTool` | **`google.adk.tools.vertex_ai_load_profiles_tool`** | `(memory_service=...)` — exact `2.15.0` path (NOT `google.adk.memory.vertex_ai_memory_bank_service`!) |

### 4.3 RAG Engine, Conversational Analytics Data Agents & Optional Spanner (`l04_3`–`l04_5`)

1. **`VertexAiRagRetrieval` (`google.adk.tools.retrieval`):** Keyword-only `name`, `description`, `rag_corpora`, `rag_resources`, `similarity_top_k`, `vector_distance_threshold`. Note that `infra/main.tf` stages synthetic `data/thelook_policies/*.md` files into `gs://${module.base.artifacts_bucket_name}/rag_policies/` for corpus ingestion.
2. **`DataAgentToolset` & `DataAgentToolConfig` (`google.adk.tools.data_agent` / `.config`):** Always exposes `list_accessible_data_agents`, `get_data_agent_info`, and `ask_data_agent`. Key config fields: `max_query_result_rows=50`, `enable_data_agent_modification=False`, `location`, `api_endpoint`, timeout/poll intervals. Requires `roles/cloudaicompanion.user` plus BigQuery read roles.
3. **`SpannerToolset` (`google.adk.tools.spanner`) & `SpannerToolSettings` / `SpannerVectorStoreSettings` (`google.adk.tools.spanner.settings`):** **Important `2.15.0` source correction:** Do NOT import nonexistent `SpannerToolConfig`. Configure `SpannerToolSettings(capabilities=[Capabilities.DATA_READ], query_result_mode=QueryResultMode.DICT_LIST, vector_store_settings=SpannerVectorStoreSettings(...))` supporting `vector_store_similarity_search` over `gemini-embedding-2` embeddings (`vector_length > 0`, validated on construction).

## 5. Google Cloud Reference Architecture & Dataflow

All regional knowledge and persistence services deploy into `GOOGLE_CLOUD_REGION=us-central1` under `infra/main.tf` (using `user_project_override = true` and `billing_project = var.project_id` on both Terraform providers per `L1`), while `gemini-3.8-flash` and `gemini-embedding-2` route via `GOOGLE_CLOUD_LOCATION=global`.

```mermaid
flowchart TD
    ANALYST["Regional TheLook Analyst<br/>(Authenticated user_id)"] --> RT["ADK 2.15.0 Agent Runtime (us-central1)<br/>Keyless adk-advanced-rt SA"]

    subgraph EngineStorage["Managed State & Memory (agentengine://, $0.30/GiB-mo)"]
        SESS["VertexAiSessionService<br/>Ordered Turn Events + Checkpoints"]
        MEM["VertexAiMemoryBankService<br/>PreloadMemoryTool · LoadMemoryTool<br/>VertexAiLoadProfilesTool (Tenant Scoped)"]
    end

    subgraph Grounding["Enterprise Knowledge Backends"]
        GCS["UBLA+PAP GCS Bucket<br/>rag_policies/*.md (7d lifecycle)"] --> RAG["VertexAiRagRetrieval (rag://)<br/>similarity_top_k=5"]
        DA["DataAgentToolset (Read-Only)<br/>enable_data_agent_modification=False<br/>max_query_result_rows=50"] --> BQ["BigQuery thelook_ecommerce<br/>(L3: projectId=GOOGLE_CLOUD_PROJECT)"]
    end

    subgraph OptSpanner["Optional Operational Plane (l04_5, enable_spanner=false Default)"]
        EMB["gemini-embedding-2<br/>(global, $0.15/1M tokens)"] --> SP["SpannerToolset (DATA_READ)<br/>adk-thelook-ops / thelook_orders<br/>(FREE_INSTANCE trial default)"]
    end

    RT <--> SESS
    RT <--> MEM
    RT --> RAG
    RT --> DA
    RT -.->|"Opt-In D10 (Off Live Smoke)"| SP
```

### Multi-Backend Grounded Turn Sequence

```mermaid
sequenceDiagram
    participant User as Analyst (user_id=emea_lead)
    participant Agent as ADK Agent (global gemini-3.8-flash)
    participant Sess as VertexAiSessionService
    participant Mem as VertexAiMemoryBankService
    participant Rag as VertexAiRagRetrieval
    participant DA as DataAgentToolset (BQ)

    User->>Agent: Compare Q4 EMEA jacket returns against our 30-day VIP SLA
    Agent->>Sess: get_session(app_name, user_id, session_id)
    Agent->>Mem: PreloadMemoryTool + VertexAiLoadProfilesTool (scoped to emea_lead)
    Mem-->>Agent: Profile (region=EMEA, currency=EUR)
    Agent->>Rag: Query TheLook policy corpus (top_k=5, distance <= 0.5)
    Rag-->>Agent: Verified VIP 30-day return SLA excerpt
    Agent->>DA: ask_data_agent (read-only, <= 50 rows, projectId=GOOGLE_CLOUD_PROJECT)
    DA-->>Agent: Aggregated EMEA jacket return rate (11.4%)
    Agent-->>User: Synthesized EUR report (event.is_final_response() == True)
    Agent->>Mem: add_session_to_memory(session) -> async GenerateMemories
```

## 6. Annotated Production Code Walkthrough

### 6.1 Managed Sessions & Memory Bank with Typed Profiles (`l04_1`–`l04_2`)

```python
import os
from google.adk.agents import LlmAgent
from google.adk.memory import VertexAiMemoryBankService
from google.adk.models.google_llm import Gemini
from google.adk.runners import Runner
from google.adk.sessions import VertexAiSessionService
from google.adk.tools.load_memory_tool import load_memory
from google.adk.tools.preload_memory_tool import preload_memory
from google.adk.tools.vertex_ai_load_profiles_tool import VertexAiLoadProfilesTool

PROJECT_ID = os.environ["GOOGLE_CLOUD_PROJECT"]
REGION = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")
ENGINE_ID = os.environ["ADK_AGENT_ENGINE_ID"]

session_service = VertexAiSessionService(project=PROJECT_ID, location=REGION, agent_engine_id=ENGINE_ID)
memory_service = VertexAiMemoryBankService(project=PROJECT_ID, location=REGION, agent_engine_id=ENGINE_ID)

memory_analyst = LlmAgent(
    name="thelook_memory_analyst",
    model=Gemini(model="gemini-3.8-flash", client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")}),
    instruction="Use preloaded analyst profiles and cross-session memory strictly for the active user_id.",
    tools=[
        preload_memory,
        load_memory,
        VertexAiLoadProfilesTool(memory_service=memory_service),
    ],
)

runner = Runner(
    app_name="thelook_memory_app",
    agent=memory_analyst,
    session_service=session_service,
    memory_service=memory_service,
)
# After Turn 1 completes, re-fetch session and index durable facts asynchronously:
#   completed = await session_service.get_session(app_name="thelook_memory_app", user_id=uid, session_id=sid)
#   await memory_service.add_session_to_memory(completed)
```

### 6.2 Policy RAG, Read-Only Data Agents & Optional Spanner Vector Search (`l04_3`–`l04_5`)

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

# 1. Policy corpus grounding (l04_3)
policy_rag_tool = VertexAiRagRetrieval(
    name="thelook_policy_rag",
    description="Search authoritative TheLook refund, discount, and SLA policy Markdown documents.",
    rag_corpora=[f"projects/{PROJECT_ID}/locations/{REGION}/ragCorpora/{os.environ['THELOOK_RAG_CORPUS_ID']}"],
    similarity_top_k=5,
    vector_distance_threshold=0.5,
)

# 2. Governed read-only Conversational Analytics over BigQuery (l04_4)
data_agent_toolset = DataAgentToolset(
    data_agent_tool_config=DataAgentToolConfig(
        enable_data_agent_modification=False,
        max_query_result_rows=50,
        location=REGION,
    )
)

# 3. Optional D10 Spanner read-only + gemini-embedding-2 vector search (l04_5 — off live_smoke.txt)
def build_optional_spanner_toolset(project_id: str) -> SpannerToolset:
    return SpannerToolset(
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

### 6.3 Ambient Profile Preloading via Async `InstructionProvider` (`l04_2`)

When every analyst turn depends on region, reporting currency, and escalation role, injecting the typed profile directly through an async `InstructionProvider` removes a tool-calling hop completely while enforcing strict `user_id` tenant scoping:

```python
from google.adk.agents.readonly_context import ReadonlyContext

async def build_personalized_instruction(ctx: ReadonlyContext) -> str:
    """Preload tenant-scoped analyst preferences into system instructions before Turn 1."""
    user_id = ctx.session.user_id
    profile = ctx.state.get("user:analyst_profile") or {"region": "GLOBAL", "currency": "USD"}
    return (
        "You are the TheLook Governed Data Agent.\n"
        f"Active authenticated analyst: {user_id}.\n"
        f"Default reporting region: {profile['region']} (currency: {profile['currency']}).\n"
        "Cite policy excerpts from thelook_policy_rag before stating SLA terms, and never "
        "request write/DDL actions through DataAgentToolset or SpannerToolset."
    )
```

### 6.4 Declarative `ServiceRegistry` Wiring (`services.yaml` & `services.py`)

ADK `2.15.0` resolves `agentengine://`, `gs://`, `rag://`, `sqlite://`, `postgresql://`, and `mysql://` URIs uniformly across `adk web`, `adk api_server`, and `get_fast_api_app(...)`. Teams that wrap custom session or memory services register factories cleanly in `services.py` or `services.yaml`:

```python
# services.py — register a custom audited wrapper around VertexAiSessionService
from google.adk.cli.service_registry import get_service_registry
from google.adk.sessions import VertexAiSessionService

def _audited_session_factory(uri: str, **kwargs):
    return VertexAiSessionService(
        project=kwargs["project"],
        location=kwargs.get("location", "us-central1"),
        agent_engine_id=kwargs["agent_engine_id"],
    )

get_service_registry().register_session_service("thelook-sessions", _audited_session_factory)
```

```bash
# Launch adk api_server locally pointing at regional Vertex AI Agent Runtime services
uv run --directory workshops/google-adk-advanced adk api_server \
  --host 127.0.0.1 --port 8000 \
  --session_service_uri "agentengine://projects/PROJECT_ID/locations/us-central1/reasoningEngines/ENGINE_ID" \
  --memory_service_uri "agentengine://projects/PROJECT_ID/locations/us-central1/reasoningEngines/ENGINE_ID" \
  --artifact_service_uri "gs://your-project-adk-advanced" \
  workshops/google-adk-advanced/m04_state_memory_and_knowledge
```

### 6.5 Staging TheLook Policy Documents & Spanner Vector Schema (`infra/main.tf`)

In `workshops/google-adk-advanced/infra/main.tf`, Terraform stages synthetic policy Markdown documents (`data/thelook_policies/*.md`) into the 7-day-lifecycle UBLA+PAP bucket so `l04_3` imports reproducible corpus chunks without relying on external web links:

```hcl
# Uploaded automatically by infra/main.tf for Vertex AI RAG Engine ingestion (l04_3)
resource "google_storage_bucket_object" "thelook_policies" {
  for_each = fileset("${path.module}/../data/thelook_policies", "*.md")
  name     = "rag_policies/${each.value}"
  bucket   = module.base.artifacts_bucket_name
  source   = "${path.module}/../data/thelook_policies/${each.value}"
}
```

For optional lesson `l04_5` (`enable_spanner = true`), `SpannerVectorStoreSettings` issues a read-only `COSINE_DISTANCE` lookup against `product_embeddings` indexed with `gemini-embedding-2` (`768` dimensions):

```sql
SELECT product_id, description,
       COSINE_DISTANCE(embedding, @query_embedding) AS distance
FROM product_embeddings
ORDER BY distance ASC
LIMIT 5;
```

### 6.6 End-to-End Persistence & Grounding Verification Checklist

1. **Cross-runner session reload (`l04_1`):** Write a state key in `Runner` #1, instantiate `Runner` #2 against the same `VertexAiSessionService`, call `await get_session(...)`, and assert the key persists.
2. **Tenant isolation (`l04_2`):** Store Analyst A's memory under `user_id="analyst_a"`, query under `user_id="analyst_b"`, and assert zero cross-tenant recall.
3. **Strict read-only enforcement (`l04_4`–`l04_5`):** Assert `DataAgentToolConfig.enable_data_agent_modification is False`, `max_query_result_rows <= 50`, and `Capabilities.DATA_READ` is the sole Spanner capability granted.
4. **Storage purge audit:** Confirm `infra/teardown.py --dry-run` schedules deletion of both session documents and Memory Bank records (`\$0.30/GiB-month`) prior to deleting Reasoning Engines.

### 6.7 Memory Bank Extraction Taxonomy & Data Agent Business Context Contract

Production Memory Bank deployments separate unstructured semantic facts from strongly typed analyst profile schemas so downstream tools consume reliable attributes without regex parsing:

| Memory Category | Example Extracted Record | Retrieval Mechanism | Retention Governance |
| :--- | :--- | :--- | :--- |
| **Typed User Profile** | `{"region": "EMEA", "currency": "EUR", "role": "Merchandising Lead"}` | `VertexAiLoadProfilesTool` / ambient `InstructionProvider` | Scoped strictly to `user_id`; updated explicitly on preference change |
| **Semantic Episodic Fact** | `"Analyst prefers return-adjusted gross margin excluding canceled orders."` | `PreloadMemoryTool` or `LoadMemoryTool` | Extracted asynchronously by `GenerateMemories`; purged via rolling window |
| **Authoritative Policy (NOT Memory)** | `"VIP return window is 30 calendar days from delivery timestamp."` | `VertexAiRagRetrieval` (`rag://`) | Managed centrally in versioned GCS policy corpus — never stored per user |

**Conversational Analytics Data Agent (`l04_4`) Grounding Contract:**
When authoring a BigQuery Data Agent over `bigquery-public-data.thelook_ecommerce`, pair table references (`orders`, `order_items`, `products`, `users`) with verified **business context** (glossary definitions for `net_revenue`, canonical join keys `order_items.product_id = products.id`, and explicit golden SQL examples). Without verified business context, natural-language analytics frequently double-counts multi-item orders or includes `'Cancelled'` statuses in gross revenue.

**RAG Corpus Chunking & Distance Tuning Reference (`l04_3`):**

| Parameter | Recommended Starting Value | Effect of Tuning Too Low / Too High |
| :--- | :---: | :--- |
| `chunk_size` (ingestion) | `512` tokens (`100`-token overlap) | Too small splits SLA exceptions from headings; too large dilutes vector similarity |
| `similarity_top_k` | `5` chunks | Too low misses multi-clause policies; too high bloats prompt tokens |
| `vector_distance_threshold` | `0.45`–`0.55` | Too strict (`0.05`) returns empty results (`l04_3` Break-It); too loose injects off-topic noise |

### 6.8 Choosing Across ADK `2.15.0` Session Backends

| Session Service | URI Scheme | Scaling & Ops Model | Best Stage in the ADK Track |
| :--- | :--- | :--- | :--- |
| **`InMemorySessionService`** | `memory://` | Single-process volatile RAM (lost on restart) | Offline unit tests (`--offline`) |
| **`DatabaseSessionService(db_url=...)`** | `sqlite://`, `postgresql://`, `mysql://` | Self-managed SQLite / Cloud SQL instance | Local durable dev or existing Cloud SQL fleet |
| **`FirestoreSessionService`** | Custom / Basics default | Serverless document store on Firestore | Stage 1 (`google-adk-basics` default) |
| **`VertexAiSessionService`** | `agentengine://` | Fully managed regional Agent Runtime sessions (`\$0.30/GiB-mo`) | **Stage 3 (`google-adk-advanced`) & Stage 4 production** |

```bash
# Verify regional session/memory teardown queue and confirm 0 active resources after cleanup
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
uv run --directory workshops/google-adk-advanced python infra/teardown.py
```

```hcl
# Optional Spanner instance in infra/main.tf (disabled by default per D10; off live_smoke.txt)
resource "google_spanner_instance" "thelook_ops" {
  count            = var.enable_spanner ? 1 : 0
  project          = var.project_id
  name             = var.spanner_instance_id
  config           = "regional-${var.region}"
  instance_type    = var.spanner_use_free_trial ? "FREE_INSTANCE" : "PROVISIONED"
  processing_units = var.spanner_use_free_trial ? null : 100
  force_destroy    = var.force_destroy_storage
}
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **Cross-tenant memory exposure (`l04_2` Break-It)** | Analyst B sees Analyst A's private EUR/margin preference | Shared a constant `user_id="default"` across all callers | Derive `user_id` strictly from verified auth claims on every `Runner` call |
| **`ImportError` on `VertexAiLoadProfilesTool`** | `ModuleNotFoundError` / `ImportError` from `google.adk.memory` | Imported from outdated module path | Import from `google.adk.tools.vertex_ai_load_profiles_tool` |
| **`ImportError` on `SpannerToolConfig`** | Symbol not found in ADK `2.15.0` | Used nonexistent config class name | Use `SpannerToolSettings` and `SpannerVectorStoreSettings` from `google.adk.tools.spanner.settings` |
| **RAG returns zero policy chunks (`l04_3` Break-It)** | Model falls back to ungrounded guessing | Set overly strict `vector_distance_threshold=0.05` | Tune `vector_distance_threshold` (`0.45`–`0.60`) and assert non-empty retrieved citations |
| **Spanner invalid vector config (`l04_5` Break-It)** | Pydantic `ValidationError` / `ValueError` | Passed `vector_length=0` or missing embedding column | Enforce `vector_length=768` matching `gemini-embedding-2` output dimensionality |
| **Unpurged `\$0.30/GiB-month` storage bill** | Cloud Billing keeps charging after deleting Reasoning Engine | Deleted engine without purging Sessions & Memory Bank | Always run `infra/teardown.py`, which purges sessions and memories before deleting engines |
| **Managed BigQuery MCP `403` (`L3`)** | BigQuery MCP refuses query execution | Passed `bigquery-public-data` as `projectId` | Pass `GOOGLE_CLOUD_PROJECT` as `projectId` for job billing attribution |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Grounding / Persistence Need | Recommended Backend | Latency (`p50`) | Primary Cost / Security Guardrail |
| :--- | :--- | :---: | :--- |
| **Active multi-turn conversation & checkpoints** | `VertexAiSessionService` (`agentengine://`) | `~40 ms` | Purge expired sessions via `infra/teardown.py` (`\$0.30/GiB-mo`) |
| **Cross-session user preferences & profiles** | `VertexAiMemoryBankService` + `VertexAiLoadProfilesTool` | `~85 ms` | Strict `user_id` tenant isolation + rolling storage purge |
| **Authoritative SOPs & return policies** | `VertexAiRagRetrieval` (`rag://`) | `~240 ms` | Stage docs in UBLA+PAP bucket with 7-day lifecycle (`infra/main.tf`) |
| **Governed analytical aggregations (OLAP)** | `DataAgentToolset` (Conversational Analytics) | `~1,450 ms` | `enable_data_agent_modification=False`, `max_query_result_rows=50` |
| **Sub-100 ms OLTP + semantic vector search** | Optional `SpannerToolset` + `gemini-embedding-2` | `~95 ms` | `Capabilities.DATA_READ`, `enable_spanner=false` default, **off `live_smoke.txt`** |

- **Zero-Orphan Teardown Requirement:** Run `uv run --directory workshops/google-adk-advanced python infra/teardown.py` and verify `python3 workshops/google-adk-advanced/infra/teardown.py --dry-run` shows `0` active entries after every live session so neither Sessions/Memory Bank storage (`\$0.30/GiB-month`) nor optional Spanner instances linger.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Storage Drift Calculation:** An organization deploys an agent serving `2,000` users who generate `6.0 GiB/month` of combined Sessions and Memory Bank storage. Compare the Month 12 monthly storage bill with vs. without a 30-day rolling purge at `\$0.30/GiB-month`.

<details>
<summary>Worked Solution</summary>

- **With 30-day rolling purge (`6.0 GiB` steady state):** `6.0 GiB * \$0.30 = \$1.80/month`.
- **Without purging (`12 * 6.0 = 72.0 GiB` by Month 12):** `72.0 GiB * \$0.30 = \$21.60/month` (`12x` higher recurring storage spend every month going forward, even if idle compute is `\$0.00`).

</details>

2. **Memory Tool Selection:** When should you attach `PreloadMemoryTool` vs. `LoadMemoryTool` vs. `VertexAiLoadProfilesTool`, and which exact module exports `VertexAiLoadProfilesTool` in ADK `2.15.0`?

<details>
<summary>Worked Solution</summary>

Use `PreloadMemoryTool` when nearly every turn needs cross-session context (saves a tool round-trip), `LoadMemoryTool` when memory lookup is only needed occasionally (avoids irrelevant context injection), and `VertexAiLoadProfilesTool` to retrieve typed user profile attributes deterministically. Import `VertexAiLoadProfilesTool` from `google.adk.tools.vertex_ai_load_profiles_tool` (NOT `google.adk.memory`).

</details>

3. **Read-Only Data Agent Guardrails:** Which two `DataAgentToolConfig` settings protect BigQuery Conversational Analytics against accidental definition edits and context-window row floods?

<details>
<summary>Worked Solution</summary>

Set `enable_data_agent_modification=False` (locks the toolset to read-only discovery and `ask_data_agent`) and `max_query_result_rows=50` (caps returned rows per query so large result tables cannot overflow model context or inflate token bills).

</details>

4. **Spanner Verification Policy (D10):** Why is `l04_5_spanner_operational_data_and_vector_search` kept off `tests/live_smoke.txt` by default, and what is the correct ADK `2.15.0` settings class for read-only Spanner vector search?

<details>
<summary>Worked Solution</summary>

Spanner free-trial instances have strict project-level quota limits and provisioned instances cost `~\$65.70/month` at 100 PU if orphaned, so `enable_spanner` defaults to `false` in Terraform and `l04_5` stays excluded from automated live smoke (D10 / R5). In ADK `2.15.0`, configure `SpannerToolSettings` and `SpannerVectorStoreSettings` from `google.adk.tools.spanner.settings` with `Capabilities.DATA_READ`.

</details>

### Official References & Go Deeper

- [Agent Runtime Sessions with ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk)
- [ADK Memory Guide](https://adk.dev/sessions/memory/)
- [Vertex AI Memory Bank ADK Quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/adk-quickstart)
- [Vertex AI Memory Bank User Profiles](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles)
- [Vertex AI RAG Engine Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview)
- [ADK Data Agent Toolset Integration](https://adk.dev/integrations/data-agent/)
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [BigQuery: Create Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents)
- [ADK Spanner Integration](https://adk.dev/integrations/spanner/)
- [Vertex AI Gemini Embedding 2 Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/embedding-2)
- **First-Principles Learning Track:** [`learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb`](../../../learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb) · [`learning/16-agents-and-tool-use/03_memory_and_state.ipynb`](../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
