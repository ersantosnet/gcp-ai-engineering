# Architecture 02 — Structured Contracts and Schema Validation Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 02](../lectures/02_structured_contracts_and_validation.md) | [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md) | [Cheatsheet 02](../cheatsheets/02_runner_session_and_event_api.md)

## 1. Architectural Context and Design Mandate

Module 02 (`m02_structured_contracts`, Lessons `l02_1`–`l02_2`) turns an open-ended conversational agent into a **typed data-engineering component** capable of ingesting validated requests and emitting BigQuery-row-shaped JSON payloads reliably.

Two verified ADK `2.15.0` runtime behaviors govern this architecture and directly correct widespread misconceptions from older tutorials:
1. **Root `input_schema` Validates Pre-LLM:** Setting `input_schema=KpiQueryRequest` on a root `LlmAgent` causes `BaseNode.run()` -> `BaseNode._validate_input_data()` -> `TypeAdapter.validate_python()` to validate incoming user text **before** calling Vertex AI. Invalid plain text raises `pydantic_core.ValidationError` immediately at zero token cost.
2. **`output_schema` Combines Cleanly with Tools:** In ADK `2.x`, `LlmAgent(output_schema=..., tools=[...])` is fully supported. When both are declared (`LlmCapabilities(output_schema_and_tools=True)`), ADK's prompt processor (`flows/llm_flows/prompt/_schema.py`) automatically injects an internal `set_model_response` tool so Gemini executes analytical tools first and then calls `set_model_response(...)` to produce schema-validated JSON stored into `session.state[output_key]`.

## 2. Primary System Topology

```mermaid
flowchart LR
    subgraph INGRESS["Ingress Boundary (l02_2)"]
        REQ["Caller Payload<br/>(JSON or Plain Text)"]
        VAL["BaseNode._validate_input_data()<br/>(Pydantic input_schema)"]
        ERR["pydantic_core.ValidationError<br/>(0 LLM Calls, $0.00 Billed)"]
        REQ --> VAL
        VAL -->|"Invalid"| ERR
    end

    subgraph CORE["ADK 2.15 Agent Runtime (l02_1)"]
        AGT["LlmAgent<br/>(output_schema + output_key + tools)"]
        TOOL["Analytical Tool<br/>(TheLook KPI Lookup)"]
        SMR["Injected set_model_response Tool<br/>(Schema Enforcement)"]
        AGT -->|"Step 1: Fetch Data"| TOOL
        TOOL -->|"Tool Result"| AGT
        AGT -->|"Step 2: Typed Finalization"| SMR
    end

    subgraph SINK["Downstream Persistence"]
        STATE["session.state[output_key]<br/>(Validated Dict / JSON)"]
        BQ["BigQuery Row Contract<br/>(Zero Regex Fragility)"]
        STATE --> BQ
    end

    VAL -->|"Valid Input"| AGT
    SMR --> STATE
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant Caller as Caller / Pipeline
    participant Node as BaseNode._validate_input_data()
    participant Agent as LlmAgent (output_schema + tools)
    participant Tool as TheLook Data Tool
    participant State as SessionService State

    Note over Caller,Node: Path A - Break-It Early Rejection (l02_2)
    Caller->>Node: send plain text "show me revenue"
    Node->>Node: TypeAdapter(KpiQueryRequest).validate_python()
    Node-->>Caller: raise ValidationError (0 Vertex AI calls)

    Note over Caller,State: Path B - Tool-Backed Structured Output (l02_1)
    Caller->>Node: send valid JSON {"category": "Outerwear", "top_n": 3}
    Node->>Agent: pass validated payload
    Agent->>Tool: call lookup_category_metrics("Outerwear", 3)
    Tool-->>Agent: {"category": "Outerwear", "orders": 4120, "revenue_usd": 498210.50}
    Agent->>Agent: call injected set_model_response(CategoryKpiRow)
    Agent->>State: append_event(state_delta={output_key: validated_json})
    Agent-->>Caller: final JSON response matching CategoryKpiRow
```

## 4. Service-to-Module and Component Contract Matrix

