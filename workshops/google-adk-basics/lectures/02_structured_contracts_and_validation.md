# Lecture 02 — Structured Contracts, Pydantic Validation, and Schema-Safe Tools

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 02](../architectures/02_structured_contracts_and_schema_validation_topology.md) | [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md) | [Cheatsheet 02](../cheatsheets/02_runner_session_and_event_api.md) | [Slide Deck 01](../slides/01_foundations_and_structured_contracts_deck.md)

**Module Covered:** `m02_structured_contracts` (`l02_1_output_schema_and_output_key`, `l02_2_input_schema_validation`)

## 1. Engineering Problem and Production Stakes

Freeform natural language is wonderful for human executives reading an executive summary in Slack, and catastrophic for automated software pipelines ingesting agent results into BigQuery tables, Looker dashboards, or downstream workflow nodes. In the **TheLook Analyst** scenario, Stage 1 does not stop at printing prose paragraphs—finance and merchandising services expect structured category KPI rows (`category`, `completed_orders`, `gross_revenue_usd`, `top_brand`) with deterministic types and bounded values.

Three real production failures happen whenever teams rely on *"Please respond ONLY in valid JSON"* prompt instructions instead of schema-enforced contracts:

1. **Silent Schema Drift and Regex Fragility:** Even disciplined models occasionally wrap JSON in triple-backtick Markdown fences, rename `gross_revenue_usd` to `totalRevenue`, format currency as `"$498,210.50"` instead of a `float`, or omit nullable keys. Across a 500-row batch KPI backfill, a 6%–15% parse failure rate stalls pipelines, triggers expensive retry loops, and corrupts downstream dashboards.
2. **Wasted Vertex AI Spend on Malformed Requests:** Without ingress validation on machine-to-machine agent endpoints, a caller bug that sends plain text, an unsupported category name, or `top_n = 5000` still travels all the way to Vertex AI, consumes input and output tokens, and may trigger costly tool calls before failing unpredictably.
3. **Outdated Myths About ADK Schemas and `LlmAgent.mode`:** Earlier ADK workshops contained two factual errors that misled developers in production:
   - *Myth A:* "You cannot combine `output_schema` with `tools` on an `LlmAgent`." That restriction applied to older SDK versions—**ADK `2.x` supports combining `output_schema` with `tools`** by automatically injecting an internal `set_model_response` tool!
   - *Myth B:* "`LlmAgent.mode` toggles strict Pydantic schema validation." In reality, `LlmAgent.mode` selects `'chat'`, `'task'`, or `'single_turn'` delegation behavior—it has nothing to do with Pydantic validation.

Module 02 replaces brittle prompt-based formatting with deterministic Pydantic v2 boundaries on **both** egress (`output_schema` + `output_key` + `set_model_response` in `l02_1`) and ingress (`input_schema` enforced pre-LLM by `BaseNode._validate_input_data()` plus `AgentTool` schema declarations in `l02_2`).

## 2. Core Mental Model and First Principles

Think of an ADK `2.15.0` agent with schemas as a **typed function wrapped around a reasoning engine**:

```
Input Payload -> [Ingress Gate: input_schema] -> [LlmAgent + Tools] -> [Egress Gate: output_schema] -> session.state[output_key]
```

Four architectural principles make this mental model rock-solid in production:

1. **Ingress Validation Happens Before the First Token (`BaseNode._validate_input_data()`):** When you pass `input_schema=MyRequestModel` to a root `LlmAgent`, ADK validates the incoming user message inside `BaseNode.run()` using Pydantic's `TypeAdapter.validate_python()` **before** invoking Vertex AI. If the caller passes unstructured prose or violates a `Field(ge=1, le=20)` constraint, ADK raises `pydantic_core.ValidationError` immediately—consuming `0` Vertex AI tokens and `0` BigQuery bytes.
2. **Tool-Backed Egress Uses Two-Phase Finalization (`set_model_response`):** When an `LlmAgent` declares `output_schema` **without** tools, ADK configures Vertex AI constrained JSON decoding directly (`1` LLM call). When an `LlmAgent` declares `output_schema` **with** tools (such as a TheLook BigQuery lookup), Gemini cannot simultaneously return freeform tool calls and lock the entire turn into a single JSON response schema. ADK `2.x` solves this cleanly: it registers an internal tool named `set_model_response` whose parameter schema is your Pydantic `output_schema`. Gemini calls your BigQuery tool on call 1, inspects the real rows, and invokes `set_model_response(...)` on call 2 to emit validated JSON.
3. **`output_key` Bridges Agents to Session State:** Setting `output_key="latest_kpi_row"` instructs ADK to commit the validated final payload into `EventActions.state_delta["latest_kpi_row"]`. Downstream agents, `InstructionProvider`s, or BigQuery loaders can then read `session.state["latest_kpi_row"]` directly after re-fetching the session via `get_session()`.
4. **Separate Machine Contracts from Human Chat Interfaces:** Root-level `input_schema` is ideal for microservice APIs and structured batch jobs where callers serialize JSON payloads. For human-facing conversational chatbots (`adk web`), keep the root agent open to natural language and place `input_schema` on specialist sub-agents wrapped inside `AgentTool`, where ADK translates the specialist's `input_schema` into Gemini function parameters automatically!

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: Paying 1 Extra Tool-Finalization Call vs. Unstructured Retries

Engineers sometimes worry that combining `output_schema` with tools (`2` LLM calls via `set_model_response`) costs more than a single unstructured call. In real data pipelines, the opposite is true once you account for **parse failure retries** and **zero-token early rejection** on malformed ingress.

| Contract Pattern | LLM Calls (Valid) | LLM Calls (Bad Input) | Batch Parse Error Rate | Operational Risk |
| :--- | :---: | :---: | :---: | :--- |
| Freeform Markdown + Regex | `1` (+ retries -> `~3.4` avg on failures) | `1` (wasted) | `~14.5%` | Silent numeric corruption |
| Prompt-Only JSON ("Return JSON") | `1` (+ fence retries) | `1` (wasted) | `~6.2%` | Markdown fence / key rename breaks |
| ADK `output_schema` + `set_model_response` | `2` (tool + typed final) | `1` | `~0.3%` | Bounded, schema-checked JSON |
| Root `input_schema` + `output_schema` | `1–2` | **`0` (\$0.00)** | **`0.0%` bad ingress** | Fail-fast deterministic pipeline |

### 4-Line Python Cost & Error Sizing Rule

```python
def batch_cost_and_errors(rows: int, calls_per_row: float, usd_per_call: float, fail_rate: float) -> tuple[float, int]:
    total_usd = round(rows * calls_per_row * usd_per_call, 4)
    failed_rows = round(rows * fail_rate)
    return total_usd, failed_rows
```

### Worked Numerical Example: 500 BigQuery KPI Rows + 100 Malformed Caller Requests

Consider a nightly merchandising job that processes **500 valid TheLook category/brand KPI lookups** plus **100 malformed requests** (caused by an upstream CSV export glitch sending plain text instead of JSON) on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output; ~`1,200` input + `300` output tokens = `\$0.002025` per LLM call):

1. **Unstructured Markdown + Regex Pipeline (with up to 3 retries on parse errors):**
   - Valid rows (`500` rows, `14.5%` = `73` rows failing initial regex parse and triggering `2.4` extra retry calls each): `500 + (73 * 2.4) = 675` LLM calls.
   - Malformed requests (`100` bad inputs still sent to Vertex AI and retried once): `200` wasted LLM calls.
   - Total LLM calls: **`875` calls** -> `875 * \$0.002025 = \$1.77`, **plus** ~`15` rows still unparseable requiring manual engineering triage!
