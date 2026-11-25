# ADR 03 — Context Engineering, Built-In Plugins, Sandboxes, and Consumption Tiers

- **Module Alignment:** `m03_context_engineering_and_extensibility` (`l03_1_context_caching_and_compaction`, `l03_2_plugins_and_bigquery_agent_analytics`, `l03_3_agent_skills_and_skill_registry`, `l03_4_agent_sandbox_code_execution`, `l03_5_consumption_tiers_and_model_routing`)
- **Companions:** [Lecture 03](../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Cheatsheet 03](../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md) | [Deck 02](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)

## 1. Architectural Context and Scope

At production scale, token economics, cross-agent observability, cryptographic tool-call integrity, progressive skill loading, and isolated code execution separate prototypes from reliable enterprise platforms. Module 03 unites five ADK `2.15.0` and Vertex AI extensibility pillars:

1. **Context caching & event compaction (`l03_1`):** `ContextCacheConfig` on `App` caches static TheLook schemas and policy prefixes for a `90%` PayGo cached-input discount (and **`10:1` / `0.1` PT burndown on Gemini 3.x vs. `20:1` / `0.05` on Gemini 4 Argon**), while `EventsCompactionConfig` (`google.adk.apps.app`) summarizes aging turns to bound context growth.
2. **App-wide plugins & HMAC integrity (`l03_2`):** `BigQueryAgentAnalyticsPlugin` streams 17-column telemetry via Storage Write API into `agent_analytics.agent_events`, while ADK `2.15.0`'s **`ToolCallIntegrityPlugin`** HMAC-SHA256 stamps every emitted function call against session-store tampering or replay.
3. **Progressive skills & sandboxes (`l03_3`–`l03_4`):** `SkillToolset` loads L1 summaries -> L2 `SKILL.md` -> L3 `references/` on demand (paired with Preview Skill Registry scanning policies), while `AgentEngineSandboxCodeExecutor` (Preview gVisor, 14-day TTL) and `CloudRunSandboxCodeExecutor` (stateless) isolate untrusted Python execution.
4. **Consumption tier routing (`l03_5`):** Distinguishes `RunConfig.service_tier` (interactions API only) from `generate_content` HTTP headers (`X-Vertex-AI-LLM-Shared-Request-Type: flex|priority` + `X-Vertex-AI-LLM-Request-Type: shared`), routing Flex PayGo exclusively to `GOOGLE_CLOUD_LOCATION=global` on supported 3.x models and asserting response `trafficType`.

## 2. Primary System Topology

```mermaid
flowchart TD
    REQ["Analyst Session Turn"] --> APP["ADK App Container<br/>ContextCacheConfig + EventsCompactionConfig<br/>App(plugins=[BigQueryAgentAnalytics, ToolCallIntegrity])"]

    APP -->|"L1 -> L2 -> L3"| SKILL["SkillToolset + Skill Registry (v1alpha Preview)<br/>Scan Policy: ENABLED_BLOCKING"]
    APP -->|"Code Analysis"| SBOX["Code Execution Isolation<br/>AgentEngineSandbox (gVisor, 14d TTL, Preview)<br/>OR CloudRunSandbox (stateless)"]

    subgraph Serving["Vertex AI Consumption Tier Router"]
        STD["Standard PayGo<br/>(DSQ baseline, global)"]
        FLEX["Flex PayGo (50% off)<br/>global ONLY · 3.x models only<br/>X-Vertex-AI-LLM-Shared-Request-Type: flex"]
        PRIO["Priority PayGo<br/>X-Vertex-AI-LLM-Shared-Request-Type: priority<br/>+ X-Vertex-AI-LLM-Request-Type: shared"]
        PT["Provisioned Throughput (GSUs)<br/>Cached Burndown: 10:1 (3.x) vs 20:1 (Argon)"]
    end

    APP --> STD
    APP --> FLEX
    APP --> PRIO
    APP --> PT

    APP -->|"Storage Write API (PyArrow)"| BQ["BigQuery agent_analytics.agent_events<br/>(17 cols, PARTITION DATE, >500 KB -> GCS)"]
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant Model as Vertex AI Gemini (global)
    participant App as ADK App + Plugins
    participant HMAC as ToolCallIntegrityPlugin (2.15.0)
    participant BQ as BigQueryAgentAnalyticsPlugin -> agent_events
    participant Tool as Sandboxed / BigQuery Tool

    Model-->>App: Emit FunctionCall (name, args) + usage_metadata (cached tokens, trafficType)
    App->>HMAC: on_event_callback -> compute HMAC-SHA256 over canonical JSON
    HMAC-->>App: Stamp custom_metadata (_HMAC_META_KEY, prefix v1:)
    App->>BQ: Enqueue structured event row (ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)
    Note over App,Tool: Session persisted or resumed across HITL / restart boundary
    App->>HMAC: before_run_callback + before_tool_callback verify v1: stamp
    alt Signature matches active or rotated secret_key
        HMAC-->>App: Verified -> allow execution
        App->>Tool: Execute tool inside gVisor / Cloud Run Sandbox or BQ read-only
        Tool-->>App: Tool result returned
        App->>BQ: Flush PyArrow batch via Storage Write API
    else Tampered args or unstamped call (allow_unstamped_calls=False)
        HMAC-->>App: Raise ToolCallIntegrityError (blocks execution)
    end
```

