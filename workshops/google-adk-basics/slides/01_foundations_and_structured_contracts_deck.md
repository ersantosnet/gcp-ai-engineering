---
marp: true
theme: default
paginate: true
---

# Google ADK Basics — Deck 01
## Foundations and Structured Contracts (`m00_setup`, `m01`, `m02`)

- **Scenario:** TheLook Analyst (Stage 1) over `bigquery-public-data.thelook_ecommerce`
- **Runtime:** Python `3.12`, `google-adk 2.15.0`, Vertex AI Default (`--offline` CI)
- **Companions:** [Lecture 01](../lectures/01_agent_foundations_on_vertex_ai.md) · [Lecture 02](../lectures/02_structured_contracts_and_validation.md) · [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md) · [Cheatsheet 02](../cheatsheets/02_runner_session_and_event_api.md)

---

## Why Pure-Python ADK on Google Cloud?

Production agents ship as Python packages—not notebooks.

- **Zero translation debt:** Every lesson exposes a `<= 60`-line declarative `agent.py` loadable by `adk web` and `NestedAgentLoader`.
- **Live-by-default discipline:** Runs against real Vertex AI with Terraform `infra/` and a deterministic teardown ledger (`.adk_lab_state.json`).
- **Fail-fast credentials:** Missing ADC exits with code `2` and setup instructions—zero silent mock fallbacks in live mode.
- **Deterministic `--offline` CI:** Passing `--offline` swaps in `adk_lab.offline.ScriptedLlm` v2 and `adk_lab.fakes` (\$0.00 cost).
- **6-Stage `demo.py` contract:** Preflight -> Build -> Run -> Inspect -> Break-It -> Cleanup.

---

## Step 0: Pre-Flight, ADC, and Warning-Free Dual Enterprise Env

Configure keyless Application Default Credentials and zero-deprecation Vertex AI routing:

```dotenv
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_CLOUD_REGION=us-central1
GEMINI_MODEL=gemini-3.8-flash
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
```

- **Why both flags?** `google-genai 2.34+` and `google-adk 2.15.0` emit zero warnings when both `GOOGLE_GENAI_USE_ENTERPRISE` and `GOOGLE_GENAI_USE_VERTEXAI` are `TRUE`.
- **Span privacy default:** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` keeps customer prompts out of Cloud Trace spans.
- **Preflight command:** `uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py`

---

## `LlmAgent` Anatomy and Valid-Identifier Folder Contract

Every module and lesson uses valid Python identifiers (`mNN_slug/lNN_M_slug`):

- **Why?** ADK `2.15.0` `NestedAgentLoader` imports folders dynamically from the workshop root (`adk web --host 127.0.0.1 --port 8000 .`).
- **Reserved names:** `"user"` and hyphenated/digit-leading names raise `ValueError`.
- **Clean separation:** Keep hub directories (`lectures/`, `architectures/`, `assets/`) free of `agent.py` and `__init__.py` so they never leak into the `adk web` dropdown.
- **Core `LlmAgent` fields:** `name`, `model`, `description`, `instruction`, `tools`, `generate_content_config`, `input_schema`, `output_schema`, `output_key`, `mode`.

---

## `App`, `Runner`, and the ADK Event Loop

Attach plugins to `App(plugins=[...])`—never deprecated `Runner(plugins=...)`:

```mermaid
flowchart LR
    U["User Prompt"] --> R["Runner.run_async()"]
    R --> A["App (root_agent + plugins)"]
    A --> L["LlmAgent (gemini-3.8-flash)"]
    L --> V["Vertex AI Gemini"]
    V --> E["Event Stream"]
    E --> S["SessionService.append_event()"]
    E --> F["event.is_final_response()"]
