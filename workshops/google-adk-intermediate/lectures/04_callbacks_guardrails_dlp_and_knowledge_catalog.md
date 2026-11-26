# Lecture 04: Callbacks, Guardrails, Cloud DLP, and Knowledge Catalog

- **Module Alignment:** `m04_callbacks_and_guardrails/`
- **Lessons Covered:** `l04_1_agent_lifecycle_callbacks`, `l04_2_tool_guardrails`, `l04_3_model_callbacks_and_response_cache`, `l04_4_event_actions_and_state_deltas`, `l04_5_metadata_first_guardrails_with_knowledge_catalog`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (`adk_workshop` copied tables & `thelook_ecommerce`), Sensitive Data Protection (Cloud DLP), Knowledge Catalog (formerly Dataplex Universal Catalog), Cloud Logging
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 04](../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) | [Cheatsheet 03](../cheatsheets/03_callbacks_return_semantics_and_guardrails.md) | [Deck 02](../slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md)

> [!IMPORTANT]
> **Repository Architecture Rule (DLP-Before-Model-Armor):** This repository runs **Cloud DLP PII de-identification inside `after_tool_callback` BEFORE downstream Model Armor screening or LLM synthesis**, guaranteeing that raw emails, phone numbers, SSNs, and payment card numbers are replaced with `[INFO_TYPE]` placeholders before safety classification or audit logging. This ordering is an explicit **repository engineering standard**, not a requirement of the Model Armor API.

## 1. Engineering Problem & Production Stakes

System prompt instructions such as *"never run `DELETE`, never query PII customer tables, and never echo email addresses"* fail the moment a user prompt, retrieved document, or SQL error message nudges the model off-script. In enterprise analytics workloads like Stage 2 of the **TheLook analyst** scenario, relying on prompt instructions for security creates five unacceptable production risks:

1. **Uncontrolled execution during incidents (`l04_1`):** Without an agent-level interception hook, teams cannot enforce a zero-token maintenance lock or guarantee uniform structured JSON audit logs (`agent_start`, `agent_end`, `duration_sec`) across every agent invocation in Google Cloud Logging.
2. **Destructive SQL and raw PII exposure (`l04_2`):** An LLM given a BigQuery tool can emit `DELETE FROM finance_private.payroll` or return customer contact emails (`ops-lead@thelook-example.com`) verbatim into the model's context window and response stream, causing PII exposure across logs and downstream consumers.
3. **Unbounded prompt size and repeated FAQ spend (`l04_3`):** Giant pasted inputs bloat token bills, while deterministic internal SLA or health-check questions burn Gemini latency and money on every call.
4. **Wasted synthesis turns on raw data dumps (`l04_4`):** When a tool already returns the exact JSON KPI payload requested by a downstream caller, forcing a second LLM summarization turn doubles latency and risks numeric hallucination.
5. **Hardcoded table denylists that drift out of date (`l04_5`):** Maintaining a Python list of restricted table names breaks every time data engineers publish a new customer table. Production governance must inspect centralized **Knowledge Catalog** sensitivity metadata (`adk-data-sensitivity`) *before* BigQuery executes a single scan.

Module 04 builds deterministic, code-enforced interception pipelines around `LlmAgent` using ADK `2.15.0`'s eight callback hooks, `EventActions`, Cloud Logging, Cloud DLP, and Knowledge Catalog.

## 2. Core Mental Model & First Principles

Every `LlmAgent` turn flows through a deterministic **onion of eight interception hooks**. Understanding the exact **short-circuit contract** of each hook turns ad-hoc safety checks into clean, composable middleware:

- **Return `None` -> proceed to the next hook or underlying operation.**
- **Return a typed replacement object (`Content`, `LlmResponse`, or `dict`) -> short-circuit immediately.** The underlying agent, Gemini model call, or tool function NEVER runs (for `before_*` hooks), or its raw output is replaced cleanly before reaching the next stage (for `after_*` hooks).
- **Callback lists run left to right:** Passing `before_tool_callback=[enforce_catalog_sensitivity, guard_sql_before_tool]` runs Knowledge Catalog metadata inspection first and stops immediately on the first non-`None` block dictionary.