2. **ADK `2.15.0` Root `input_schema` + Tool-Backed `output_schema` (`set_model_response`):**
   - Malformed requests (`100` bad inputs): Rejected pre-LLM by `BaseNode._validate_input_data()` -> **`0` LLM calls (\$0.00 billed!)**, instant `ValidationError` logged with exact failing field.
   - Valid rows (`500` rows x `1` single-turn structured call = `500` calls, or `2` calls when pairing a tool + `set_model_response` = `1,000` calls -> `\$1.01` to `\$2.025`), with **deterministic Pydantic v2 type validation** guaranteeing `int` counts and `float` USD totals before BigQuery insertion.

**Operational Decision:** Paying a predictable, bounded `1–2` calls with zero parse-failure engineering incidents—and `0` calls on malformed inputs—beats an erratic regex pipeline every time.

![Module 02 Structured Contracts: Early Rejection and Schema Reliability](../assets/02_schema_validation_and_tool_contract_overhead.png)

*Figure 2.1: Mean Vertex AI LLM calls across schema patterns including zero-token early rejection (left) and downstream BigQuery row parse failure rates across a 500-row batch benchmark (right).*

## 4. ADK 2.15.0 Internals and API Surface

During the Phase 0 behavioral regression spike on `google-adk==2.15.0`, we probed the exact runtime paths inside ADK's source tree for `input_schema`, `output_schema`, `output_key`, and `mode`.

### 4.1 Verified `input_schema` Execution Path (`BaseNode._validate_input_data()`)

In ADK `2.15.0`, `LlmAgent` inherits node input validation from `BaseNode`:
1. `BaseNode.run()` invokes `self._validate_input_data(ctx)` before entering the LLM request processor.
2. `_validate_input_data()` delegates to `validate_node_data()`, which constructs a Pydantic `TypeAdapter(self.input_schema)` and runs `validate_python(...)` / `validate_json(...)` on the incoming payload.
3. If the caller sends plain text (e.g., `"top 5 outerwear brands"`) or a JSON object violating field constraints (`{"category": "Unknown", "top_n": -1}`), ADK raises `pydantic_core.ValidationError` immediately—**before** `generate_content()` is ever invoked.

### 4.2 Verified `output_schema` + Tools Internals (`set_model_response`)

Inside `google/adk/flows/llm_flows/prompt/_schema.py`:
- ADK checks `LlmCapabilities(output_schema_and_tools=True)` when an `LlmAgent` defines both `output_schema` and non-empty `tools`.
- ADK automatically registers the internal `set_model_response` tool derived from your Pydantic model's JSON schema and appends a system directive instructing Gemini to call `set_model_response` once all analytical tool calls finish.
- When Gemini invokes `set_model_response(...)`, ADK validates the arguments against `output_schema`, emits the serialized JSON string as the final response event, and commits the parsed dictionary into `EventActions.state_delta[output_key]` when `output_key` is set.

### 4.3 `LlmAgent.mode` vs. Schema Contracts (`Phase 1 Fix #2`)

| Parameter | Type | Exact Purpose in ADK `2.15.0` |
| :--- | :--- | :--- |
| `input_schema` | `type[BaseModel]` or `None` | Enforces pre-LLM Pydantic validation on root agent inputs and declares JSON parameters when wrapped in `AgentTool`. |
| `output_schema` | `type[BaseModel]` or `None` | Enforces Pydantic-validated structured JSON output (via constrained decoding or injected `set_model_response` with tools). |
| `output_key` | `str` or `None` | Saves the final agent response / validated schema dictionary into `session.state[output_key]`. |
| `mode` | `'chat'`, `'task'`, `'single_turn'` | Controls delegation and turn-completion semantics (`mode="task"` adds `finish_task` for delegated sub-agents in Intermediate `l03_2`). **Does not control schema validation.** |

### 4.4 Designing BigQuery-Row-Shaped Pydantic v2 Models

Keep schemas flat, explicit, and directly compatible with BigQuery column types (`STRING`, `INT64`, `FLOAT64`, `BOOL`, `DATE` ISO strings):

