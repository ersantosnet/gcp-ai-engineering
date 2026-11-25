# Lecture 03 — Context Engineering, Built-In Plugins, Sandboxes, and Consumption Tiers

- **Module Alignment:** `m03_context_engineering_and_extensibility`
- **Lessons Covered:** `l03_1_context_caching_and_compaction`, `l03_2_plugins_and_bigquery_agent_analytics`, `l03_3_agent_skills_and_skill_registry`, `l03_4_agent_sandbox_code_execution`, `l03_5_consumption_tiers_and_model_routing`
- **Google Cloud Services:** Vertex AI Context Caching (`GOOGLE_CLOUD_LOCATION=global`), Vertex AI PayGo (Standard / Flex / Priority) & Provisioned Throughput, BigQuery Storage Write API (`agent_analytics.agent_events`), Agent Registry Skills (`v1alpha` Preview), Agent Sandbox (Preview gVisor) & Cloud Run Sandbox
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 03](../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md) | [Deck 02](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)

## 1. Engineering Problem & Production Stakes

Once **TheLook Governed Data Agent** carries complete BigQuery schemas, regional tax and refund policies, multi-turn SQL troubleshooting history, and dynamic Python analysis, three production failure modes collide at scale:

1. **Quadratic Token Inflation and Unbounded GSU Consumption:** Every additional turn re-sends the entire static TheLook schema, policy handbook, and prior tool outputs. Under high traffic (`200` requests/sec with a `50,000`-token static prefix), uncached input burns `10,000,000` input tokens/sec — forcing massive over-provisioning of Vertex AI Provisioned Throughput GSUs or runaway PayGo bills. Worse, legacy samples hid broken caching behind synthetic `cached_content_token_count = 4096` mocks, and engineers regularly set `RunConfig(service_tier="flex")` expecting Flex PayGo on `generate_content`, unaware that `generate_content` silently ignores `service_tier`.
2. **Session-Store Tampering, Blind Telemetry, and Prompt Bloat:** When multi-turn agents pause across HITL confirmations or untrusted client hops, an altered `FunctionCall` argument stored in a session row can redirect a previously approved BigQuery query to a restricted table unless calls are cryptographically signed (`ToolCallIntegrityPlugin`). Meanwhile, dumping 25 domain playbooks into one giant system instruction degrades instruction adherence and wastes context tokens compared to progressive disclosure (`SkillToolset` L1/L2/L3), and failing to stream structured turns to BigQuery (`agent_events`) leaves FinOps and security teams blind.
3. **Host Compromise via Unsafe Code Execution:** Retail analysts frequently ask the agent to run cohort regressions, bootstrap confidence intervals, or pivot CSV extracts from BigQuery. Executing model-generated Python via `exec()` or `subprocess` inside the main agent container exposes ADC credentials, environment variables, and VPC endpoints directly to prompt injection. Production systems require kernel-level or microVM isolation (`AgentEngineSandboxCodeExecutor` gVisor or stateless `CloudRunSandboxCodeExecutor`).

Module 03 equips the Stage 3 agent with real Vertex AI context caching and compaction, the complete ADK `2.15.0` built-in plugin architecture (including `BigQueryAgentAnalyticsPlugin` and `ToolCallIntegrityPlugin`), progressive `SkillToolset` + Skill Registry scanning policies, isolated code sandboxes, and verified Vertex AI consumption tier routing.

## 2. Core Mental Model & First Principles

### Principle 1: Prefix Stability Governs Context Caching

Transformer KV-cache reuse requires **byte-for-byte prefix identity** from token 0 through the cache boundary (`min_tokens >= 4096` on Vertex AI explicit caching). Injecting a current timestamp, random request UUID, or volatile user state at the *start* of the system prompt invalidates the entire cached KV prefix on every single call.

```text
[ STATIC PREFIX (>= 4,096 tokens): System Charter + TheLook DDL + Policy Rules ]  <-- CACHED (90% off PayGo; 10:1 or 20:1 PT!)
[ COMPACTED SUMMARY: EventsCompactionConfig summary of turns 1..k-2 ]             <-- BOUNDED
[ VOLATILE SUFFIX: Recent turns + current timestamp + user prompt ]               <-- FRESH TOKENS
```

### Principle 2: App-Wide Plugins vs. Per-Agent Callbacks

Callbacks (`before_tool_callback`, `after_model_callback`) belong to one `LlmAgent` and protect domain-specific invariants (such as SQL table allowlists). **Plugins** (`google.adk.plugins.BasePlugin`) attach once on **`App(plugins=[...])`** (never deprecated `Runner(plugins=...)`) and intercept *every* agent, sub-agent, model call, tool call, and event across the entire invocation tree. Cross-cutting platform concerns — BigQuery analytics telemetry (`BigQueryAgentAnalyticsPlugin`), cryptographic function-call integrity (`ToolCallIntegrityPlugin`), automated retries (`ReflectAndRetryToolPlugin`), and Model Armor screening (`ModelArmorPlugin`) — belong at the `App` plugin layer.

