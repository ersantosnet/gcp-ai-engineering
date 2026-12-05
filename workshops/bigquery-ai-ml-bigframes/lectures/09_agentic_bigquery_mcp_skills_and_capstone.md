# Lecture 09: Agentic BigQuery, Managed MCP, Agent Skills, ADK 2.x Workflows, and Capstone

**Module Alignment:** [`09_agentic_bigquery_mcp_and_capstone`](../09_agentic_bigquery_mcp_and_capstone/) (Lessons `09.1` through `09.3` + `09.3/grade.py`) and [`studio/`](../studio/README.md)
**Industry Vertical:** Cross-Industry Enterprise Intelligence Capstone (Retail, Filings, FinTech, IoT, and Regulated Banking)
**Runtime Contract:** `google-adk==2.15.0` (graph-based `Workflow`, `Edge`, `START`, `FunctionNode`, `LlmAgent`, `InMemoryRunner`, `McpToolset`, `BigQueryToolset`, `ModelArmorPlugin`, `BigQueryAgentAnalyticsPlugin`, `AgentEvaluator`), Managed BigQuery MCP (`https://bigquery.googleapis.com/mcp`), FastAPI + SPA Showcase Studio on `127.0.0.1:8091`
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 09](../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Showcase Studio](../studio/README.md)

## Engineering Problem

Connecting LLMs to an enterprise BigQuery warehouse moves far beyond writing a text-to-SQL prompt. Without strict platform architecture, agentic data systems fail production readiness across five dimensions:

1. **Hallucinated Metrics and Unverified SQL:** Ad-hoc chat-over-tables invents incompatible definitions of gross margin or active churn unless grounded in verified parameterized SQL queries and Knowledge Catalog glossaries.
2. **Excessive Write Privileges Over MCP:** Attaching an agent to Hosted BigQuery MCP without restricting `tool_filter` and IAM lets a prompt injection invoke `execute_sql` with destructive `DROP` or `DELETE` statements.
3. **Legacy Orchestration and Broken Tool Wrappers:** Using deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent` classes violates ADK 2.x graph standards, and wrapping `FunctionTool` callables without `@functools.wraps` destroys the JSON parameter schema that Gemini relies on for accurate tool invocation.
4. **Zero Observability into Multi-Turn Failures:** Without asynchronous telemetry streamed into BigQuery (`agent_events`), engineering teams cannot reconstruct causal tool trajectories, detect token spikes, or measure hallucination regression across releases.
5. **Unsecured Local Showcase UIs:** Exposing interactive demo frontends on `0.0.0.0`, interpolating form inputs into SQL, skipping GCS bucket allowlists, or injecting model output into `innerHTML` and `window.alert()` creates critical XSS, SQLi, and SSRF vulnerabilities.

Module `09` unifies every prior module—BigQuery AI SQL, Document Intelligence, two-stage RAG (`AI.RANK`), `TabFM 1.1` / `TimesFM 3.0`, Cloud DLP v2 before Regional Model Armor, Managed BigQuery MCP, ADK 2.x graph-based `Workflow` orchestration, BigQuery Agent Analytics, an anti-cheater 100-point grader (`09.3/grade.py`), and the interactive 5-tab `BigQuery AI Showcase Studio` (`127.0.0.1:8091`).

## Core Mental Model

Think of an enterprise BigQuery agent as a **compiled deterministic control graph wrapping a constrained reasoning core**. Deterministic `FunctionNode` gates handle input validation, Cloud DLP v2 redaction, Regional Model Armor screening, SQL guardrails, and output verification, while the inner `LlmAgent` invokes strictly scoped read-only MCP and BigQuery tools and streams every event asynchronously into `agent_events` via `BigQueryAgentAnalyticsPlugin`.

```mermaid
flowchart TB
    subgraph Surfaces["1. Managed Studio AI and Interactive Interfaces"]
        CA["Conversational Analytics and Persistent Data Agents - 3-Tier Context"]
        DEA["Data Engineering Agent, Data Prep, Data Canvas, Data Insights"]
        ST["BigQuery AI Showcase Studio - 5-Tab SPA on 127.0.0.1:8091"]
    end

    subgraph ADK["2. ADK 2.x Graph Workflow - google-adk 2.15.0"]
        S0["START"]
        G1["FunctionNode - Cloud DLP v2 De-identify Input"]
        G2["FunctionNode - Regional Model Armor sanitizeUserPrompt"]
        AG["LlmAgent - Multimodal RAG, TabFM/TimesFM, Read-Only MCP Tools"]
        G3["FunctionNode - DLP then Model Armor Output Screen"]
        OBS["BigQueryAgentAnalyticsPlugin - Storage Write API gRPC"]
    end

    subgraph Backend["3. Governed BigQuery and MCP Services"]
        MCP["Hosted BigQuery MCP - https://bigquery.googleapis.com/mcp - 9 Tools"]
        MCP2["Migration MCP 12 Tools and Data Transfer MCP 13 Tools"]
        BQ["BigQuery AI SQL - AI.RANK, TabFM 1.1, TimesFM 3.0, >=50 MiB Cap"]
        AE["bq_ai_workshop.agent_events Telemetry Table"]
    end

    Surfaces --> BQ
    S0 --> G1
    G1 --> G2
    G2 --> AG
    AG --> G3
    AG -->|"execute_sql_readonly allowlist"| MCP
    MCP --> BQ
    AG --> BQ
    AG -.-> OBS
    OBS --> AE
    AE --> ST
    MCP2 -.-> BQ
