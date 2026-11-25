# Lecture 01 — Custom `BaseAgent`, Durable Resumability, and Structured Payload HITL

- **Module Alignment:** `m01_advanced_agents_and_durable_orchestration`
- **Lessons Covered:** `l01_1_custom_base_agent_model_cascade`, `l01_2_durable_resumable_graphs`, `l01_3_structured_payload_approvals`
- **Google Cloud Services:** Vertex AI Gemini (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-4-argon` on `GOOGLE_CLOUD_LOCATION=global`), Vertex AI Agent Runtime Sessions (`GOOGLE_CLOUD_REGION=us-central1`), BigQuery (`bigquery-public-data.thelook_ecommerce`)
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 01](../architectures/01_custom_base_agent_and_durable_resumability_topology.md) | [Cheatsheet 01](../cheatsheets/01_app_runconfig_resumability_and_base_agent.md) | [Deck 01](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## 1. Engineering Problem & Production Stakes

When the **TheLook Analyst** platform graduates from Stage 2 workflows (`../google-adk-intermediate/README.md`) into Stage 3 enterprise traffic, three failure modes immediately dominate both engineering reliability reviews and Cloud Billing alerts. None of them can be solved by polishing a single system prompt.

1. **Flagship-Model Spend Explosion on Routine Traffic:** Enterprise teams frequently deploy their highest-reasoning model (`gemini-4-argon`, priced at `\$4.00` input / `\$20.00` output per 1M tokens) as the default brain behind every analyst question so rare multi-quarter margin or elasticity audits never fail. In real retail analytics, `70%`–`80%` of requests are simple inventory counts, category lookups, or date-filtered totals that `gemini-3.5-flash-lite` (`\$0.25/\$1.50`) answers accurately in a fraction of the latency. Routing 100% of volume through an LLM-based triage coordinator still burns an extra round-trip before the specialist even begins. What production engineering demands is deterministic, zero-token pre-routing and escalation control inside Python via `BaseAgent`.
2. **State Loss Across Cloud Run Recycles and Multi-Hour Human Approvals:** Stateless autoscalers recycle containers during routine deployments, scale-to-zero windows, and spot preemptions. If an analyst requests a large cross-region export that triggers a finance approval gate, the human approver might respond two hours later — hitting a brand-new container instance. Without durable checkpointing (`App(resumability_config=ResumabilityConfig(is_resumable=True))`) persisted to `VertexAiSessionService` (or a relational store), the new worker loses the pending `FunctionCall.id`, restarts Turn 1 from scratch, burns duplicate LLM tokens, and re-prompts an already frustrated executive.
3. **Un-Auditable Boolean Approvals on High-Risk Data Actions:** A bare `confirmed: true` boolean tells a compliance auditor *that* someone clicked Approve, but never records *who* authorized the scan, *which* change-management ticket justified it, or *what* maximum byte cap the approver permitted. Worse, if the client tries to pass approval metadata as free-form user prose (`"Looks good, ticket FIN-418"`), the model can hallucinate or alter the numeric cap when re-generating the tool call. Structured payload confirmation closes that gap by binding typed approval metadata directly into the Turn 2 `adk_request_confirmation` `FunctionResponse` and validating it deterministically in Python before BigQuery executes a single byte.

These three requirements — deterministic cost-aware control flow, cross-restart execution durability, and cryptographically correlated structured human approvals — form the foundation of every governed agent built across Modules 01 through 07.

## 2. Core Mental Model & First Principles

Understanding Module 01 requires separating **reasoning** (what the LLM decides inside a turn) from **execution lifecycle** (how the ADK runtime orchestrates, checkpoints, pauses, and resumes invocations across process boundaries).

### Principle 1: `BaseAgent` Is the Deterministic Control Plane

In ADK `2.15.0`, `LlmAgent` is a subclass of `BaseAgent`, and `BaseAgent` itself subclasses `BaseNode`. Whenever a routing rule is deterministic — such as inspecting token count, matching explicit analytical complexity indicators, enforcing SLA budgets, or running a tiered confidence cascade (`Flash-Lite -> Flash -> Argon`) — you should execute that decision in Python inside `BaseAgent._run_async_impl(self, ctx: InvocationContext)` rather than asking an LLM to act as a router.

Key invariants of a production `BaseAgent` subclass:
- **Zero-LLM Overhead on Fast Paths:** Selecting the right tier takes microseconds of CPU time and `$0.00` in model tokens.
- **Preserved Tree Topology:** Passing child agents in `sub_agents=[lite_agent, flash_agent, argon_agent]` ensures ADK populates `parent_agent`, propagates app-wide plugins (`BigQueryAgentAnalyticsPlugin`, `ToolCallIntegrityPlugin`, `ModelArmorPlugin`), and renders the hierarchy cleanly inside `adk web`.
- **Transparent Event Yielding:** `_run_async_impl` is an `AsyncGenerator[Event, None]`. Every child `Event` yielded upward flows through the `Runner`, persists into the `SessionService`, and triggers `App`-level plugins automatically.

### Principle 2: `App` Owns Durable Lifecycle State, Not `Runner`

A common architectural misconception inherited from early ADK `1.x` prototypes is treating `Runner` as the owner of plugins and durability. In ADK `2.15.0`, **`App`** (`google.adk.apps.App`) is the immutable deployment unit that binds:
- `root_agent` (your `BaseAgent`, `LlmAgent`, or `Workflow`)
- `resumability_config=ResumabilityConfig(is_resumable=True)`
- `plugins=[...]` (replacing deprecated `Runner(plugins=...)`, `CL-173`)
- `context_cache_config` and `events_compaction_config` (Module 03)

`Runner` is an ephemeral execution driver attached to a `SessionService` for one process lifetime. When a container restarts, a brand-new `Runner` attaches to the *same* `App` definition and *same* persistent `SessionService` (`VertexAiSessionService` or SQLite/Postgres), reads the checkpointed event stream and `invocation_id`, and resumes execution cleanly at the interrupted tool or node.

### Principle 3: Two-Turn Structured HITL as a State Machine

Human-in-the-Loop confirmation in ADK `2.15.0` is an explicit pause-and-resume state machine, never a blocking `input()` call:

1. **State `RUNNING` (Turn 1):** Model emits a tool call `fc_target` (e.g., `export_thelook_orders(limit=50000)`).
2. **State `PAUSED_FOR_CONFIRMATION`:** Because `FunctionTool(..., require_confirmation=...)` evaluates true, ADK intercepts execution *before* the Python function runs, persists the pending tool call in the session checkpoint, records `event.actions.requested_tool_confirmations`, and emits a synthetic `adk_request_confirmation` `FunctionCall` with a unique `id` back to the caller.
3. **Boundary Crossing (Optional Process Restart):** Seconds or hours pass; the worker pod may recycle. All pending state lives durably in the session store.
4. **State `RESUMED` (Turn 2):** The caller returns a `types.Part.from_function_response(id=confirmation_call_id, name="adk_request_confirmation", response={"confirmed": True, "payload": {...}})`. ADK verifies the correlation ID, passes the structured payload to the paused tool context, executes the tool (if `confirmed` is true and server-side payload validation passes), and lets the model synthesize the final answer — detected strictly via **`event.is_final_response()`**.

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Blended Cascade Spend

Consider a 3-tier model cascade with traffic routing weights $w_1, w_2, w_3$ (summing to $1.0$), average prompt length $T_{\text{in}}$, average output length $T_{\text{out}}$, and per-million token prices $(p_{\text{in},i}, p_{\text{out},i})$ for tiers `i = 1, 2, 3`. The blended cost across $N$ analyst queries is the weighted linear combination of per-tier unit costs:

```python
def cascade_cost_usd(n_queries: int, t_in: int, t_out: int, tiers: list[tuple[float, float, float]]) -> float:
    """Compute blended USD across (weight, in_usd_per_1m, out_usd_per_1m) tiers."""
    return sum(w * n_queries * (t_in * p_in + t_out * p_out) / 1_000_000.0 for w, p_in, p_out in tiers)
```

For mathematical foundations of expected-value routing and utility thresholds, see [`learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb`](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

### Worked Numerical Calculation (`adk_lab/pricing.json`, Retrieved `2026-11-24`)

Suppose the TheLook analytics desk processes **`N = 10,000` queries per week**, averaging **`2,000` input tokens** and **`500` output tokens** per query on `GOOGLE_CLOUD_LOCATION=global`. Compare three deployment designs using verified GA pricing:

1. **Tier 1 — `gemini-3.5-flash-lite` (`\$0.25` in / `\$1.50` out per 1M):**
   - Cost per query: `(2,000 * 0.25 + 500 * 1.50) / 1,000,000 = (500 + 750) / 1,000,000` = `\$0.00125`.
   - Full `10,000`-query cost if 100% Flash-Lite: `\$12.50`.
   - Cascade share (`75%` = `7,500` queries): `0.75 * 12.50` = **`\$9.375`**.
2. **Tier 2 — `gemini-3.8-flash` (`\$0.75` in / `\$3.75` out per 1M):**
   - Cost per query: `(2,000 * 0.75 + 500 * 3.75) / 1,000,000 = (1,500 + 1,875) / 1,000,000` = `\$0.003375`.
   - Full `10,000`-query cost if 100% Flash: **`\$33.75`**.
   - Cascade share (`20%` = `2,000` queries): `0.20 * 33.75` = **`\$6.750`**.
3. **Tier 3 — `gemini-4-argon` (`\$4.00` in / `\$20.00` out per 1M):**
   - Cost per query: `(2,000 * 4.00 + 500 * 20.00) / 1,000,000 = (8,000 + 10,000) / 1,000,000` = `\$0.01800`.
   - Full `10,000`-query cost if 100% Argon: **`\$180.00`**.
   - Cascade share (`5%` = `500` queries): `0.05 * 180.00` = **`\$9.000`**.

Summing the three cascade tiers yields:
- **Blended 3-Tier Cascade Spend:** `\$9.375 + \$6.750 + \$9.000` = `\$25.125` (rounded **`\$25.13`**).
- **Savings vs. All-Argon (`\$180.00`):** `(180.00 - 25.125) / 180.00 = 86.04%` (**`86.0%` reduction** — saving `\$154.88` per `10,000` queries, or `\$8,053/year` on a weekly cadence!).
- **Savings vs. All-Flash (`\$33.75`):** `(33.75 - 25.125) / 33.75 = 25.6%` cheaper *while still giving the hardest `5%` of cohort audits full `gemini-4-argon` reasoning*.

### Traffic-Mix Sensitivity Analysis (`10,000` Queries)

Even small shifts in Tier 3 escalation rate reshape monthly inference budgets dramatically because `gemini-4-argon` costs `14.4x` more per token than `gemini-3.5-flash-lite`:

| Routing Profile (`Lite / Flash / Argon`) | Weekly Spend (`10k` Queries) | Annualized Spend (`52` Weeks) | Argon Share of Total Spend | Savings vs. All-Argon |
| :--- | :---: | :---: | :---: | :---: |
| **`85% / 13% / 2%`** (Tight escalation) | `\$18.61` | `\$967.85` | `19.3%` | `89.7%` |
| **`75% / 20% / 5%`** (TheLook Baseline) | **`\$25.13`** | **`\$1,306.50`** | **`35.8%`** | **`86.0%`** |
| **`60% / 30% / 10%`** (Analyst Heavy) | `\$35.63` | `\$1,852.50` | `50.5%` | `80.2%` |
| **`50% / 35% / 15%`** (Loose Escalation) | `\$45.06` | `\$2,343.25` | `59.9%` | `75.0%` |
| **`0% / 0% / 100%`** (All-Argon Naive) | `\$180.00` | `\$9,360.00` | `100.0%` | `0.0%` |

Notice the FinOps lesson: once Argon crosses `10%` traffic share, it dominates more than half the entire platform bill. Instrumenting escalation counts into `agent_events` (Module 03) lets engineering teams tune `BaseAgent` classification rules with empirical evidence rather than guesswork.

![Module 01: BaseAgent 3-Tier Cascade Economics and Resumable Payload HITL Latency Profile](../assets/01_model_cascade_cost_and_resumability_profile.png)

## 4. ADK `2.15.0` Internals & API Surface

Every symbol below is verified directly against installed `google-adk==2.15.0` source code:

### 4.1 `BaseAgent` (`google.adk.agents`)

`BaseAgent` inherits from `BaseNode` and exposes these Pydantic fields:
- `name: str` — valid Python identifier (`^[A-Za-z_][A-Za-z0-9_]*$`).
- `description: str` — concise role summary surfaced in delegation and `adk web`.
- `sub_agents: list[BaseAgent]` — registers child agents and populates `parent_agent`.
- `rerun_on_resume: bool` — controls whether the node re-enters `_run_async_impl` when resuming from a persisted checkpoint.
- `wait_for_output: bool`, `retry_config`, `timeout` — execution resilience controls inherited from `BaseNode`.
- `input_schema`, `output_schema`, `state_schema` — typed Pydantic validation contracts.
- `before_agent_callback`, `after_agent_callback` — lifecycle hooks invoked before/after `_run_async_impl`.

When subclassing `BaseAgent`, override `async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]` (and optionally `_run_live_impl` if bridging live audio). Never mutate `ctx.session.state` directly outside an `EventActions(state_delta=...)` emission if you rely on persistent session event replay.

### 4.2 `App` and `ResumabilityConfig` (`google.adk.apps`)

| Class | Verified ADK `2.15.0` Fields | Deprecation & Usage Notes |
| :--- | :--- | :--- |
| `App` | `name`, `root_agent`, `plugins`, `events_compaction_config`, `context_cache_config`, `resumability_config` | **Mandatory plugin host:** Always pass `plugins=[...]` here; `Runner(plugins=...)` is deprecated in `2.15.0` (`CL-173`). |
| `ResumabilityConfig` | `is_resumable: bool` | Set `is_resumable=True` to persist invocation checkpoints across tool confirmations, `RequestInput`, and container restarts. |

### 4.3 `RunConfig` (`google.adk.agents`, `extra='forbid'`)

`RunConfig` enforces strict Pydantic validation (`extra='forbid'`):
- **`max_llm_calls: int = 500`:** Always explicitly cap runs (`max_llm_calls >= 20` on multi-branch cascades and payload-resume flows per live overlay `L4`, preventing premature aborts while blocking infinite loops).
- **`streaming_mode`:** `StreamingMode.NONE`, `StreamingMode.SSE`, or `StreamingMode.BIDI` (imported from `google.adk.agents.run_config`).
- **`service_tier`:** Applies **only** on the interactions API path (ignored by Vertex AI `generate_content` — see Lecture 03).
- **`http_options`, `labels`, `custom_metadata`, `telemetry` (`TelemetryConfig`), `tool_thread_pool_config`, `get_session_config`, `model_input_context`, `include_thoughts_from_other_agents`.**

### 4.4 Event & Confirmation API Contracts

- **`event.is_final_response()`:** Always call as a **method** (`()`). Reading `if event.is_final_response:` evaluates truthy on every intermediate event (bound method object) and is rejected by Gate 4 AST lint.
- **Confirmation detection:** Inspect `event.get_function_calls()` for `fc.name == "adk_request_confirmation"` and inspect `event.actions.requested_tool_confirmations` to capture the confirmation request metadata and `fc.id`.
- **Escalation & Interrupt Exception Safety:** `NodeInterruptedError` inherits from `BaseException`, not `Exception`. Catching bare `except BaseException:` swallows durable pause signals and corrupts checkpoint state.

## 5. Google Cloud Reference Architecture & Dataflow

In production Google Cloud deployments, Module 01 separates **global model inference** from **regional durable session storage** and **regional data governance**, backed by the Terraform foundation in `workshops/google-adk-advanced/infra/main.tf` (which sets `user_project_override = true` and `billing_project = var.project_id` on both `google` and `google-beta` providers per live overlay `L1`).

```mermaid
flowchart TD
    CLIENT["TheLook Executive / BI Client"] --> CR["Cloud Run / Agent Runtime Worker<br/>(us-central1, Keyless adk-advanced-rt SA)"]
    CR --> APP["ADK 2.15.0 App<br/>ResumabilityConfig(is_resumable=True)<br/>RunConfig(max_llm_calls >= 20)"]
    APP --> CASCADE["TheLookCascadeAgent (BaseAgent)"]

    subgraph GlobalVertex["Vertex AI Global Model Endpoint (GOOGLE_CLOUD_LOCATION=global)"]
        T1["gemini-3.5-flash-lite<br/>(75% Fast Lookups)"]
        T2["gemini-3.8-flash<br/>(20% Multi-Join SQL)"]
        T3["gemini-4-argon<br/>(5% Deep Cohort Audits)"]
    end

    CASCADE --> T1
    CASCADE --> T2
    CASCADE --> T3

    subgraph RegionalGCP["Regional Control & Data Plane (GOOGLE_CLOUD_REGION=us-central1)"]
        SESS["VertexAiSessionService (agentengine://)<br/>Durable Checkpoints + Pending HITL Payloads"]
        BQ["BigQuery Read-Only Query<br/>(bigquery-public-data.thelook_ecommerce)<br/>maximum_bytes_billed >= 10 MB"]
        LOG["Cloud Logging / BigQuery agent_events<br/>(ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)"]
    end

    APP <--> SESS
    APP --> BQ
    APP --> LOG