### Principle 3: Cryptographic Tool-Call Integrity (`ToolCallIntegrityPlugin`)

ADK `2.15.0` introduces `ToolCallIntegrityPlugin` (`plugins/_tool_call_integrity_plugin.py`) to close an entire class of session-tampering and replay attacks:
1. When the model emits a `FunctionCall`, `on_event_callback` canonicalizes the call arguments as JSON (normalizing whole-number floats so JSON/SQLite/Firestore round-trips never break signatures), computes an HMAC-SHA256 digest with the active `secret_key`, and writes the `v1:` stamp into `custom_metadata`.
2. Before any resumed or confirmed tool executes, `before_run_callback` and `before_tool_callback` recompute and verify the HMAC against `secret_key` (supporting zero-downtime key rotation via `Sequence[bytes]`).
3. If an attacker or corrupted client modifies tool arguments — or injects an unstamped call while `allow_unstamped_calls=False` — the plugin immediately raises **`ToolCallIntegrityError(ValueError)`** before the tool runs.

### Principle 4: Progressive Disclosure & Untrusted Execution Isolation

- **Skills (`SkillToolset`):** Split domain knowledge into **L1** (name + 1-line summary visible in tool declarations), **L2** (`SKILL.md` loaded only when relevant), and **L3** (`references/` deep guides fetched on demand). In **Skill Registry (`v1alpha` Preview)**, enforce security scanning policies (`ENABLED_BLOCKING`) before promoting private ZIP bundles (`private-` prefix) from `DRAFT` to `ACTIVE`.
- **Sandboxes:** Treat all LLM-generated Python as untrusted code. Run stateful multi-step analyses inside **gVisor** microVMs (`AgentEngineSandboxCodeExecutor`, Preview, up to 14-day TTL) or stateless single-shot computations inside **`CloudRunSandboxCodeExecutor`** (`--with_cloud_run_sandbox`, `stateful=False`, `timeout_seconds=300`). Never use deprecated `VertexAiCodeExecutor` in ADK `2.15.0`.

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Per-Model Provisioned Throughput Burndown & PayGo Tier Math

Under **Vertex AI Provisioned Throughput (PT)**, cached input tokens do not burn committed GSUs at a `1:1` rate — instead, they burn down at a **model-specific cached burndown ratio** $r_{\text{model}}$ (`0.10` / `10:1` on Gemini 3.x models vs. `0.05` / `20:1` on Gemini 4 models):

```python
def effective_pt_input_tps(prefix_tokens: int, rps: int, burndown_ratio: float) -> float:
    """Compute effective input tokens/sec burning Provisioned Throughput GSUs."""
    return prefix_tokens * rps * burndown_ratio
```

For first-principles KV-cache memory layout and serving economics, review [`learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb`](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) and [`learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb`](../../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb).

### Worked Numerical Calculation (PT Burndown + PayGo Comparison, `pricing.json` `2026-11-24`)

**Part A — Provisioned Throughput Cached-Token Burndown (`50,000`-token static TheLook prefix × `200` RPS):**
1. **Uncached Baseline (`1:1` ratio):**
   - `50,000 tokens * 200 RPS * 1.00` = **`10,000,000` effective input TPS** burning GSUs continuously.
2. **Explicit Cache on Gemini 3.x (`gemini-3.8-flash`, `gemini-3.5-flash-lite` — `10:1` / `0.10` burndown ratio):**
   - `50,000 tokens * 200 RPS * 0.10` = **`1,000,000` effective input TPS** — a **`90%` reduction** in required input GSU capacity!
3. **Explicit Cache on Gemini 4 (`gemini-4-argon` — `20:1` / `0.05` burndown ratio):**
   - `50,000 tokens * 200 RPS * 0.05` = **`500,000` effective input TPS** — a **`95%` reduction** in required input GSU capacity!

**Part B — PayGo Input Token Unit Economics per 1M Input Tokens (`GOOGLE_CLOUD_LOCATION=global`):**

| Model (`pricing.json`, `2026-11-24`) | Standard PayGo | Flex PayGo (`50%` off, `global` only) | Explicit Cache (`90%` off) | Batch + Cache (`95%` off) | PT Cached Ratio |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`gemini-3.5-flash-lite`** | `\$0.25` | `\$0.125` | `\$0.025` | `\$0.0125` | `10:1` (`0.10`) |
| **`gemini-3.8-flash`** | `\$0.75` | `\$0.375` | `\$0.075` | `\$0.0375` | `10:1` (`0.10`) |
| **`gemini-4-argon`** | `\$4.00` | **Unsupported** | `\$0.400` | `\$0.2000` | `20:1` (`0.05`) |