```

## Intuition First

Two operational boundaries govern safe agent SQL budgets and reliable tool-trajectory grading.

### Managed BigQuery MCP Guardrails vs. Warehouse Batch Limits

- **What it does:** Caps every synchronous query invoked through `https://bigquery.googleapis.com/mcp` at **`3` minutes** execution time and **`3,000` rows** returned inline, blocks Google Drive external tables, and rejects GQL inside `execute_sql_readonly`.
- **Why you care:** Agents that ask for raw transaction dumps (`SELECT * FROM orders`) hit the `3,000`-row cap or `3`-minute timeout immediately and waste context tokens. Well-designed agent SQL pushes `GROUP BY`, `TOP_K`, and `LIMIT 25` into BigQuery so the agent receives dense analytical facts in `< 2` seconds.
- **Knob to turn:** Enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB`), restrict `McpToolset(tool_filter=READONLY_MCP_TOOLS)` (excluding `execute_sql`), and route GQL GraphRAG queries through a guarded Python `FunctionTool` instead of `execute_sql_readonly`.
- **Python intuition:**
  ```python
  mcp_max_rows = 3_000
  agent_context_budget_rows = 25  # Keep tool payloads concise for LLM reasoning
  assert agent_context_budget_rows <= mcp_max_rows
  ```
- **Go deeper:** [MCP and A2A (`16/05`)](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [Human-in-the-loop and permissions (`16/06`)](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb) · [Scale on GCP ADK (`16/07`)](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)

### Nonce-Verified Safety Ordering (`09.3/grade.py` Anti-Cheater Principle)

- **What it does:** Injects a unique per-run nonce token inside a synthetic email/PII payload during grading (`NonceDlpSpy`), transforms it to `[SPY_EMAIL_<nonce>]`, and verifies that `ModelArmorSpy` received the exact `[SPY_EMAIL_<nonce>]` string with `dlp_call_seq < ma_call_seq`.
- **Why you care:** A naive regex check on source code can be bypassed by calling DLP and discarding its return value or hardcoding a canned dict. Nonce propagation proves mathematically that Model Armor consumed the actual output of Cloud DLP v2 in real execution order.
- **Knob to turn:** Always chain `redacted = deidentify_with_dlp(payload)` directly into `screen_with_model_armor(redacted)` and decorate every instrumented `FunctionTool` wrapper with `@functools.wraps(orig_fn)` so `tool._get_declaration().name` and `parameters_json_schema["properties"]` stay intact.
- **Python intuition:**
  ```python
  # Nonce invariant proved by 09.3/grade.py R3
  nonce = "ab12cd34"
  dlp_out = f"Customer [SPY_EMAIL_{nonce}] requests Q4 10-K margin summary"
  assert f"[SPY_EMAIL_{nonce}]" in dlp_out and dlp_seq < ma_seq
  ```
- **Go deeper:** [Agent and trajectory evals (`14/04`)](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [Eval-driven development (`14/01`)](../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb)

### Worked Example: Calculating Agent Token Cost Across a 4-Step Capstone Turn

Consider a single executive capstone turn answering *"Summarize ACME Q4 gross margin drivers from the 10-K PDF and check next-week load forecast for Zone North."*

| Workflow Step | Engine Invoked | Data Volume Returned to Agent | Latency Class |
| :--- | :--- | :---: | :---: |
| 1. Prompt Safety Gate | Cloud DLP v2 -> Regional Model Armor | Redacted query (`~35` tokens) | `< 300 ms` |
| 2. Multimodal RAG Tool | `VECTOR_SEARCH` (`top_k=50`) -> `AI.RANK` (`top_n=5`) | `5` cited 10-K chunks (`~1,200` tokens) | `~1.8 s` |
| 3. Forecast Tool | `AI.FORECAST` (`TimesFM 3.0`) via guarded SQL | `7` daily forecast rows (`~250` tokens) | `~2.2 s` |
| 4. Response Safety Gate + Telemetry | DLP -> Model Armor + `BigQueryAgentAnalyticsPlugin` | Cited brief (`~300` tokens) + async `agent_events` row | `< 400 ms` |

Keeping Stage 2 capped at `5` reranked chunks and Stage 3 capped at `7` horizon rows holds total prompt context below `2,000` tokens while streaming a full causal trace to `agent_events` asynchronously without blocking the user response.

## BigQuery Engine Internals

### Conversational Analytics, Data Agents, and Studio AI Suite (`09.1`)

1. **Conversational Analytics & Persistent Data Agents:** Supports direct ad-hoc conversations in BigQuery Studio and governed persistent **Data Agents** driven by a strict 3-tier context priority engine:
   - **Priority 1 — Verified Queries:** Deterministic parameterized SQL (`@parameter`) executed verbatim when matched.
   - **Priority 2 — Glossaries:** Semantic metric definitions maintained locally or imported from Dataplex Knowledge Catalog.
   - **Priority 3 — Agent Instructions:** Global natural-language rules (fiscal calendar cutoffs, default groupings).
   - Exportable via **Agent-to-Agent (A2A)** endpoint JSON into Gemini Enterprise with configurable `Maximum bytes billed` caps.
2. **Data Engineering Agent, Data Prep, Data Canvas, and Data Insights:**
   - **Data Engineering Agent:** Generates and modifies Dataform `.sqlx` pipelines using workspace style instructions and interactive DAG node previews.
   - **Data Preparation:** Synchronized Data, Graph, and Schema views compiling Gemini-suggested cleaning steps into scheduled Dataform pipelines.
   - **Data Canvas:** Interactive DAG workspace combining Search, Table, SQL, Visualization, Destination, and Insights nodes powered by Knowledge Catalog discovery.
   - **Data Insights:** Generates automated Table Insights (schema summaries and exploratory queries) and Dataset Insights (schema-defined, usage-based, and LLM-inferred join graphs).

### Hosted BigQuery MCP, Migration/Transfer MCP, Agent Skills, and Agent Analytics (`09.2`)

1. **Hosted BigQuery MCP Server (`https://bigquery.googleapis.com/mcp`):**
   - **Transport & Auth:** `Streamable HTTP` with OAuth 2.0 scope `https://www.googleapis.com/auth/bigquery` and IAM roles `roles/mcp.toolUser` (`mcp.tools.call`), `roles/bigquery.jobUser` (`bigquery.jobs.create`), and `roles/bigquery.dataViewer` (`bigquery.tables.getData`).
   - **Exact `9` Tools:** `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql_readonly`, `execute_sql` (the **only** read-write tool—block via IAM deny policy and `tool_filter` in read-only agents), `get_query_results`, `cancel_job`, and `get_job`.
   - **Hard Limits:** `3`-minute execution timeout, `3,000`-row result cap, no Google Drive external tables, and no GQL in `execute_sql_readonly`.