## 4. Component, IAM, and Service Contract Table

| Component | Exact ADK `2.15.0` Import & Key Settings | Operational Invariant |
| :--- | :--- | :--- |
| **Context Cache** | `ContextCacheConfig` (`google.adk.agents.context_cache_config`): `cache_intervals=10`, `ttl_seconds=1800`, `min_tokens=4096` | Report real measured `cached_content_token_count`; never fabricate synthetic `4096` values offline (`ScriptedLlm` v2 returns `0`) |
| **Event Compaction** | `EventsCompactionConfig` (`google.adk.apps.app` — NOT `google.adk.apps.__init__`) | Fields: `summarizer`, `compaction_interval`, `overlap_size`, `token_threshold`, `event_retention_size` |
| **Tool Integrity Plugin** | `ToolCallIntegrityPlugin` (`google.adk.plugins`): `secret_key: bytes \| Sequence[bytes]`, `allow_unstamped_calls=False` | Supports multi-key rotation via `Sequence[bytes]`; normalizes whole-number floats for session round-trips; raises `ToolCallIntegrityError` on tampering |
| **Analytics Plugin** | `BigQueryAgentAnalyticsPlugin` + `BigQueryLoggerConfig` (`google.adk.plugins`) | Default `table_id="agent_events"` (17 columns, partitioned by `DATE(timestamp)`, clustered by `event_type, agent, user_id`); offloads payloads `> 500 KB` to `gcs_bucket_name` |
| **Skills & Registry** | `SkillToolset` (`google.adk.tools.skill_toolset`); Skill Registry (`v1alpha` Preview) | Progressive L1/L2/L3 disclosure; private skills use `private-` prefix; scan policies: `ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED` |
| **Sandboxes** | `AgentEngineSandboxCodeExecutor` (`google.adk.code_executors`, Preview) & `CloudRunSandboxCodeExecutor` (`google.adk.integrations.cloud_run`) | Agent Sandbox: gVisor microVM, up to 14-day TTL, 5 platform types; Cloud Run Sandbox: stateless (`stateful=False`, `timeout_seconds=300`, `--with_cloud_run_sandbox`) |
| **Serving Tiers** | HTTP `http_options` headers on `generate_content` | Use `X-Vertex-AI-LLM-Shared-Request-Type: flex\|priority` (+ `X-Vertex-AI-LLM-Request-Type: shared` to bypass PT); verify response `trafficType` (`ON_DEMAND_FLEX`, `ON_DEMAND_PRIORITY`, `ON_DEMAND`) |

## 5. Trade-Offs and Anti-Patterns

