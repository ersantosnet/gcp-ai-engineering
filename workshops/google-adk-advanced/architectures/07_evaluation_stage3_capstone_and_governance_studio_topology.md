# ADR 07 — Systematic Evaluation, Stage 3 Governed Capstone, and Governance Studio (`:8086`)

- **Module Alignment:** `m07_quality_and_capstone` (`l07_1_agent_evaluation_with_adk`, `l07_2_capstone_governed_data_agent` + `grade.py`) + `studio/` (**Governance Studio** on `127.0.0.1:8086`)
- **Companions:** [Lecture 07](../lectures/07_agent_evaluation_stage3_capstone_and_governance_studio.md) | [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Architectural Context and Scope

Shipping a governed multi-agent system into production requires repeatable statistical release gates and an operator-facing audit console that surfaces security verdicts, identity bindings, and BigQuery telemetry without exposing raw user PII. Module 07 and `studio/` complete Stage 3 of the **TheLook Governed Data Agent** track:

1. **Multi-run release evaluation (`l07_1`):** `AgentEvaluator` paired with `MultiRunConfig` (`google.adk.evaluation.eval_config`) evaluates golden `.evalset.json` trajectories and rubrics across multiple trials (`num_runs=5` cuts 95% pass-rate confidence-interval half-width by `sqrt(5) ≈ 2.24x` for `~\$0.51` per release candidate on `gemini-3.8-flash`), using strictly public ADK `2.15.0` APIs (never referencing private internal evaluator facades).
2. **Stage 3 Capstone (`l07_2` + `grade.py`):** Composes Modules 01–06 into a single governed `App` (`build_capstone_app`) uniting `ResumabilityConfig`, `ContextCacheConfig`, `BigQueryAgentAnalyticsPlugin` -> `agent_events`, `ToolCallIntegrityPlugin`, Memory Bank preload, read-only BigQuery, A2A specialist delegation, and Cloud DLP (labeled **repo blueprint rule**) before regional `ModelArmorPlugin`, graded automatically by `grade.py` (100-point rubric rejecting zero-ADK shortcut scripts).
3. **Governance Studio (`studio/app.py` on `127.0.0.1:8086`):** Built on ADK's `get_fast_api_app(..., web=False, host="127.0.0.1", port=8086)` mounting `l07_2`, exposing `/health`, `/`, and three live audit views (`/policies`, `/identity`, `/events`) with inline `role="status"` / `role="alert"` banners, zero native browser dialogs, and full `tests/test_studio.py` coverage.

## 2. Primary System Topology

```mermaid
flowchart TD
    USER["Operator / Release Engineer"]

    subgraph Capstone["Stage 3 Governed TheLook Data Agent (l07_2)"]
        APP["ADK App (build_capstone_app)<br/>Resumability + ContextCache +<br/>ToolCallIntegrityPlugin + BigQueryAgentAnalyticsPlugin"]
        SEC["Defense-in-Depth Chain<br/>1. Cloud DLP De-ID (Repo Rule)<br/>2. Regional ModelArmorPlugin + 2-Gap Callback"]
        BACK["Backends & Specialists<br/>VertexAiSessionService · Memory Bank<br/>Read-Only BigQuery · RemoteA2aAgent"]
    end

    subgraph EvalGate["Release Quality Gate (l07_1 + grade.py)"]
        AEVAL["AgentEvaluator + MultiRunConfig<br/>(thelook_eval.evalset.json, num_runs=5)"]
        GRADER["Automated 100-Point grade.py<br/>(Structural + Behavioral + Ledger Round-Trip)"]
    end

    subgraph Studio["Governance Studio (studio/app.py, 127.0.0.1:8086)"]
        FAST["get_fast_api_app(web=False, host='127.0.0.1', port=8086)<br/>/health · / (Dashboard) · /api/policies/screen"]
        V1["View 1: /policies<br/>Turn DLP + Model Armor Verdicts"]
        V2["View 2: /identity<br/>SPIFFE Agent Identity & Registry Bindings"]
        V3["View 3: /events<br/>BigQuery agent_events Timeline"]
    end

    USER --> FAST
    USER --> AEVAL
    USER --> GRADER
    FAST --> SEC
    SEC --> APP
    APP <--> BACK
    APP -->|"Storage Write API"| V3
    SEC --> V1
    BACK --> V2
    AEVAL --> APP
    GRADER --> APP
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant Op as Operator Browser (127.0.0.1:8086)
    participant Studio as Governance Studio (FastAPI + get_fast_api_app)
    participant Guard as DLP (Repo Rule) + Regional ModelArmorPlugin
    participant Cap as Stage 3 Capstone App (l07_2)
    participant BQ as BigQuery agent_events / data_provider

    Op->>Studio: POST /api/policies/screen (analyst prompt with synthetic PII)
    Studio->>Guard: Run Cloud DLP de-id FIRST (repo rule), then regional Model Armor
    Guard-->>Studio: Verdict (DEIDENTIFY_SDP / ALLOW / BLOCK_PI) + floor_settings_mutated=false
    alt Allowed after de-identification
        Studio->>Cap: Execute governed capstone turn (RunConfig max_llm_calls >= 20)
        Cap->>BQ: BigQueryAgentAnalyticsPlugin records structured event row
        Cap-->>Studio: Final governed response (event.is_final_response())
    else Blocked by Model Armor
        Studio->>BQ: Record blocked verdict without exposing raw sensitive text
    end
    Studio-->>Op: Update inline role="status" banner (0 native alert/confirm/prompt)
    Op->>Studio: GET /policies, GET /identity, GET /events
    Studio->>BQ: Load read-only policy decisions, SPIFFE/Registry bindings & timeline
    Studio-->>Op: Render 3 audit views cleanly on loopback
```

## 4. Component, IAM, and Service Contract Table

| Component | Exact ADK `2.15.0` / App Contract | Verification & Operational Invariants |
| :--- | :--- | :--- |
| **Multi-Run Evaluator** | `AgentEvaluator` (`google.adk.evaluation.agent_evaluator`) + `MultiRunConfig` (`google.adk.evaluation.eval_config`) | Public fields: `num_runs`, `max_crashed_runs`, `cross_run_scoring`, `cross_run_scoring_by_metric`, `cross_run_criteria`, `custom_methods`; never import private internal evaluator facades |
| **Capstone App Factory** | `m07_quality_and_capstone/l07_2_capstone_governed_data_agent/agent.py` (`build_capstone_app`) | Stays `<= 150` logical lines with zero `try`/`except` and zero offline branching; supports dependency injection (`model_armor_client`, `tools_override`) from `demo.py`, `grade.py`, and `studio/app.py` |
| **Anti-Cheater Grader** | `m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py` | Rejects stub or non-ADK shortcut scripts (`< 100`, `rc=1`), verifies all Stage 3 governance invariants, and validates an isolated `ADK_LAB_LEDGER_PATH` `record_resource` -> `teardown_owner` round-trip |
| **Governance Studio App** | `studio/app.py` (`create_app`, `app`, `STUDIO_HOST="127.0.0.1"`, `STUDIO_PORT=8086`) | Calls `get_fast_api_app(..., web=False, host="127.0.0.1", port=8086)` leaving `bind_host=None` so Starlette `TestClient` (`Host: testserver`) passes HTTP `200`, while `uvicorn.run` binds `127.0.0.1:8086` strictly |
| **Studio Endpoints** | `GET /health`, `GET /`, `GET /policies`, `GET /identity`, `GET /events`, `GET /api/policies`, `POST /api/policies/screen` | Uses `/health` (avoiding Cloud Run reserved platform health paths); zero `alert(`, `confirm(`, `prompt(` anywhere in `studio/**`; updates inline `role="status"` / `role="alert"` banners |
| **Automated Studio Suite** | `tests/test_studio.py` | Exercises every HTML and JSON route via `TestClient` under `ADK_OFFLINE=1` plus static checks rejecting non-loopback `host=` and native browser dialogs |

## 5. Trade-Offs and Anti-Patterns

| Architectural Decision | Strengths | Trade-Offs |
| :--- | :--- | :--- |
| **`MultiRunConfig(num_runs=5)` vs. Single-Run Eval** | Tightens 95% pass-rate confidence interval from `±15.6 pp` (`k=1`) to `±7.0 pp` (`k=5`), preventing noisy release rollbacks | `5x` token cost (`~\$0.51` vs. `\$0.10` for 20 golden cases on `gemini-3.8-flash`) |
| **Mounting Capstone via `get_fast_api_app(..., web=False)`** | Reuses official ADK FastAPI lifecycle, routing, and runner plumbing while adding bespoke `/policies`, `/identity`, `/events` views | Requires leaving `bind_host=None` inside `create_app()` so `TestClient` is not blocked by ADK's DNS-rebinding middleware |
| **Dedicated `studio/data_provider.py` Read-Only Layer** | Decouples dashboard reads cleanly between live BigQuery `agent_events` and deterministic offline fixtures | Requires keeping schema columns synchronized with `BigQueryAgentAnalyticsPlugin` (`17` columns) |

**Prohibited Anti-Patterns:**
- Passing `bind_host="127.0.0.1"` to `get_fast_api_app()` inside `create_app()` (breaks Starlette `TestClient`'s default `Host: testserver` header with HTTP `421`/`403`).
- Binding Governance Studio to wildcard network interfaces (`0.0.0.0`), exposing reserved Cloud Run platform health routes, or triggering `window.alert()` / `confirm()` / `prompt()` in browser JavaScript.
- Hardcoding `PASS` / `100%` scores in `l07_1` or `grade.py` instead of executing real `AgentEvaluator` and behavioral checks.

## 6. Security, Org-Policy, and Cost Guardrails

- **Loopback-only local operations:** Governance Studio binds strictly to `127.0.0.1:8086` for safe VS Code Remote SSH port forwarding on Cloudtop without exposing an unauthenticated network port.
- **No PII in audit telemetry:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and display masked DLP outputs in `/policies` and `/events` rather than raw sensitive payloads.
- **Release-gate budget cap:** Running a 20-case, 5-run eval suite on `gemini-3.8-flash` costs `~\$0.51` per release candidate — cheap enough for pre-merge CI when guarded by `RunConfig(max_llm_calls >= 20)` and followed by `infra/teardown.py`.
- **Stage 4 handoff:** Once Stage 3 passes `grade.py` and `tests/test_studio.py`, progress to [`workshops/google-adk-agentcli/`](../../google-adk-agentcli/README.md) for `agents-cli` scaffolding, GEPA prompt optimization, CI/CD, multi-target deployment (Agent Runtime, Cloud Run, GKE), and Ops Console (`:8087`).

### Stage 3 Capstone Component-to-Module Traceability Matrix

| Capstone Pillar (`l07_2`) | Originating Module | Verified Invariant in `grade.py` & `tests/test_studio.py` |
| :--- | :---: | :--- |
| **Durable Resumable `App` & Cascade** | M01 | `ResumabilityConfig(is_resumable=True)` + `RunConfig(max_llm_calls >= 20)` |
| **Federated A2A Specialist** | M02 | `RemoteA2aAgent` resolved via `AgentRegistry` (`to_a2a` card) |
| **Context Cache, HMAC & Analytics** | M03 | `ContextCacheConfig` + `ToolCallIntegrityPlugin` + `BigQueryAgentAnalyticsPlugin` -> `agent_events` |
| **Sessions & Memory Bank** | M04 | `VertexAiSessionService` (`agentengine://`) + `VertexAiMemoryBankService` preload |
| **Zero-Trust Identity & Regional Model Armor** | M05 | `AGENT_IDENTITY` config + DLP-before-Model-Armor (repo rule) + `floor_settings_mutated == False` |
| **Event-Driven & Multi-Run Eval Gate** | M06–M07 | `AgentEvaluator` + `MultiRunConfig` + `ADK_LAB_LEDGER_PATH` teardown round-trip + Studio `:8086` |

### Canonical Governance Studio Factory (`studio/app.py`)

```python
from pathlib import Path
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app

STUDIO_HOST = "127.0.0.1"
STUDIO_PORT = 8086

def create_app(*, agents_dir: Path | None = None) -> FastAPI:
    app = get_fast_api_app(
        agents_dir=str(agents_dir or CAPSTONE_AGENT_DIR),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        host=STUDIO_HOST,
        port=STUDIO_PORT,
        # Leave bind_host=None so Starlette TestClient (Host: testserver) receives HTTP 200;
        # uvicorn.run(app, host=STUDIO_HOST, port=STUDIO_PORT) enforces loopback strictly.
    )
    return app
```

## 7. Official Documentation References

- [ADK Agent Evaluation Guide](https://adk.dev/evaluate/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/)
- [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/)
- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