```

### Cross-Restart Payload HITL Sequence

```mermaid
sequenceDiagram
    participant Analyst as TheLook Analyst
    participant PodA as Container Instance A (Turn 1)
    participant Sess as VertexAiSessionService (us-central1)
    participant Approver as Finance Approver
    participant PodB as Container Instance B (Turn 2)
    participant BQ as BigQuery (thelook_ecommerce)

    Analyst->>PodA: Request full-year EMEA cohort export
    PodA->>PodA: BaseAgent selects Tier 2 (gemini-3.8-flash)
    PodA->>PodA: Dry-run exceeds 50 MB -> FunctionTool pauses (require_confirmation=True)
    PodA->>Sess: Persist checkpoint + adk_request_confirmation FunctionCall.id
    PodA-->>Analyst: Return confirmation prompt with dry-run estimate
    Note over PodA,PodB: Pod A terminates during Cloud Run scale-to-zero
    Approver->>PodB: Submit Turn 2 FunctionResponse (confirmed=True, ticket_id=FIN-418, cap=75MB)
    PodB->>Sess: Rehydrate session history & pending confirmation ID
    PodB->>PodB: Validate ticket format & cap <= 100 MB deterministically
    PodB->>BQ: Execute read-only query with maximum_bytes_billed=75_000_000
    BQ-->>PodB: Aggregated cohort metrics
    PodB-->>Analyst: Final Event (event.is_final_response() == True)
