# ADR 09: Agentic BigQuery, Managed MCP, ADK 2.x Graph Workflows, Agent Analytics, and Showcase Studio

**Status:** Accepted
**Module Scope:** [`09_agentic_bigquery_mcp_and_capstone`](../09_agentic_bigquery_mcp_and_capstone/) (`09.1`–`09.3` + `09.3/grade.py`) and [`studio/`](../studio/README.md) — Cross-Industry Capstone
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 09](../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) | [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md)

## Context and Architectural Problem

Autonomous enterprise data agents increasingly bridge natural-language exploration, SQL query execution, multimodal document intelligence, and predictive forecasting. Naive agent integrations fail production security and reliability reviews in five ways:

1. **Unconstrained Write Access Over MCP:** Exposing `execute_sql` without IAM deny policies or read-only tool allowlists allows a prompt-injected agent to execute `DROP TABLE` or `DELETE` statements.
2. **Legacy Agent Orchestration Wrappers:** Relying on deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent` classes instead of **ADK 2.x graph-based `Workflow`** primitives breaks forward compatibility and obscures explicit state transitions.
3. **Blind Agent Execution Without Telemetry:** Running multi-turn tool loops without streaming structured traces into BigQuery leaves platform teams unable to audit latency, token spend, hallucination rates, or tool failures.
4. **Overlooking Managed MCP Platform Caps:** Routing long-running batch aggregations, Google Drive external tables, or ISO GQL `GRAPH_TABLE` queries through `https://bigquery.googleapis.com/mcp` fails against its `3`-minute timeout, `3,000`-row cap, and no-GQL constraint on `execute_sql_readonly`.
5. **Insecure Local Demo Apps:** Binding showcase UIs to `0.0.0.0`, colliding with active local ports (`:8086`–`:8090`), interpolating user text into SQL, or rendering LLM output via `innerHTML` and `window.alert()` creates SSRF, SQLi, XSS, and UX failures.

## Decision

Standardize Module `09` and the interactive `BigQuery AI Showcase Studio` on a governed, observable, graph-orchestrated agentic architecture:

1. **Managed Conversational Analytics and Studio AI (`09.1`):** Configure BigQuery Conversational Analytics and persistent Data Agents using the strict 3-tier context priority hierarchy: (1) Verified `@param` SQL queries, (2) Knowledge Catalog glossaries, and (3) natural-language instructions, with `Maximum bytes billed` caps and A2A endpoint export. Pair with Data Engineering Agent (`Dataform .sqlx` pipelines), Data Preparation, Data Canvas, and Table/Dataset Data Insights.
2. **Managed BigQuery MCP, Migration/Transfer MCP, Agent Skills, and Agent Analytics (`09.2`):**
   - Connect read-only agent tools to Google's Hosted **BigQuery MCP Server** (`https://bigquery.googleapis.com/mcp`, Streamable HTTP transport, OAuth scope `https://www.googleapis.com/auth/bigquery`, IAM roles `roles/mcp.toolUser` + `roles/bigquery.jobUser` + `roles/bigquery.dataViewer`).
   - Audit all **`9` core MCP tools** (`list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql_readonly`, `execute_sql`, `get_query_results`, `cancel_job`, `get_job`), restrict agents strictly to read-only tools (`execute_sql_readonly` allowlist, IAM-denying `execute_sql`), and design around hard MCP caps (`3`-minute query timeout, `3,000`-row inline result limit, no Google Drive external tables, no GQL in `execute_sql_readonly`).
   - Document companion **Migration MCP** (`reference/migration/mcp`) and **Data Transfer MCP** (`reference/datatransfer/mcp`) surfaces, **MCP Toolbox**, **Agent Skills** (`bigquery-basics`, `bigquery-ai-ml`), Gemini CLI, and **BigQuery Agent Analytics** (`BigQueryAgentAnalyticsPlugin` streaming asynchronously over the Storage Write API into `agent_events`, queried via `bigquery_agent_analytics.Client`).