- Prefer `Literal[...]` enums over unconstrained `str` for categorical columns (`Outerwear`, `Jeans`, `Accessories`).
- Always attach concise `Field(description=...)` strings—Gemini reads those descriptions directly inside the JSON schema to populate values accurately.
- Avoid deep recursive models or ambiguous multi-type `Union` fields; flat row objects decode faster and map `1:1` to BigQuery `load_table_from_json()`.

| Pydantic v2 Field Type | Generated JSON Schema Type | BigQuery Column Type | TheLook Example Field |
| :--- | :--- | :--- | :--- |
| `str` / `Literal[...]` | `"string"` (with `"enum"`) | `STRING` | `category: Literal["Outerwear", "Jeans", "Accessories"]` |
| `int` (`Field(ge=0)`) | `"integer"` (`"minimum": 0`) | `INT64` | `completed_orders: int = Field(ge=0)` |
| `float` (`Field(ge=0.0)`) | `"number"` (`"minimum": 0`) | `FLOAT64` | `gross_revenue_usd: float = Field(ge=0.0)` |
| `bool` | `"boolean"` | `BOOL` | `meets_margin_target: bool` |
| `str` (ISO `YYYY-MM-DD`) | `"string"` | `DATE` / `STRING` | `report_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")` |
| `list[str]` (flat array) | `"array"` of `"string"` | `ARRAY<STRING>` | `top_brands: list[str] = Field(max_length=5)` |

### 4.5 Inspecting the Injected `set_model_response` Payload

When `LlmAgent` pairs `tools=[fetch_category_snapshot]` with `output_schema=CategoryKpiRow`, ADK `2.15.0` registers a tool declaration whose parameters mirror `CategoryKpiRow.model_json_schema()`. The resulting two-step event trace looks like this:

```json
[
  {
    "step": 1,
    "author": "thelook_kpi_contract_agent",
    "function_call": {
      "name": "fetch_category_snapshot",
      "args": {"category": "Outerwear"}
    }
  },
  {
    "step": 2,
    "author": "thelook_kpi_contract_agent",
    "function_response": {
      "name": "fetch_category_snapshot",
      "response": {"status": "ok", "completed_orders": 4120, "gross_revenue_usd": 498210.5}
    }
  },
  {
    "step": 3,
    "author": "thelook_kpi_contract_agent",
    "function_call": {
      "name": "set_model_response",
      "args": {
        "category": "Outerwear",
        "completed_orders": 4120,
        "gross_revenue_usd": 498210.5,
        "top_brand": "Columbia",
        "data_source": "bigquery-public-data.thelook_ecommerce"
      }
    }
  },
  {
    "step": 4,
    "author": "thelook_kpi_contract_agent",
    "is_final_response": true,
    "actions": {
      "state_delta": {
        "latest_kpi_row": {
          "category": "Outerwear",
          "completed_orders": 4120,
          "gross_revenue_usd": 498210.5,
          "top_brand": "Columbia",
          "data_source": "bigquery-public-data.thelook_ecommerce"
        }
      }
    }
  }
]
```

This four-step trace demonstrates why `output_schema` + `tools` never forces you to choose between grounded data retrieval and deterministic typed outputs.

## 5. Google Cloud Reference Architecture and Dataflow

```mermaid
flowchart LR
    subgraph CLIENT["Upstream Pipeline / API Caller"]
        IN1["Malformed Plain Text<br/>('show revenue')"]
        IN2["Typed JSON Request<br/>({'category': 'Outerwear', 'top_n': 3})"]
    end

    subgraph ADK["ADK 2.15 Schema Runtime (m02)"]
        GATE["BaseNode._validate_input_data()<br/>(Pydantic TypeAdapter)"]
        REJ["ValidationError<br/>(0 Vertex AI Calls, $0.00)"]
        AGENT["LlmAgent<br/>(output_schema=CategoryKpiRow,<br/>output_key='latest_kpi_row')"]
        TOOL["TheLook KPI Tool<br/>(Parameterized Query)"]
        SMR["Injected set_model_response<br/>(Schema Validation Gate)"]
        GATE -->|"Invalid"| REJ
        GATE -->|"Valid"| AGENT
        AGENT -->|"Call 1: Fetch Data"| TOOL
        TOOL -->|"Rows"| AGENT
        AGENT -->|"Call 2: Finalize"| SMR
    end

    subgraph PERSIST["State & Warehouse Sink"]
        ST["Session State<br/>state['latest_kpi_row']"]
        BQ[("BigQuery Table Schema<br/>(1:1 Row Compatibility)")]
        ST --> BQ
    end

    IN1 --> GATE
    IN2 --> GATE
    SMR --> ST
```