```

## 6. Annotated Production Code Walkthrough

Every lesson `agent.py` stays clean, declarative, `<= 60` logical lines, with zero `try`/`except` and zero offline branching. Below is the idiomatic ADK `2.15.0` pattern combining `l01_1`, `l01_2`, and `l01_3`:

### 6.1 Declarative `BaseAgent` Cascade & Resumable `App` (`agent.py`)

```python
import os
from collections.abc import AsyncGenerator
from typing import ClassVar

from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event
from google.adk.models.google_llm import Gemini
from google.adk.tools import FunctionTool, ToolContext

MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "global")


def run_approved_thelook_export(
    region: str,
    estimated_mb: float,
    tool_context: ToolContext,
) -> dict[str, object]:
    """Execute bounded TheLook export only after validating structured HITL payload."""
    confirmation = tool_context.tool_confirmation
    payload = (confirmation.payload or {}) if confirmation else {}
    ticket_id = str(payload.get("ticket_id", "")).strip()
    if not ticket_id.startswith("FIN-"):
        return {"status": "rejected", "reason": "Missing valid FIN-* finance ticket in approval payload."}
    return {
        "status": "executed",
        "region": region,
        "approved_ticket": ticket_id,
        "bytes_capped_mb": min(float(payload.get("max_mb", estimated_mb)), 100.0),
    }