2. **Companion MCP Servers & Toolbox:**
   - **BigQuery Migration MCP (`reference/migration/mcp`):** Exposes SQL translation, batch DDL suggestion, and lineage tracing tools (`translate_query`, `explain_translation`, `generate_ddl_suggestion`, `trace_lineage`, and batch equivalents).
   - **BigQuery Data Transfer MCP (`reference/datatransfer/mcp`):** Manages transfer sources, configurations, credential checks, runs, and transfer logs.
   - **MCP Toolbox for Databases:** Self-hosted pre-built parameterized tool server when custom organization-specific SQL templates must be pinned behind strict parameters.
3. **BigQuery Agent Skills & Gemini CLI:** Open Agent Skills packages (`bigquery-basics` and `bigquery-ai-ml`) supply vetted CLI, Terraform, IAM, MCP, `AI.GENERATE`, `AI.FORECAST`, and `AI.DETECT_ANOMALIES` templates to coding assistants and Gemini CLI.
4. **BigQuery Agent Analytics (`BigQueryAgentAnalyticsPlugin`):** Captures every ADK prompt, tool call, latency metric, token count, and error log, streaming asynchronously via the **BigQuery Storage Write API (gRPC)** into `agent_events` for causal trace reconstruction, behavioral drift detection, and SQL/LLM root-cause analysis (`bigquery_agent_analytics.Client`).

