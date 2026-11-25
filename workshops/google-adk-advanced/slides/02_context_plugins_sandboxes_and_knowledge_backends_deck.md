---
marp: true
theme: default
paginate: true
---

# Google ADK Advanced — Deck 02
## Context Engineering, Plugins, Sandboxes & Knowledge Backends (Modules M03–M04)

- **Stage 3 Focus:** Token economics, cryptographic tool integrity, isolated code sandboxes, serving-tier routing, and managed persistence/grounding on Google Cloud
- **Runtime:** Python 3.12 · `uv` · `google-adk==2.15.0` · `adk_lab/pricing.json` (`2026-11-24`)
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Cheatsheet 03](../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md) | [Cheatsheet 04](../cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md)

---

## Context Caching & Event Compaction (`l03_1`)

- **`ContextCacheConfig`** (`google.adk.agents.context_cache_config`):
  - `min_tokens=4096`, `ttl_seconds=1800`, `cache_intervals=10`.
  - Cuts repeated static prefix PayGo input cost by **`90%`** (`\$0.075/1M` on `gemini-3.8-flash`).
  - Always report real measured `cached_content_token_count` (zero synthetic `4096` offline values).
- **`EventsCompactionConfig`** (`from google.adk.apps.app import EventsCompactionConfig` — NOT `google.adk.apps`!):
  - Summarizes aging turns via `compaction_interval`, `overlap_size`, `token_threshold`, and `event_retention_size`.
- Keep static schemas/policies at the prompt start; place volatile timestamps/state at the end.

---

## Provisioned Throughput Cached-Token Burndown: `10:1` vs. `20:1`

- Workload: `50,000`-token static TheLook schema + policy prefix at `200` RPS = **`10,000,000` raw input TPS**.
- Cached-token burndown ratio is **model-dependent** under Vertex AI Provisioned Throughput:

| Serving Model | PT Cached Ratio | Effective Input TPS | GSU Savings |
| :--- | :---: | :---: | :---: |
| Uncached Baseline | `1:1` (`1.00`) | `10,000,000` TPS | `0%` |
| **`gemini-3.5-flash-lite` / `gemini-3.8-flash`** | **`10:1` (`0.10`)** | **`1,000,000` TPS** | **`90%`** |
| **`gemini-4-argon`** | **`20:1` (`0.05`)** | **`500,000` TPS** | **`95%`** |

- Stack explicit context caching with PT reservations to cut committed GSU spend by `10x`–`20x`.

---

## ADK `2.15.0` Built-In Plugins: Analytics & HMAC Integrity (`l03_2`)

- Always attach plugins on `App(plugins=[...])` — never deprecated `Runner(plugins=...)`.
- **`BigQueryAgentAnalyticsPlugin`:** Streams 17-column telemetry via Storage Write API into `agent_analytics.agent_events` (`PARTITION BY DATE(timestamp)`, offloads `> 500 KB` blobs to GCS).
- **`ToolCallIntegrityPlugin` (New in ADK `2.15.0`):**
  - Stamps every emitted `FunctionCall` with `v1:` HMAC-SHA256 in `custom_metadata`.
  - Verifies stamps in `before_run_callback` and `before_tool_callback`; supports multi-key rotation via `secret_key: bytes | Sequence[bytes]`; raises `ToolCallIntegrityError` on tampering/replay.
- Full catalog also includes `ReflectAndRetryToolPlugin`, `ReflectAndRetryModelPlugin`, `AutoTracingPlugin`, `ContextFilterPlugin`, `GlobalInstructionPlugin`, and `SaveFilesAsArtifactsPlugin`.

---

## Progressive Disclosure: `SkillToolset` & Skill Registry (`l03_3`, Preview)

- Loading 30 verbose domain playbooks into every prompt wastes context and increases latency.
- **`SkillToolset`** (`google.adk.tools.skill_toolset`) loads instructions progressively:
  1. **L1:** Compact skill name + 1-line summary in tool catalog.
  2. **L2:** Full `SKILL.md` loaded only when selected.
  3. **L3:** Supporting `references/` files loaded on demand.
- **Skill Registry (`v1alpha` Preview):**
  - Private skills use `private-` prefix in ZIP packages with root `SKILL.md`.
  - Lifecycle: `DRAFT` -> `ACTIVE` -> `DISABLED` / `DEPRECATED` / `DECOMMISSIONED`.
  - Security scanning policies: **`ENABLED_BLOCKING`**, `ENABLED_NONBLOCKING`, `DISABLED` (dry-run safe when non-allowlisted).

---

## Isolated Code Execution: Agent Sandbox vs. Cloud Run Sandbox (`l03_4`)

- Never execute LLM-generated Python inside the host agent container with `exec()` or `subprocess`.

| Executor | Isolation & Lifecycle | Best Fit |
| :--- | :--- | :--- |
| **`AgentEngineSandboxCodeExecutor`** *(Preview)* | gVisor microVM/container, up to `14`-day stateful TTL; 5 platform sandbox types (`EnvironmentToolset`) | Multi-step DataFrame analysis over BigQuery extracts; falls back to labeled dry-run if non-allowlisted |
| **`CloudRunSandboxCodeExecutor`** *(GA)* | **Stateless only** (`stateful=False`, `timeout_seconds=300`); `--with_cloud_run_sandbox` | Single-shot calculations and Cloud Run-native deployments |