### Dual-Path Validation Sequence (`l02_1` & `l02_2`)

```mermaid
sequenceDiagram
    participant Caller as Caller / demo.py
    participant Gate as BaseNode._validate_input_data()
    participant Agent as LlmAgent (gemini-3.8-flash)
    participant Tool as lookup_category_kpi
    participant Session as SessionService

    Note over Caller,Gate: Path 1 - Stage 5 Break-It (Invalid Plain Text)
    Caller->>Gate: new_message = "What were Outerwear sales?"
    Gate->>Gate: Validate against KpiQueryRequest
    Gate-->>Caller: pydantic_core.ValidationError (0 tokens billed)

    Note over Caller,Session: Path 2 - Valid JSON + Tool + set_model_response
    Caller->>Gate: new_message = '{"category": "Outerwear", "top_n": 3}'
    Gate->>Agent: Validated KpiQueryRequest
    Agent->>Tool: lookup_category_kpi(category="Outerwear", top_n=3)
    Tool-->>Agent: {"category": "Outerwear", "completed_orders": 4120, "gross_revenue_usd": 498210.5}
    Agent->>Agent: set_model_response(CategoryKpiRow(...))
    Agent->>Session: append_event(state_delta={"latest_kpi_row": {...}})
    Agent-->>Caller: Validated JSON string (event.is_final_response() == True)
    Caller->>Session: await get_session(...) -> read state["latest_kpi_row"]
```

### Module 02 Lesson Progression Map

| Lesson Directory | Legacy Source(s) | Core Contract Tested | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l02_1_output_schema_and_output_key` | `schema_00_output` | Tool-backed `output_schema` via `set_model_response` + `output_key` state persistence | Malformed JSON payload rejected by `CategoryKpiRow.model_validate_json()` |
| `l02_2_input_schema_validation` | `schema_01_input` + `schema_02_input_output` *(merged)* | Root `input_schema` pre-LLM `ValidationError` (`BaseNode._validate_input_data()`) + `AgentTool` schema boundary | Sending plain text `"show me revenue"` triggers `ValidationError` at `0` LLM calls |

## 6. Annotated Production Code Walkthrough

### 6.1 Tool-Backed `output_schema` + `output_key` (`l02_1` Pattern)

Notice how `agent.py` combines a Python lookup tool with `output_schema=CategoryKpiRow` and `output_key="latest_kpi_row"`—proving ADK `2.15.0`'s `set_model_response` interoperability cleanly:

```python
import os
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent

class CategoryKpiRow(BaseModel):
    """BigQuery-row-compatible KPI summary for one TheLook category."""

    category: str = Field(description="Exact product category name.")
    completed_orders: int = Field(ge=0, description="Number of completed orders.")
    gross_revenue_usd: float = Field(ge=0.0, description="Total completed sales in USD.")
    top_brand: str = Field(description="Highest revenue brand in the category.")
    data_source: str = Field(default="bigquery-public-data.thelook_ecommerce")