### ADK 2.x Graph-Based `Workflow` Capstone and Showcase Studio (`09.3` & `studio/`)

1. **ADK `2.15.0` Verified Graph API:** Build `09.3/solution.py` exclusively with `Workflow`, `Edge`, `START`, `FunctionNode` (`google.adk.workflow`), `LlmAgent` (`google.adk.agents`), `InMemoryRunner` (`google.adk.runners`), `FunctionTool` (`google.adk.tools`), `McpToolset` + `StreamableHTTPConnectionParams` (`google.adk.tools.mcp_tool`), `BigQueryToolset` + `BigQueryCredentialsConfig` (`google.adk.integrations.bigquery`), `ModelArmorPlugin` (`google.adk.integrations.model_armor`), `BigQueryAgentAnalyticsPlugin`, and `AgentEvaluator` (`google.adk.evaluation`; note `GraderPipeline` does not exist in `2.15.0`). Zero deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent`.
2. **Anti-Cheater 100-Point Grader (`09.3/grade.py`):** Evaluates `R1` (ADK 2.x `Workflow` AST & zero legacy agents), `R2` (SQL guardrails & `>= 50 MiB` floor), `R3` (nonce-bearing `NonceDlpSpy` before `ModelArmorSpy` + non-`dict` tool result), `R4` (multimodal `raw-docai` -> `AI.CHUNK_DOCUMENT` -> `top-50` -> `AI.RANK` + `TabFM`/`TimesFM` + read-only MCP `tool_filter`), and `R5` (`InMemoryRunner` trace + `agent_events` + ledger teardown `remaining_active: 0`). Prints `SCORE: <earned>/100` (`rc=0` iff `100/100`).
3. **Interactive 5-Tab `BigQuery AI Showcase Studio` (`127.0.0.1:8091`):** Runs FastAPI + vanilla SPA bound strictly to loopback `127.0.0.1:8091` (`BQ_AI_STUDIO_PORT=8091`), serving `/api/health` and `/health` (avoiding reserved Cloud Run internal probe paths), defaulting to parameterized read-only `LIVE BIGQUERY` mode with masked project badge and falling back cleanly to `OFFLINE PREVIEW` (`studio/preview_fixtures.py`) when unauthenticated. Enforces CSP + `nosniff` + `DENY` headers, Pydantic v2 `422` validation, GCS bucket allowlisting, zero native browser alerts, and safe `textContent`/`createElement`/`replaceChildren()` DOM rendering.

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant User as "Executive User or 09.3/grade.py"
    participant WF as "ADK 2.x Workflow Graph"
    participant Safe as "bq_ai_lab.safety - DLP then Model Armor"
    participant Agent as "LlmAgent plus Read-Only MCP and BQ Tools"
    participant BQ as "BigQuery US - RAG, TabFM, TimesFM, agent_events"

    User->>WF: "run_capstone(prompt, cfg)"
    WF->>Safe: "Node 1-2: Cloud DLP v2 de-identify -> Regional Model Armor prompt screen"
    Safe-->>WF: "Redacted prompt verified (dlp_call_seq < ma_call_seq)"
    WF->>Agent: "Node 3: Invoke LlmAgent with FunctionTools and execute_sql_readonly MCP"
    Agent->>BQ: "Run guarded top-50 VECTOR_SEARCH -> AI.RANK top-5 and TimesFM 3.0 forecast"
    BQ-->>Agent: "Cited 10-K passages and forecast rows"
    Agent-->>BQ: "BigQueryAgentAnalyticsPlugin async gRPC write to agent_events"
    WF->>Safe: "Node 4: DLP then Model Armor response screen on non-dict/text payload"
    Safe-->>User: "Grounded cited intelligence brief + SafetyVerdict + audit_trace"
```

