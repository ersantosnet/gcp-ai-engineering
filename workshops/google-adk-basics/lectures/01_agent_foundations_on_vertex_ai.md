# Lecture 01 — Agent Foundations, Event Loop, and Vertex AI Runtime

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 01](../architectures/01_agent_foundations_and_event_loop_topology.md) | [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md) | [Cheatsheet 02](../cheatsheets/02_runner_session_and_event_api.md) | [Slide Deck 01](../slides/01_foundations_and_structured_contracts_deck.md)

**Module Covered:** `m01_agent_foundations` (`l01_1_hello_agent_on_vertex_ai`, `l01_2_runner_sessions_and_events`, `l01_3_generation_config_and_labels`, `l01_4_app_and_adk_cli`)

## 1. Engineering Problem and Production Stakes

Most teams build their first generative AI prototype by wrapping a single `generate_content()` HTTP call inside a Python script or notebook cell. That approach works for a five-minute proof of concept, yet it breaks down rapidly the moment the prototype becomes **TheLook Analyst**—an internal retail analytics agent serving merchandise planners, finance managers, and category leads over `bigquery-public-data.thelook_ecommerce`.

Three concrete production failure modes explain why enterprises move from ad-hoc model scripts to the **Google Agent Development Kit (`google-adk 2.15.0`)**:

1. **Unbounded Token Loops and Unattributed Cloud Spend:** When an analytical prompt triggers multiple reasoning turns or repeated retries against an ambiguous request, a hand-rolled `while` loop without a hard call ceiling can burn tens of thousands of tokens before anyone notices. Worse, without structured Vertex AI billing `labels` and model tier discipline, finance teams cannot separate development experimentation from production KPI queries or identify why an overly expensive flagship model was used for simple category triage.
2. **Broken Multi-Turn State and Subtle Event-Loop Bugs:** Real analysts ask follow-up questions (*"Now filter that revenue summary to Outerwear in Q4"*). Hand-rolled prompt arrays often drop tool calls, duplicate partial streaming chunks, or silently mishandle final-response detection. In earlier ADK workshops, a classic Python bug—writing `if event.is_final_response:` instead of `if event.is_final_response():`—appeared across 17 standalone runners. Because a bound Python method object is always truthy, intermediate tool-call events silently overwrote final user answers whenever a turn emitted more than one event.
3. **Environment Drift, Fragile Credentials, and Packaging Friction:** Hardcoded API keys, notebook-only scripts, and silent `except` fallbacks that print fake answers mask broken Google Cloud IAM permissions until launch day. Similarly, naming folders with leading digits or hyphens breaks ADK `2.15.0`'s dynamic package discovery (`NestedAgentLoader`), preventing engineers from inspecting the exact same agent code inside `adk web`, `pytest`, and Vertex AI Agent Runtime.

Module 01 eliminates all three failure classes up front. By the end of Lessons `l01_1` through `l01_4`, you have a clean, warning-free, pure-Python `LlmAgent` wrapped in an `App`, executed through `Runner` with hard `RunConfig(max_llm_calls=...)` bounds, authenticated via keyless Application Default Credentials (ADC) on Vertex AI, and inspectable locally on loopback `127.0.0.1:8000`.

## 2. Core Mental Model and First Principles

To reason cleanly about any ADK `2.15.0` application, separate **what an agent is** from **how an agent executes**. ADK enforces a strict four-object decomposition that remains identical from your laptop all the way to Vertex AI Agent Runtime:

| Layer | ADK Primitive | Responsibility | Lifespan |
| :--- | :--- | :--- | :--- |
| **Specification** | `LlmAgent` | Declares identity (`name`), model tier (`model`), instructions, `GenerateContentConfig`, `ThinkingConfig`, and tools. | Immutable definition per release |
| **Application Boundary** | `App` | Binds `name`, `root_agent`, cross-cutting `plugins`, caching, compaction, and resumability policies. | Process / deployment lifetime |
| **Execution Engine** | `Runner` / `InMemoryRunner` | Drives the asynchronous yield-commit-resume loop, enforces `RunConfig`, and coordinates Session/Artifact/Memory services. | Server or CLI execution lifetime |
| **Audit & Continuity Log** | `Session` & `Event` | Records every user message, model turn, tool call, `usage_metadata`, and atomic `EventActions` state delta. | Persisted across user turns |