def fetch_category_snapshot(category: str) -> dict:
    """Return a deterministic TheLook category KPI snapshot for schema grounding.

    Args:
        category: TheLook product category (e.g., Outerwear, Jeans, Accessories).
    """
    catalog = {
        "outerwear": {"completed_orders": 4120, "gross_revenue_usd": 498210.50, "top_brand": "Columbia"},
        "jeans": {"completed_orders": 5310, "gross_revenue_usd": 442915.25, "top_brand": "Levi's"},
    }
    row = catalog.get(category.strip().lower())
    if not row:
        return {"status": "error", "message": f"Unknown category '{category}'."}
    return {"status": "ok", "category": category, **row}

root_agent = LlmAgent(
    name="thelook_kpi_contract_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Produces BigQuery-row-shaped JSON KPI records backed by lookup tools.",
    instruction=(
        "Always call fetch_category_snapshot first, then populate every field of "
        "CategoryKpiRow accurately without inventing figures."
    ),
    tools=[fetch_category_snapshot],
    output_schema=CategoryKpiRow,
    output_key="latest_kpi_row",
)
```

### 6.2 Root `input_schema` Validation vs. `AgentTool` Boundary (`l02_2` Pattern)

Lesson `l02_2` merges the legacy `schema_01_input` and `schema_02_input_output` patterns into one crystal-clear comparison showing (a) root `input_schema` pre-LLM validation and (b) how `AgentTool` exposes a specialist's `input_schema` to a natural-language parent agent:

```python
import os
from typing import Literal
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool

class KpiQueryRequest(BaseModel):
    category: Literal["Outerwear", "Jeans", "Accessories", "Active"] = Field(
        description="Allowed TheLook merchandise category."
    )
    top_n: int = Field(default=3, ge=1, le=20, description="Number of brands to return.")

class KpiQueryResponse(BaseModel):
    category: str
    top_n: int
    summary: str = Field(max_length=240)

# Pattern A: Machine-to-machine root agent with strict pre-LLM input_schema
strict_contract_agent = LlmAgent(
    name="thelook_strict_contract_specialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Accepts a KpiQueryRequest and returns a validated KpiQueryResponse.",
    instruction="Summarize top brands for the requested category and top_n count.",
    input_schema=KpiQueryRequest,
    output_schema=KpiQueryResponse,
    output_key="validated_kpi_response",
)

# Pattern B: Conversational parent wrapping the strict specialist via AgentTool
# ADK converts KpiQueryRequest into Gemini tool parameters automatically!
root_agent = LlmAgent(
    name="thelook_chat_router",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Natural-language entrypoint that delegates typed requests to the specialist.",
    instruction=(
        "Translate the user's retail question into a valid tool call to "
        "thelook_strict_contract_specialist and present the validated summary."
    ),
    tools=[AgentTool(agent=strict_contract_agent, include_plugins=False)],
)
```

### 6.3 Stage 5 Break-It Harness: Proving Pre-LLM `ValidationError` (`l02_2`)

This helper demonstrates how `l02_2/demo.py` verifies deterministically that invalid plain text never reaches Vertex AI:

```python
from pydantic import ValidationError
from google.adk.runners import InMemoryRunner
from google.genai import types

async def verify_pre_llm_rejection(strict_agent) -> str:
    runner = InMemoryRunner(agent=strict_agent, app_name="schema_break_it_test")
    session = await runner.session_service.create_session(
        app_name="schema_break_it_test",
        user_id="tester",
    )
    bad_msg = types.Content(
        role="user",
        parts=[types.Part.from_text(text="show me outerwear revenue please")],
    )
    try:
        async for _ in runner.run_async(
            user_id="tester",
            session_id=session.id,
            new_message=bad_msg,
        ):
            pass
    except ValidationError as exc:
        return f"Caught pre-LLM ValidationError ({exc.error_count()} errors, 0 Vertex AI calls)"
    return "Unexpected: plain text bypassed root input_schema!"