3. **ADK 2.x Graph-Based `Workflow` Capstone and Anti-Cheater Grader (`09.3`):**
   - Build `09.3/solution.py` exclusively on **`google-adk==2.15.0` graph-based `Workflow`** (`from google.adk.workflow import Workflow, Edge, START, FunctionNode`, `LlmAgent`, `InMemoryRunner`, `FunctionTool`, `McpToolset`, `BigQueryToolset`, `ModelArmorPlugin`, `BigQueryAgentAnalyticsPlugin`, and `AgentEvaluator`) with **zero** deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent` classes.
   - Orchestrate the full multi-industry pipeline: GCS `ObjectRef` + `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` -> `VECTOR_SEARCH` (`top-50`) + `AI.RANK` (`top-5`) -> `TabFM 1.1` / `TimesFM 3.0` -> **Cloud DLP v2 BEFORE Regional Model Armor** -> Managed MCP read-only query (`>= 50 MiB` cap) -> `agent_events` telemetry.
   - Verify submissions with `09.3/grade.py` (`R1`–`R5`, `100` points) using `@functools.wraps` spy wrappers preserving `FunctionTool._get_declaration().name` and JSON parameter schemas, plus nonce-bearing stateful `NonceDlpSpy`, `ModelArmorSpy`, and `RecordingBqSpy` checks proving real DLP-before-Model-Armor execution.
4. **Interactive 5-Tab `BigQuery AI Showcase Studio` (`127.0.0.1:8091`):**
   - Bind strictly to loopback `127.0.0.1:8091` (`BQ_AI_STUDIO_PORT=8091`, avoiding `:8086`–`:8090`).
   - Expose `/api/health` and `/health` (avoiding reserved Cloud Run internal probe paths), `/api/config`, and 5 typed Pydantic v2 POST routes (`/api/tab1/sql-playground` through `/api/tab5/safety-agent`) returning deterministic HTTP `422` on malformed input, SSRF, path traversal, or unlisted GCS buckets.
   - Default to live read-only parameterized BigQuery (`>= 50 MiB` cap, masked project badge `LIVE BIGQUERY`) when authenticated, falling back to visibly badged `OFFLINE PREVIEW` backed strictly by `studio/preview_fixtures.py` when unauthenticated.
   - Enforce CSP (`default-src 'self'; script-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, zero native browser alerts, and safe DOM rendering (`textContent`, `createElement`, `replaceChildren()`).

## ADK 2.x Capstone Workflow and Studio Topology

```mermaid
flowchart TB
    subgraph Client["1. User and Showcase Interfaces"]
        CLI["Capstone CLI and 09.3/grade.py"]
        ST["Showcase Studio SPA on 127.0.0.1:8091 - 5 Tabs"]
        CA["BigQuery Conversational Analytics and Data Agents"]
    end

    subgraph ADK["2. ADK 2.x Graph Workflow - google-adk 2.15.0"]
        S0["START Node"]
        N1["FunctionNode - DLP v2 De-identify Prompt"]
        N2["FunctionNode - Regional Model Armor Prompt Screen"]
        N3["LlmAgent - Multimodal RAG, TabFM, TimesFM, Managed MCP Read-Only"]
        N4["FunctionNode - DLP then Model Armor Output Screen"]
        PL["BigQueryAgentAnalyticsPlugin - Async gRPC Telemetry"]
    end

    subgraph Data["3. Governed BigQuery and Safety Services"]
        MCP["Managed BigQuery MCP - https://bigquery.googleapis.com/mcp"]
        BQ["BigQuery AI SQL - AI.RANK, TabFM 1.1, TimesFM 3.0"]
        AE["bq_ai_workshop.agent_events Table"]
        DLPMA["Cloud DLP v2 and Regional Model Armor REP"]
    end

    CLI --> S0
    ST --> BQ
    ST --> DLPMA
    CA --> BQ
    S0 --> N1
    N1 --> N2
    N2 --> N3
    N3 --> N4
    N1 --> DLPMA
    N2 --> DLPMA
    N4 --> DLPMA
    N3 -->|"execute_sql_readonly only"| MCP
    MCP --> BQ
    N3 --> BQ
    N3 -.-> PL
    PL -->|"Storage Write API"| AE
    AE --> ST
```

## Managed BigQuery MCP Tool Governance Matrix

The table classifies all `9` Hosted BigQuery MCP tools and their security posture in this workshop.

| MCP Tool Name | Access Mode | Allowed in Read-Only Capstone | Governance Policy |
| :--- | :---: | :---: | :--- |
| `list_dataset_ids` | Read-only | Yes | Discover workshop datasets within caller project |
| `get_dataset_info` | Read-only | Yes | Inspect dataset location (`US`) and labels |
| `list_table_ids` | Read-only | Yes | Enumerate views and multi-industry tables |
| `get_table_info` | Read-only | Yes | Retrieve column schemas and partitioning metadata |
| `execute_sql_readonly` | Read-only | Yes | Primary query execution tool; blocks DDL/DML/Python UDFs/GQL; capped at `3` min and `3,000` rows |
| `get_query_results` | Read-only | Yes | Retrieve paged results for completed query jobs |
| `get_job` | Read-only | Yes | Inspect bytes billed and execution diagnostics |
| `cancel_job` | Job control | Conditional | Cancel runaway jobs owned by the caller |
| `execute_sql` | **Read-Write** | **No (Denied)** | Only mutating MCP tool; exclude from `tool_filter` and block with IAM deny policy in read-only agents |