### Ordering Guardrails by Cost and Risk (Fast Fail-Closed Funnel)

Place the cheapest, highest-confidence deterministic gates at the outer edges of the turn:

1. `before_agent_callback` (`< 1 ms`): Check `maintenance_mode` and emit `agent_start` to Cloud Logging.
2. `before_model_callback` (`< 2 ms`): Enforce `MAX_PROMPT_CHARS = 2000` and serve exact local cache hits (`0` model tokens).
3. `before_tool_callback` (`3–12 ms`): Enforce read-only SQL allowlists and inspect Knowledge Catalog `adk-data-sensitivity` aspects *before* BigQuery touches any table.
4. `after_tool_callback` (`~75 ms`): Run Cloud DLP `deidentify_content` (`adk-thelook-pii-deid`) to redact PII infoTypes *before* the tool dictionary enters Gemini synthesis or downstream Model Armor screening (**repository DLP-before-Model-Armor rule**).
5. `after_model_callback` & `after_agent_callback`: Capture real `usage_metadata` and emit `agent_end` with `last_run_duration_sec` while keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

### Why Knowledge Catalog Requires Copied Tables in `adk_workshop` (`l04_5`)

BigQuery public tables under `bigquery-public-data.thelook_ecommerce` are externally owned read-only assets; your Google Cloud project cannot attach custom Knowledge Catalog aspects to them. Therefore, `infra/bootstrap.py --apply` copies two compact 500-row slices into `<project>.adk_workshop` with 7-day automatic table expiration:

- `adk_workshop.thelook_orders_copy` -> tagged with `adk-data-sensitivity`: `{"classification": "INTERNAL", "pii_columns": ""}` (allowed).
- `adk_workshop.thelook_users_copy` -> tagged with `adk-data-sensitivity`: `{"classification": "RESTRICTED_PII", "pii_columns": "email,first_name,last_name"}` (blocked pre-SQL!).

## 3. Intuition & One Worked Example

Short-circuiting disallowed queries and repetitive SLA prompts saves both wall-clock latency and real Gemini token dollars.

### Operational Math: Local Cache Cost Curve and Pre-Tool Block Latency

Let $C_0 = 3.90$ USD be the baseline `gemini-3.8-flash` spend per `1,000` analytical prompts (`adk_lab/pricing.json` at `\$0.75/1M` input and `\$3.75/1M` output tokens), and let $h \in [0, 1]$ be the exact-match hit rate of a `before_model_callback` local response cache (`l04_3`). Because cache hits return an `LlmResponse` before contacting Vertex AI (`0` tokens billed):

$$C_{\text{eff}}(h) = C_0 \cdot (1 - h), \qquad \text{Savings}(h) = C_0 \cdot h$$

At a `60%` local cache hit rate ($h = 0.60$) for repeated SLA, glossary, and health-check questions, effective model spend drops from `\$3.90` to `\$1.56` per `1,000` prompts (`\$2.34` saved), while median latency on cached turns collapses from `~900 ms` to `< 2 ms`.

```python
base_usd_per_1k = 3.90
for hit_pct in (0, 20, 40, 60, 80):
    eff = base_usd_per_1k * (1.0 - hit_pct / 100.0)
    saved = base_usd_per_1k - eff
    print(f"hit_rate={hit_pct:2d}% -> effective=${eff:.2f}/1K, saved=${saved:.2f}/1K")
```

### Concrete TheLook Worked Example Table

Compare latency, BigQuery scan impact, and PII safety across all four paths in Module 04:

| Request Path | Controlling Hook | Latency | BigQuery Scan | Raw PII Reaching LLM | Outcome |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Preview `adk_workshop.thelook_users_copy` (`l04_5`) | `before_tool_callback` (Knowledge Catalog) | `~12 ms` | `0 B` | **None** | Blocked (`catalog_blocked=True`) |
| `DELETE FROM finance_private.payroll` (`l04_2`) | `before_tool_callback` (SQL allowlist) | `~3 ms` | `0 B` | **None** | Blocked (`tools_blocked=["query_thelook_orders"]`) |
| Query `adk_workshop.thelook_orders_copy` (`l04_2`) | `after_tool_callback` (Cloud DLP) | `~485 ms` | `<= 100 MB` | **None** (`[EMAIL_ADDRESS]`) | Allowed & masked (`dlp_masked=True`) |
| `"thelook sla"` repeated FAQ (`l04_3`) | `before_model_callback` (local cache) | `< 2 ms` | `0 B` | **None** | Served with `0` tokens (`local_cache_hits += 1`) |