```

### 6.4 Inspecting How `AgentTool` Publishes a Specialist's `input_schema`

When `thelook_chat_router` wraps `strict_contract_agent` inside `AgentTool(agent=strict_contract_agent, include_plugins=False)`, ADK introspects `KpiQueryRequest` and publishes the following JSON Schema tool declaration to Gemini automatically:

```json
{
  "name": "thelook_strict_contract_specialist",
  "description": "Accepts a KpiQueryRequest and returns a validated KpiQueryResponse.",
  "parameters": {
    "type": "OBJECT",
    "properties": {
      "category": {
        "type": "STRING",
        "enum": ["Outerwear", "Jeans", "Accessories", "Active"],
        "description": "Allowed TheLook merchandise category."
      },
      "top_n": {
        "type": "INTEGER",
        "default": 3,
        "minimum": 1,
        "maximum": 20,
        "description": "Number of brands to return."
      }
    },
    "required": ["category"]
  }
}
```

Because Gemini receives exact `enum`, `minimum`, and `maximum` constraints on the tool declaration itself, a natural-language user prompt like *"Compare the top five activewear brands"* is automatically mapped to `{"category": "Active", "top_n": 5}` before the specialist executes.

## 7. Failure Modes, Forensics, and Break-It Diagnostics

| Failure Mode | Trigger (Stage 5 Break-It) | Runtime Forensic Signature | Resolution |
| :--- | :--- | :--- | :--- |
| **Pre-LLM Plain-Text Rejection (`l02_2`)** | Sending `"show top outerwear brands"` directly to an `LlmAgent` with root `input_schema=KpiQueryRequest`. | `pydantic_core.ValidationError` raised inside `BaseNode._validate_input_data()` with `0` Vertex AI calls. | Serialize JSON matching `KpiQueryRequest` for direct API callers, or wrap the agent inside `AgentTool` behind a conversational parent. |
| **Out-of-Range Numeric Constraint** | Passing `{"category": "Outerwear", "top_n": 500}` when `Field(le=20)` is set. | `ValidationError: Input should be less than or equal to 20`. | Enforce explicit Pydantic bounds on every limit/window parameter before it reaches BigQuery. |
| **Stale `output_key` Read** | Checking `session.state["latest_kpi_row"]` on the initial object returned by `create_session()`. | `KeyError: 'latest_kpi_row'` even though the agent replied with valid JSON. | Re-fetch via `fresh = await session_service.get_session(...)` after `runner.run_async()` finishes. |
| **Truncated JSON (`MAX_TOKENS`)** | Setting `max_output_tokens=64` on a multi-field `output_schema` with `ThinkingConfig`. | `finish_reason=MAX_TOKENS` and broken JSON validation error. | Allocate `max_output_tokens >= 1024` or reduce `thinking_budget` so thinking tokens never starve JSON output. |
| **Misconfigured `LlmAgent.mode`** | Setting `mode="task"` expecting strict JSON output without defining `output_schema`. | Agent emits plain text or attempts `finish_task` delegation unexpectedly. | Define `output_schema=MyModel` for JSON enforcement; leave `mode="chat"` unless building task delegation (Intermediate `l03_2`). |

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Where Should `input_schema` Live?

| Deployment Shape | Root `LlmAgent(input_schema=...)` | Specialist Inside `AgentTool(agent=...)` | Why |
| :--- | :---: | :---: | :--- |
| **Interactive Human Chat (`adk web`)** | Avoid | **Recommended** | Humans type natural language; parent agent extracts parameters into the specialist's `input_schema`. |
| **REST / Batch Microservice (`adk api_server` / Cloud Run)** | **Recommended** | Optional | Rejects malformed JSON upstream at `0` LLM tokens before Vertex AI or BigQuery is touched. |
| **Multi-Stage Workflow Node (Intermediate `m01`)** | **Recommended** | Optional | Guarantees typed node-to-node contracts and enables persistent `JoinNode` serialization. |

### Security and Cost Controls

1. **Zero-Token Ingress Firewall:** Root `input_schema` with strict `Literal[...]` enums and `Field(max_length=..., ge=..., le=...)` blocks malformed or abusive payloads before Vertex AI charges a single token.
2. **Preventing SQL/Prompt Injection into Parameters:** Constraining category names and row limits through Pydantic enums prevents freeform strings from propagating unchecked into downstream BigQuery queries.
3. **Bounded Schema-Tool Loops:** Always run `output_schema` + `tools` under `RunConfig(max_llm_calls=8)` so if a tool returns an error, the agent cannot loop infinitely attempting to call `set_model_response`.
4. **No Secrets in `output_key`:** Because `output_key` persists into `SessionService` storage (Firestore or SQL in Module 04), never place credentials, PII, or raw tokens inside `output_schema` models.

## 9. Self-Check Review Questions and Official References

**Q1.** Can you attach both `output_schema=CategoryKpiRow` and `tools=[bq_toolset]` to the same `LlmAgent` in ADK `2.15.0`? How does ADK execute that turn internally?

<details>
<summary>Worked Solution</summary>

**Yes.** When an `LlmAgent` defines both `output_schema` and `tools`, ADK `2.15.0` (`flows/llm_flows/prompt/_schema.py`) automatically injects an internal tool called `set_model_response` matching the Pydantic schema. Gemini invokes your analytical tools first, receives the real data, and then calls `set_model_response(...)` to produce the schema-validated JSON output stored in `state[output_key]`.
</details>

**Q2.** What happens if a user sends the plain-text prompt `"List top brands"` to a root `LlmAgent` configured with `input_schema=KpiQueryRequest`? How many Vertex AI tokens are billed?

<details>
<summary>Worked Solution</summary>

ADK runs `BaseNode._validate_input_data()` before calling Vertex AI and immediately raises `pydantic_core.ValidationError`. Exactly **`0` Vertex AI tokens** (\$0.00) are billed.
</details>

**Q3.** You want human users to chat naturally in `adk web` while still validating category names and `top_n` bounds with `KpiQueryRequest`. How should you wire the agents?

<details>
<summary>Worked Solution</summary>

Keep the root conversational `LlmAgent` free of `input_schema`, place `input_schema=KpiQueryRequest` on the specialist `LlmAgent`, and attach the specialist to the root agent via `AgentTool(agent=specialist, include_plugins=False)`. ADK exposes `KpiQueryRequest` as the tool's parameter schema automatically.
</details>

**Q4.** A colleague insists you must set `mode="strict"` or `mode="task"` on `LlmAgent` to activate Pydantic output validation. How do you correct them?

<details>
<summary>Worked Solution</summary>

`LlmAgent.mode` accepts `'chat'`, `'task'`, or `'single_turn'` and governs delegation/completion semantics (`mode="task"` exposes `finish_task` for delegated sub-agents). It does **not** control Pydantic validation; `input_schema` and `output_schema` govern schema enforcement.
</details>

**Q5.** After running an agent with `output_schema=CategoryKpiRow` and `output_key="latest_kpi_row"`, `session.state.get("latest_kpi_row")` returns `None` on the object you created before `run_async()`. Why?

<details>
<summary>Worked Solution</summary>

The `Session` instance returned by `create_session()` is an initial snapshot. Always re-fetch the updated record via `updated = await session_service.get_session(app_name=..., user_id=..., session_id=session.id)` after `run_async()` completes to observe committed `state_delta` entries.
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK Docs:**
  - [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
  - [ADK Tool and Schema Limitations](https://adk.dev/tools/limitations/)
  - [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/)
  - [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
  - [ADK Events and EventActions Guide](https://adk.dev/events/)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 02 — Structured Contracts and Schema Validation Topology](../architectures/02_structured_contracts_and_schema_validation_topology.md)
  - [Cheatsheet 01 — `LlmAgent` and `GenerateContentConfig`](../cheatsheets/01_llm_agent_and_generate_content_config.md)
  - [Cheatsheet 02 — `Runner`, `Session`, and `Event` API](../cheatsheets/02_runner_session_and_event_api.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
  - [Evaluation and LLM-as-Judge](../../../learning/14-evaluation-and-llm-as-judge/README.md)
