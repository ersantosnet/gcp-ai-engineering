# Cheatsheet 03 — Context Cache, Consumption Tiers, PT Burndown, and Built-In Plugins

- **Module Alignment:** `m03_context_engineering_and_extensibility` (`l03_1`–`l03_5`)
- **Companions:** [Lecture 03](../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [ADR 03](../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheets Index](./README.md)

## 1. Context Caching & Event Compaction (`l03_1`)

| Config Class & Exact Import | Fields & Defaults | Production Rule |
| :--- | :--- | :--- |
| `ContextCacheConfig`<br/>(`google.adk.agents.context_cache_config`) | `cache_intervals: int = 10`, `ttl_seconds: int = 1800`, `min_tokens: int = 0`, `create_http_options: types.HttpOptions \| None = None` | Set `min_tokens >= 4096` for Vertex explicit caching; always inspect real measured `cached_content_token_count` (`0` in `--offline` `ScriptedLlm` v2) |
| `EventsCompactionConfig`<br/>(`google.adk.apps.app` — NOT `google.adk.apps`) | `summarizer: BaseEventsSummarizer \| None = None`, `compaction_interval: int \| None = None`, `overlap_size: int \| None = None`, `token_threshold: int \| None = None`, `event_retention_size: int \| None = None` | Keep `overlap_size >= 1` so recent tool call context survives summarization cleanly |

## 2. Vertex AI Consumption Tiers, Headers & `trafficType` Verification (`l03_5`)

> [!IMPORTANT]
> `RunConfig.service_tier` applies **ONLY** on the interactions API path and is ignored by Vertex AI `generate_content`. For `generate_content`, select Flex or Priority PayGo via `types.HttpOptions(headers=...)` and verify response `trafficType`.

| Consumption Tier | Endpoint & Model Constraints | Request Headers (`generate_content`) | Expected `trafficType` | Discount / Pricing |
| :--- | :--- | :--- | :--- | :--- |
| **Standard PayGo** | `GOOGLE_CLOUD_LOCATION=global` (GA 3.x/4) | None (default DSQ) | `ON_DEMAND` | Baseline (`pricing.json`) |
| **Flex PayGo** | **`global` ONLY**; `gemini-3.8-flash`, `gemini-3.5-flash-lite` (**unsupported on `gemini-4-argon`**) | `X-Vertex-AI-LLM-Shared-Request-Type: flex` | `ON_DEMAND_FLEX` (or `ON_DEMAND` if downgraded) | `50%` off input & output |
| **Priority PayGo** | `global` or supported region | `X-Vertex-AI-LLM-Shared-Request-Type: priority` + `X-Vertex-AI-LLM-Request-Type: shared` | `ON_DEMAND_PRIORITY` | Priority SLO over shared pool |
| **Explicit Context Cache** | `min_tokens >= 4096`, `ttl_seconds` | Configured via `App(context_cache_config=...)` | Tier-preserving | `90%` off cached input tokens |
| **Batch + Cache** | Asynchronous GCS/BQ batch jobs | Batch API | Batch | `50%` off base; `95%` off stacked with cache |
| **Provisioned Throughput (PT)** | Committed GSUs (bypass via `X-Vertex-AI-LLM-Request-Type: shared`) | Default routed to reservation | `PROVISIONED_THROUGHPUT` | Per-model cached burndown below |

## 3. Provisioned Throughput Cached-Token Burndown & Unit Prices (`pricing.json`, `2026-11-24`)

| Model / Platform Resource | Input / Output (per 1M) | Cached Input Discount | Flex PayGo (`global`) | PT Cached Burndown Ratio | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | `\$0.25 / \$1.50` | `90%` (`\$0.025`) | Yes (`50%` off) | **`10:1` (`0.10`)** | `90%` GSU savings on cached prefix |
| `gemini-3.8-flash` | `\$0.75 / \$3.75` | `90%` (`\$0.075`) | Yes (`50%` off) | **`10:1` (`0.10`)** | Default workshop workhorse model |
| `gemini-4-argon` | `\$4.00 / \$20.00` | `90%` (`\$0.40`) | **No** | **`20:1` (`0.05`)** | `95%` GSU savings on cached prefix |
| `gemini-3.8-live` *(regional)* | `\$0.75 / \$3.75` text<br/>`\$3.00 / \$12.00` audio | `90%` | No | `10:1` (`0.10`) | Requires `GOOGLE_CLOUD_REGION=us-central1` |
| `gemini-embedding-2` | `\$0.15 / \$0.00` | N/A | No | `1:1` (`1.00`) | Multimodal embeddings (`l04_5`) |
| **Agent Platform Compute / Mem** | `\$0.085 / vCPU-hr`<br/>`\$0.009 / GiB-hr` | — | — | — | Idle compute unbilled; `15,000` Gateway calls / vCPU-hr |
| **Sessions & Memory Storage** | `\$0.30 / GiB-month` | — | — | — | Billed until explicitly purged (`infra/teardown.py`) |

## 4. Complete ADK `2.15.0` Built-In Plugin Catalog (`google.adk.plugins`)

Attach every plugin on `App(plugins=[...])` — NEVER `Runner(plugins=...)`.

| Plugin Class | Constructor Key Parameters | Production Purpose |
| :--- | :--- | :--- |
| **`ToolCallIntegrityPlugin`** *(New in 2.15.0)* | `secret_key: bytes \| Sequence[bytes]`, `allow_unstamped_calls=False`, `name='tool_call_integrity'` | HMAC-SHA256 stamps emitted `FunctionCall`s (`custom_metadata`, `v1:`) and verifies in `before_run_callback` & `before_tool_callback`; supports key rotation; raises `ToolCallIntegrityError` on tampering/replay |
| **`BigQueryAgentAnalyticsPlugin`** | `project_id`, `dataset_id`, `table_id=None` (defaults `"agent_events"`), `config=BigQueryLoggerConfig(...)`, `location='US'` | Streams 17-column telemetry via Storage Write API (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`); offloads payloads `> 500 KB` to `gcs_bucket_name` |
| **`ReflectAndRetryToolPlugin`** | `max_retries=3`, `throw_exception_if_retry_exceeded=True`, `tracking_scope=TrackingScope.INVOCATION`, `reflection_guidance=None` | Feeds structured tool failures back to the model for bounded self-correction |
| **`ReflectAndRetryModelPlugin`** | `max_retries=3`, `tracking_scope=TrackingScope.INVOCATION`, `on_model_errors=None` | Bounded recovery on transient model/schema errors |
| **`AutoTracingPlugin`** | `extra_scope_prefixes=()`, `tracer=None`, `max_repr_len=4096`, `max_recorded_yields=16`, `max_walk_depth=30` | Emits rich OTel spans across custom Python helpers automatically |
| **`ContextFilterPlugin`** | `num_invocations_to_keep=None`, `custom_filter=None`, `remove_amount=1` | Trims older invocations deterministically before model submission |
| **`GlobalInstructionPlugin`** | `global_instruction=''`, `name='global_instruction'` | Injects uniform enterprise policy instructions across every agent in the `App` |
| **`SaveFilesAsArtifactsPlugin`** | `attach_file_reference=True` | Auto-persists user-uploaded binary blobs into `ArtifactService` (`gs://`) |
| **`LoggingPlugin` / `DebugLoggingPlugin`** | `name=...` | Structured lifecycle logging (keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) |
| **`MultimodalToolResultsPlugin`** | `retention='next_model_call' \| 'session'` | Controls how long binary tool results remain in conversation history |
| **`ForceEscalationPlugin` / `ModelConsultObservabilityPlugin`** | Specialized escalation & consultation hooks | Enterprise routing telemetry and deterministic escalation triggers |

*Note:* `ModelArmorPlugin` lives in `google.adk.integrations.model_armor` (Cheatsheet 06), NOT `google.adk.plugins`.

## 5. `SkillToolset`, Skill Registry (Preview), and Sandboxes (`l03_3`–`l03_4`)

| Surface | Import / CLI | Key Configuration & Constraints |
| :--- | :--- | :--- |
| **`SkillToolset`** | `google.adk.tools.skill_toolset` | Progressive disclosure: `L1` summary -> `L2` `SKILL.md` -> `L3` `references/` loaded only when triggered |
| **Skill Registry (`v1alpha` Preview)** | `adk.dev/integrations/skills-registry/` | `private-` prefix; ZIP with root `SKILL.md`; lifecycle `DRAFT \| ACTIVE \| DISABLED \| DEPRECATED \| DECOMMISSIONED`; scan policies `ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED` |
| **`AgentEngineSandboxCodeExecutor`** *(Preview)* | `google.adk.code_executors` | gVisor microVM/container, up to `14`-day TTL; 5 types (`code_execution_environment`, `computer_use_environment`, `shell_environment`, `CustomContainerEnvironment`, `SandboxEnvironmentTemplate`); pairs with `EnvironmentToolset(environment=AgentEngineEnvironment(...))`; dry-run safe |
| **`CloudRunSandboxCodeExecutor`** | `google.adk.integrations.cloud_run` | **Stateless only** (`stateful=False`, `optimize_data_file=False`, `timeout_seconds=300`); deploy via `adk deploy cloud_run --with_cloud_run_sandbox` |

## 6. Copy-Paste Recipes: `App`, `ToolCallIntegrityPlugin`, `BigQueryLoggerConfig`, and Flex Headers

```python
from google.adk.agents import RunConfig
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App
from google.adk.apps.app import EventsCompactionConfig
from google.adk.plugins import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
    ReflectAndRetryToolPlugin,
    ToolCallIntegrityPlugin,
)
from google.genai import types

# 1. Production App wiring caching, compaction, HMAC key rotation & 17-column BQ telemetry
bq_cfg = BigQueryLoggerConfig(
    enabled=True,
    table_id="agent_events",
    gcs_bucket_name="your-project-adk-advanced",  # Offloads payloads > 500 KB
    enable_otel_correlation=True,
    batch_size=25,
    batch_flush_interval=2.0,
)

app = App(
    name="thelook_stage3_app",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(min_tokens=4096, ttl_seconds=1800, cache_intervals=10),
    events_compaction_config=EventsCompactionConfig(compaction_interval=6, overlap_size=2),
    plugins=[
        ToolCallIntegrityPlugin(secret_key=[new_secret_bytes, prev_secret_bytes], allow_unstamped_calls=False),
        BigQueryAgentAnalyticsPlugin(project_id=project_id, dataset_id="agent_analytics", config=bq_cfg),
        ReflectAndRetryToolPlugin(max_retries=2),
    ],
)

# 2. Flex PayGo on generate_content (requires GOOGLE_CLOUD_LOCATION=global + gemini-3.8-flash / 3.5-flash-lite)
flex_cfg = RunConfig(
    max_llm_calls=20,
    http_options=types.HttpOptions(
        headers={
            "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
            "X-Vertex-AI-LLM-Request-Type": "shared",
        }
    ),
)
```

## 7. Quick Troubleshooting Matrix

| Symptom | Root Cause | Immediate Fix |
| :--- | :--- | :--- |
| `trafficType` stays `ON_DEMAND` instead of `ON_DEMAND_FLEX` | Set `RunConfig.service_tier="flex"`, used regional endpoint, or targeted `gemini-4-argon` | Pass `X-Vertex-AI-LLM-Shared-Request-Type: flex` via `http_options`, set `GOOGLE_CLOUD_LOCATION=global`, and use `gemini-3.8-flash` or `gemini-3.5-flash-lite` |
| `ImportError: cannot import name 'EventsCompactionConfig' from 'google.adk.apps'` | Not re-exported from `google.adk.apps.__init__` in `2.15.0` | Import from `google.adk.apps.app` |
| `ToolCallIntegrityError` raised on session resume | Stored `FunctionCall` arguments altered or missing `v1:` HMAC stamp | Reject tampered session; rotate keys via `secret_key=[new_key, old_key]` during deployment |
| `cached_content_token_count == 0` on live turn | Prefix below `min_tokens` (`4096`) or dynamic timestamp injected at start of system prompt | Move volatile state/timestamps to the tail of the prompt and keep static schema prefix `>= 4096` tokens |
| Skill Registry `v1alpha` returns permission error | Project not allowlisted for Preview Skill Registry | Inspect labeled dry-run manifest locally (`tests/test_preview_manifests.py`) and verify `ENABLED_BLOCKING` scan rules |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