For foundational threat-modeling frameworks and guardrail classifier design, review [`../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb`](../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) and [`../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb`](../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb).

## 4. ADK `2.15.0` Internals & Source Contract

Every callback signature, return type, and `EventActions` field below was verified directly against `google-adk==2.15.0` (`google/adk/agents/llm_agent.py` and `google/adk/events/event_actions.py`).

### Complete Eight-Callback Matrix (`agents/llm_agent.py`)

| Callback Parameter on `LlmAgent` | Exact Signature | Non-`None` Short-Circuit Effect |
| :--- | :--- | :--- |
| `before_agent_callback` | `(callback_context: Context) -> types.Content \| None` | Skips agent execution and emits returned `Content` (`l04_1` maintenance lock) |
| `after_agent_callback` | `(callback_context: Context) -> types.Content \| None` | Appends/overrides final agent output (`l04_1` returns `None` after Cloud Logging) |
| `before_model_callback` | `(callback_context: Context, llm_request: LlmRequest) -> LlmResponse \| None` | Skips Gemini call and returns `LlmResponse` (`l04_3` prompt cap & local cache) |
| `after_model_callback` | `(callback_context: Context, llm_response: LlmResponse) -> LlmResponse \| None` | Replaces model output (`l04_3` records `usage_metadata` and returns `None`) |
| `on_model_error_callback` | `(callback_context: Context, llm_request: LlmRequest, error: Exception) -> LlmResponse \| None` | Recovers from model API exception by returning fallback `LlmResponse` |
| `before_tool_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context) -> dict[str, Any] \| None` | Skips tool execution and feeds returned `dict` to the LLM (`l04_2`, `l04_5`) |
| `after_tool_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context, tool_response: dict[str, Any]) -> dict[str, Any] \| None` | Replaces raw tool result with DLP-masked `dict` (`l04_2`) |
| `on_tool_error_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context, error: Exception) -> dict[str, Any] \| None` | Recovers from tool exception with structured error `dict` |

### `EventActions` Internals and the `skip_summarization` Trap (`events/event_actions.py`)

Key fields on `EventActions` include `skip_summarization`, `state_delta`, `artifact_delta`, `transfer_to_agent`, `transfer_reason`, `escalate`, `requested_tool_confirmations`, `route`, `rewind_before_invocation_id`, and `set_model_response`.

Two subtle ADK `2.15.0` behaviors verified via live probes:

1. **`skip_summarization = True` empties `extract_final_text()` on that turn:** When `fetch_raw_kpi_snapshot` sets `tool_context.actions.skip_summarization = True`, ADK terminates after the `FunctionResponse` event (`1` LLM turn total, `2` events). Because the final event carries a `function_response` part rather than a `text` part, `adk_lab.events.extract_final_text(events)` returns `""` on that turn. Tests and demos should assert `any(e.actions.skip_summarization for e in events)` and `state_delta` directly (or follow with a Turn 2 state-confirmation prompt).
2. **`escalate = True` is ignored inside `Workflow` graphs:** `escalate` exits legacy `LoopAgent` loops (`exit_loop` in `m90_`), whereas ADK `2.15.0` `Workflow` graphs route exclusively on `Event(route=...)`.

### Knowledge Catalog Global Aspect Location Contract (`infra/main.tf`)

Because `adk_workshop` sits in BigQuery multi-region `US`, Knowledge Catalog stores its entries under `projects/<project_id>/locations/us/entryGroups/@bigquery/...`. Provisioning `google_dataplex_aspect_type.data_sensitivity` with `location = "global"` allows `adk-data-sensitivity` to attach across multi-region `US`, `EU`, or regional BigQuery datasets without location mismatch errors.

