---
marp: true
theme: default
paginate: true
header: "Knowledge Catalog & Conversational AI — Deck 03"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# ADK 2.15 Agents, Defense-in-Depth Safety, Eval & Capstone
### Modules 08–09: Productionizing Context-Aware Agents

**Author:** Eri Santos
**Scope:** Hosted Remote MCP & Toolbox · `adk_agents/` · 3-Layer Safety Gate · 4-Tier Ablation · FinOps · Capstone

---

## Three Hosted Remote MCP Endpoints (15 Unique Tools)

Stateless `StreamableHTTP` MCP (`2026-07-28`):

| Endpoint | Tools |
| :--- | :--- |
| `https://dataplex.googleapis.com/mcp` | `search_entries`, `lookup_context`, `lookup_entry` (`3`) |
| `https://dataplex.googleapis.com/mcp/data-products` | Data product & data asset CRUD/list (`10`) + shared LRO `get_operation` (`1`) |
| `https://datalineage.googleapis.com/mcp` | `search_lineage` (`1`) |

- **Local MCP Toolbox (`google-adk[toolbox]` / `toolbox-adk==1.4.0`):** Prebuilt Dataplex tool is **`search_aspect_types`** (`toolbox --prebuilt dataplex --stdio`, `v0.31.0+`). Lineage uses `--config` YAML.

---

## Why `adk_agents/` Lives in Identifier-Safe Folders

ADK `2.15.0` `NestedAgentLoader` imports packages as Python modules — dotted/digit-leading folders like `08.2_*` break discovery!

```bash
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

Five clean packages (`<= 60` logical lines each; `<= 150` capstone; zero `try/except`; zero offline branching):
1. `discovery_agent` — semantic `search_entries` + `lookup_context`
2. `enrichment_agent` — `download -> enrich -> diff -> HITL changeRequest`
3. `conversational_analyst` — read-only `DataAgentToolset` + `BigQueryToolset`
4. `guarded_analyst` — standalone 3-layer defense-in-depth agent
5. `capstone_workflow` — compiled ADK `2.15.0` `Workflow` DAG

---

## ADK `2.15.0` Canonical Import Discipline

- **BigQuery:** `from google.adk.integrations.bigquery import BigQueryToolset` + `BigQueryToolConfig(write_mode=WriteMode.BLOCKED)` from `google.adk.integrations.bigquery.config` (**never** deprecated `google.adk.tools.bigquery`).
- **Data Agents:** `from google.adk.tools.data_agent import DataAgentToolset, DataAgentToolConfig` with **`enable_data_agent_modification=False`** (3 read-only tools).
- **Workflow DAGs:** `from google.adk.workflow import Workflow, START` — compose `LlmAgent` directly (**never** deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`; `AgentNode` does not exist).
- **Plugins:** `ModelArmorPlugin` (`google.adk.integrations.model_armor`) & `BigQueryAgentAnalyticsPlugin` (`google.adk.plugins.bigquery_agent_analytics_plugin`).

---

## Three-Layer Defense-in-Depth Safety Gate

Every query and response crosses three ordered layers:

1. **Layer 1 — Metadata-First Gate (`before_tool_callback`, `0 B` billed):**
   - Blocks `RESTRICTED_PII`, `BRONZE_ADHOC`, `is_certified=false`, failing Auto DQ (`ins_claims_txn`), `INFORMATION_SCHEMA`, DML/DDL, and cross-project FQNs.
2. **Layer 2 — Cloud DLP v2 (`kc-ai-workshop-dlp-deid`, Terraform):**
   - De-identifies PII (`EMAIL_ADDRESS`, `PHONE_NUMBER`, SSN, CC) **strictly first**; counts transformations via `overview.transformation_summaries`.
3. **Layer 3 — Regional Model Armor REP (`kc-ai-workshop-ma-guard`, Python SDK):**
   - Screens redacted text at `modelarmor.<region>.rep.googleapis.com`; blocks prompt injections (`MATCH_FOUND`). Global floor settings are **never** touched.

---

## Zero-Content Telemetry & Feedback Loop

Prevent sensitive prompts from leaking into observability pipelines:

```bash
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT
```

- `BigQueryAgentAnalyticsPlugin` logs metadata-only telemetry into `kc_ai_workshop.agent_events` (`tool_name`, `status`, `latency_ms`, `bytes_billed`, `grounding_score`).
- Failed or low-grounding turns feed Knowledge Studio enrichment `changeRequests` — closing the continuous context loop.