### Three First-Principles Invariants

- **Invariant 1 — Declarative Purity of `agent.py`:** An `agent.py` file should declare `root_agent` (and optionally `app`) in `<= 60` logical lines with zero `try`/`except` blocks, zero CLI parsing, and zero offline mock branches. Keeping side effects out of `agent.py` guarantees that `adk web`, `adk run`, `adk api_server`, `pytest`, and `adk deploy agent_engine` all import the exact same Python object deterministically.
- **Invariant 2 — Event-Driven Yield-Commit-Resume Semantics:** `Runner.run_async()` is an asynchronous generator. Whenever `LlmAgent` produces a candidate response, requests a tool call, or completes a tool execution, it yields an `Event`. The `Runner` immediately commits that event (along with `event.actions.state_delta` and `event.actions.artifact_delta`) to the `SessionService` **before** yielding the event to the caller and resuming the agent. This guarantees that downstream steps always observe committed state and prevents split-brain memory.
- **Invariant 3 — Live-by-Default Fail-Fast Discipline:** In this workshop track, live execution on Google Cloud Vertex AI is the default. If ADC credentials or `GOOGLE_CLOUD_PROJECT` are missing, `adk_lab.preflight` exits immediately with status code `2` and prints exact setup steps—it never fabricates a simulated answer during a live run. Deterministic local CI uses an explicit `--offline` flag that substitutes `adk_lab.offline.ScriptedLlm` v2 outside `agent.py`.

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: Choosing the Right Vertex AI Model Tier

Selecting a Gemini model is not an aesthetic preference—it is an operational capacity and FinOps decision. Every agent turn pays two separate token rates: **input tokens** (system instruction, conversation history, tool schemas, and tool outputs) and **output tokens** (reasoning/thinking tokens plus visible response text). Because output tokens cost **`5x` to `6x`** more per million tokens than input tokens across Vertex AI Gemini tiers, bloated prompts and unconstrained reasoning budgets compound rapidly across multi-turn conversations.

The primary operational knobs you tune in Module 01 are:

| Knob | Where You Set It | Effect on Latency & Spend |
| :--- | :--- | :--- |
| `model` | `LlmAgent(model=...)` | Shifts unit token pricing by up to `14.4x` between Flash-Lite and flagship tiers. |
| `max_output_tokens` | `GenerateContentConfig(...)` | Hard ceiling on worst-case output token spend per model invocation. |
| `thinking_budget` | `ThinkingConfig(...)` | Bounds hidden reasoning tokens (which bill at output rates) for predictable p95 latency. |
| `max_llm_calls` | `RunConfig(max_llm_calls=12)` | Prevents runaway loops when a tool repeatedly returns recoverable errors. |
| `labels` | `GenerateContentConfig` / `RunConfig` | Tags Vertex AI API usage for BigQuery billing export attribution. |

### 4-Line Python Cost Sizing Rule

You can compute the exact projected spend of any model workload directly against `workshops/google-adk-shared/adk_lab/pricing.json` (retrieved `2026-11-24`):

```python
def estimate_turns_usd(turns: int, in_tok: int, out_tok: int, in_rate: float, out_rate: float) -> float:
    in_cost = (turns * in_tok / 1_000_000) * in_rate
    out_cost = (turns * out_tok / 1_000_000) * out_rate
    return round(in_cost + out_cost, 3)
```

### Worked Numerical Example: 1,000 TheLook Analyst Turns

Suppose your retail analytics team runs **1,000 turns** of the Stage 1 TheLook Analyst agent during a monthly business review cycle. Each turn averages **1,800 input tokens** (system policy, conversation context, and tool metadata) and **450 output tokens** (structured KPI summary plus brief explanation). Total token volume is:

- Total input tokens: `1,000 * 1,800 = 1,800,000` (`1.8M` input tokens)
- Total output tokens: `1,000 * 450 = 450,000` (`0.45M` output tokens)

Applying the dated Vertex AI Standard PayGo rates from `adk_lab/pricing.json` across the three active GA text tiers:

1. **`gemini-3.5-flash-lite`** (\$0.25 / 1M input, \$1.50 / 1M output):
   - Input cost: `1.8 * \$0.25 = \$0.450`
   - Output cost: `0.45 * \$1.50 = \$0.675`
   - **Total: \$1.125** (`\$0.001125` per turn)