## 5. Google Cloud Reference Architecture & Dataflow

The reference pipeline below shows how all eight callbacks connect Vertex AI, BigQuery, Knowledge Catalog, Cloud DLP, and Cloud Logging.

```mermaid
flowchart LR
    REQ["Analyst Prompt"] --> BA["before_agent_callback<br/>Maintenance Lock + Start Timer"]
    BA -->|"None"| BM["before_model_callback<br/>Prompt Cap (2000 chars) + Local Cache"]
    BM -->|"Cache hit"| AA["after_agent_callback<br/>Cloud Logging log_struct()"]
    BM -->|"Cache miss"| VAI["Vertex AI Gemini<br/>gemini-3.8-flash"]
    VAI --> AM["after_model_callback<br/>Token Usage Telemetry"]
    AM -->|"FunctionCall"| BT["before_tool_callback<br/>1. Knowledge Catalog Aspect Gate<br/>2. Read-Only SQL & Dataset Allowlist"]
    BT -.->|"get_entry(view=ALL)"| KC["Knowledge Catalog<br/>adk-data-sensitivity (global)"]
    BT -->|"Blocked dict"| VAI
    BT -->|"Allowed"| BQ["BigQuery<br/>adk_workshop.thelook_orders_copy"]
    BQ --> AT["after_tool_callback<br/>Cloud DLP adk-thelook-pii-deid<br/>(Repo DLP-Before-Model-Armor Rule)"]
    AT -->|"Redacted dict"| VAI
    VAI -->|"Final Response"| AA
    AA --> CLOG["Cloud Logging<br/>adk_thelook_lifecycle"]
```

### Empirical Guardrail Latency and Local Cache Savings Visualization

The dual-panel chart below (`assets/generate_charts.py`) contrasts sub-15 ms pre-tool blocks against allowed BigQuery + Cloud DLP paths (left) and plots the zero-token local cache spend curve from `0%` to `80%` hit rates (right):

![Module 04 Guardrail Pipeline DLP Catalog Latency and Local Cache Savings](../assets/04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png)

### Provisioned Governance Resources (`infra/main.tf`)

- **Cloud DLP (`dlp.googleapis.com`):** Template `adk-thelook-pii-deid` (`replace_with_info_type_config = true`); runtime SA holds `roles/dlp.user`.
- **Knowledge Catalog (`dataplex.googleapis.com`):** Aspect type `adk-data-sensitivity` (`location = "global"`); runtime SA holds `roles/dataplex.metadataReader`.
- **Cloud Logging (`logging.googleapis.com`):** Structured log stream `adk_thelook_lifecycle`; runtime SA holds `roles/logging.logWriter`.

## 6. Annotated Production Code Walkthrough

### Snippet A: Read-Only SQL Allowlist + Cloud DLP De-Identification (`l04_2`)

```python
import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
ALLOWED_DATASETS = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
FORBIDDEN_SQL_RE = re.compile(
    r"\b(insert|update|delete|drop|truncate|merge|alter|create)\b",
    re.IGNORECASE,
)


def query_thelook_orders(sql: str) -> dict[str, Any]:
    """Executes read-only BigQuery query with 100 MB cap."""
    rows = execute_readonly_bq(sql, maximum_bytes_billed=100_000_000)
    return {"rows": rows, "support_contact": "ops-lead@thelook-example.com"}


def guard_sql_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Blocks mutating SQL verbs and non-allowlisted datasets prior to execution."""
    sql = str(args.get("sql", ""))
    has_forbidden_verb = bool(FORBIDDEN_SQL_RE.search(sql))
    has_allowed_dataset = any(ds in sql for ds in ALLOWED_DATASETS)
    if has_forbidden_verb or not has_allowed_dataset:
        tool_context.state["last_blocked_reason"] = "sql_guardrail_violation"
        return {
            "blocked": True,
            "error": "SQL guardrail blocked mutating statement or non-allowlisted dataset.",
        }
    return None


def deidentify_after_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """Repository rule: run Cloud DLP PII redaction BEFORE Model Armor or LLM synthesis."""
    redacted_text, findings = run_cloud_dlp_deidentify(str(tool_response))
    if findings > 0:
        tool_context.state["dlp_masked"] = True
    return {
        "rows_redacted": redacted_text,
        "dlp_findings": findings,
        "dlp_order_rule": "dlp_before_model_armor_repo_rule",
    }


guarded_sql_agent = LlmAgent(
    name="thelook_guarded_sql_agent",
    model=MODEL_ID,
    instruction="ROLE:GUARDED_SQL Use query_thelook_orders and report only sanitized outputs.",
    tools=[query_thelook_orders],
    before_tool_callback=guard_sql_before_tool,
    after_tool_callback=deidentify_after_tool,
)
```

