# ADR 01 — Custom `BaseAgent` Cascade, Durable Resumability, and Structured Payload HITL

- **Module Alignment:** `m01_advanced_agents_and_durable_orchestration` (`l01_1_custom_base_agent_model_cascade`, `l01_2_durable_resumable_graphs`, `l01_3_structured_payload_approvals`)
- **Companions:** [Lecture 01](../lectures/01_custom_base_agents_durable_resumability_and_hitl.md) | [Cheatsheet 01](../cheatsheets/01_app_runconfig_resumability_and_base_agent.md) | [Deck 01](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## 1. Architectural Context and Scope

Enterprise analytics assistants cannot route every user question to the most expensive reasoning model, nor can they lose multi-step approval state when a Cloud Run revision recycles or an executive approves a data export four hours later. Module 01 establishes three core ADK `2.15.0` durability primitives for the **TheLook Governed Data Agent**:

1. **Deterministic model cascade (`l01_1`):** Subclassing `google.adk.agents.BaseAgent` (`_run_async_impl`) routes queries across `gemini-3.5-flash-lite` (75% simple lookups), `gemini-3.8-flash` (20% multi-table SQL), and `gemini-4-argon` (5% complex margin/cohort reasoning) on `GOOGLE_CLOUD_LOCATION=global`, cutting 10,000-query spend from `\$180.00` (all-Argon) to `\$25.13` (`86.0%` savings).
2. **Cross-restart resumability (`l01_2`):** Packaging the agent inside `App(..., resumability_config=ResumabilityConfig(is_resumable=True))` backed by persistent `VertexAiSessionService` (or SQLite/Firestore) checkpoints invocation state so a new process instance resumes from the interrupted step instead of re-executing prior LLM calls.
3. **Structured payload HITL (`l01_3`):** Extending boolean tool confirmation to carry a typed approval payload (approver ID, justification ticket, approved byte limit) inside the Turn 2 `FunctionResponse(response={"confirmed": True, "payload": ...})`, audited before BigQuery execution proceeds.

## 2. Primary System Topology

```mermaid
flowchart LR
    USER["TheLook Analyst Request"] --> APP["ADK App Container<br/>ResumabilityConfig(is_resumable=True)"]
    APP --> CLASS["BaseAgent._run_async_impl<br/>Deterministic Cascade Router"]
    CLASS -->|"Simple Lookup (75%)"| LITE["Tier 1: gemini-3.5-flash-lite<br/>($0.25 / $1.50 per 1M, global)"]
    CLASS -->|"Multi-Join SQL (20%)"| FLASH["Tier 2: gemini-3.8-flash<br/>($0.75 / $3.75 per 1M, global)"]
    CLASS -->|"Deep Cohort Audit (5%)"| ARGON["Tier 3: gemini-4-argon<br/>($4.00 / $20.00 per 1M, global)"]
    LITE --> CKPT["Persistent Session Checkpoint<br/>(VertexAiSessionService / DB)"]
    FLASH --> CKPT
    ARGON --> CKPT
    CKPT --> HITL["Structured Payload HITL Gate<br/>(adk_request_confirmation)"]
    HITL -->|"Approved + Payload"| BQ["BigQuery Read-Only Execution<br/>(thelook_ecommerce)"]
    HITL -->|"Rejected"| DENY["Audited Denial Response"]
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant Client as Analyst Client
    participant P1 as Worker Process #1 (App + Runner)
    participant Sess as Persistent Session Store
    participant Tool as BigQuery Export Tool (require_confirmation)
    participant P2 as Worker Process #2 (After Restart)

    Client->>P1: Turn 1: Export high-volume TheLook order slice
    P1->>P1: BaseAgent._run_async_impl selects Tier 2 (gemini-3.8-flash)
    P1->>Tool: Dry-run exceeds policy threshold -> require_confirmation=True
    P1->>Sess: Persist checkpoint + invocation_id + requested_tool_confirmations
    P1-->>Client: Event carrying adk_request_confirmation function call
    Note over P1,P2: Container recycles or scales to zero while waiting for human approval
    Client->>P2: Turn 2: FunctionResponse(id, response=confirmed True + payload ticket/reason)
    P2->>Sess: Rehydrate session events & checkpoint state
    P2->>Tool: Validate structured payload & execute BigQuery query
    Tool-->>P2: Bounded query result rows
    P2-->>Client: Final Event (verified via event.is_final_response())
```

## 4. Component, IAM, and Service Contract Table

| Component | ADK `2.15.0` Symbol & Import | Key Configuration & Invariants |
| :--- | :--- | :--- |
| **Custom Orchestrator** | `BaseAgent` (`google.adk.agents`) | Override `async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]`; declare children in `sub_agents=[...]` so parent links and `adk web` graph inspection remain intact |
| **App Container** | `App` (`google.adk.apps`) | Fields: `name`, `root_agent`, `plugins`, `events_compaction_config`, `context_cache_config`, `resumability_config`; always attach plugins here (never `Runner(plugins=...)`) |
| **Resumability Policy** | `ResumabilityConfig` (`google.adk.apps`) | Set `ResumabilityConfig(is_resumable=True)` and pair with a persistent session service (`VertexAiSessionService` or DB); `InMemorySessionService` loses checkpoints across process restarts |
| **Execution Guardrails** | `RunConfig` (`google.adk.agents`, `extra='forbid'`) | Set `max_llm_calls >= 20` (`L4`) for multi-branch cascades and payload resume turns; unknown fields raise Pydantic `ValidationError` |
| **Confirmation Protocol** | `adk_request_confirmation` & `event.actions.requested_tool_confirmations` | Turn 1 captures confirmation `FunctionCall.id`; Turn 2 submits `types.Part.from_function_response(name="adk_request_confirmation", response={"confirmed": True, "payload": {...}})` |
| **Event Terminal Check** | `event.is_final_response()` | Always invoke as a **method** (`()`); reading `event.is_final_response` as an attribute is always truthy and fails Gate 4 AST lint |

## 5. Trade-Offs and Anti-Patterns

| Option | Strengths | Trade-Offs / Constraints |
| :--- | :--- | :--- |
| **Custom `BaseAgent` Cascade** | Deterministic zero-LLM routing logic, exact cost control (`86.0%` cheaper than all-Argon), explicit fallback escalation on confidence failure | Requires Python subclassing and explicit `sub_agents` registration |
| **Single `LlmAgent` with `gemini-4-argon`** | Zero routing code; highest baseline reasoning on every query | `7.2x` higher spend on routine queries and higher median latency |
| **Boolean HITL vs. Structured Payload HITL** | Boolean confirmation is simplest for yes/no gates; structured payload captures approver identity, Jira/ticket ID, and bounded overrides in the session audit trail | Structured payload requires schema validation in the tool before execution |

**Prohibited Anti-Patterns:**
- Catching `BaseException` around `sub_agent.run_async(ctx)` or `ctx.run_node(...)`, which swallows interrupt/resume signals; catch `Exception` only.
- Omitting `ResumabilityConfig(is_resumable=True)` while testing cross-restart resume (ADK starts a brand-new invocation instead of replaying checkpointed tool confirmation).
- Using `InMemorySessionService` in production Cloud Run services where scale-to-zero wipes suspended approvals.

## 6. Security, Org-Policy, and Cost Guardrails

- **Server-side payload validation:** Never trust unvalidated client confirmation payloads; verify approver ticket format and enforce maximum BigQuery `maximum_bytes_billed` (`>= 10 MB`) inside the tool before executing.
- **Model location & billing hygiene:** Route `gemini-3.5-flash-lite`, `gemini-3.8-flash`, and `gemini-4-argon` through `GOOGLE_CLOUD_LOCATION=global`, while keeping persistent session stores regional (`GOOGLE_CLOUD_REGION=us-central1`).
- **Loop and budget bounds:** Configure `RunConfig(max_llm_calls >= 20)` and label requests with `RunConfig(labels={"workshop": "google-adk-advanced", "module": "m01"})` for BigQuery billing attribution, with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

### Canonical Resumable `App` & Payload Resume Contract

```python
from google.adk.agents import BaseAgent, LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.genai import types

app = App(
    name="thelook_durable_analyst",
    root_agent=cascade_agent,  # BaseAgent subclass with sub_agents=[lite, flash, argon]
    resumability_config=ResumabilityConfig(is_resumable=True),
)

# Turn 2 resume message submitted after container restart:
resume_msg = types.Content(
    role="user",
    parts=[
        types.Part.from_function_response(
            name="adk_request_confirmation",
            response={
                "confirmed": True,
                "payload": {
                    "approver": "finance_lead",
                    "ticket_id": "FIN-2026-418",
                    "max_bytes_billed": 50_000_000,
                },
            },
        )
    ],
)
```

### Model Cascade Tier Economics (`10,000` Queries, `2,000` in / `500` out)

| Strategy / Tier | Traffic Share | Model (`GOOGLE_CLOUD_LOCATION=global`) | Unit Price (In / Out per 1M) | Batch Spend (`10,000` Queries) |
| :--- | :---: | :--- | :---: | :---: |
| **Tier 1 — Fast Triage** | `75%` | `gemini-3.5-flash-lite` | `\$0.25 / \$1.50` | `\$9.38` |
| **Tier 2 — SQL & Synthesis** | `20%` | `gemini-3.8-flash` | `\$0.75 / \$3.75` | `\$6.75` |
| **Tier 3 — Deep Escalation** | `5%` | `gemini-4-argon` | `\$4.00 / \$20.00` | `\$9.00` |
| **3-Tier Cascade Total** | `100%` | Weighted blend (`75/20/5`) | Blended | **`\$25.13`** (`-86.0%` vs. all-Argon `\$180.00`) |

### Failure Modes and Recovery Matrix

| Failure Mode | Observable Symptom | Root Cause | Recovery Action |
| :--- | :--- | :--- | :--- |
| **Restart replays Turn 1 from scratch** | Duplicate confirmation prompt after pod recycle | `ResumabilityConfig(is_resumable=True)` omitted or `InMemorySessionService` used | Enable `ResumabilityConfig(is_resumable=True)` with `VertexAiSessionService` / DB |
| **Payload confirmation silently dropped** | Tool executes with `payload=None` or errors | Client sent plain text `"approved"` instead of `FunctionResponse` matching `FunctionCall.id` | Send `Part.from_function_response(name="adk_request_confirmation", ...)` |
| **Escalation loop hits call cap** | `MaxLlmCallsExceeded` before Argon completes | `RunConfig(max_llm_calls)` set too low (`< 20`) | Raise `max_llm_calls >= 20` (`L4`) and cap retries per cascade tier |
| **Final answer missed in streaming loop** | Runner exits after first intermediate tool event | Checked `if event.is_final_response:` without `()` | Always call `if event.is_final_response():` as a method |

## 7. Official Documentation References

- [ADK Custom Agents Guide](https://adk.dev/agents/custom-agents/)
- [ADK Runtime Resume Guide](https://adk.dev/runtime/resume/)
- [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [Vertex AI Gemini 4 Argon Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