2. **`gemini-3.8-flash`** (\$0.75 / 1M input, \$3.75 / 1M output — **workshop default**):
   - Input cost: `1.8 * \$0.75 = \$1.350`
   - Output cost: `0.45 * \$3.75 = \$1.6875`
   - **Total: \$3.038** (`\$0.003038` per turn, `2.7x` Flash-Lite)
3. **`gemini-4-argon`** (\$4.00 / 1M input, \$20.00 / 1M output — complex synthesis):
   - Input cost: `1.8 * \$4.00 = \$7.200`
   - Output cost: `0.45 * \$20.00 = \$9.000`
   - **Total: \$16.200** (`\$0.016200` per turn, **`14.4x` Flash-Lite** and **`5.3x` Flash**)

**Operational Decision:** Notice that on a 4:1 input-to-output ratio (`1,800 : 450`), output tokens still account for **55.6%** of total spend on `gemini-3.8-flash` (\$1.6875 of \$3.038). Defaulting the TheLook Analyst to `gemini-3.8-flash` saves **\$13.16 per 1,000 turns** compared to `gemini-4-argon` while retaining strong tool-calling reliability, reserving `gemini-4-argon` only for multi-step escalations (covered in Advanced `l01_1` model cascades).

### Sensitivity Analysis: Prompt Bloat and Thinking Budget Impact