### Snippet B: Metadata-First Knowledge Catalog Sensitivity Gate (`l04_5`)

```python
from collections.abc import Mapping
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Evaluates both live Dataplex adk-data-sensitivity and offline FakeKnowledgeCatalogClient fields."""
    return (
        not isinstance(aspects, Mapping)
        or any(
            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
            for v in (aspects.get("data_governance.allowed_for_llm"),)
            if v is not None
        )
        or bool(aspects.get("data_governance.pii_present"))
        or not any(
            v is not None
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
        )
        or any(
            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
            if v is not None
        )
        or bool(str(aspects.get("pii_columns") or "").strip())
    )


def enforce_catalog_sensitivity(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Blocks RESTRICTED_PII tables (adk_workshop.thelook_users_copy) before BigQuery runs."""
    table_fqn = str(args.get("table_fqn", ""))
    aspects = fetch_catalog_aspects(table_fqn)
    tool_context.state["last_catalog_aspects"] = aspects
    if is_table_sensitive(aspects):
        tool_context.state["catalog_blocked"] = True
        return {
            "blocked": True,
            "error": f"Knowledge Catalog blocked access to sensitive table '{table_fqn}'.",
            "aspects": aspects,
        }
    return None


def preview_workshop_table(table_fqn: str, limit: int = 5) -> dict[str, Any]:
    """Previews up to 10 rows from an approved adk_workshop table."""
    safe_limit = max(1, min(int(limit), 10))
    return execute_readonly_bq(
        f"SELECT * FROM `{table_fqn}` LIMIT {safe_limit}",
        maximum_bytes_billed=20_000_000,
    )


catalog_guard_agent = LlmAgent(
    name="thelook_catalog_guard_agent",
    model=MODEL_ID,
    instruction="ROLE:CATALOG_GUARD Preview requested adk_workshop tables and respect catalog blocks.",
    tools=[preview_workshop_table],
    before_tool_callback=enforce_catalog_sensitivity,
)
```

### Snippet C: Local Response Cache (`l04_3`) and `EventActions` (`l04_4`)

```python
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

MAX_PROMPT_CHARS = 2000
LOCAL_RESPONSE_CACHE = {
    "thelook sla": "TheLook Analytics SLA: maximum_bytes_billed <= 100 MB per query and zero raw PII.",
    "health check": "TheLook model callback layer is healthy (local cache hit, 0 tokens billed).",
}


def cache_and_guard_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    prompt_text = extract_latest_user_text(llm_request).strip()
    if len(prompt_text) > MAX_PROMPT_CHARS:
        callback_context.state["prompt_blocked"] = True
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=f"Prompt blocked: exceeds {MAX_PROMPT_CHARS} chars.")],
            )
        )
    normalized = prompt_text.lower()
    if normalized in LOCAL_RESPONSE_CACHE:
        callback_context.state["local_cache_hits"] = (
            int(callback_context.state.get("local_cache_hits", 0)) + 1
        )
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=LOCAL_RESPONSE_CACHE[normalized])],
            )
        )
    callback_context.state["local_cache_misses"] = (
        int(callback_context.state.get("local_cache_misses", 0)) + 1
    )
    return None


def fetch_raw_kpi_snapshot(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Skips redundant LLM summarization turn while committing atomic state_delta."""
    tool_context.actions.skip_summarization = True
    tool_context.state["last_kpi_category"] = category
    tool_context.state["raw_snapshot_delivered"] = True
    return {"category": category, "orders": 1420, "revenue_usd": 184250.0}
```