Consider a nightly TheLook anomaly-sweep processing `100M` repeated prefix input tokens on `gemini-3.8-flash`: Standard PayGo costs **`\$75.00`**, Flex PayGo (`global`) cuts it in half to **`\$37.50`**, Explicit Context Caching cuts it `90%` to **`\$7.50`**, and Batch + Caching drops it to **`\$3.75`**.

| PayGo Request Header (`http_options`) | Required Location | Model Eligibility | Expected Response `trafficType` |
| :--- | :---: | :--- | :--- |
| *(None — default)* | `global` | All GA Gemini 3.x / 4 models | `ON_DEMAND` |
| `X-Vertex-AI-LLM-Shared-Request-Type: flex` | **`global` ONLY** | `gemini-3.8-flash`, `gemini-3.5-flash-lite` (NOT `gemini-4-argon`) | `ON_DEMAND_FLEX` (or `ON_DEMAND` if downgraded) |
| `X-Vertex-AI-LLM-Shared-Request-Type: priority` + `X-Vertex-AI-LLM-Request-Type: shared` | `global` or region | Supported PayGo models (bypasses PT) | `ON_DEMAND_PRIORITY` |

![Module 03: Provisioned Throughput Cached Burndown (10:1 vs 20:1) and PayGo Serving Tiers](../assets/03_pt_burndown_context_cache_and_paygo_tiers.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 `ContextCacheConfig` & `EventsCompactionConfig`

- **`ContextCacheConfig`** (`google.adk.agents.context_cache_config`):
  - `cache_intervals: int = 10` — number of invocations between cache refreshes.
  - `ttl_seconds: int = 1800` — explicit cache lifetime on Vertex AI (`30` min default; balance TTL storage fee against hit rate).
  - `min_tokens: int = 0` — always set `>= 4096` for Vertex AI explicit caching.
  - `create_http_options: types.HttpOptions | None = None`.
- **`EventsCompactionConfig`** (**`google.adk.apps.app`** — NOT re-exported from `google.adk.apps.__init__`!):
  - `summarizer: BaseEventsSummarizer | None = None`
  - `compaction_interval: int | None = None`
  - `overlap_size: int | None = None`
  - `token_threshold: int | None = None`
  - `event_retention_size: int | None = None`

### 4.2 Complete ADK `2.15.0` Built-In Plugin Catalog (`google.adk.plugins.__all__`)

`BasePlugin(name: str)` defines twelve lifecycle hooks (`on_user_message_callback`, `before_run_callback`, `on_event_callback`, `after_run_callback`, `before_agent_callback`, `after_agent_callback`, `before_model_callback`, `after_model_callback`, `on_model_error_callback`, `before_tool_callback`, `after_tool_callback`, `on_tool_error_callback`, plus `close`). ADK `2.15.0` ships these built-in plugins:

| Built-In Plugin | Verified Signature / Key Config | Production Responsibility |
| :--- | :--- | :--- |
| **`ToolCallIntegrityPlugin`** *(2.15.0)* | `(secret_key: bytes \| Sequence[bytes], *, allow_unstamped_calls=False, name='tool_call_integrity')` | HMAC-SHA256 stamps/verifies `FunctionCall`s (`v1:` in `custom_metadata`); supports key rotation; raises `ToolCallIntegrityError` |
| **`BigQueryAgentAnalyticsPlugin`** | `(project_id, dataset_id, table_id=None, config=BigQueryLoggerConfig(...), location='US')` | Streams 17-column rows into `agent_events` (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`); offloads `> 500 KB` blobs to `gcs_bucket_name`; supports `enable_otel_correlation`, `auto_schema_upgrade`, `create_views`, `event_allowlist`, `event_denylist`, `custom_tags` |
| **`ReflectAndRetryToolPlugin`** | `(max_retries=3, throw_exception_if_retry_exceeded=True, tracking_scope=TrackingScope.INVOCATION, *, reflection_guidance=None)` | Self-healing tool-error retry loop |
| **`ReflectAndRetryModelPlugin`** | `(max_retries=3, tracking_scope=TrackingScope.INVOCATION, on_model_errors=None)` | Bounded recovery for transient model or schema failures |
| **`AutoTracingPlugin`** | `(*, extra_scope_prefixes=(), tracer=None, max_repr_len=4096, max_recorded_yields=16, max_walk_depth=30)` | Automatically instruments helper functions with OTel spans |
| **`ContextFilterPlugin`** | `(num_invocations_to_keep=None, custom_filter=None, remove_amount=1)` | Deterministic invocation window trimming |
| **`GlobalInstructionPlugin`** | `(global_instruction='', name='global_instruction')` | App-wide system policy prefix across all agents |
| **`SaveFilesAsArtifactsPlugin`** | `(*, attach_file_reference=True)` | Persists uploaded blobs to `ArtifactService` (`gs://`) automatically |
| **`LoggingPlugin` / `DebugLoggingPlugin`** | `(name=...)` | Structured lifecycle logging |
| **`MultimodalToolResultsPlugin`** | `(retention='next_model_call' \| 'session')` | Bounds binary tool payload retention in model context |
| **`ForceEscalationPlugin` / `ModelConsultObservabilityPlugin`** | Specialized escalation & consultation telemetry | Deterministic escalation hooks and consultation metrics |

### 4.3 `SkillToolset`, Skill Registry, Sandboxes & Consumption Tier Headers

- **`SkillToolset` (`google.adk.tools.skill_toolset`):** Loads local or Skill Registry (`v1alpha` Preview) ZIP bundles containing root `SKILL.md` (`private-` prefix for org-private skills; lifecycle `DRAFT`, `ACTIVE`, `DISABLED`, `DEPRECATED`, `DECOMMISSIONED`; security scan policies `ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED`).
- **Sandboxes:**
  - `AgentEngineSandboxCodeExecutor` (`google.adk.code_executors`, Preview): gVisor microVM/container, up to 14-day TTL; 5 platform types (`code_execution_environment`, `computer_use_environment`, `shell_environment`, `CustomContainerEnvironment`, `SandboxEnvironmentTemplate`), paired with `EnvironmentToolset(environment=AgentEngineEnvironment(...))`.
  - `CloudRunSandboxCodeExecutor` (`google.adk.integrations.cloud_run`, GA): **stateless only** (`stateful=False`, `optimize_data_file=False`, `timeout_seconds=300`), deployed with `adk deploy cloud_run --with_cloud_run_sandbox`.
- **Consumption Tier Routing Trap:** `RunConfig.service_tier` applies **only** on the interactions API path and is ignored by `generate_content`. For Vertex AI `generate_content`, supply HTTP headers via `types.HttpOptions(headers={"X-Vertex-AI-LLM-Shared-Request-Type": "flex" | "priority", "X-Vertex-AI-LLM-Request-Type": "shared"})`, pin `GOOGLE_CLOUD_LOCATION=global` for Flex on `gemini-3.8-flash` / `gemini-3.5-flash-lite` (never `gemini-4-argon`), and assert response **`trafficType`** (`ON_DEMAND_FLEX`, `ON_DEMAND_PRIORITY`, or `ON_DEMAND`).

## 5. Google Cloud Reference Architecture & Dataflow

```mermaid
flowchart TD
    USER["TheLook Analyst Turn"] --> APP["ADK 2.15.0 App<br/>ContextCacheConfig + EventsCompactionConfig<br/>ToolCallIntegrityPlugin (HMAC) + BigQueryAgentAnalyticsPlugin"]

    APP -->|"L1 -> L2 -> L3"| SKILL["SkillToolset + Skill Registry (v1alpha Preview)<br/>Scan Policy: ENABLED_BLOCKING"]
    APP -->|"Isolated Python"| SBOX["Sandbox Execution<br/>AgentEngineSandbox (gVisor 14d TTL, Preview)<br/>OR CloudRunSandbox (stateless GA)"]

    subgraph VertexServing["Vertex AI Serving Tiers (GOOGLE_CLOUD_LOCATION=global)"]
        CACHE["Vertex Explicit Context Cache<br/>(90% PayGo discount; 10:1 / 20:1 PT)"]
        TIERS["Standard PayGo · Flex PayGo (global, 3.x)<br/>Priority PayGo · Provisioned Throughput"]
    end

    subgraph Telemetry["Analytics & Storage Plane (infra/main.tf, us-central1)"]
        BQ["BigQuery agent_analytics.agent_events<br/>(17 cols, 7d table expiration, PARTITION DATE)"]
        GCS["UBLA+PAP GCS Bucket (PROJECT-adk-advanced)<br/>(&gt;500 KB payload offload, 7d lifecycle)"]
    end

    APP --> CACHE
    CACHE --> TIERS
    APP -->|"Storage Write API"| BQ
    APP -->|"Blobs &gt; 500 KB"| GCS
```

### HMAC Integrity, Context Cache & Analytics Sequence

```mermaid
sequenceDiagram
    participant App as ADK App (ContextCache + Plugins)
    participant Vertex as Vertex AI Gemini (global)
    participant HMAC as ToolCallIntegrityPlugin
    participant Sbox as gVisor / Cloud Run Sandbox
    participant BQ as BigQuery agent_events

    App->>Vertex: Send static prefix (cache hit) + Flex/Priority headers
    Vertex-->>App: FunctionCall + usage_metadata (cached_content_token_count, trafficType)
    App->>HMAC: on_event_callback -> HMAC-SHA256 canonical JSON -> v1: stamp
    App->>BQ: Buffer structured telemetry row (ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)
    App->>HMAC: before_tool_callback -> verify v1: stamp against rotated keys
    alt Valid HMAC signature
        HMAC-->>App: Verified
        App->>Sbox: Execute isolated Python over BigQuery extract (zero host creds)
        Sbox-->>App: Computed cohort dataframe summary
        App->>BQ: Flush PyArrow batch via Storage Write API
    else Tampered arguments or missing stamp
        HMAC-->>App: Raise ToolCallIntegrityError (abort before execution)
    end
```

### Platform Sandbox Types (`AgentEngineSandboxCodeExecutor` Preview)

Google Cloud Agent Sandbox supports five isolated execution environments via `EnvironmentToolset(environment=AgentEngineEnvironment(...))`:

| Sandbox Environment Type | Isolation & Persistence | Ideal Enterprise Use Case |
| :--- | :--- | :--- |
| `code_execution_environment` | Ephemeral or 14-day TTL gVisor Python runtime | Multi-step Pandas/NumPy cohort analysis over BigQuery extracts |
| `shell_environment` | Isolated POSIX shell with no host credentials | Controlled CLI diagnostics and log parsing |
| `computer_use_environment` | Sandboxed virtual desktop & browser viewport | Automated UI testing and legacy web portal interaction |
| `CustomContainerEnvironment` | Custom Artifact Registry container inside gVisor | Domain-specific wheels (`scipy`, `statsmodels`, proprietary parsers) |
| `SandboxEnvironmentTemplate` | Reusable pre-warmed sandbox specification | Sub-second cold-start pools across multi-tenant analyst fleets |

## 6. Annotated Production Code Walkthrough

### 6.1 `App` Wiring Context Cache, Compaction, `ToolCallIntegrityPlugin`, and `BigQueryAgentAnalyticsPlugin` (`l03_1`–`l03_2`)

```python
import os
from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App
from google.adk.apps.app import EventsCompactionConfig
from google.adk.models.google_llm import Gemini
from google.adk.plugins import (
    BasePlugin,
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
    ReflectAndRetryToolPlugin,
    ToolCallIntegrityPlugin,
)
from google.genai import types

# Rotate HMAC keys cleanly via Secret Manager without breaking in-flight sessions
ACTIVE_HMAC_KEY = os.environ["ADK_TOOL_HMAC_KEY_CURRENT"].encode("utf-8")
PREV_HMAC_KEY = os.environ.get("ADK_TOOL_HMAC_KEY_PREVIOUS", "").encode("utf-8")
hmac_keys = [k for k in (ACTIVE_HMAC_KEY, PREV_HMAC_KEY) if k]


class TierBudgetAuditPlugin(BasePlugin):
    """Example custom BasePlugin tracking per-invocation LLM turn counts across all sub-agents."""

    def __init__(self, name: str = "tier_budget_audit") -> None:
        super().__init__(name=name)
        self.model_calls: int = 0

    async def after_model_callback(self, *, callback_context, llm_response):
        self.model_calls += 1
        return None


bq_logger_cfg = BigQueryLoggerConfig(
    enabled=True,
    table_id="agent_events",  # Canonical 17-column BigQuery Agent Analytics table name
    gcs_bucket_name=os.environ.get("ADK_ARTIFACTS_BUCKET"),
    enable_otel_correlation=True,
    batch_size=25,
    batch_flush_interval=2.0,
)

analyst_agent = LlmAgent(
    name="thelook_context_analyst",
    model=Gemini(model="gemini-3.8-flash", client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")}),
    instruction=STATIC_THELOOK_SCHEMA_AND_POLICY_PREFIX,  # Keep >= 4,096 tokens & 100% static!
    tools=[run_readonly_thelook_sql],
)

app = App(
    name="thelook_extensible_app",
    root_agent=analyst_agent,
    context_cache_config=ContextCacheConfig(min_tokens=4096, ttl_seconds=1800, cache_intervals=10),
    events_compaction_config=EventsCompactionConfig(compaction_interval=6, overlap_size=2),
    plugins=[
        TierBudgetAuditPlugin(),
        ToolCallIntegrityPlugin(secret_key=hmac_keys, allow_unstamped_calls=False),
        BigQueryAgentAnalyticsPlugin(
            project_id=os.environ["GOOGLE_CLOUD_PROJECT"],
            dataset_id="agent_analytics",
            config=bq_logger_cfg,
        ),
        ReflectAndRetryToolPlugin(max_retries=2),
    ],
)
```

### 6.2 Verified PayGo Header Routing & `trafficType` Assertion (`l03_5`)

```python
def build_paygo_run_config(tier: str = "flex") -> RunConfig:
    """Route generate_content via Vertex PayGo HTTP headers (NOT RunConfig.service_tier)."""
    if tier not in {"standard", "flex", "priority"}:
        raise ValueError(f"Unsupported PayGo tier: {tier!r}")
    headers = {}
    if tier in {"flex", "priority"}:
        headers["X-Vertex-AI-LLM-Shared-Request-Type"] = tier
        headers["X-Vertex-AI-LLM-Request-Type"] = "shared"
    return RunConfig(
        max_llm_calls=20,
        http_options=types.HttpOptions(headers=headers) if headers else None,
        labels={"workshop": "google-adk-advanced", "serving_tier": tier},
    )

# Inspect response usage_metadata after turn completes:
#   cached_tokens = getattr(event.usage_metadata, "cached_content_token_count", 0) or 0
#   traffic_type = getattr(event.usage_metadata, "traffic_type", "ON_DEMAND")
# Expect "ON_DEMAND_FLEX" on global gemini-3.8-flash / gemini-3.5-flash-lite.
```

### 6.3 Progressive `SkillToolset`, Skill Registry Bundle Layout & Sandbox Pairing (`l03_3`–`l03_4`)

A valid Skill Registry (`v1alpha` Preview) package zips a root `SKILL.md` (with `private-` skill ID prefix for internal registries) plus optional `references/` files loaded only at L3:

```text
private-thelook-cohort-skill.zip
├── SKILL.md                          # L1 YAML frontmatter summary + L2 procedural steps
└── references/
    └── margin_definitions.md         # L3 deep reference fetched only on demand
```

```python
from pathlib import Path
from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor
from google.adk.tools.skill_toolset import SkillToolset, load_skill_from_dir

# Load L1/L2/L3 TheLook forecasting skill progressively (zero prompt bloat until invoked)
forecast_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "thelook_cohort_skill")
skill_toolset = SkillToolset(skills=[forecast_skill])

# Stateless GA Cloud Run Sandbox (or AgentEngineSandboxCodeExecutor Preview with dry-run fallback)
sandbox_executor = CloudRunSandboxCodeExecutor(
    stateful=False,
    optimize_data_file=False,
    timeout_seconds=300,
)
```

### 6.4 Auditing Cache Hit Ratio and Latency in BigQuery `agent_events`

Once `BigQueryAgentAnalyticsPlugin` streams events into `agent_analytics.agent_events`, FinOps engineers validate explicit cache hit ratios and p95 latencies directly in SQL using `APPROX_QUANTILES`:

```sql
SELECT
  agent,
  COUNTIF(event_type = 'LLM_RESPONSE') AS llm_turns,
  APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)] AS p95_ms,
  SUM(CAST(JSON_VALUE(content_parts, '$[0].cached_tokens') AS INT64)) AS total_cached_tokens
FROM `your-gcp-project-id.agent_analytics.agent_events`
WHERE DATE(timestamp) >= CURRENT_DATE() - 7
GROUP BY agent
ORDER BY llm_turns DESC;
```

### 6.5 Default 17-Column `agent_events` Schema & Compaction Tuning Guide

`BigQueryAgentAnalyticsPlugin` auto-provisions `agent_events` with `PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`. Understanding the core columns prevents downstream Looker Studio and Governance Studio (`/events`) schema drift:

| Column Group | Canonical Columns in `agent_events` | Governance & FinOps Usage |
| :--- | :--- | :--- |
| **Temporal & Partitioning** | `timestamp`, `invocation_id`, `session_id` | Partition pruning (`WHERE DATE(timestamp) >= ...`) keeps dashboard queries under `10 MB` |
| **Actor & Classification** | `event_type`, `agent`, `user_id` | Clustering keys for fast per-agent error rates and per-tenant audit trails |
| **OTel Correlation** | `trace_id`, `span_id`, `parent_span_id` | Joins BigQuery rows directly to Cloud Trace spans (`enable_otel_correlation=True`) |
| **Payload & Offload** | `content`, `content_parts`, `attributes`, `error_message` | Offloads payloads `> 500 KB` automatically to `gcs_bucket_name` (UBLA+PAP, 7-day lifecycle) |
| **Performance & Metadata** | `latency_ms`, `status`, `custom_tags`, `event_id` | Powers `APPROX_QUANTILES` p50/p95 SLO tracking and serving-tier attribution |

**`EventsCompactionConfig` Tuning Rules (`google.adk.apps.app`):**
1. **Set `compaction_interval` to `5`–`8` turns** on interactive analytical sessions so summarization runs infrequently enough to keep context cache hits high (`cache_intervals=10`) while preventing unbounded context creep.
2. **Keep `overlap_size >= 2`** so the most recent tool query and its returned BigQuery slice stay verbatim after older turns compress.
3. **Never compact across an active HITL pause:** Allow Turn 2 confirmation payloads to resolve before compacting the interrupted invocation window.
4. **Always pair with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`** so compacted summaries and raw customer records stay excluded from default telemetry spans.

### 6.6 Skill Registry Lifecycle & Security Scanning Policies (`l03_3`, `v1alpha` Preview)

Before promoting any internal `private-` skill ZIP bundle into production, Agent Registry evaluates automated security scans according to the configured enforcement policy:

| Lifecycle State / Scan Policy | Allowed Runtime Behavior | Recommended Environment |
| :--- | :--- | :--- |
| **`DRAFT` -> `ACTIVE`** | Only `ACTIVE` revisions resolve via `SkillToolset` in production | Standard promotion pipeline |
| **`DISABLED` / `DEPRECATED` / `DECOMMISSIONED`** | Blocks new bindings or warns callers during deprecation window | Controlled retirement |
| **`ENABLED_BLOCKING`** | Rejects skill activation automatically on high-severity findings | Production cohorts (default workshop manifest) |
| **`ENABLED_NONBLOCKING`** | Logs scan findings into observability without blocking activation | Staging & dry-run onboarding |
| **`DISABLED`** | Skips automated security scan (audit exception required) | Isolated local prototyping only |

### 6.7 Pre-Production Verification Checklist (`l03_1`–`l03_5`)

- Confirm `ContextCacheConfig` reports genuine `cached_content_token_count > 0` on repeated live Vertex AI turns (and `0` in `--offline` mode — never synthetic `4096`).
- Confirm `ToolCallIntegrityPlugin` rejects mutated `FunctionCall` arguments with `ToolCallIntegrityError` and supports two-key rotation (`[new_key, old_key]`).
- Confirm `l03_5` asserts response `trafficType == "ON_DEMAND_FLEX"` on `global` `gemini-3.8-flash` and never sends Flex requests to `gemini-4-argon`.
- Confirm `AgentEngineSandboxCodeExecutor` (Preview) degrades cleanly to a labeled dry-run manifest when a project is not allowlisted, while `CloudRunSandboxCodeExecutor` validates stateless execution (`stateful=False`, `timeout_seconds=300`).

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **Flex PayGo silently ignored (`l03_5` Break-It)** | Response `trafficType` stays `ON_DEMAND` despite `service_tier="flex"` | `RunConfig.service_tier` applies only on the interactions API, OR targeted regional endpoint, OR used `gemini-4-argon` | Pass `X-Vertex-AI-LLM-Shared-Request-Type: flex` via `http_options`, set `GOOGLE_CLOUD_LOCATION=global`, and use `gemini-3.8-flash` / `gemini-3.5-flash-lite` |
| **Zero cached tokens on live turn (`l03_1` Break-It)** | `cached_content_token_count == 0` on repeated queries | Dynamic timestamp placed at start of system instruction OR prefix `< 4,096` tokens | Move volatile state to prompt tail and keep static schema prefix `>= 4,096` tokens |
| **`ImportError` on `EventsCompactionConfig`** | `cannot import name 'EventsCompactionConfig' from 'google.adk.apps'` | Not re-exported from `google.adk.apps.__init__` in `2.15.0` | Import from `google.adk.apps.app` |
| **`ToolCallIntegrityError` on resumed session (`l03_2` Break-It)** | Execution halts before tool runs | Tampered `FunctionCall` args in session store, missing `v1:` stamp, or old key removed too early | Reject tampered sessions; pass `[new_key, old_key]` during key rotation |
| **Analytics table mismatch** | Looker / Governance Studio `/events` finds no rows | Configured a non-default custom table name instead of canonical `table_id` | Keep default `table_id="agent_events"` (17 columns) |
| **Preview allowlist denial (`l03_3`, `l03_4`)** | Skill Registry `v1alpha` or Agent Sandbox returns permission error | Project not allowlisted for Preview surface | Fall back cleanly to labeled dry-run manifest validation (verified in `tests/test_preview_manifests.py`) |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Capability Need | Recommended Solution | Key Trade-Off & Guardrail |
| :--- | :--- | :--- |
| **Reduce repeated prompt costs on PayGo** | `ContextCacheConfig(min_tokens=4096)` (`90%` off) | Keep static prefix immutable; watch TTL storage fee if QPS is tiny |
| **Reduce committed GSU burn at scale** | Explicit cache + Provisioned Throughput (`10:1` 3.x / `20:1` Argon) | Verify cache hit ratio in `agent_events` before downsizing GSUs |
| **Cut async / batch-tolerant PayGo bill by 50%** | Flex PayGo headers on `global` (`gemini-3.8-flash`) | Higher tail latency; never assign `gemini-4-argon` to Flex |
| **Multi-step stateful Python analysis** | `AgentEngineSandboxCodeExecutor` (gVisor Preview, 14d TTL) | Preview dry-run fallback when non-allowlisted |
| **Stateless single-shot Python execution** | `CloudRunSandboxCodeExecutor` (`--with_cloud_run_sandbox`) | GA stateless (`stateful=False`, `timeout_seconds=300`) |

- **Telemetry Privacy:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, enable `agent_analytics` 7-day table expiration (`infra/main.tf`), and offload blobs `> 500 KB` to the UBLA+PAP artifacts bucket (`7-day` lifecycle).
- **Skill Supply Chain:** Require `ENABLED_BLOCKING` Skill Registry scanning before marking any private skill `ACTIVE`.
- **Zero-Orphan Teardown:** `adk_lab.teardown` deletes active Vertex AI context caches and temporary BigQuery tables automatically after every live demo unless `--keep` is passed.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **PT Cached Burndown Sizing:** An enterprise agent sends a `60,000`-token static prefix at `100` RPS (`6,000,000` raw input TPS). Compute effective PT input burndown TPS on `gemini-3.8-flash` (`10:1`) vs. `gemini-4-argon` (`20:1`).

<details>
<summary>Worked Solution</summary>

- Raw uncached input TPS: `60,000 * 100 = 6,000,000` TPS.
- **`gemini-3.8-flash` (`0.10` ratio):** `6,000,000 * 0.10 = 600,000` effective TPS (`90%` GSU savings).
- **`gemini-4-argon` (`0.05` ratio):** `6,000,000 * 0.05 = 300,000` effective TPS (`95%` GSU savings).

</details>

2. **Flex PayGo Debugging:** A developer sets `RunConfig(service_tier="flex")` against `gemini-4-argon` in `us-central1` and complains their bill did not drop by `50%`. Identify all three bugs.

<details>
<summary>Worked Solution</summary>

1. `RunConfig.service_tier` works only on the interactions API; `generate_content` requires `http_options` header `X-Vertex-AI-LLM-Shared-Request-Type: flex`.
2. Flex PayGo requires **`GOOGLE_CLOUD_LOCATION=global`**, not regional `us-central1`.
3. `gemini-4-argon` does **not** support Flex PayGo — switch to `gemini-3.8-flash` or `gemini-3.5-flash-lite` and assert `trafficType == "ON_DEMAND_FLEX"`.

</details>

3. **Zero-Downtime Key Rotation with `ToolCallIntegrityPlugin`:** How do you rotate the HMAC secret key on a production deployment without breaking suspended HITL sessions that were stamped by the previous revision?

<details>
<summary>Worked Solution</summary>

Pass a sequence of keys `ToolCallIntegrityPlugin(secret_key=[new_secret_bytes, previous_secret_bytes], allow_unstamped_calls=False)`. The plugin stamps all newly emitted `FunctionCall`s with the first key (`new_secret_bytes`) while verifying resumed calls against any key in the sequence until old sessions drain.

</details>

4. **Sandbox Selection:** Why must you avoid `VertexAiCodeExecutor` in ADK `2.15.0`, and when should you pick `CloudRunSandboxCodeExecutor` over `AgentEngineSandboxCodeExecutor`?

<details>
<summary>Worked Solution</summary>

`VertexAiCodeExecutor` is deprecated in ADK `2.15.0` (and its warning fails the non-appendix deprecation gate). Choose `CloudRunSandboxCodeExecutor` (`stateful=False`, `--with_cloud_run_sandbox`) when you need GA stateless single-shot execution with Cloud Run ops; choose `AgentEngineSandboxCodeExecutor` (Preview gVisor, up to 14-day TTL) when multi-turn workflows need persistent workspace files across tool calls.

</details>

### Official References & Go Deeper

- [ADK Context Caching Guide](https://adk.dev/context/caching/)
- [ADK Event Compaction Guide](https://adk.dev/context/compaction/)
- [Vertex AI Context Caching Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)
- [ADK Plugins Guide](https://adk.dev/plugins/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [Agent Registry: Scan Skills](https://docs.cloud.google.com/agent-registry/scan-skills)
- [ADK Agent Runtime Code Execution](https://adk.dev/integrations/code-exec-agent-runtime/)
- [Vertex AI Flex PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/flex-paygo)
- [Vertex AI Priority PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/priority-paygo)
- [Vertex AI Provisioned Throughput Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/overview)
- **First-Principles Learning Track:** [`learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb`](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) · [`learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb`](../../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb)
- **Standalone Reference Apps:** [`demos/adk-context-caching/README.md`](../../../demos/adk-context-caching/README.md) · [`demos/vertex-consumption-options/README.md`](../../../demos/vertex-consumption-options/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