| Contract Boundary | ADK `2.15.0` Mechanism | Behavior When Valid | Behavior When Violated | Primary Lesson |
| :--- | :--- | :--- | :--- | :---: |
| **Root Agent Ingress** | `LlmAgent(input_schema=ReqModel)` | Parses JSON string via `BaseNode._validate_input_data()` before model invocation. | Raises `pydantic_core.ValidationError` immediately (`0` tokens billed). | `l02_2` |
| **Specialist Tool Ingress** | `AgentTool(agent=specialist_with_input_schema)` | Exposes `ReqModel` fields as Gemini function parameters on the parent agent. | Model retries or tool call fails schema validation cleanly. | `l02_2`, `l03_3` |
| **Tool-Free Egress** | `LlmAgent(output_schema=RowModel)` | Configures Vertex AI `response_schema` constrained decoding (`1` LLM call). | Pydantic rejects malformed JSON before returning. | `l02_1` |
| **Tool-Backed Egress** | `LlmAgent(output_schema=RowModel, tools=[...])` | Injects `set_model_response` tool so tools run before schema finalization (`2` LLM calls). | Validation error returned to model to self-correct within `max_llm_calls`. | `l02_1` |
| **State Materialization** | `LlmAgent(output_key="latest_kpi_row")` | Writes validated payload into `EventActions.state_delta["latest_kpi_row"]`. | Downstream steps find missing key if `output_key` is omitted. | `l02_1`, `l04_1` |
| **Delegation Semantics** | `LlmAgent(mode="chat" or "task" or "single_turn")` | Controls conversational vs. delegated task (`finish_task`) completion lifecycle. | Misusing `mode` thinking it toggles Pydantic strictness leaves schemas unvalidated. | `l01_1`, `l02_1` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Option | Parse Reliability | LLM Calls / Turn | Best Architectural Use Case |
| :--- | :---: | :---: | :--- |
| **Freeform Markdown + Regex** | Low (`~14.5%` drift risk on batch rows) | `1–3+` (retries) | Never use for automated downstream BigQuery or API pipelines. |
| **Prompt-Only JSON ("Return JSON")** | Medium (`~6.2%` markdown-fence drift) | `1–2` | Acceptable only for ad-hoc exploration, never production writes. |
| **ADK `output_schema` + `set_model_response`** | High (`~0.3%` edge drift) | `2` (tool + response) | Grounded TheLook KPI reports feeding dashboards or BigQuery sinks. |
| **Root `input_schema` + `output_schema`** | Deterministic (`0.0%` bad ingress) | `0` (bad input) / `1–2` (valid) | Machine-to-machine microservice endpoints and batch pipelines. |

**Anti-Patterns to Avoid:**
- **Putting `input_schema` on a Human Chatbot:** Human learners typing natural language in `adk web` will immediately trigger `ValidationError` unless the client UI serializes form fields into JSON. Reserve root `input_schema` for structured API callers and use `AgentTool` schemas for human-facing chat roots.
- **Confusing `LlmAgent.mode` with Schema Validation:** `mode` governs `'chat'`, `'task'`, and `'single_turn'` execution modes—always use `input_schema` / `output_schema` for Pydantic enforcement.
- **Deeply Nested Optional Unions in Schemas:** Overly complex recursive Pydantic schemas degrade constrained decoding speed; keep BigQuery-row schemas flat with explicit `Field(description=...)` constraints (`ge=0`, `max_length=...`).

## 6. Security, Org-Policy, and Cost Guardrails

- **Pre-LLM Cost Shield:** Root `input_schema` blocks malformed, oversized, or missing-field payloads before Vertex AI is invoked, keeping attack/bug token spend at \$0.00.
- **Bounded Numeric & String Constraints:** Use Pydantic `Field(ge=1, le=50)` and `Literal[...]` enums to constrain category names, date windows, and row limits before those values reach BigQuery tools.
- **Loop Bounds on Schema Retries:** Always pair `output_schema` + tools with `RunConfig(max_llm_calls=8)` so a malformed tool call cannot spin indefinitely.
- **No Raw Credential Fields in Schemas:** Never model tokens, project numbers, or user secrets inside `input_schema` or `output_schema` (they persist into `session.state[output_key]`).

## 7. Reference Pydantic Contract and Verification Criteria

The Stage 1 TheLook row contract aligns directly with BigQuery column types so downstream loaders ingest `session.state[output_key]` without regex post-processing:

```python
from typing import Literal
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent

class KpiQueryRequest(BaseModel):
    category: Literal["Outerwear", "Jeans", "Accessories", "Active", "Swim"] = Field(
        description="Allowed TheLook product category."
    )
    top_n: int = Field(default=3, ge=1, le=20, description="Bounded row count.")

class CategoryKpiRow(BaseModel):
    category: str = Field(description="Product category matching products.category.")
    completed_orders: int = Field(ge=0, description="Total completed order items.")
    gross_revenue_usd: float = Field(ge=0.0, description="Total completed sale_price in USD.")
    top_brand: str = Field(description="Highest revenue brand within the category.")

# Tool-backed structured output agent (ADK 2.15 injects set_model_response automatically)
structured_analyst = LlmAgent(
    name="thelook_contract_analyst",
    model="gemini-3.8-flash",
    instruction="Look up the requested category metrics and return a CategoryKpiRow.",
    input_schema=KpiQueryRequest,
    output_schema=CategoryKpiRow,
    output_key="latest_kpi_row",
)
```

### Module 02 Acceptance Assertions

- **Root Pre-LLM Rejection (`l02_2`):** Passing plain text `"show revenue"` raises `pydantic_core.ValidationError` inside `BaseNode._validate_input_data()` with `0` Vertex AI calls.
- **Tool + Schema Interop (`l02_1`):** Combining `tools=[...]` and `output_schema=CategoryKpiRow` executes the analytical tool first, invokes ADK's injected `set_model_response`, and commits a valid JSON object to `session.state["latest_kpi_row"]`.
- **Fresh State Read:** Re-fetching the session via `await session_service.get_session(...)` returns the parsed `CategoryKpiRow` payload cleanly.
- **Zero Mode Confusion:** `LlmAgent.mode` remains documented as delegation mode (`'chat'`, `'task'`, `'single_turn'`), never conflated with Pydantic schema validation.

## 8. Official Documentation References

- [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
- [ADK Tool and Schema Limitations](https://adk.dev/tools/limitations/)
- [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/)
- [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
- [ADK Events and EventActions Guide](https://adk.dev/events/)