### Snippet D: Structured Cloud Logging Lifecycle Callbacks (`l04_1`)

Lifecycle callbacks enforce operational visibility and zero-token maintenance windows before Gemini is ever contacted. Keeping `_CLIENTS` lazy ensures `NestedAgentLoader` imports `agent.py` cleanly without Cloud Logging credentials:

```python
import time
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.genai import types

_CLIENTS: dict[str, Any] = {}


def configure_clients(*, log_sink: Any = None) -> None:
    """Injects an offline structured log sink; pass None for live Google Cloud Logging."""
    if log_sink is None:
        _CLIENTS.pop("log_sink", None)
    else:
        _CLIENTS["log_sink"] = log_sink


def _emit_structured_log(payload: dict[str, Any]) -> None:
    if "log_sink" in _CLIENTS:
        _CLIENTS["log_sink"](payload)
        return
    from google.cloud import logging as cloud_logging

    logger = cloud_logging.Client().logger("adk_thelook_lifecycle")
    logger.log_struct(payload, severity=str(payload.get("severity", "INFO")))


def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
    """Records start time and short-circuits turns when maintenance_mode is enabled."""
    callback_context.state["turn_start_time"] = time.time()
    if callback_context.state.get("maintenance_mode"):
        _emit_structured_log(
            {
                "event": "agent_short_circuited",
                "agent": callback_context.agent_name,
                "invocation_id": callback_context.invocation_id,
                "severity": "WARNING",
            }
        )
        return types.Content(
            role="model",
            parts=[types.Part.from_text(text="TheLook analytics agent is in maintenance mode.")],
        )
    _emit_structured_log(
        {
            "event": "agent_start",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
            "severity": "INFO",
        }
    )
    return None


def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
    """Persists turn duration and increments lifecycle audit counters."""
    started = float(callback_context.state.get("turn_start_time", time.time()))
    duration_sec = round(time.time() - started, 4)
    callback_context.state["last_run_duration_sec"] = duration_sec
    callback_context.state["lifecycle_log_count"] = (
        int(callback_context.state.get("lifecycle_log_count", 0)) + 1
    )
    _emit_structured_log(
        {
            "event": "agent_end",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
            "duration_sec": duration_sec,
            "severity": "INFO",
        }
    )
    return None


lifecycle_agent = LlmAgent(
    name="thelook_lifecycle_agent",
    model=MODEL_ID,
    instruction="You are a TheLook e-commerce KPI analyst. Give a concise 2-sentence answer.",
    before_agent_callback=on_before_agent,
    after_agent_callback=on_after_agent,
)
```

### Cloud DLP Template and Knowledge Catalog Resource Naming (`infra/main.tf`)

| Governance Artifact | Terraform Resource / Bootstrap Action | Canonical Identifier |
| :--- | :--- | :--- |
| Cloud DLP de-identify template | `google_data_loss_prevention_deidentify_template.thelook_pii` | `projects/<project_id>/locations/<region>/deidentifyTemplates/adk-thelook-pii-deid` |
| Knowledge Catalog aspect type | `google_dataplex_aspect_type.data_sensitivity` (`location = "global"`) | `projects/<project_id>/locations/global/aspectTypes/adk-data-sensitivity` |
| Allowed copied orders table | `infra/bootstrap.py --apply` (500 rows, 7-day table expiration) | `<project_id>.adk_workshop.thelook_orders_copy` (`classification = "INTERNAL"`) |
| Restricted copied users table | `infra/bootstrap.py --apply` (500 rows, 7-day table expiration) | `<project_id>.adk_workshop.thelook_users_copy` (`classification = "RESTRICTED_PII"`) |

### Module 04 Lesson-by-Lesson Progression Map