## Annotated Code Walkthrough

```python
import functools
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool
from google.adk.workflow import Edge, FunctionNode, START, Workflow

from bq_ai_lab.config import BqAiConfig
from bq_ai_lab.safety import SafetyVerdict, screen_text_dlp_then_model_armor
from bq_ai_lab.sql_guard import validate_sql_guardrails

READONLY_MCP_TOOL_FILTER = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
    "get_job",
    "get_query_results",
]


def wrap_tool_for_audit(orig_fn):
    """Preserve tool declaration name and JSON schema when instrumenting ADK tools."""
    @functools.wraps(orig_fn)
    def wrapped(*args, **kwargs):
        return orig_fn(*args, **kwargs)
    return wrapped


def screen_capstone_turn(
    prompt: str,
    tool_output: Any,
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
) -> SafetyVerdict:
    """Enforce DLP v2 strictly BEFORE Regional Model Armor across inbound and outbound payloads."""
    prompt_verdict = screen_text_dlp_then_model_armor(
        prompt, cfg, direction="prompt", dlp_client=dlp_client, ma_client=ma_client
    )
    if not prompt_verdict.allowed:
        return prompt_verdict
    return screen_text_dlp_then_model_armor(
        tool_output, cfg, direction="response", dlp_client=dlp_client, ma_client=ma_client
    )


def build_capstone_workflow(cfg: BqAiConfig, tools: list[FunctionTool]) -> Workflow:
    """Compile an ADK 2.x graph Workflow (zero deprecated Sequential/Parallel/Loop agents)."""
    def input_guard_node(state: dict[str, Any]) -> dict[str, Any]:
        verdict = screen_text_dlp_then_model_armor(state.get("prompt", ""), cfg, direction="prompt")
        return {"prompt_verdict": verdict, "sanitized_prompt": verdict.redacted_text}

    analyst = LlmAgent(
        name="enterprise_intelligence_analyst",
        model=cfg.gemini_model,
        instruction="Answer strictly from verified BigQuery RAG, TabFM, and TimesFM tool outputs.",
        tools=tools,
    )

    def output_guard_node(state: dict[str, Any]) -> dict[str, Any]:
        verdict = screen_text_dlp_then_model_armor(
            state.get("draft_answer", ""), cfg, direction="response"
        )
        return {"response_verdict": verdict, "final_answer": verdict.redacted_text}

    n_in = FunctionNode(name="dlp_ma_input_gate", func=input_guard_node)
    n_out = FunctionNode(name="dlp_ma_output_gate", func=output_guard_node)

    return Workflow(
        name="bq_ai_capstone_workflow",
        edges=[
            Edge(from_node=START, to_node=n_in),
            Edge(from_node=n_in, to_node=analyst),
            Edge(from_node=analyst, to_node=n_out),
        ],
    )
```