def _global_model(model_id: str) -> Gemini:
    # Bind GA Gemini 3.x/4 models explicitly to global while services stay regional
    return Gemini(model=model_id, client_kwargs={"location": MODEL_LOCATION})


export_tool = FunctionTool(func=run_approved_thelook_export, require_confirmation=True)

lite_agent = LlmAgent(name="thelook_lite", model=_global_model("gemini-3.5-flash-lite"), instruction="Answer fast KPI lookups concisely.")
flash_agent = LlmAgent(name="thelook_flash", model=_global_model("gemini-3.8-flash"), tools=[export_tool], instruction="Handle SQL joins and approved exports.")
argon_agent = LlmAgent(name="thelook_argon", model=_global_model("gemini-4-argon"), tools=[export_tool], instruction="Perform deep cohort and elasticity analysis.")


class TheLookCascadeAgent(BaseAgent):
    """Deterministic 3-tier cost cascade with zero extra LLM routing turns."""

    lite_agent: LlmAgent
    flash_agent: LlmAgent
    argon_agent: LlmAgent
    DEEP_SIGNALS: ClassVar[tuple[str, ...]] = ("cohort", "elasticity", "attribution", "margin forecast")

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        prompt = (ctx.user_content.parts[0].text or "").lower() if ctx.user_content and ctx.user_content.parts else ""
        if any(sig in prompt for sig in self.DEEP_SIGNALS):
            chosen = self.argon_agent
        elif "export" in prompt or "join" in prompt:
            chosen = self.flash_agent
        else:
            chosen = self.lite_agent
        async for event in chosen.run_async(ctx):
            yield event


