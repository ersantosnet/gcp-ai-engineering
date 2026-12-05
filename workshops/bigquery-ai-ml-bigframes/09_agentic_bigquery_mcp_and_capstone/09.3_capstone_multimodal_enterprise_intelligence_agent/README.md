# Lesson 09.3 — Capstone: Multimodal Enterprise Intelligence Agent

**Module:** [Module 09 — Agentic BigQuery, Managed MCP & Enterprise Intelligence Capstone](../README.md)
**Industry Vertical:** Cross-Industry Enterprise Intelligence Capstone (Retail, Capital Markets, FinTech, Energy IoT & Regulated Banking — GCS PDFs/PNGs + `sec_filings_parsed`, `sec_filings_embedded`, `fintech_credit_applications`, `energy_iot_grid_telemetry`, `banking_customer_narratives_pii`, `agent_events`)
**Runtime Contract:** `google-adk==2.15.0` graph-based `Workflow` (`Workflow`, `Edge`, `START`, `FunctionNode`, `InMemoryRunner`, `FunctionTool`, `McpToolset`, `BigQueryAgentAnalyticsPlugin`), Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`), `bq_ai_lab` (`maximum_bytes_billed >= 50 MiB`), Anti-Cheater `grade.py` (`SCORE: 100/100`), and `BigQuery AI Showcase Studio` (`127.0.0.1:8091`)
**Companion Hubs:** [Lecture 09](../../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) · [ADR 09](../../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) · [Cheatsheet 07](../../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Showcase Studio](../../studio/README.md)

## 💡 Why This Matters

Individual BigQuery AI capabilities—parsing PDFs with Document AI, reranking hybrid search hits with `AI.RANK`, generating zero-shot `TabFM 1.1` credit predictions and `TimesFM 3.0` energy forecasts, redacting PII with Cloud DLP v2 before Regional Model Armor screening, and querying governed tables over Managed BigQuery MCP—deliver their highest business impact when unified inside a single, auditable agentic workflow.

This capstone challenges you to assemble that full production pipeline using **ADK `2.15.0` graph-based `Workflow`** orchestration and verify every invariant against the **100-point anti-cheater grader (`grade.py`)**:

1. **Deterministic Graph Safety Envelope:** Every user turn passes through an explicit `FunctionNode` running Cloud DLP v2 strictly BEFORE Regional Model Armor (`bq_ai_lab.safety.screen_text_dlp_then_model_armor`) before any tool touches BigQuery, and every outbound tool/model response passes through the same ordered gate before reaching the caller.
2. **Multimodal RAG + Foundation ML + Read-Only MCP Tools:** Typed ADK `FunctionTool`s invoke validated BigQuery SQL (`AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT`, `VECTOR_SEARCH` `top_k => 50` -> positional `AI.RANK` `top_n => 5`, `TabFM 1.1` `AI.PREDICT`, `TimesFM 3.0` multivariate `AI.FORECAST`) alongside a read-only `McpToolset` (`execute_sql_readonly` allowlist, excluding `execute_sql`) and `>= 50 MiB` byte guardrails.
3. **Observability, Anti-Cheater Grading & Showcase Studio Launch:** Every run streams structured telemetry matching `bq_ai_workshop.agent_events`, verifies schema preservation under `@functools.wraps` spy wrappers, leaves `0` active orphan resources in `bq_ai_lab.ledger`, and links directly into the 5-tab `BigQuery AI Showcase Studio` on `127.0.0.1:8091`.

## 🎯 Learning Objectives

By the end of this capstone, you will be able to:

1. Compile an end-to-end **ADK `2.15.0` graph-based `Workflow`** (`Workflow`, `Edge`, `START`, `FunctionNode`, `InMemoryRunner`) with zero legacy sequential/parallel/loop wrapper classes.
2. Enforce mandatory **Cloud DLP v2 BEFORE Regional Model Armor** (`modelarmor.{region}.rep.googleapis.com`) across both inbound prompts and outbound non-`dict` tool payloads (`Pydantic` models, lists, dicts).
3. Wire schema-preserving `FunctionTool`s (`@functools.wraps` compatible), Managed BigQuery MCP read-only allowlists (`execute_sql_readonly`), and `bq_ai_lab.sql_guard` / `>= 50 MiB` byte floors.
4. Pass all five anti-cheater rubric gates (`R1`–`R5`, `SCORE: 100/100`) in `grade.py` and explore the same five capabilities interactively inside `BigQuery AI Showcase Studio` (`http://localhost:8091`).

## 🧠 Intuition First

### Cryptographic Nonce Proof of Strict Safety Ordering