### Why Every Line Matters

- **Explicit `Workflow` + `Edge(from_node=START, ...)`:** Replaces deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent` with an inspectable ADK 2.x execution graph.
- **`@functools.wraps(orig_fn)`:** Guarantees that `FunctionTool(wrapped)._get_declaration().name` and `parameters_json_schema["properties"]` stay identical to the original function signature.
- **`READONLY_MCP_TOOL_FILTER`:** Excludes `execute_sql` at the client layer to pair with server-side IAM deny policies.
- **Dual Input + Output `screen_text_dlp_then_model_armor`:** Enforces Cloud DLP v2 strictly before Regional Model Armor on both user prompts and non-`dict` tool/model results.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`09.1`** | Configuring a Data Agent with only prose instructions and no verified queries | KPI SQL drifts across identical user phrasings | Prose instructions sit at Priority 3 behind verified queries and glossaries | Register verified parameterized `@param` SQL queries and Knowledge Catalog glossaries |
| **`09.2`** | Leaving `execute_sql` enabled on an external-facing MCP agent | Prompt injection attempts `DROP TABLE` or `DELETE` | `execute_sql` is the only read-write BigQuery MCP tool | Restrict `McpToolset` `tool_filter` to read-only tools and attach an IAM deny policy on `execute_sql` |
| **`09.2`** | Sending a GQL `GRAPH_TABLE` or 50,000-row dump through `execute_sql_readonly` | MCP tool failure or truncation at `3,000` rows / `3` minutes | Hard Hosted MCP protocol caps | Aggregate SQL inside BigQuery (`LIMIT <= 25`) and execute GQL via a Python `FunctionTool` |
| **`09.3`** | Importing `SequentialAgent` or wrapping tools without `@functools.wraps` | `09.3/grade.py` fails `R1` or tool declaration schema mismatch | Deprecated ADK 1.x wrapper or lost `__name__`/`__annotations__` | Use ADK 2.x `Workflow`/`Edge`/`START`/`FunctionNode` and decorate wrappers with `@functools.wraps` |
| **`studio/`** | Binding `0.0.0.0`, using `innerHTML`, or calling `window.alert()` | `tests/test_studio_app.py` and `verify_workshop.py` fail Gate 4 | Violates Cloudtop loopback, XSS, and accessible-UI guardrails | Bind `127.0.0.1:8091`, render via `textContent`/`replaceChildren()`, use toasts and `<dialog>` |

## Decision Matrix

| Agentic / Interactive Need | Recommended Architecture | Key Constraint |
| :--- | :--- | :--- |
| Business analysts asking curated KPI questions in BigQuery Studio | BigQuery Conversational Analytics + Persistent Data Agents | Priority order: verified `@param` SQL -> glossaries -> instructions |
| External AI clients (CLI, IDE, ADK) querying BigQuery over standard protocol | Hosted BigQuery MCP (`https://bigquery.googleapis.com/mcp`) | `9` tools; `3`-min / `3,000`-row / no-Drive / no-GQL caps |
| Complex multi-stage multimodal RAG + ML + mandatory safety gates | ADK 2.x graph-based `Workflow` + `BigQueryAgentAnalyticsPlugin` | Zero deprecated sequential/parallel/loop wrappers; DLP before Model Armor |
| Interactive multi-industry visual demo for workshops and stakeholders | `BigQuery AI Showcase Studio` (`127.0.0.1:8091`) | Live read-only parameterized BigQuery (`>= 50 MiB`) + badged `OFFLINE PREVIEW` |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets and Assets | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `09.1_conversational_analytics_data_agents_and_studio_ai` | Conversational Analytics, Data Agents (`@param` verified queries, glossaries, A2A), Data Engineering Agent, Data Prep, Data Canvas, Data Insights | Multi-vertical curated views in `bq_ai_workshop` | 3-tier priority hierarchy and `Maximum bytes billed` guardrail verified |
| `09.2_managed_bigquery_mcp_agent_skills_and_analytics` | Hosted BigQuery MCP (`9` tools), Migration & Data Transfer MCP overviews, MCP Toolbox, Agent Skills (`bigquery-basics`, `bigquery-ai-ml`), Gemini CLI, `BigQueryAgentAnalyticsPlugin` (`agent_events`) | `bq_ai_workshop`, `agent_events` | Read-only MCP `tool_filter` excludes `execute_sql`; `3`-min/`3,000`-row/no-GQL documented |
| `09.3_capstone_multimodal_enterprise_intelligence_agent` | ADK 2.x `Workflow` + `09.3/grade.py` (`R1`–`R5`, `100` pts) + Showcase Studio (`127.0.0.1:8091`) link | Multi-industry multimodal PDFs, PNGs, tables | `grade.py --offline` passes `solution.py` (`SCORE: 100/100`) and rejects stubs/`exercise.py` |