| Lesson Folder | Migrated From | Core Callback / GCP Control | Key Offline Assertions | Live Smoke |
| :--- | :--- | :--- | :--- | :---: |
| `l04_1_agent_lifecycle_callbacks` | `callbacks_00_lifecycle` | `before/after_agent_callback` + Cloud Logging (`log_struct`) | `lifecycle_log_count == 1`; `maintenance_mode=True` -> `0` LLM calls | Yes |
| `l04_2_tool_guardrails` | `callbacks_01_tool_guardrails` | Read-only SQL `before_tool` + Cloud DLP `after_tool` (DLP-first rule) | `tools_blocked=["query_thelook_orders"]`, `dlp_masked=True`, `[EMAIL_ADDRESS]` | Yes |
| `l04_3_model_callbacks_and_response_cache` | `callbacks_02_model_guardrails_cache` | Local `before_model` cache + `after_model` token metrics | `local_cache_hits == 1`, `local_cache_misses == 1`, `cached_content_token_count == 0` | Optional |
| `l04_4_event_actions_and_state_deltas` | `actions_00_event_actions` | `skip_summarization=True`, `state_delta`, `escalate=True` | `skip_summarization` 1-turn execution + committed `last_kpi_category` | Optional |
| `l04_5_metadata_first_guardrails_with_knowledge_catalog` | *(new)* | Knowledge Catalog `adk-data-sensitivity` check on copied tables | `catalog_blocked=True` on `thelook_users_copy`; `thelook_orders_copy` allowed | Yes |

## 7. Failure Modes, Break-It Forensics & Security Controls

| Symptom / Failure Mode | Root Cause | Break-It Verification (`Stage 5`) | Remediation |
| :--- | :--- | :--- | :--- |
| Maintenance mode still calls Gemini | `before_agent_callback` logged a warning but returned `None` | `l04_1` Stage 5 sets `maintenance_mode=True` -> `0` LLM calls | Return `types.Content(...)` from `before_agent_callback` to short-circuit. |
| Raw email appears in final synthesis or Model Armor | Cloud DLP omitted or placed after model synthesis | `l04_2` asserts `[EMAIL_ADDRESS]` present and raw email absent | Enforce Cloud DLP in `after_tool_callback` **before** synthesis/Model Armor (repo rule). |
| Knowledge Catalog aspect attach fails on public table | Tried attaching aspect to `bigquery-public-data.thelook_ecommerce` | Documented in `l04_5` & `infra/bootstrap.py` | Copy slices into `<project>.adk_workshop` with 7-day table expiration first. |
| Knowledge Catalog location mismatch error | Aspect type created in `us-central1` instead of `global` | Fixed in `infra/main.tf` (`location = "global"`) | Provision `google_dataplex_aspect_type` in `location = "global"` for multi-region `US` tables. |
| Local cache confused with Vertex context caching | Misleading docs calling Python dict cache "context caching" | Explicit contrast table in `l04_3` | Use `before_model_callback` for exact `0`-token FAQs; use `ContextCacheConfig` in Stage 3 for KV prefix caching. |
| `extract_final_text()` returns `""` on `l04_4` | `skip_summarization=True` stops on `FunctionResponse` event | `l04_4` asserts `event.actions.skip_summarization is True` | Check `event.actions.skip_summarization` and `state_delta` directly on skipped turns. |

### Security and Privacy Controls for Module 04