To see why `max_output_tokens` and `thinking_budget` matter as much as model selection, compare how three configuration choices change the 1,000-turn cost of `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output):

| Configuration Profile | Input Tokens / Turn | Output + Thinking Tokens / Turn | 1,000-Turn Cost (USD) | Cost Multiplier vs. Tuned Default |
| :--- | :---: | :---: | :---: | :---: |
| **Tuned Basics Default (`l01_3`)** | `1,800` | `450` (`thinking_budget=256`) | \$3.038 | `1.00x` |
| **Unbounded History (No Compaction)** | `6,400` | `450` | \$6.488 | `2.14x` |
| **High Thinking Budget (`2,048` tokens)** | `1,800` | `2,200` | \$9.600 | `3.16x` |
| **Unbounded History + Verbose Output** | `6,400` | `2,200` | \$13.050 | `4.30x` |

Notice the operational lesson: simply letting hidden thinking tokens expand from `256` to `2,048` triples per-turn cost on the exact same model—making `ThinkingConfig(thinking_budget=...)` and `max_output_tokens` essential first-day controls.

![Module 01 Vertex AI Gemini Model Economics for TheLook Analyst](../assets/01_vertex_model_cost_and_token_economics.png)

*Figure 1.1: Vertex AI standard PayGo token rates (left) and projected 1,000-turn TheLook Analyst costs (right) generated dynamically from `adk_lab/pricing.json` (`assets/generate_charts.py`).*

## 4. ADK 2.15.0 Internals and API Surface

Every symbol below was verified directly against `google-adk==2.15.0` and `google-genai==2.34.0` during the Phase 0 symbol spike.

### Core Classes and Verified Fields

| Class | Canonical Import Path | Critical ADK `2.15.0` Parameters & Behavior |
| :--- | :--- | :--- |
| `LlmAgent` | `google.adk.agents.LlmAgent` | `name` (valid Python ID, `"user"` rejected), `model`, `description`, `instruction`, `tools`, `generate_content_config`, `input_schema`, `output_schema`, `output_key`, `mode` (`'chat'`, `'task'`, `'single_turn'`), `include_contents`, `code_executor`. |
| `App` | `google.adk.apps.App` | `name`, `root_agent`, `plugins` (replaces deprecated `Runner(plugins=...)`), `context_cache_config`, `events_compaction_config`, `resumability_config`. |
| `Runner` | `google.adk.runners.Runner` | `app=` (preferred) or `agent=` + `app_name=`, `session_service` (required), `artifact_service`, `memory_service`, `auto_create_session=False`. |
| `InMemoryRunner` | `google.adk.runners.InMemoryRunner` | Convenience `Runner` subclass pre-wired with `InMemorySessionService`, `InMemoryArtifactService`, and `InMemoryMemoryService`. |
| `RunConfig` | `google.adk.agents.RunConfig` | Pydantic model with `extra='forbid'`: `max_llm_calls` (default `500`), `streaming_mode` (`StreamingMode.NONE`/`SSE`/`BIDI`), `labels`, `custom_metadata`, `http_options`, `telemetry`. |
| `GenerateContentConfig` | `google.genai.types.GenerateContentConfig` | `temperature`, `top_p`, `max_output_tokens`, `stop_sequences`, `seed`, `safety_settings`, `thinking_config=types.ThinkingConfig(...)`, `labels`. |

### Anatomy of an ADK `2.15.0` `Event` Record

When you inspect a turn inside `adk web` or `adk_lab.events`, each yielded `Event` carries structured metadata that enables deterministic debugging and FinOps accounting:

```json
{
  "id": "evt_01JXYZ",
  "invocation_id": "inv_01JXYA",
  "author": "thelook_foundations_analyst",
  "partial": false,
  "turn_complete": true,
  "finish_reason": "STOP",
  "usage_metadata": {
    "prompt_token_count": 1784,
    "candidates_token_count": 412,
    "cached_content_token_count": 0,
    "total_token_count": 2196
  },
  "actions": {
    "state_delta": {},
    "artifact_delta": {},
    "transfer_to_agent": null,
    "skip_summarization": null
  }
}
```

Understanding these exact fields explains why `adk_lab.offline.ScriptedLlm` v2 records `cached_content_token_count = 0` unless an actual Vertex AI context cache is active—never fabricating fake cache hit ratios during offline tests.

### Five Verified ADK `2.15.0` Internals and Migration Traps

1. **Dual Enterprise Environment Variables (`CL-171`):** Starting in `google-genai 2.34.0`, relying solely on `GOOGLE_GENAI_USE_VERTEXAI=TRUE` emits a `DeprecationWarning` recommending `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`. However, `google-adk 2.15.0` still checks `GOOGLE_GENAI_USE_VERTEXAI` in several internal helpers. Setting **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` routes every call cleanly to Vertex AI with zero deprecation warnings.
2. **Plugins Belong on `App`, Never `Runner`:** Passing `Runner(agent=root_agent, app_name="...", plugins=[...])` emits a `DeprecationWarning` in `google/adk/runners.py`. Always construct `app = App(name=..., root_agent=root_agent, plugins=[...])` and pass `InMemoryRunner(app=app)` or `Runner(app=app, session_service=...)`.
3. **`event.is_final_response()` Is a Method:** Defined on `google.adk.events.Event`, `is_final_response()` checks that the event is not partial, has no pending function calls/responses, and carries no trailing code execution parts. Calling `if event.is_final_response():` with parentheses is mandatory.
4. **`NestedAgentLoader` Valid-Identifier Naming Rule:** Running `adk web --host 127.0.0.1 --port 8000 workshops/google-adk-basics` uses ADK's `NestedAgentLoader` to walk subdirectories for `agent.py` or `root_agent.yaml`. Folder names starting with digits (e.g., `01_hello`) or containing hyphens fail Python module import validation (`ValueError: Invalid agent name`). Every directory in this track therefore uses `mNN_slug/lNN_M_slug`, while Reference Hub folders (`lectures/`, `architectures/`, `cheatsheets/`, `slides/`, `references/`, `assets/`) intentionally contain zero `__init__.py` or `agent.py` files so they never clutter the `adk web` dropdown.
5. **`adk telemetry` vs. OpenTelemetry Tracing:** Running `adk telemetry status`, `adk telemetry disable`, or `adk telemetry enable` controls **CLI usage analytics only**. It has zero effect on OpenTelemetry agent spans (`--otel_to_cloud`) or prompt payload capture (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`).

## 5. Google Cloud Reference Architecture and Dataflow

Module 01 maps local developer entry points (`demo.py`, `adk run`, `adk web`, `adk api_server`) onto the Vertex AI Gemini inference plane using keyless ADC authentication and loopback-only local servers.

```mermaid
flowchart TB
    subgraph DEV["Developer Workstation / Cloudtop (Loopback 127.0.0.1 Only)"]
        D1["demo.py (6-Stage adk_lab Harness)"]
        D2["adk web --host 127.0.0.1 --port 8000"]
        D3["adk api_server --host 127.0.0.1 --port 8000"]
        D4["adk run lesson_dir 'prompt'"]
        STORE[(".adk/ Local Dev Storage<br/>(Git-Ignored)")]
    end

    subgraph ADK["ADK 2.15 Runtime Core"]
        LDR["NestedAgentLoader<br/>(m01_agent_foundations/l01_*)"]
        APP["App(name, root_agent, plugins=[])"]
        RUN["Runner / InMemoryRunner<br/>(RunConfig: max_llm_calls, labels)"]
        LDR --> APP --> RUN
    end

    subgraph GCP["Google Cloud Project (ADC Keyless Auth)"]
        VAI["Vertex AI Gemini Endpoint<br/>(global / gemini-3.8-flash)"]
        BILL["Cloud Billing Labels<br/>(workshop=google-adk)"]
        TRACE["Cloud Trace (--otel_to_cloud)<br/>(ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)"]
    end

    D1 --> LDR
    D2 --> LDR
    D3 --> LDR
    D4 --> LDR
    D2 -.-> STORE
    RUN -->|"ADC + Dual Enterprise Env"| VAI
    VAI -.-> BILL
    RUN -.->|"Sanitized Spans Only"| TRACE
```

### Multi-Turn Event Loop Sequence (`l01_2`)

```mermaid
sequenceDiagram
    participant User as Analyst / demo.py
    participant Runner as InMemoryRunner (App)
    participant Session as InMemorySessionService
    participant Agent as LlmAgent (gemini-3.8-flash)
    participant Vertex as Vertex AI API

    User->>Session: await create_session(app_name, user_id)
    Session-->>User: Session(id="sess_01")
    User->>Runner: Turn 1: "We focus on Outerwear KPIs in US."
    Runner->>Session: append_event(User Turn 1)
    Runner->>Agent: invoke with Turn 1 history + GenerateContentConfig
    Agent->>Vertex: generate_content(labels={"workshop": "google-adk"})
    Vertex-->>Agent: Text answer + usage_metadata
    Agent-->>Runner: yield Event(author="thelook_analyst")
    Runner->>Session: append_event(Model Turn 1)
    Runner-->>User: yield Event (event.is_final_response() == True)
    User->>Runner: Turn 2: "Which category did I ask to track?"
    Runner->>Session: load Turn 1 + append Turn 2
    Runner->>Vertex: generate_content(full conversation history)
    Vertex-->>Runner: "Outerwear in the US market."
    Runner-->>User: yield final Event (grounded in session history)
```

### Module 01 Lesson Progression Map

| Lesson Directory | Legacy Source | Primary API Introduced | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l01_1_hello_agent_on_vertex_ai` | `simple_agent_00` | `LlmAgent`, ADC, `gemini-3.8-flash` | Missing credentials exit code `2` via `adk_lab.preflight` |
| `l01_2_runner_sessions_and_events` | `simple_agent_01_noweb` | `InMemoryRunner`, multi-turn `Session`, `event.is_final_response()` | Tight `RunConfig(max_llm_calls=1)` loop limit trip |
| `l01_3_generation_config_and_labels` | `config_00_generation_params` | `GenerateContentConfig`, `ThinkingConfig`, FinOps `labels` | Invalid label / tight `max_output_tokens` diagnostic |
| `l01_4_app_and_adk_cli` | *(new)* | `App`, `adk run`, `adk web`, `adk api_server`, `.adk/`, `adk telemetry` | Verifying `adk telemetry` vs. OpenTelemetry span capture |

## 6. Annotated Production Code Walkthrough

### 6.1 Minimal Declarative Agent (`l01_1` & `l01_3` Pattern)

Every `agent.py` stays clean, readable, and strictly declarative (`<= 60` logical lines):

```python
import os
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.genai import types

# 1. Read default model from environment without hardcoded project numbers or API keys
MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# 2. Tune determinism, bounded reasoning, output ceiling, and FinOps billing labels
GEN_CONFIG = types.GenerateContentConfig(
    temperature=0.2,
    max_output_tokens=1024,
    thinking_config=types.ThinkingConfig(
        include_thoughts=False,
        thinking_budget=256,
    ),
    labels={
        "workshop": "google-adk",
        "module": "m01_agent_foundations",
    },
)

# 3. Export root_agent (valid Python identifier) for adk web & NestedAgentLoader
root_agent = LlmAgent(
    name="thelook_foundations_analyst",
    model=MODEL_ID,
    description="Answers concise retail analytics questions for TheLook e-commerce.",
    instruction=(
        "You are Stage 1 of the TheLook Analyst assistant. "
        "Provide crisp, structured answers grounded in the user's context, "
        "and state clearly when live database tools are not yet attached."
    ),
    generate_content_config=GEN_CONFIG,
)

# 4. Wrap in App so plugins attach cleanly without Runner(plugins=...) warnings
app = App(name="thelook_foundations_app", root_agent=root_agent, plugins=[])
```

### 6.2 Wiring the 6-Stage `adk_lab.demo` Harness (`demo.py` Pattern)

Every lesson runner delegates CLI flags, preflight verification, event table printing, pricing estimation, Break-It execution, and `finally` ledger cleanup to `adk_lab.demo.run_lesson_demo()`. Note two critical Phase 0 contracts: always pass `argv=sys.argv[1:]` explicitly, and define `build_target(cfg, offline)` with **positional** parameters (never keyword-only `*, offline`):

```python
import sys
from collections.abc import Sequence
from pathlib import Path
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent

def build_target(cfg: AdkLabConfig, offline: bool):
    """Build the live App or patch models deterministically when --offline is passed."""
    target = lesson_agent.app
    if offline:
        script = ScriptedLlm.from_file(LESSON_DIR / "offline_script.json")
        patch_agent_models(target.root_agent, script)
    return target

def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate a controlled RunConfig validation guardrail."""
    from google.adk.agents import RunConfig
    try:
        RunConfig(unknown_flag=True)  # extra='forbid' rejects typos immediately
    except Exception as exc:
        return f"Expected RunConfig validation guard triggered: {type(exc).__name__}"
    return "Unexpected: RunConfig accepted unknown field"

def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_id="l01_1_hello_agent_on_vertex_ai",
        build_fn=build_target,
        prompts=["Introduce yourself as the TheLook Stage 1 Analyst in two bullets."],
        break_it_fn=break_it,
        argv=cli_args,
    )
    return 0
```

### 6.3 Multi-Turn `Runner` and Safe Event Inspection (`l01_2` Pattern)

Inside multi-turn runners, configure `RunConfig(max_llm_calls=8)` and invoke `event.is_final_response()` properly:

```python
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

async def run_two_turn_conversation(app) -> list[str]:
    runner = InMemoryRunner(app=app)
    session = await runner.session_service.create_session(
        app_name=app.name,
        user_id="analyst_01",
    )
    run_config = RunConfig(
        max_llm_calls=8,
        labels={"workshop": "google-adk", "lesson": "l01_2"},
    )
    prompts = [
        "Track our Q4 focus category: Outerwear in the US region.",
        "Confirm which category and region we are tracking in one sentence.",
    ]
    answers: list[str] = []

    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        reply = ""
        async for event in runner.run_async(
            user_id="analyst_01",
            session_id=session.id,
            new_message=msg,
            run_config=run_config,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                reply = "".join(part.text or "" for part in event.content.parts)
        answers.append(reply)
    return answers
```

### 6.4 CLI and Web Inspection Workflow (`l01_4` Pattern)

```bash
# Single-turn non-interactive execution passing the lesson folder path
uv run --directory workshops/google-adk-basics adk run --in_memory \
  m01_agent_foundations/l01_4_app_and_adk_cli \
  "Summarize the four objects in the ADK runtime stack."

# Interactive Web UI bound strictly to loopback 127.0.0.1:8000
uv run --directory workshops/google-adk-basics adk web \
  --host 127.0.0.1 --port 8000 --max_llm_calls 12 .

# Check CLI analytics status (independent of OpenTelemetry span export)
uv run --directory workshops/google-adk-basics adk telemetry status
```

## 7. Failure Modes, Forensics, and Break-It Diagnostics

Every Module 01 lesson includes a controlled **Stage 5 Break-It** check so you observe real runtime guardrails before encountering them in production.

| Failure Mode / Legacy Bug | Exact Symptom Observed | Root Cause | Verified Fix in ADK `2.15.0` |
| :--- | :--- | :--- | :--- |
| **Uncalled `is_final_response`** *(fixed across 17 legacy runners)* | Tool call or empty intermediate event captured as the final reply. | Writing `if event.is_final_response:` evaluates a truthy bound method reference instead of calling it. | Always invoke `if event.is_final_response():` with parentheses (enforced by Gate 4 AST lint). |
| **Missing ADC / Placeholder Project** *(Break-It `l01_1`)* | `adk_lab.preflight` exits with status code `2`. | Live execution is default and refuses to silently fake Vertex AI output when credentials are absent. | Run `gcloud auth application-default login` and set `GOOGLE_CLOUD_PROJECT` in `.env`, or pass `--offline`. |
| **Single Vertex Env Flag Warning** | `DeprecationWarning: GOOGLE_GENAI_USE_VERTEXAI is deprecated`. | `google-genai 2.34+` checks `GOOGLE_GENAI_USE_ENTERPRISE` while `adk 2.15.0` still reads `GOOGLE_GENAI_USE_VERTEXAI`. | Set **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`. |
| **Runaway Call Loop** *(Break-It `l01_2`)* | Invocation terminates cleanly with call-limit error when `max_llm_calls=1` is exceeded. | `RunConfig.max_llm_calls` enforces a deterministic invocation cap (default `500` is too high). | Always set `RunConfig(max_llm_calls=<=12)` in production handlers and lessons. |
| **Invalid Label Characters** *(Break-It `l01_3`)* | Vertex AI rejects request with `400 INVALID_ARGUMENT`. | Billing `labels` reject uppercase letters, spaces, or keys exceeding 63 characters. | Normalize all FinOps label keys and values to lowercase `[a-z0-9_-]`. |
| **Digit-Leading Folder Name** | `adk web` / `AgentLoader` raises `ValueError: Invalid agent name`. | `NestedAgentLoader` imports lesson directories as Python packages. | Use identifier-safe names (`m01_agent_foundations/l01_1_hello_agent_on_vertex_ai`). |
| **Legacy `Runner(plugins=...)`** | `DeprecationWarning` from `google/adk/runners.py` tripping Gate 6. | ADK `2.15.0` moved plugin registration to `App`. | Attach plugins on `App(name=..., root_agent=..., plugins=[...])`. |

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Choosing Your Local Execution Entry Point

| Entry Point | Best Used For | Persistence Default | Security Binding Rule |
| :--- | :--- | :--- | :--- |
| **`demo.py` (`adk_lab.demo`)** | Automated 6-stage learning runs, Break-It tests, CI `--offline` sweeps. | Ephemeral / ledger-tracked | Sanitizes project IDs and tokens via `adk_lab.sanitizer`. |
| **`adk run <folder>`** | Quick CLI smoke prompts, `--jsonl` piping, `--replay` / `--resume` scripts. | `.adk/` unless `--in_memory` | Local stdin/stdout only (zero network sockets). |
| **`adk web`** | Visual event timeline, tool payload inspection, live prompt iteration. | `.adk/` local storage | **Must bind `--host 127.0.0.1`** (unauthenticated dev server). |
| **`adk api_server`** | Local REST client integration testing before Cloud Run or Agent Runtime deploy. | `.adk/` or explicit URI | **Must bind `--host 127.0.0.1`** behind trusted loopback only. |

### Mandatory Security and Cost Guardrails for Module 01

1. **Keyless Authentication Only:** Never download or commit service account JSON keys or static API keys into `.env` or source code. Use `gcloud auth application-default login` locally and keyless runtime service accounts (`adk-basics-rt`) in GCP.
2. **Trace Payload Privacy (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`):** Keep prompt and response body capture disabled by default so customer questions and sensitive analytics do not enter Cloud Trace logs inadvertently.
3. **Budget Ceilings & FinOps Labels:** Pair `RunConfig(max_llm_calls=<=12)` with `GenerateContentConfig(max_output_tokens=1024, labels={"workshop": "google-adk", ...})` and default to `gemini-3.8-flash` (\$3.038 per 1,000 turns vs. \$16.200 on `gemini-4-argon`).
4. **Loopback Discipline:** Never expose local `adk web` or `adk api_server` instances on all-interface wildcard host bindings; always keep `--host 127.0.0.1` so SSH port forwarding handles browser access securely.