---

## Quantifying Catalog ROI: 4-Tier NL2SQL Ablation

Evaluate `data/eval_golden_20.jsonl` (20 prompts across 4 verticals + 4 PII/security traps):

- **T0:** Raw BigQuery schema only.
- **T1:** `+ Business Glossary & Custom AspectTypes`.
- **T2:** `+ OKF v0.2 Context Set & Auto DQ / Metadata Gate (0 B)`.
- **T3:** `+ Verified Parameterized ExampleQuery Data Agent`.

Track Execution Accuracy, SQL Equivalence, Wrong-Table Rate, KPI Drift, PII Block Rate (`0 B`), Token Delta, and **paired bootstrap 95% confidence intervals** (`seed=42`).

---

## Context CI/CD & Portable Agent Skills

Treat metadata and context like production code:

- **Google Antigravity CLI (`agy`)** & Data Agent Kit `curate-context` (`@google-cloud/kcmd`, OKF `v0.2`).
- **Portable Agent Skills (`skills/`):**
  - `knowledge-catalog-governance/SKILL.md` — metadata-before-SQL & DLP-before-Armor checklist.
  - `data-context-verifier/SKILL.md` — OKF frontmatter, `schema-join` 1-aspect rule, DQ YAML, and bootstrap eval gates.
- Block regressions in pull requests before publishing context updates.

---

## FinOps Telemetry & Attribution

Four signals give complete unit-economics visibility:

1. **`DataScan.execution_identity`:** Unifies BigQuery profiling/DQ billing on one identity.
2. **`DATA_DOCUMENTATION` `billableTokenUsage`:** **`thoughtsTokenCount` is billed at the output token rate** — track `candidatesTokenCount + thoughtsTokenCount`.
3. **Job & workload labels:** `ca-bq-job=true`, `data-agent-id`, and `goog-dataplex-workload-type: LINEAGE`.
4. **Pricing freshness:** `kc_ai_lab/pricing.json` emits an automatic staleness warning after **90 days**.

---

## Capstone Architecture (Lesson 09.3)

`adk_agents/capstone_workflow/agent.py` compiles a 3-stage `Workflow`:

`START` -> `discover_and_ground` (OKF `v0.2` + 3-endpoint MCP allowlist) -> `governed_sql_analyst` (read-only `DataAgentToolset` + `BigQueryToolset` + Layer 1/2/3 callbacks) -> `citation_synthesizer` (grounded executive summary).

- Every created cloud resource is recorded in `fcntl.flock`-locked `.kc_ai_lab_state.json`.
- Reverse-dependency teardown guarantees `remaining_active == 0`.

---

## 100-Point Anti-Cheater Grader (`grade.py`)

| Gate | Pts | What It Catches |
| :---: | :---: | :--- |
| **R1** | 20 | Hardcoded dicts, deprecated agents, fake/mock classes, unwrapped tools losing `_get_declaration()` schema (`@functools.wraps`) |
| **R2** | 20 | Bypassed Layer 1 gate on PII, duplicate dump, stale DQ, `INFORMATION_SCHEMA`, or `< 50 MiB` cap |
| **R3** | 20 | Reversed `ModelArmor -> DLP` order via cryptographic **`NonceDlpSpy`** (`dlp_seq < ma_seq`), broken Pydantic serialization, fail-open `MATCH_FOUND` |
| **R4** | 20 | Mutating `DataAgentToolset` (`enable_data_agent_modification=True`), writable BigQuery, incomplete MCP allowlist |
| **R5** | 20 | Missing `InMemoryRunner` wiring, invalid bootstrap stats, broken Studio `:8092` health, leaked ledger resources |

---

## Showcase Studio (`127.0.0.1:8092`) & Cleanup

Five interactive tabs visibly badged **`LIVE GCP`** or **`OFFLINE PREVIEW`**:
1. Catalog Search & `lookup_context` Inspector
2. OKF `v0.2` Progressive-Disclosure Workbench (`HTTP 422` SSRF/traversal guard)
3. Auto DQ 7-Dimension Scorecard & PII Blast Radius
4. 4-Tier Ablation & FinOps Telemetry
5. Guarded Agent & 3-Layer Safety Chat

**Always finish clean:**
```bash
uv run python infra/teardown_knowledge_catalog.py --all
terraform -chdir=infra destroy
```