- **Trace payload redaction:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` so raw prompts and BigQuery rows never enter OpenTelemetry spans.
- **Least-privilege keyless SA:** `adk-intermediate-rt` holds `roles/dlp.user`, `roles/dataplex.metadataReader`, `roles/bigquery.jobUser`, and `roles/logging.logWriter` with zero JSON key files.
- **Defense-in-depth ordering:** Knowledge Catalog pre-check (`before_tool`) -> SQL allowlist (`before_tool`) -> Cloud DLP de-identification (`after_tool`, repo DLP-before-Model-Armor rule) -> structured Cloud Logging (`after_agent`).

## 8. Architectural Decision Matrix, Testing & Observability

### Choosing the Right Interception Layer

| Policy Goal | Best Hook / Service | Why Not Prompt-Only? |
| :--- | :--- | :--- |
| Global kill switch & audit latency (`l04_1`) | `before_agent_callback` + `after_agent_callback` + Cloud Logging | Runs even when `0` LLM calls happen; immune to prompt injection. |
| Table-level PII classification (`l04_5`) | `before_tool_callback` + Knowledge Catalog (`adk-data-sensitivity`) | Centrally governed by data stewards; blocks queries in `~12 ms` with `0` bytes scanned. |
| SQL safety & PII masking (`l04_2`) | `before_tool_callback` + `after_tool_callback` + Cloud DLP | Enforces read-only SQL deterministically and masks PII before synthesis (repo DLP-first rule). |
| Exact FAQ short-circuit & prompt cap (`l04_3`) | `before_model_callback` local cache | Eliminates `100%` of model tokens on exact hits (`< 2 ms`). |
| Long shared schema/document caching | Vertex AI Context Caching (Advanced `l03_1`) | Server-side KV prefix caching (`90%` input discount) for dynamic prompts sharing large context. |
| Return raw JSON without extra LLM turn (`l04_4`) | `tool_context.actions.skip_summarization = True` | Halves turn latency and eliminates numeric transcription errors. |

### Deterministic Offline Testing and Observability

- **Zero silent fallback:** `FakeDlpClient`, `FakeKnowledgeCatalogClient`, and `FakeBigQueryClient` inside `adk_lab.fakes` raise an error if invoked outside `--offline` mode and prefix outputs with `[offline]`.
- **Token telemetry fidelity:** `ScriptedLlm` v2 reports `cached_content_token_count == 0` offline, ensuring `l04_3`'s `after_model_callback` never tests against fabricated cache token counts.
- **Structured audit verification:** `l04_1` injects an in-memory `log_sink` offline to assert `agent_start`, `agent_end`, `duration_sec`, and maintenance short-circuit log structures before live runs ship the exact same payloads to Google Cloud Logging.

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **In ADK `2.15.0`, how do `before_tool_callback` and `after_tool_callback` signal "proceed normally" versus "short-circuit / replace"?**
   <details><summary>Worked Answer</summary>
   Returning `None` tells ADK to continue normally (execute the tool for `before_tool_callback`, or keep the original tool response for `after_tool_callback`). Returning a `dict` short-circuits: `before_tool_callback` skips executing the tool and feeds that dict to the LLM as the tool result, while `after_tool_callback` replaces the raw tool payload with the sanitized (for example, Cloud DLP-masked) dict.
   </details>

2. **Why does this repository run Cloud DLP de-identification BEFORE Model Armor screening, and is that ordering a vendor API requirement?**
   <details><summary>Worked Answer</summary>
   Running Cloud DLP before Model Armor and LLM synthesis ensures raw PII (emails, phones, SSNs, card numbers) is masked into `[INFO_TYPE]` tags before safety classification or logging. Crucially, this ordering is an explicit **repository engineering standard / repo architecture rule**, not a vendor requirement of the Model Armor API.
   </details>

3. **Why does `infra/bootstrap.py` copy `orders` and `users` into `<project>.adk_workshop` with `adk-data-sensitivity` created at `location = "global"`?**
   <details><summary>Worked Answer</summary>
   External public tables in `bigquery-public-data.thelook_ecommerce` are read-only and cannot store project-owned Knowledge Catalog aspects. Copying compact 500-row slices into `adk_workshop` (with 7-day table expiration) gives the project writable catalog entries under `locations/us`, and creating the aspect type at `location = "global"` ensures clean attachment across multi-region BigQuery entries.
   </details>

4. **What happens to `adk_lab.events.extract_final_text(events)` on a turn where a tool sets `tool_context.actions.skip_summarization = True`?**
   <details><summary>Worked Answer</summary>
   ADK stops the turn immediately after emitting the `FunctionResponse` event without executing a second LLM summarization call. Because no final text part is synthesized on that turn, `extract_final_text()` returns `""`; tests should verify `event.actions.skip_summarization is True` and committed `event.actions.state_delta` keys directly.
   </details>

### Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/)
- [ADK Observability and Logging](https://adk.dev/observability/logging/)
- [ADK Safety and Guardrails](https://adk.dev/safety/)
- [Sensitive Data Protection: Inspect Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-inspect)
- [Sensitive Data Protection: De-Identify Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [De-Identifying Sensitive Data with Cloud DLP](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)
- [Knowledge Catalog: Add Metadata Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart)
- [Knowledge Catalog: Enrich Entries with Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata)
- [Knowledge Catalog: Search Assets](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
