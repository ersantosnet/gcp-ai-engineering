# Architecture 01 — Agent Foundations and Event Loop Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 01](../lectures/01_agent_foundations_on_vertex_ai.md) | [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md)

## 1. Architectural Context and Design Mandate

Module 01 (`m01_agent_foundations`, Lessons `l01_1`–`l01_4`) establishes the foundational runtime stack for every subsequent module in the **TheLook Analyst** track. Rather than treating a Gemini call as a stateless single HTTP request, ADK `2.15.0` separates **declarative agent specification** (`LlmAgent` + `App`) from **stateful asynchronous orchestration** (`Runner` + `SessionService` + `Event` stream).

This separation satisfies four concrete engineering requirements:
1. The exact same `agent.py` file must execute identically inside `demo.py`, `adk run`, `adk web`, `adk api_server`, `pytest`, and Vertex AI Agent Runtime.
2. Plugin attachment must happen on `App(plugins=[...])` to eliminate deprecated `Runner(plugins=...)` warnings in ADK `2.15.0`.
3. Every invocation must be bounded by `RunConfig(max_llm_calls=...)` and attributed with FinOps `labels`.
4. Event loop consumers must invoke `event.is_final_response()` as a method and honor `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` by default.

## 2. Primary System Topology

```mermaid
flowchart TB
    subgraph ENTRY["Entry Surfaces (Loopback Only in Dev)"]
        CLI["adk run / demo.py"]
        WEB["adk web (127.0.0.1:8000)"]
        API["adk api_server (127.0.0.1:8000)"]
    end

    subgraph LOADER["Discovery & Packaging Layer"]
        NL["NestedAgentLoader<br/>(Valid Python IDs: mNN_slug/lNN_M_slug)"]
        APP["App(name, root_agent, plugins)"]
        AGT["LlmAgent<br/>(GenerateContentConfig + ThinkingConfig)"]
        NL --> APP --> AGT
    end

    subgraph EXEC["Execution & State Layer"]
        RUN["Runner / InMemoryRunner<br/>(RunConfig: max_llm_calls, labels)"]
        SES["SessionService<br/>(InMemory or .adk Local Store)"]
        EVT["Immutable Event Stream<br/>(usage_metadata + EventActions)"]
        RUN --> SES
        RUN --> EVT
    end

    subgraph CLOUD["Google Cloud Vertex AI"]
        VAI["Vertex AI Gemini Endpoint<br/>(gemini-3.8-flash / flash-lite / 4-argon)"]
        TEL["Cloud Trace (--otel_to_cloud)<br/>(Message Content Disabled)"]
    end

    CLI --> NL
    WEB --> NL
    API --> NL
    APP --> RUN
    RUN -->|"Dual Enterprise Env + ADC"| VAI
    VAI --> EVT
    RUN -.->|"Optional OTel Spans"| TEL
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant Caller as Caller / adk web
    participant Runner as Runner.run_async()
    participant Session as SessionService
    participant Agent as LlmAgent (App)
    participant Vertex as Vertex AI Gemini

    Caller->>Session: await create_session(app_name, user_id)
    Session-->>Caller: Session(id, state={}, events=[])
    Caller->>Runner: run_async(user_id, session_id, new_message, run_config)
    Runner->>Session: append_event(user Event)
    loop While model requests tools and calls < max_llm_calls
        Runner->>Agent: build_llm_request(history + GenerateContentConfig + labels)
        Agent->>Vertex: generate_content(gemini-3.8-flash)
        Vertex-->>Agent: Candidate + usage_metadata + finish_reason
        Agent-->>Runner: yield Event(author, content, actions)
        Runner->>Session: append_event(model Event + state_delta)
        Runner-->>Caller: yield Event
        Caller->>Caller: check event.is_final_response()
    end
    Caller->>Session: await get_session(app_name, user_id, session_id)
    Session-->>Caller: Fresh Session snapshot with committed events
```

## 4. Service-to-Module and Component Contract Matrix

### Core Runtime Responsibility Split

| Component | Module / Import Path | Owns | Explicitly Does NOT Own |
| :--- | :--- | :--- | :--- |
| **`LlmAgent`** | `google.adk.agents.LlmAgent` | Prompt instructions, model ID, `GenerateContentConfig`, `ThinkingConfig`, tool declarations. | Session persistence, CLI parsing, offline test branching. |
| **`App`** | `google.adk.apps.App` | Logical `name`, `root_agent`, `plugins` list, caching/compaction/resumability configs. | Network binding or individual HTTP request routing. |
| **`Runner`** | `google.adk.runners.Runner` | Asynchronous yield-commit-resume loop, enforcing `RunConfig(max_llm_calls=...)`, persisting events. | Business SQL logic or prompt wording. |
| **`RunConfig`** | `google.adk.agents.RunConfig` | Per-turn overrides (`max_llm_calls`, `streaming_mode`, `labels`, `telemetry`), strict `extra='forbid'`. | Permanent agent identity or static system instructions. |
| **`NestedAgentLoader`** | `google.adk.cli.utils.agent_loader` | Discovering valid-identifier `mNN_slug/lNN_M_slug` packages from the workshop root. | Loading hub directories (`lectures/`, `assets/`). |