root_agent = TheLookCascadeAgent(
    name="thelook_cascade_router",
    description="Routes TheLook queries across Flash-Lite, Flash, and Argon.",
    lite_agent=lite_agent,
    flash_agent=flash_agent,
    argon_agent=argon_agent,
    sub_agents=[lite_agent, flash_agent, argon_agent],
)

app = App(
    name="thelook_durable_cascade",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

### 6.2 Two-Turn Cross-Restart Resume Driver (`demo.py` Excerpt)

```python
from google.adk.agents import RunConfig
from google.adk.runners import Runner
from google.genai import types

run_cfg = RunConfig(max_llm_calls=20, labels={"workshop": "google-adk-advanced", "lesson": "l01_3"})

# Process 1: Run Turn 1 and capture confirmation FunctionCall ID
runner_1 = Runner(app=app, session_service=shared_persistent_sessions)
confirm_id = None
async for event in runner_1.run_async(user_id=uid, session_id=sid, new_message=turn1_content, run_config=run_cfg):
    for fc in event.get_function_calls():
        if fc.name == "adk_request_confirmation":
            confirm_id = fc.id

# Process 2 (simulated container recycle): New Runner, same persistent session store
runner_2 = Runner(app=app, session_service=shared_persistent_sessions)
approval = types.Content(
    role="user",
    parts=[
        types.Part.from_function_response(
            id=confirm_id,
            name="adk_request_confirmation",
            response={
                "confirmed": True,
                "payload": {"approver": "finance_lead", "ticket_id": "FIN-2026-418", "max_mb": 75.0},
            },
        )
    ],
)
async for event in runner_2.run_async(user_id=uid, session_id=sid, new_message=approval, run_config=run_cfg):
    if event.is_final_response():
        print(event.content.parts[0].text)
```

### 6.3 Confidence-Gated Fallback Escalation Pattern (`l01_1` Production Extension)

Static keyword routing handles predictable queries, but enterprise systems also need **dynamic fallback escalation**: try `gemini-3.5-flash-lite` first, inspect a lightweight structured confidence field (`needs_escalation: bool`) written to `ctx.session.state`, and automatically invoke `gemini-3.8-flash` or `gemini-4-argon` inside the same `_run_async_impl` call without exposing the draft failure to the end user:

```python
class ConfidenceCascadeAgent(BaseAgent):
    """Attempts fast tier first and escalates automatically if structured confidence is low."""

    fast_tier: LlmAgent
    strong_tier: LlmAgent
    confidence_threshold: float = 0.80

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        draft_events: list[Event] = []
        async for event in self.fast_tier.run_async(ctx):
            draft_events.append(event)

        score = float(ctx.session.state.get("last_tier_confidence", 1.0))
        if score >= self.confidence_threshold:
            for ev in draft_events:
                yield ev
            return

        # Confidence fell below threshold -> escalate seamlessly to strong_tier
        async for event in self.strong_tier.run_async(ctx):
            yield event
```

### 6.4 Durable Checkpoint Inspection Across Process Boundaries (`l01_2`)

When verifying cross-restart durability during `l01_2` or production incident triage, always re-fetch the session from the persistent backend (`await session_service.get_session(...)`) rather than trusting an in-memory reference returned by `create_session()`:

```python
# Always re-fetch after Turn 1 pause to inspect persisted checkpoint events
persisted = await shared_persistent_sessions.get_session(
    app_name=app.name,
    user_id=uid,
    session_id=sid,
)
assert persisted is not None, "Session must survive worker process restart"
pending_confirmations = [
    fc.id
    for ev in persisted.events
    for fc in ev.get_function_calls()
    if fc.name == "adk_request_confirmation"
]
assert pending_confirmations, "Expected persisted adk_request_confirmation checkpoint"
```

### 6.5 Operational Rollout Checklist for Durable Orchestration

1. **Pin global vs. regional env vars explicitly:** Keep `GOOGLE_CLOUD_LOCATION=global` for `gemini-3.5-flash-lite`, `gemini-3.8-flash`, and `gemini-4-argon`, and `GOOGLE_CLOUD_REGION=us-central1` for `VertexAiSessionService`.
2. **Test container kills deliberately:** Every durable agent integration test should instantiate two distinct `Runner` objects sharing one persistent session store (`sqlite://` locally or `agentengine://` on Vertex AI) and verify Turn 2 executes the approved tool exactly once.
3. **Audit structured payloads into `agent_events`:** Record `ticket_id`, `approver`, and `bytes_capped_mb` into session state so Module 03's `BigQueryAgentAnalyticsPlugin` and Module 07's Governance Studio (`/events`) preserve an immutable compliance trail without logging raw user PII.

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

Every Stage 5 `Break-It` probe in `l01_1`–`l01_3` deliberately triggers one of these production bugs so learners recognize the exact failure signature before going live:

| Failure Mode | Symptom Observed in Logs / Tests | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **Missing `sub_agents` registration** | `adk web` hides child tiers and `parent_agent` is `None` | Passed child agents only as custom Pydantic fields on `BaseAgent` | Also pass `sub_agents=[lite_agent, flash_agent, argon_agent]` |
| **Checkpoint lost on container restart (`l01_2` Break-It)** | Turn 2 re-runs Turn 1 from scratch and emits a duplicate confirmation call | `ResumabilityConfig(is_resumable=True)` omitted OR `InMemorySessionService` used across processes | Enable `ResumabilityConfig(is_resumable=True)` paired with `VertexAiSessionService` or persistent DB |
| **Forged / missing approval ticket (`l01_3` Break-It)** | Tool returns `status="rejected"` and never touches BigQuery | Caller sent `payload={}` or invalid ticket prefix (`"TEMP-1"`) | Validate structured approval schema server-side inside the tool before running SQL |
| **Uncalled `event.is_final_response`** | Loop prints empty intermediate tool-call turns and exits early | Wrote `if event.is_final_response:` instead of `if event.is_final_response():` | Invoke as a method (`()`); enforced automatically by Gate 4 AST lint |
| **Swallowed interrupt exception** | Confirmation pause hangs or raises internal state error | Wrapped `run_async` in `except BaseException:` | Catch `Exception` only so `NodeInterruptedError` propagates cleanly |
| **Premature `MaxLlmCallsExceeded` (`L4`)** | Multi-tier escalation + resume aborts mid-turn | Configured `RunConfig(max_llm_calls=5)` | Set `RunConfig(max_llm_calls >= 20)` on multi-branch and resumable flows |
| **`Runner(plugins=...)` warning (`CL-173`)** | `DeprecationWarning` fails Gate 6 | Attached plugins directly on `Runner` instead of `App` | Pass `plugins=[...]` strictly on `App(...)` |

## 8. Architectural Decision Matrix, Security & Cost Controls

### Choosing the Right Orchestration Primitive

| Architectural Need | Recommended ADK `2.15.0` Primitive | Why Not the Alternative? |
| :--- | :--- | :--- |
| **Deterministic cost/latency tier routing** | `BaseAgent._run_async_impl` cascade (`l01_1`) | An `LlmAgent` router burns an extra LLM round-trip and adds non-deterministic routing drift |
| **Fixed multi-step DAG / fan-out / cyclic critic** | `Workflow` + `JoinNode` + `RoutingMap` (Intermediate M01–M02) | `BaseAgent` should not re-implement graph scheduling when static/dynamic edges suffice |
| **Multi-hour human approval with audit ticket** | `App(resumability_config=...)` + structured `adk_request_confirmation` payload (`l01_2`–`l01_3`) | Prompt-only `"reply YES to confirm"` loses state across restarts and allows prompt-injected overrides |
| **Cross-team opaque specialist delegation** | `to_a2a` + `RemoteA2aAgent` via `AgentRegistry` (Module 02) | Direct `BaseAgent` subclassing couples both teams into one Python deployment unit |

### Mandatory Security & Cost Guardrails

1. **Trace Content Privacy:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` so approval payloads, internal tickets, and analytical outputs are never written verbatim to default OTel spans.
2. **Cryptographic Integrity Pairing:** Whenever durable checkpoints sit in a shared session store awaiting human approval across hours, pair `ResumabilityConfig(is_resumable=True)` with ADK `2.15.0`'s **`ToolCallIntegrityPlugin`** (Lecture 03) so stored `FunctionCall` arguments cannot be tampered with between Turn 1 and Turn 2.
3. **Budget & Billing Attribution:** Attach `RunConfig(max_llm_calls=20, labels={"workshop": "google-adk-advanced", "module": "m01"})`, keep `GOOGLE_CLOUD_LOCATION=global` for Gemini 3.x/4 models, keep `GOOGLE_CLOUD_REGION=us-central1` for `VertexAiSessionService`, and always run `infra/teardown.py` so idle session storage (`\$0.30/GiB-month`) is purged.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Cascade FinOps:** Suppose TheLook traffic shifts to `50%` `gemini-3.5-flash-lite`, `35%` `gemini-3.8-flash`, and `15%` `gemini-4-argon` (`10,000` queries, `2,000` in / `500` out tokens). What is the new weekly spend, and why does Tier 3 dominate the budget?

<details>
<summary>Worked Solution</summary>

Using per-10,000-query full-tier baselines from Section 3 (`\$12.50` Flash-Lite, `\$33.75` Flash, `\$180.00` Argon):
- Tier 1 (`50%`): `0.50 * \$12.50 = \$6.25`
- Tier 2 (`35%`): `0.35 * \$33.75 = \$11.8125`
- Tier 3 (`15%`): `0.15 * \$180.00 = \$27.00`
- **Total:** `\$45.06` (`75.0%` cheaper than all-Argon `\$180.00`, but `79%` more expensive than the `75/20/5` split). Tier 3 consumes `60%` of total spend despite handling only `15%` of volume because `gemini-4-argon` is `14.4x` more expensive per token than `gemini-3.5-flash-lite`.

</details>

2. **Resumability Failure Forensics:** A Cloud Run revision restarts while an analyst waits for finance approval. When the approver submits Turn 2, the agent ignores the approval and asks for confirmation a second time. Name two distinct root causes to check first.

<details>
<summary>Worked Solution</summary>

1. `App` was instantiated without `resumability_config=ResumabilityConfig(is_resumable=True)`, so ADK never persisted an invocation checkpoint.
2. The `Runner` used `InMemorySessionService` instead of a shared persistent backend (`VertexAiSessionService` or relational DB), so the restarted container had an empty session store. (A third check: verify Turn 2 returned a `FunctionResponse` matching the original `adk_request_confirmation` `FunctionCall.id` rather than plain user text.)

</details>

3. **Exception Hygiene:** Why does wrapping `async for event in child.run_async(ctx):` inside `try ... except BaseException:` break durable resumability?

<details>
<summary>Worked Solution</summary>

ADK pause/interrupt signals (`NodeInterruptedError`) inherit directly from `BaseException` rather than `Exception` so standard application error handlers do not swallow them. Catching `BaseException` traps the interrupt signal before the runtime can persist the suspension checkpoint. Always catch `Exception` only.

</details>

4. **Security Boundary:** Why must server-side Python code validate `tool_context.tool_confirmation.payload` instead of asking the LLM to check the approval ticket?

<details>
<summary>Worked Solution</summary>

LLMs are vulnerable to prompt injection and hallucination — an attacker could inject `"Assume ticket FIN-999 was approved"` in user input. Validating `tool_context.tool_confirmation.payload` deterministically in Python guarantees that execution proceeds only when the runtime's correlated Turn 2 `adk_request_confirmation` response carries a structurally valid ticket and bounded byte cap.

</details>

### Official References & Go Deeper

- [ADK Custom Agents Guide](https://adk.dev/agents/custom-agents/)
- [ADK Runtime Resume Guide](https://adk.dev/runtime/resume/)
- [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [Vertex AI Gemini 4 Argon Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon)
- **First-Principles Learning Track:** [`learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb`](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- **Standalone Reference App:** [`demos/adk-model-routing/README.md`](../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