## Anti-Cheater Capstone Grader Rubric (`09.3/grade.py`)

```mermaid
flowchart LR
    Sub["Candidate Module - solution.py or exercise.py"] --> R1["R1 20 pts - ADK 2.x Workflow AST and Zero Legacy Agents"]
    R1 --> R2["R2 20 pts - SQL Guardrail and >= 50 MiB Floor"]
    R2 --> R3["R3 20 pts - NonceDlpSpy before ModelArmorSpy Ordering"]
    R3 --> R4["R4 20 pts - Multimodal RAG, TabFM/TimesFM, MCP Read-Only Filter"]
    R4 --> R5["R5 20 pts - InMemoryRunner Trace, agent_events, Teardown = 0"]
    R5 --> Score["Final Line - SCORE: 100/100 exit 0 else exit 1"]
```

## Reference ADK 2.x Workflow Skeleton

```python
from google.adk.agents import LlmAgent
from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin
from google.adk.tools import FunctionTool
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.adk.workflow import Edge, FunctionNode, START, Workflow

from bq_ai_lab.config import BqAiConfig
from bq_ai_lab.safety import screen_text_dlp_then_model_armor

READONLY_MCP_TOOLS = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
    "get_job",
    "get_query_results",
]

def build_readonly_mcp_toolset(access_token: str) -> McpToolset:
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url="https://bigquery.googleapis.com/mcp",
            headers={"Authorization": f"Bearer {access_token}"},
        ),
        tool_filter=READONLY_MCP_TOOLS,
    )
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Importing Legacy `SequentialAgent`, `ParallelAgent`, or `LoopAgent`:** Fails `09.3/grade.py` `R1` and ADK 2.x architecture checks. Construct explicit graph transitions with `Workflow`, `START`, `Edge`, `FunctionNode`, and `LlmAgent`.
2. **Anti-Pattern — Omitting `@functools.wraps` on Tool Instrumentation Wrappers:** Mutates `FunctionTool._get_declaration().name` and strips typed parameter schemas, breaking LLM tool calling. Always decorate wrappers with `@functools.wraps(orig_fn)`.
3. **Anti-Pattern — Using `window.alert()` or `innerHTML` in Showcase Studio:** Breaks automated accessibility/security scans and creates XSS risk. Render all dynamic output with `textContent`/`createElement`/`replaceChildren()` and use inline `role="alert"` banners, auto-dismissing toasts, and `<dialog>` modals.
4. **Anti-Pattern — Binding Showcase Studio to `0.0.0.0` or Colliding Ports (`:8086`–`:8090`):** Exposes local credentials externally or collides with peer workshops. Bind exclusively to `127.0.0.1:8091`.

## Module 09 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `09.1_conversational_analytics_data_agents_and_studio_ai` | Conversational Analytics, Data Agents (3-tier context priority, A2A), Data Engineering Agent, Data Prep, Data Canvas, Data Insights |
| `09.2_managed_bigquery_mcp_agent_skills_and_analytics` | Managed BigQuery MCP (`9` tools, caps, IAM), Migration & Data Transfer MCP, MCP Toolbox, Agent Skills (`bigquery-basics`, `bigquery-ai-ml`), Gemini CLI, Agent Analytics (`agent_events`) |
| `09.3_capstone_multimodal_enterprise_intelligence_agent` | End-to-end ADK 2.x graph `Workflow` capstone, anti-cheater `grade.py`, and Showcase Studio (`127.0.0.1:8091`) integration |

## Official Documentation References

- [Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Create Data Agents in BigQuery](https://docs.cloud.google.com/bigquery/docs/create-data-agents)
- [Data Engineering Agent for Pipelines](https://docs.cloud.google.com/bigquery/docs/data-engineering-agent-pipelines)
- [BigQuery Data Preparation Introduction](https://docs.cloud.google.com/bigquery/docs/data-prep-introduction)
- [BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas)
- [BigQuery Data Insights](https://docs.cloud.google.com/bigquery/docs/data-insights)
- [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [BigQuery MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)
- [BigQuery Migration MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp)
- [BigQuery Data Transfer MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp)
- [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview)
- [BigQuery Agent Analytics](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics)