| Mechanism | Strengths | Trade-Offs / Limitations |
| :--- | :--- | :--- |
| **Flex PayGo (`50%` off)** | Halves PayGo spend for async/batch-tolerant analytics | Strictly `global` endpoint only; supported on `gemini-3.8-flash` and `gemini-3.5-flash-lite`, **unsupported on `gemini-4-argon`**; higher tail latency |
| **Provisioned Throughput + Cache** | Predictable latency + `90%` GSU burndown savings on Gemini 3.x (`10:1`) and `95%` on Gemini 4 (`20:1`) | Requires committed GSU capacity reservation |
| **`AgentEngineSandboxCodeExecutor` vs. `CloudRunSandboxCodeExecutor`** | Agent Sandbox preserves multi-step files up to 14 days in gVisor; Cloud Run Sandbox is GA stateless with familiar container ops | Agent Sandbox is Preview (requires dry-run fallback when non-allowlisted); Cloud Run Sandbox cannot keep state across turns (`stateful=False`) |

**Prohibited Anti-Patterns:**
- Setting `RunConfig(service_tier="flex")` expecting `generate_content` to route to Flex PayGo (`service_tier` applies only to the interactions API path).
- Attaching plugins via deprecated `Runner(plugins=[...])` instead of `App(plugins=[...])`.
- Running `exec()` or `subprocess` on untrusted model-generated Python directly inside the agent container instead of a gVisor or Cloud Run sandbox.

## 6. Security, Org-Policy, and Cost Guardrails

- **Cryptographic session integrity:** Enable `ToolCallIntegrityPlugin` whenever sessions cross untrusted client boundaries or HITL pause windows, rotating `secret_key` via Secret Manager (`Sequence[bytes]`).
- **Privacy & storage caps:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`; configure `agent_analytics` dataset with 7-day default table expiration and offload blobs `> 500 KB` to the UBLA+PAP artifacts bucket (`7-day` lifecycle).
- **Skill supply-chain safety:** Enforce `ENABLED_BLOCKING` scan policies in Skill Registry before activating third-party or team-authored `SKILL.md` ZIP packages.

### Canonical `App` Context, Plugin, and PayGo Header Configuration

```python
from google.adk.agents import RunConfig
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App
from google.adk.apps.app import EventsCompactionConfig
from google.adk.plugins import BigQueryAgentAnalyticsPlugin, ToolCallIntegrityPlugin
from google.genai import types

app = App(
    name="thelook_governed_analytics",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(min_tokens=4096, ttl_seconds=1800, cache_intervals=10),
    events_compaction_config=EventsCompactionConfig(compaction_interval=6, overlap_size=2),
    plugins=[
        ToolCallIntegrityPlugin(secret_key=[active_hmac_key, previous_hmac_key]),
        BigQueryAgentAnalyticsPlugin(project_id=project_id, dataset_id="agent_analytics"),
    ],
)

# Flex PayGo on generate_content requires HTTP headers + GOOGLE_CLOUD_LOCATION=global (NOT RunConfig.service_tier)
flex_run_config = RunConfig(
    max_llm_calls=20,
    http_options=types.HttpOptions(
        headers={
            "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
            "X-Vertex-AI-LLM-Request-Type": "shared",
        }
    ),
)
```

### Provisioned Throughput Cached-Token Burndown Matrix (`50k` Prefix × `200` RPS)

| Serving Model | Raw Input TPS | PT Cached Burndown Ratio | Effective Burndown TPS | GSU Reduction | Flex PayGo (`global`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `gemini-3.5-flash-lite` | `10,000,000` | `10:1` (`0.10`) | `1,000,000` | `90%` | Supported (`50%` off) |
| `gemini-3.8-flash` | `10,000,000` | `10:1` (`0.10`) | `1,000,000` | `90%` | Supported (`50%` off) |
| `gemini-4-argon` | `10,000,000` | `20:1` (`0.05`) | `500,000` | `95%` | Unsupported |

## 7. Official Documentation References

- [ADK Context Caching Guide](https://adk.dev/context/caching/)
- [ADK Event Compaction Guide](https://adk.dev/context/compaction/)
- [ADK Plugins Guide](https://adk.dev/plugins/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [ADK Agent Runtime Code Execution](https://adk.dev/integrations/code-exec-agent-runtime/)
- [Vertex AI Flex PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/flex-paygo)
- [Vertex AI Provisioned Throughput Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