```

- **Yield-commit-resume loop:** Every model response or tool output becomes an immutable `Event` carrying `actions.state_delta` and `usage_metadata`.
- **Session continuity:** `InMemoryRunner` is ideal for tests; `Runner` accepts Firestore or SQL backends in production.

---

## The `event.is_final_response()` Bug and `RunConfig` Guardrails

Two high-impact runtime guards introduced in `l01_2` and `l01_3`:

1. **Always call `event.is_final_response()` with parentheses:**
   - Reading the bound method without `()` is always truthy in Python and prematurely captures intermediate tool-call events.
2. **Bound every run with `RunConfig(max_llm_calls=12)`:**
   - Default `max_llm_calls` is `500`—far too high for a buggy tool loop.
   - `RunConfig` enforces `extra='forbid'` so typos fail immediately.
3. **Attach FinOps billing labels:**
   - `RunConfig(labels={"workshop": "google-adk", "lesson": "l01_3"})` attributes spend cleanly per workload.

---

## `GenerateContentConfig`, `ThinkingConfig`, and Model Economics

Dated Vertex AI PayGo token rates (`adk_lab/pricing.json`, retrieved `2026-11-24`):

| Model ID | Input / 1M | Output / 1M | 1,000 TheLook Turns (`1800` in / `450` out) | Role |
| :--- | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | \$0.25 | \$1.50 | \$1.125 | Fast triage & routing |
| `gemini-3.8-flash` | \$0.75 | \$3.75 | \$3.038 | **Default analytics tier** |
| `gemini-4-argon` | \$4.00 | \$20.00 | \$16.200 (`14.4x` Lite) | Deep multi-step synthesis |

- Set `temperature=0.0`–`0.2` and explicit `max_output_tokens` for SQL and JSON analytics.
- Tune `ThinkingConfig(include_thoughts=False, thinking_budget=256)` to balance reasoning depth and latency.

---

## Local Developer Loop: `adk run`, `adk web`, `adk api_server`, and Telemetry

Four local CLI workflows covered in `l01_4`:

- **`adk run <agent_folder> "prompt"`:** Single-turn or interactive terminal execution (`--jsonl`, `--save_session`, `--timeout 30s`).
- **`adk web --host 127.0.0.1 --port 8000 .`:** Interactive Web UI with live event inspector, tool call payloads, and state diffs (never bind `0.0.0.0`).
- **`adk api_server --host 127.0.0.1 --port 8000 .`:** Unauthenticated local FastAPI REST endpoints for client smoke testing.
- **Local `.adk/` storage:** Created automatically unless `--no_use_local_storage` or explicit service URIs are set (git-ignored).
- **`adk telemetry status|disable`:** Controls **CLI usage analytics only**—separate from OpenTelemetry tracing (`--otel_to_cloud` and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`).

---

## Structured Output: `output_schema`, `output_key`, and `set_model_response`

Eliminate brittle regex parsing over Markdown tables (`l02_1`):

```python
class CategoryKpiRow(BaseModel):
    category: str
    order_count: int
    gross_revenue_usd: float
```

- **ADK `2.x` myth busted:** `output_schema` **CAN** combine with tools! ADK injects an internal `set_model_response` tool (`flows/llm_flows/prompt/_schema.py`) so Gemini calls BigQuery tools first and then emits schema-validated JSON.
- **`output_key="latest_kpi_row"`:** Automatically persists the validated payload into `session.state["latest_kpi_row"]` aligned with BigQuery row schemas.
- **`LlmAgent.mode` clarity:** `mode` selects `'chat'`, `'task'`, or `'single_turn'` delegation—not Pydantic strictness.

---

## Input Validation: Root `input_schema` vs. `AgentTool` Schemas

Enforce strict contracts before spending a single Vertex AI token (`l02_2`):

- **Verified ADK `2.15.0` behavior:** Setting `input_schema=KpiQueryRequest` on a root `LlmAgent` triggers `BaseNode._validate_input_data()` before the LLM call.
- **Zero-token rejection:** Plain text or malformed JSON raises `pydantic_core.ValidationError` immediately (`0` LLM calls, \$0.00 billed).
- **Sub-agent boundary:** When an `LlmAgent` with `input_schema` is wrapped inside `AgentTool`, ADK converts that Pydantic model into the parent agent's JSON tool parameter schema.
- **Takeaway:** Use root `input_schema` for machine-to-machine APIs and `AgentTool` schemas for internal specialist boundaries.

---

## Stage 5 Break-It Forensics (`m01` and `m02`)

Every lesson deliberately breaks one assumption in Stage 5 so you recognize production errors immediately:

| Lesson | Controlled Break-It Trigger | Observed Signal & Lesson Learned |
| :--- | :--- | :--- |
| `l01_1` | Missing ADC / placeholder project in live mode | Exit code `2` from `adk_lab.preflight` (fail-fast, never fake live runs). |
| `l01_2` | Setting `RunConfig(max_llm_calls=1)` on multi-step prompt | Bounded halt prevents runaway token loops. |
| `l01_3` | Invalid uppercase billing label / tight `max_output_tokens` | Immediate validation or `MAX_TOKENS` finish reason visibility. |
| `l02_1` | Parsing malformed string vs validated `output_schema` | Deterministic Pydantic validation catches drift before BigQuery writes. |
| `l02_2` | Sending plain text `"top categories?"` to `input_schema` root agent | `pydantic_core.ValidationError` raised pre-LLM (`0` tokens spent). |

---

## Hands-On Checkpoints and Takeaways

Complete before moving to Deck 02 (`m03` and `m04`):

1. Run `uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py`.
2. Execute `l01_1`–`l02_2` via `demo.py` (live Vertex AI) and `demo.py --offline`.
3. Inspect `l02_1` events and `state["latest_kpi_row"]` inside `adk web --host 127.0.0.1 --port 8000 .`.
4. Solve `l01_1/exercise.py` and `l02_2/exercise.py` and compare against `solution.py --offline`.

**Next Deck:** [Deck 02 — Tools, State, Sessions, and Artifacts](./02_tools_state_sessions_and_artifacts_deck.md)