## 9. Self-Check Review Questions and Official References

Test your understanding before moving to Module 02 (`m02_structured_contracts`). Attempt each question before opening its worked solution.

**Q1.** Why does `if event.is_final_response:` silently break multi-step tool loops in Python even though it raises zero syntax or runtime errors?

<details>
<summary>Worked Solution</summary>

`event.is_final_response` without parentheses evaluates to the bound method object `<bound method Event.is_final_response of ...>`. In Python, every method object is truthy (`bool(event.is_final_response) is True`), so the branch executes on **every** event—including intermediate tool-call events with no final user text. Always invoke `event.is_final_response()` with parentheses.
</details>

**Q2.** A team switches their 10,000-turn/month TheLook Analyst workload (`1,800` input + `450` output tokens/turn) from `gemini-4-argon` to `gemini-3.8-flash`. Using `adk_lab/pricing.json`, how much monthly spend do they save?

<details>
<summary>Worked Solution</summary>

At 10,000 turns (`18M` input + `4.5M` output tokens):
- `gemini-4-argon`: `18 * \$4.00 + 4.5 * \$20.00 = \$72.00 + \$90.00 = \$162.00`
- `gemini-3.8-flash`: `18 * \$0.75 + 4.5 * \$3.75 = \$13.50 + \$16.875 = \$30.375`
- **Monthly savings:** `\$162.00 - \$30.375 = \$131.625` (an **81.25%** cost reduction).
</details>