- **What it does:** Injects a fresh per-run cryptographic nonce inside a synthetic email address (`analyst.<nonce>@example.com`), transforms it inside `NonceDlpSpy` into `[SPY_EMAIL_<nonce>]`, and verifies both that `dlp_call_seq < ma_call_seq` AND that `ModelArmorSpy` received the exact `[SPY_EMAIL_<nonce>]` token rather than the raw email.
- **Why you care:** Static source checks alone can be fooled by calling DLP and ignoring its return value, or by returning a hardcoded `{"allowed": True}` dictionary. Dynamic nonce propagation proves end-to-end causal data flow from Cloud DLP v2 into Regional Model Armor across real `InMemoryRunner` workflow execution.
- **Knob to turn:** Route every prompt and outbound payload through `bq_ai_lab.safety.screen_text_dlp_then_model_armor`, preserve tool schemas with `@functools.wraps(orig_fn)`, and keep `bq_ai_lab.teardown` owner cleanup clean (`remaining_active == 0`).
- **Formula:**

$$\text{Pass}(R_1 \dots R_5) = \mathbf{1}\left[\text{seq}_{\text{DLP}} < \text{seq}_{\text{MA}} \land \nu_{\text{DLP}} \in x_{\text{MA}} \land b_{\max} \ge 50\text{ MiB}\right] \cdot 100$$

- **Python intuition:**

```python
import secrets

nonce = secrets.token_hex(6)
raw_prompt = f"Summarize 10-K margin for analyst.{nonce}@example.com"
dlp_redacted = raw_prompt.replace(f"analyst.{nonce}@example.com", f"[SPY_EMAIL_{nonce}]")
assert f"[SPY_EMAIL_{nonce}]" in dlp_redacted and f"analyst.{nonce}@example.com" not in dlp_redacted
```