### Vertex AI Model Tier Matrix (`adk_lab/pricing.json`, Retrieved `2026-11-24`)

| Model ID | Input / 1M | Output / 1M | 1,000-Turn Cost (`1800` in / `450` out) | Architectural Fit |
| :--- | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | \$0.25 | \$1.50 | \$1.125 | High-volume classification and low-latency triage. |
| `gemini-3.8-flash` | \$0.75 | \$3.75 | \$3.038 | **Default TheLook Analyst:** strong tool calling and schema reliability. |
| `gemini-4-argon` | \$4.00 | \$20.00 | \$16.200 | Deep synthesis where `5.3x` Flash premium is justified by accuracy gain. |

## 5. Architectural Trade-Offs and Anti-Patterns

- **Trade-Off — `InMemoryRunner` vs. Full `Runner`:** `InMemoryRunner(app=app)` removes boilerplate in unit tests and `l01_1`–`l01_4`, while `Runner(app=app, session_service=..., artifact_service=...)` is required once sessions persist across restarts (`m04`).
- **Trade-Off — `ThinkingConfig` Budget vs. Latency:** Setting a bounded `thinking_budget` (e.g., `256`–`512` tokens) improves analytical accuracy on multi-constraint prompts while preventing unbounded output token spend (`thinking` tokens bill at output rates).
- **Anti-Pattern 1 — Uncalled `event.is_final_response`:** Reading `if event.is_final_response:` without `()` evaluates a bound method object (always `True`), causing intermediate tool-call events to overwrite the final text answer.
- **Anti-Pattern 2 — Binding `adk web` or `adk api_server` to `0.0.0.0`:** Both servers are unauthenticated development interfaces; binding outside `127.0.0.1` exposes local credentials and tool execution to the network.
- **Anti-Pattern 3 — Confusing `adk telemetry` with Cloud Trace:** `adk telemetry disable` toggles CLI usage analytics only; it never affects OpenTelemetry tracing (`--otel_to_cloud`) or prompt content redaction.

## 6. Security, Org-Policy, and Cost Guardrails

- **Warning-Free Vertex AI Auth:** Export both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` with keyless ADC (`gcloud auth application-default login`).
- **Span Payload Privacy:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` so raw customer questions and BigQuery rows never leak into Cloud Trace spans.
- **Deterministic Loop & Token Caps:** Always set `RunConfig(max_llm_calls=<=12)` and `GenerateContentConfig(max_output_tokens=1024)` plus lowercase billing `labels` (`{"workshop": "google-adk", "lesson": "l01_3"}`).
- **Local Storage Hygiene:** Git-ignore `.adk/` directories created by default `--use_local_storage` during local `adk web` runs.

## 7. Reference Implementation Contract and Verification Criteria

The canonical `m01` entry contract pairs a minimal declarative `agent.py` with an explicit `App` wrapper and a `RunConfig`-bounded `Runner`:

```python
import os
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App
from google.genai import types

root_agent = LlmAgent(
    name="thelook_foundations_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Concise TheLook retail KPI assistant on Vertex AI.",
    instruction="Respond with structured bullet summaries and avoid speculation.",
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2,
        max_output_tokens=1024,
        thinking_config=types.ThinkingConfig(include_thoughts=False, thinking_budget=256),
        labels={"workshop": "google-adk", "module": "m01"},
    ),
)

app = App(name="thelook_foundations_app", root_agent=root_agent, plugins=[])
default_run_config = RunConfig(max_llm_calls=8, labels={"workshop": "google-adk"})
```

### Module 01 Acceptance Assertions

- `NestedAgentLoader` discovers `l01_1` through `l01_4` from `workshops/google-adk-basics/` without importing any hub directory.
- Running `demo.py` without live ADC exits with code `2`; running `demo.py --offline` completes all 6 stages with zero `DeprecationWarning`s.
- Every event loop calls `event.is_final_response()` with parentheses and prints token usage + dated `pricing.json` cost estimates.
- `adk web --host 127.0.0.1 --port 8000 .` binds strictly to loopback and surfaces the interactive trace viewer cleanly.

## 8. Official Documentation References

- [ADK Python Quickstart](https://adk.dev/get-started/python/)
- [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
- [ADK App Container and Plugins Guide](https://adk.dev/apps/)
- [ADK Runtime Event Loop](https://adk.dev/runtime/event-loop/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [ADK Events and EventActions Guide](https://adk.dev/events/)
- [ADK Web Interface (adk web) Guide](https://adk.dev/runtime/web-interface/)
- [Gemini 3.8 Flash Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)