**Q3.** You set `GOOGLE_GENAI_USE_VERTEXAI=TRUE` in `.env` and observe a `DeprecationWarning` on ADK `2.15.0` with `google-genai 2.34.0`. What is the exact warning-free configuration?

<details>
<summary>Worked Solution</summary>

Export **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` in `.env` (handled automatically by `AdkLabConfig.apply_warning_free_env()`). `google-genai 2.34+` expects `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, while `google-adk 2.15.0` internal helpers still check `GOOGLE_GENAI_USE_VERTEXAI=TRUE`.
</details>

**Q4.** An engineer runs `adk telemetry disable` believing it prevents customer prompts from appearing in Google Cloud Trace when `--otel_to_cloud` is enabled. Are they protected?

<details>
<summary>Worked Solution</summary>

**No.** `adk telemetry disable` only disables ADK CLI usage analytics. To prevent prompt and response message bodies from being recorded inside OpenTelemetry / Cloud Trace spans, you must set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
</details>

**Q5.** Why must ADK `2.15.0` plugins be passed to `App(plugins=[...])` instead of `Runner(plugins=[...])`, and why must lesson directories avoid digit-leading names like `01_hello_agent`?

<details>
<summary>Worked Solution</summary>

1. ADK `2.15.0` deprecated `Runner(plugins=...)` in favor of `App(name=..., root_agent=..., plugins=[...])` so plugin policies travel with the application container across `adk web`, `Runner`, and Agent Runtime deployments without deprecation warnings.
2. `NestedAgentLoader` imports each discovered agent folder as a Python module; digit-leading names and hyphens are invalid Python identifiers and fail discovery (`ValueError: Invalid agent name`).
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK & Vertex AI Docs:**
  - [ADK Python Quickstart](https://adk.dev/get-started/python/)
  - [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
  - [ADK App Container and Plugins Guide](https://adk.dev/apps/)
  - [ADK Runtime Event Loop](https://adk.dev/runtime/event-loop/)
  - [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
  - [ADK Events and EventActions Guide](https://adk.dev/events/)
  - [ADK Web Interface (adk web) Guide](https://adk.dev/runtime/web-interface/)
  - [ADK FastAPI Server (adk api_server) Guide](https://adk.dev/runtime/api-server/)
  - [Gemini 3.8 Flash Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)
  - [Gemini 3.5 Flash-Lite Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 01 — Agent Foundations and Event Loop Topology](../architectures/01_agent_foundations_and_event_loop_topology.md)
  - [Cheatsheet 01 — `LlmAgent` and `GenerateContentConfig`](../cheatsheets/01_llm_agent_and_generate_content_config.md)
  - [Cheatsheet 02 — `Runner`, `Session`, and `Event` API](../cheatsheets/02_runner_session_and_event_api.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
  - [Prompt and Context Engineering](../../../learning/12-prompt-and-context-engineering/README.md)