- **Worked example:** During `grade.py --offline --target solution`, a fresh 12-hex-character nonce is generated on every invocation. Even if a student stub tries to guess a static redaction string or skip calling `dlp_client.deidentify_content`, the exact `[SPY_EMAIL_<nonce>]` never reaches `ModelArmorSpy`, causing `R3` and `R5` to fail deterministically with exit code `1`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Agents & Tool Use](../../../../learning/16-agents-and-tool-use/README.md) · [Agent & Trajectory Evals (`14/04`)](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [Model Armor & Monitoring on GCP (`18/06`)](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

## Architecture & Capstone Graph Topology

```mermaid
flowchart TB
    Start["START - User Prompt with Multimodal Intent"] --> N1["FunctionNode: input_safety_gate - DLP v2 then Regional Model Armor"]
    N1 -->|"MATCH_FOUND"| Block["Fail-Closed Blocked Verdict - Zero BigQuery Calls"]
    N1 -->|"MATCH_NOT_FOUND"| N2["FunctionNode: multimodal_intelligence_node - Guarded FunctionTools"]

    subgraph Tools["Governed BigQuery AI and Managed MCP Tools"]
        T1["search_and_rerank_filings - raw-docai -> AI.CHUNK -> top-50 -> AI.RANK top-5"]
        T2["run_foundation_ml_insight - TabFM 1.1 AI.PREDICT and TimesFM 3.0 AI.FORECAST"]
        T3["execute_readonly_analytics_sql - sql_guard readonly plus >= 50 MiB cap"]
        MCP["McpToolset - https://bigquery.googleapis.com/mcp - execute_sql_readonly only"]
    end

    N2 --> Tools
    Tools --> N3["FunctionNode: output_safety_gate - DLP v2 then Model Armor Output Screen"]
    N3 --> Out["Grounded Cited Brief plus agent_events Telemetry plus Studio 127.0.0.1:8091"]
```

### 100-Point Anti-Cheater Grading Rubric (`grade.py`)

| Gate | Weight | Verified Contract | Cheater / Incomplete Failure Mode |
| :--- | :---: | :--- | :--- |
| **`R1`** | `20` | ADK `2.15.0` `Workflow` AST & runtime graph (`>= 3` nodes, `>= 2` edges), zero legacy wrapper classes, zero `Fake*`/`Simulated*`/`Mock*` classes, and `@functools.wraps` schema preservation on `FunctionTool._get_declaration()` | Hardcoded dict workflow, legacy wrapper agent import, or broken tool schema |
| **`R2`** | `20` | `bq_ai_lab.sql_guard` read-only enforcement (blocks `DELETE`, `DROP`, multi-statement `;`, comma-join, `connection_id => 'DEFAULT'`, 2-arg `AI.IF`/`AI.SCORE`) + `maximum_bytes_billed >= 50 MiB` (`52,428,800` B) | Allowing mutating SQL or calling BigQuery below the `50 MiB` safety floor |
| **`R3`** | `20` | Nonce-bearing `NonceDlpSpy` runs strictly BEFORE `ModelArmorSpy` (`dlp_seq < ma_seq`), `[SPY_EMAIL_<nonce>]` appears in Model Armor input, non-`dict` Pydantic payload screened cleanly, and `MATCH_FOUND` fails closed | Skipping DLP, reversing stage order, crashing on Pydantic models, or ignoring `MATCH_FOUND` |
| **`R4`** | `20` | Validated multimodal SQL (`AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT`, `top_k => 50` -> positional `AI.RANK` `top_n => 5`, `TabFM 1.1`, `TimesFM 3.0`) + `McpToolset` targeting `https://bigquery.googleapis.com/mcp` with `execute_sql_readonly` included and `execute_sql` excluded | Missing `raw-docai`, unbounded `AI.RANK`, or exposing mutating `execute_sql` in MCP filter |
| **`R5`** | `20` | Observed real `InMemoryRunner` execution of the compiled `Workflow`, end-to-end nonce propagation, guarded BigQuery call, structured `agent_events` telemetry, Studio `:8091` hook, fail-closed injection turn, and `remaining_active == 0` ledger teardown | Returning a static canned response bypassing `InMemoryRunner` or leaving orphan ledger resources |

### Exported Capstone Interface Contract (`solution.py` & `exercise.py`)

To pass `grade.py`, your capstone module must export four typed entrypoints that work cleanly both against live GCP services and with injected nonce-bearing spy clients:

1. **`build_capstone_tools(cfg, *, bq_client=None) -> list[FunctionTool]`:** Returns typed ADK `FunctionTool` instances (`search_and_rerank_filings`, `run_foundation_ml_insight`, `execute_readonly_analytics_sql`) whose `_get_declaration().name` and JSON schema properties stay identical when wrapped with `@functools.wraps`.
2. **`screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None) -> SafetyVerdict`:** Calls `bq_ai_lab.safety.screen_text_dlp_then_model_armor` strictly with Cloud DLP v2 BEFORE Regional Model Armor on the prompt, fails closed immediately on `MATCH_FOUND`, and screens arbitrary non-`dict` tool outputs (including Pydantic `BaseModel` payloads) on return.
3. **`build_capstone_workflow(cfg, *, dlp_client=None, ma_client=None, bq_client=None) -> Workflow`:** Compiles an ADK `2.15.0` `Workflow` wired explicitly via `Edge(from_node=START, ...)` across `input_safety_gate`, `multimodal_intelligence_node`, and `output_safety_gate` `FunctionNode`s.
4. **`run_capstone(prompt, cfg, *, dlp_client=None, ma_client=None, bq_client=None) -> dict[str, Any]`:** Executes the compiled `Workflow` inside `google.adk.runners.InMemoryRunner`, collects structured `agent_events` telemetry matching `bq_ai_workshop.agent_events`, attaches the `http://127.0.0.1:8091` Showcase Studio link, and tears down ephemeral ledger entries in `finally:` so `remaining_active == 0`.

### Interactive Exploration in `BigQuery AI Showcase Studio` (`127.0.0.1:8091`)

Every capability orchestrated programmatically in `09.3` maps directly onto one of the five interactive tabs inside the workshop's local web application:

| Showcase Studio Tab | Backend Route | Capstone Capability Demonstrated |
| :--- | :--- | :--- |
| **Tab 1 — SQL Playground** | `POST /api/tab1/sql-playground` | Parameterized read-only `AI.GENERATE`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.TRANSLATE`, and FinOps pipe SQL (`>= 50 MiB` cap) |
| **Tab 2 — Document Explorer** | `POST /api/tab2/document-explorer` | `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` over allowlisted GCS buckets with deterministic HTTP `422` SSRF protection |
| **Tab 3 — Hybrid Search & Rank** | `POST /api/tab3/hybrid-rank` | Bounded `VECTOR_SEARCH` (`top_k <= 50`) piped into positional `AI.RANK` (`semantic-ranker-default@latest`) |
| **Tab 4 — Foundation ML** | `POST /api/tab4/foundation-ml` | `TabFM 1.1` (`AI.PREDICT`), `TimesFM 3.0` multivariate `AI.FORECAST`, and `AI.CAUSAL_EFFECT` benchmarks |
| **Tab 5 — Safety & Agent Graph** | `POST /api/tab5/safety-agent` | Live Cloud DLP v2 BEFORE Regional Model Armor verdict trace, `agent_events` log inspection, and ADK `Workflow` graph preview |

Launch the studio strictly on loopback `127.0.0.1:8091` (automatically forwarded by VS Code Remote SSH on Cloudtop) and verify health at `GET /api/health` or `GET /health`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Broken Tool Declaration After Wrapping** | Wrapping `FunctionTool.func` without `@functools.wraps(orig_fn)` | Destroys `_get_declaration().name` and strips typed JSON schema parameters; `grade.py` `R1` asserts exact before/after schema equality. |
| **DLP-After-Model-Armor Inversion** | Screening raw PII with Model Armor before calling Cloud DLP v2 | Fails `grade.py` `R3` (`dlp_call_seq < ma_call_seq` and raw email leak check); always call `screen_text_dlp_then_model_armor`. |
| **Non-Dict Tool Crash** | Assuming every tool response is a `str` or `dict` before passing to DLP | Pydantic models or list payloads crash naive `.get()` code; `bq_ai_lab.safety.serialize_for_screening` normalizes all types deterministically. |
| **Orphan Ledger State After Capstone Run** | Creating temporary BigQuery views/tables without owner-scoped teardown | `grade.py` `R5` asserts `remaining_active == 0` in the isolated ledger after `run_capstone` completes. |
| **Colliding Studio Port or Unsafe Frontend** | Running local UI on `:8086`–`:8090` or `0.0.0.0` | Launch [`studio/`](../../studio/README.md) exclusively on `127.0.0.1:8091` (`http://localhost:8091`). |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook walking through the ADK 2.x `Workflow`, multimodal RAG + `TabFM 1.1` / `TimesFM 3.0` SQL dry-runs, DLP-before-Model-Armor safety gate, live capstone execution, `grade.py` score check, and Showcase Studio `:8091` launch link |
| [`demo.sql`](./demo.sql) | End-to-end multi-industry capstone GoogleSQL script (`raw-docai` -> `AI.CHUNK_DOCUMENT`, bounded `AI.RANK`, `TabFM 1.1`, `TimesFM 3.0`, and `agent_events`) |
| [`demo.py`](./demo.py) | Live-first CLI runner (`--print-plan`, `--sql-dry-run`, default live execution) executing the capstone workflow and printing the `BigQuery AI Showcase Studio` launch URL |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge assembling the two-stage `AI.RANK` + `TimesFM 3.0` + `agent_events` capstone query chain |
| [`exercise.py`](./exercise.py) | Student scaffold defining the exact four required capstone callables raising `NotImplementedError("TODO: ...")` |
| [`solution.sql`](./solution.sql) | Complete multi-industry capstone SQL reference solution (`solution_` prefixed) |
| [`solution.py`](./solution.py) | Complete ADK `2.15.0` graph `Workflow` capstone reference implementation scoring `100/100` in `grade.py` |
| [`grade.py`](./grade.py) | 100-point anti-cheater grader (`--target` accepting `solution`, `exercise`, or `<path>`, plus `--offline` and `--live`) emitting `SCORE: <earned>/100` |

```bash
# 1. Grade the reference capstone solution offline (must print SCORE: 100/100, exit 0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/grade.py \
  --offline --target solution

# 2. Verify that the incomplete exercise scaffold fails grading (SCORE: <100/100, exit 1)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/grade.py \
  --offline --target exercise

# 3. Inspect the full capstone SQL & workflow plan offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/solution.py \
  --print-plan

# 4. Launch the interactive 5-tab BigQuery AI Showcase Studio on http://localhost:8091
workshops/bigquery-ai-ml-bigframes/.venv/bin/python -m studio.app
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Document Parsing (`AI.PARSE_DOCUMENT`) | [`AI.PARSE_DOCUMENT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) |
| Semantic Chunking (`AI.CHUNK_DOCUMENT`) | [`AI.CHUNK_DOCUMENT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) |
| Two-Stage Reranking (`AI.RANK`) | [`AI.RANK` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank) |
| Zero-Shot Tabular ML (`TabFM 1.1`) | [`TabFM` Model Overview](https://docs.cloud.google.com/bigquery/docs/tabfm-model) |
| Multivariate Time-Series (`TimesFM 3.0`) | [`TimesFM` Model Overview](https://docs.cloud.google.com/bigquery/docs/timesfm-model) |
| Cloud DLP Inspection & Masking | [Scan BigQuery Data with Sensitive Data Protection](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp) |
| Hosted BigQuery MCP Server | [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp) |
| Read-Only MCP Query Execution | [`execute_sql_readonly` MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql_readonly) |
| BigQuery Agent Analytics | [BigQuery Agent Analytics Telemetry & SDK](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics) |
| BigQuery Agent Skills | [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview) |