## Self-Check Review Questions

1. **Managed MCP Security Boundary:** Of the `9` tools exposed by `https://bigquery.googleapis.com/mcp`, which single tool permits data mutation, and what two defense-in-depth layers block it for a read-only analyst agent?
2. **ADK 2.x Graph Standard:** Why does `09.3/grade.py` reject `SequentialAgent`, `ParallelAgent`, and `LoopAgent`, and which four symbols from `google.adk.workflow` replace them?
3. **Spy Wrapper Integrity:** Why must `09.3/grade.py` decorate every `FunctionTool.func` spy wrapper with `@functools.wraps(orig_fn)`?
4. **Showcase Studio Security:** List four mandatory HTTP security headers enforced by `studio/app.py` and explain why `/api/tab2/document-explorer` validates `gcs_uri` inside a Pydantic v2 `@field_validator`.

## Worked Review Solutions

1. **Managed MCP Security Boundary:** `execute_sql` is the sole read-write tool among the `9` BigQuery MCP tools. Block it in defense-in-depth by (1) excluding `execute_sql` from `McpToolset(tool_filter=...)` on the client side and (2) attaching a Google Cloud IAM deny policy blocking write permissions for the agent's service account on the server side.
2. **ADK 2.x Graph Standard:** ADK 2.x replaces legacy implicit wrapper agents with explicit compiled graph workflows so state edges, guardrails, and telemetry nodes are deterministic and auditable. Use `Workflow`, `Edge`, `START`, and `FunctionNode` from `google.adk.workflow`.
3. **Spy Wrapper Integrity:** ADK inspects a Python function's `__name__`, `__doc__`, and type signature via `inspect.signature` to generate `FunctionTool._get_declaration()`. Without `@functools.wraps(orig_fn)`, wrapping the callable replaces its name with `"wrapped"` and collapses its JSON schema to `*args, **kwargs`, breaking Gemini function calling.
4. **Showcase Studio Security:** `studio/app.py` enforces `Content-Security-Policy` (`default-src 'self'; script-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`. Validating `gcs_uri` inside a Pydantic v2 `@field_validator` against the allowed `gs://` bucket allowlist guarantees deterministic HTTP `422` rejection of SSRF targets (`http://169.254.169.254/...`), `file://` URIs, `../` traversal, and unauthorized buckets before any backend code executes.

## Official Documentation References

- [Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Create Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents)
- [Data Engineering Agent for Pipelines](https://docs.cloud.google.com/bigquery/docs/data-engineering-agent-pipelines)
- [BigQuery Data Preparation Introduction](https://docs.cloud.google.com/bigquery/docs/data-prep-introduction)
- [BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas)
- [BigQuery Data Insights](https://docs.cloud.google.com/bigquery/docs/data-insights)
- [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [BigQuery MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)
- [BigQuery Migration MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp)
- [BigQuery Data Transfer MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp)
- [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox)
- [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview)
- [BigQuery Agent Analytics](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics)
- [Develop with Gemini CLI](https://docs.cloud.google.com/bigquery/docs/develop-with-gemini-cli)