- Note: `VertexAiCodeExecutor` is **deprecated in ADK `2.15.0`** — do not import it.

---

## Consumption Tiers & the `RunConfig.service_tier` Trap (`l03_5`)

- **Critical ADK `2.15.0` Trap:** `RunConfig.service_tier` applies **ONLY** on the interactions API path — `generate_content` ignores it!
- Select Vertex AI PayGo tiers on `generate_content` via `types.HttpOptions(headers=...)`:
  ```python
  headers = {
      "X-Vertex-AI-LLM-Shared-Request-Type": "flex",   # or "priority"
      "X-Vertex-AI-LLM-Request-Type": "shared",        # bypasses PT reservation
  }
  ```
- **Flex PayGo (`50%` off) Hard Rules:** Requires **`GOOGLE_CLOUD_LOCATION=global`**, supported on `gemini-3.8-flash` & `gemini-3.5-flash-lite` (**unsupported on `gemini-4-argon`**).
- Always assert response **`trafficType`**: `ON_DEMAND_FLEX`, `ON_DEMAND_PRIORITY`, or `ON_DEMAND` (downgraded).

---

## Managed Persistence: `VertexAiSessionService` & Service URIs (`l04_1`)

- `VertexAiSessionService(project, location="us-central1", agent_engine_id=...)` backs multi-turn state and `ResumabilityConfig` checkpoints on regional Agent Runtime.
- **Verified ADK `2.15.0` `ServiceRegistry` Schemes (`get_service_registry()`):**
  - **Sessions:** `agentengine://`, `memory://`, `sqlite://`, `postgresql://`, `mysql://`
  - **Artifacts:** `gs://`, `file://`, `memory://`
  - **Memory:** `agentengine://`, `rag://`, `sqlite://`, `memory://`
- Extend custom backends cleanly via `services.py` or `services.yaml`; always re-fetch via `get_session()` after mutations.

---

## Long-Term Memory Bank & Typed Analyst Profiles (`l04_2`)

- `VertexAiMemoryBankService` decouples cross-session facts from single-session turn logs via async `GenerateMemories` extraction.
- **Verified ADK `2.15.0` Memory Tools:**
  1. `PreloadMemoryTool` (`google.adk.tools.preload_memory_tool`) — automatic pre-turn recall.
  2. `LoadMemoryTool` (`google.adk.tools.load_memory_tool`) — model-triggered on-demand lookup.
  3. `VertexAiLoadProfilesTool` (**`google.adk.tools.vertex_ai_load_profiles_tool`**, NOT `google.adk.memory`) — structured user profiles (currency, region, SLA role), paired with ambient `InstructionProvider` preloading.
- Enforce strict `user_id` tenant scoping so Analyst A never sees Analyst B's memories.

---

## Enterprise Grounding: RAG Engine & Data Agents (`l04_3`–`l04_4`)

- **Unstructured Policies (`l04_3`):** `VertexAiRagRetrieval` (`rag://`) grounds refund and SLA questions against synthetic `data/thelook_policies/*.md` indexed from our UBLA+PAP GCS bucket (`similarity_top_k=5`, `vector_distance_threshold=0.5`).
- **Structured Analytics (`l04_4`):** `DataAgentToolset` (`google.adk.tools.data_agent`) exposes `list_accessible_data_agents`, `get_data_agent_info`, and `ask_data_agent` over BigQuery Conversational Analytics.
- Lock read-only boundaries via `DataAgentToolConfig(enable_data_agent_modification=False, max_query_result_rows=50)`.

---

## Optional Spanner Operational Data & Vector Search (`l04_5`, D10)

- Combines sub-100 ms operational order lookups with semantic similarity search over **`gemini-embedding-2`** (`\$0.15/1M` input tokens, `GOOGLE_CLOUD_LOCATION=global`).
- **Verified ADK `2.15.0` Imports:** Use **`SpannerToolSettings`** and **`SpannerVectorStoreSettings`** from `google.adk.tools.spanner.settings` (NOT nonexistent `SpannerToolConfig`).
- Enforce `Capabilities.DATA_READ` and `QueryResultMode.DICT_LIST`.
- **Safe Workshop Default (D10):** Terraform sets `enable_spanner = false` (`FREE_INSTANCE` trial when opted in), and `l04_5` stays **excluded from `tests/live_smoke.txt`**.

---

## M03–M04 Cost Controls & Lab Checkpoints

- **Hidden Storage Warning:** Idle Agent Runtime compute is unbilled, but **Sessions and Memory Bank storage incur `\$0.30/GiB-month` until purged** — `infra/teardown.py` purges sessions and memories before deleting engines!
- **Verify before Day 2 (Deck 03 — M05–M07):**
  1. `l03_1`–`l03_2`: Real cached token counts measured; `agent_events` populated; `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
  2. `l03_3`–`l03_5`: Preview dry-run manifests pass; `trafficType` asserted on `global` Flex PayGo.
  3. `l04_1`–`l04_4`: Sessions survive runner restart; Memory Bank isolates tenants; RAG and read-only Data Agents ground answers cleanly.

*Copyright 2026 Eri Santos (`Apache-2.0`).*
