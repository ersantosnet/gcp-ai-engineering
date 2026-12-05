---
marp: true
theme: default
paginate: true
---

# Deck 03 — Lakehouse, GraphRAG, Enterprise MLOps, Safety Gates & Agentic MCP

**BigQuery AI, ML, Unstructured Data & BigFrames Mastery (`Modules 07–09` + `studio/`)**

- **Verticals Covered:** Logistics & Fraud Graphs · Regulated Banking & Platform Engineering · Cross-Industry Capstone
- **Agent & Safety Stack:** Cloud DLP v2 -> Regional Model Armor · Public Managed BigQuery MCP · Google ADK `2.15.0` `Workflow` · Showcase Studio (`127.0.0.1:8091`)
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) · [Cheatsheet 06](../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md)

---

## Slide 2 — Colab Enterprise, Data Science Agent & Interactive Data Apps (`07.1`)

- **BigQuery Studio Notebooks:** Serverless Colab Enterprise runtimes with integrated IAM, scheduled orchestration (`orchestrate-notebooks`), and `%%bigquery` SQL magics.
- **Colab Data Science Agent:** Generates multi-step exploratory analysis, feature engineering, geospatial maps (`geospatial-visualize-colab`), and modeling notebooks from natural-language objectives.
- **Colab Data Apps (`colab-data-apps`):** Share interactive visual dashboards backed directly by BigQuery queries without provisioning standalone web infrastructure.
- **5-Runtime Notebook Portability:** Every notebook in this workshop runs cleanly across Consumer Colab, Colab Enterprise (`VERTEX_PRODUCT == "COLAB_ENTERPRISE"` guarded), Vertex AI Workbench, BigQuery Studio, and local `uv`.

---

## Slide 3 — BigLake, Storage API, Data Transfers & Spark Stored Procedures (`07.2`)

| Lakehouse Capability | Core Interface | Production Benefit |
| :--- | :--- | :--- |
| **BigLake External Tables** | `CREATE EXTERNAL TABLE ... WITH CONNECTION` (Parquet, Avro, ORC, JSON, CSV) | Unified fine-grained IAM, column security, and metadata caching over GCS objects |
| **BigQuery Storage Read / Write API** | gRPC Arrow / Avro parallel streams (`google-cloud-bigquery-storage`) | High-throughput zero-file ML reads and streaming ingestion (`agent_events`) |
| **BigQuery Data Transfer Service** | GCS / Blob / SaaS / Ads connectors + Managed Data Transfer MCP | Scheduled zero-code warehouse ingestion with transfer logs |
| **Apache Spark Stored Procedures** | `CREATE PROCEDURE ... OPTIONS (engine = 'SPARK')` | Invoke Serverless PySpark transforms and ML pipelines directly from BigQuery SQL |

- Audit storage tiering (`active` vs. `long_term` physical/logical bytes) via `INFORMATION_SCHEMA.TABLE_STORAGE*`.

---

## Slide 4 — Cross-Engine Selection & GraphRAG Bridge (`07.3`)

```mermaid
flowchart LR
    Need["Enterprise AI Workload"] --> BQ["BigQuery AI & BigFrames: SQL GenAI · Vector · TabFM · TimesFM"]
    Need --> Spark["Managed Apache Spark 4.x: Distributed GPU DL · Iceberg WAP · Ray"]
    Need --> Graph["BigQuery Graph & GraphRAG: Multi-Hop Fraud & Entity Traversal"]
    BQ <-->|"Zero-Copy BigLake & Storage API"| Spark
    BQ <-->|"GQL GRAPH_TABLE + VECTOR_SEARCH"| Graph
```

- **BigQuery GraphRAG (`graph-search`):** Combines `VECTOR_SEARCH` semantic entry nodes with multi-hop property-graph traversals to surface hidden fraud rings and logistics bottlenecks.
- **Deep Companion Paths:** [Apache Spark ML Workshop](../../apache-spark-ml/README.md) · [BigQuery GraphRAG Module](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md) · [Unstructured Insights Demo](../../../demos/da-unstructured-insights/README.md).

---

## Slide 5 — Point-in-Time Features & Dual-Tier Feature Serving (`08.1`)

- **Eliminate Training-Serving Time Leakage:**
  - `ML.FEATURES_AT_TIME` retrieves feature snapshots strictly as of a historical cutoff timestamp.
  - `ML.ENTITY_FEATURES_AT_TIME` performs exact per-entity point-in-time lookups across asymmetric event timestamps.
- **Reusable Preprocessing (`MODEL_TYPE = 'TRANSFORM_ONLY'`):** Package shared SQL feature transforms once and apply via `ML.TRANSFORM` across multiple models.
- **Dual-Tier Serving (`feature-serving` + `using-row-level-security-with-features`):**
  - **Batch:** Direct BigQuery ML queries respecting Row-Level Security (RLS).
  - **Online:** Sync BigQuery feature tables to Vertex AI `FeatureOnlineStore` (Optimized `< 2 ms` or Bigtable `~6 ms`) for low-latency scoring.

---

## Slide 6 — Vertex AI Model Registry, Aliases, Export & Hybrid Serving (`08.2`)

- **Unified Model Governance:**
  ```sql
  CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_fraud_clf`
  OPTIONS (
    model_type = 'BOOSTED_TREE_CLASSIFIER',
    model_registry = 'VERTEX_AI',
    vertex_ai_model_id = 'bq_ai_fraud_clf',
    vertex_ai_model_version_aliases = ['challenger', 'v2026_q4']
  ) AS ...;
  ```
- **Model Metadata & Lifecycle:** Manage models via `ALTER MODEL`, `DROP MODEL`, `INFORMATION_SCHEMA` metadata, or BigQuery REST `v2/models/{get,list,patch,delete}`.
- **Export & Hybrid Serving:** `EXPORT MODEL` writes SavedModel / XGBoost Booster + `/transform` preprocessing graphs to GCS for Cloud Run, GKE, or Vertex AI Endpoints (`ScaleToZeroSpec` / `DeploymentResourcePool` co-hosting).

---

## Slide 7 — In-Warehouse Skew, Drift, TFDV & AI Index Monitoring (`08.3`)

| Monitoring Function / View | What It Detects | Operational Action |
| :--- | :--- | :--- |
| **`ML.VALIDATE_DATA_SKEW`** | Training-vs.-serving feature distribution divergence (Jensen-Shannon / L-infinity) | Alert MLOps team & gate challenger promotion |
| **`ML.VALIDATE_DATA_DRIFT`** | Serving-vs.-serving temporal shift across recent windows | Trigger Continuous Training (`CT`) pipeline |
| **`ML.TFDV_DESCRIBE` / `ML.TFDV_VALIDATE`** | Schema violations, missing values, out-of-range anomalies | Fail ingestion DAG before polluting training tables |
| **`INFORMATION_SCHEMA.VECTOR_INDEXES` & `AI_INDEXES`** | `coverage_percentage < 95%`, stale `last_refresh_time`, audit-log index changes | Rebuild/monitor index health & track token spend |

- **Go deeper:** [Probability & information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb)

---

## Slide 8 — Mandatory Safety Gate: Cloud DLP v2 BEFORE Regional Model Armor (`08.4`)

```mermaid
flowchart LR
    Req["Banking Narrative or Tool Payload"] --> DLP["1. Cloud DLP v2 · bq-ai-workshop-dlp-deid"]
    DLP --> MA["2. Regional Model Armor · modelarmor.us-central1.rep.googleapis.com"]
    MA -->|"MATCH_NOT_FOUND"| Exec["Safe Gemini / SQL / MCP Execution"]
    MA -->|"MATCH_FOUND"| Deny["Fail-Closed Block + Audit Trace"]
```

- **Strict Ordering Invariant:** Cloud DLP v2 **always** de-identifies PII/SSN/email/phone tokens **before** Regional Model Armor screens for prompt injection, jailbreaks, or malicious URLs (`dlp_call_seq < ma_call_seq`).
- **Regional Endpoint & Hygiene:** Target `modelarmor.{region}.rep.googleapis.com` with AIP-122 template `bq-ai-workshop-ma-guard`; handle `NotFound` and `InvalidArgument` gracefully; **never** mutate project-wide Model Armor floor settings.
- **Continuous Training (`CT`):** Compare Scheduled Queries vs. Dataform SQLX DAGs vs. Spark Procedures vs. Vertex AI KFP v2 Pipelines.

---

## Slide 9 — Conversational Analytics, Data Agents & Studio AI Tools (`09.1`)

- **Conversational Analytics & Persistent Data Agents (`create-data-agents`):**
  - Context priority: (1) **Verified Parameterized SQL Queries** -> (2) **Dataplex Knowledge Catalog Glossaries** -> (3) **Agent Instructions**.
  - Enforces configurable `Maximum bytes billed` and exports A2A endpoint JSON for Gemini Enterprise.
- **Studio AI Engineering Suite:**
  - **Data Engineering Agent (`data-engineering-agent-pipelines`):** Authors and reviews Dataform `.sqlx` pipelines using workspace guidelines.
  - **Data Preparation (`data-prep`):** Synchronized Data, Graph, and Schema views compiling into scheduled Dataform tasks.
  - **Data Canvas & Data Insights (`data-canvas`, `data-insights`):** Natural-language DAG exploration, automated table summaries, and relationship graphs.

---

## Slide 10 — Public Managed BigQuery MCP, Agent Skills & Agent Analytics (`09.2`)

- **Three Public Google-Hosted Managed MCP Servers:**
  1. **BigQuery Core MCP (`https://bigquery.googleapis.com/mcp`):** 9 tools — restrict agents to read-only `tool_filter` (`list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql_readonly`), blocking mutating `execute_sql`. (`3`-min timeout, `3,000`-row cap.)
  2. **BigQuery Migration MCP:** 12 tools (`translate_query`, `explain_translation`, `generate_ddl_suggestion`, `trace_lineage`, batch translation).
  3. **BigQuery Data Transfer MCP:** 13 tools (`list_data_sources`, `create_transfer_config`, `start_manual_transfer_runs`, `list_transfer_logs`).
- **Open Agent Skills (`agentskills.io`):** `npx skills add google/skills --skill bigquery-basics` and `--skill bigquery-ai-ml`.
- **Agent Telemetry (`BigQueryAgentAnalyticsPlugin`):** Streams multi-turn agent traces asynchronously via Storage Write API into `agent_events` for SQL root-cause analysis and `AgentEvaluator` regression testing.

---

## Slide 11 — Capstone: ADK 2.x Graph `Workflow` & Anti-Cheater Grader (`09.3`)

```mermaid
flowchart LR
    S["START"] --> Gate["DLP v2 -> Regional Model Armor Node"]
    Gate --> RAG["ObjectRef -> AI.PARSE_DOCUMENT -> AI.CHUNK_DOCUMENT -> VECTOR_SEARCH -> AI.RANK"]
    RAG --> ML["TabFM 1.1 / TimesFM 3.0 & Managed MCP Read-Only Node"]
    ML --> Out["Grounded Synthesis + agent_events Telemetry"]
```

- **ADK `2.15.0` Contract:** Uses graph-based **`Workflow`** (`Edge`, `START`, `FunctionNode`, `LlmAgent`, `InMemoryRunner`) — zero deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent`.
- **100-Point Anti-Cheater Grader (`09.3/grade.py`):**
  - `R1` (`20`): ADK 2.x `Workflow` AST & zero hardcoded fake outputs.
  - `R2` (`20`): SQL guardrails & `>= 50 MiB` billing cap.
  - `R3` (`20`): Stateful nonce proof that **DLP runs strictly BEFORE Model Armor**.
  - `R4` (`20`): Two-stage RAG (`raw-docai` -> `top-50` -> `AI.RANK` `top-5`) + `TabFM`/`TimesFM` + read-only MCP `tool_filter`.
  - `R5` (`20`): Real `Workflow` execution, `agent_events` telemetry, and teardown (`remaining_active: 0`).

---

## Slide 12 — Interactive 5-Tab `BigQuery AI Showcase Studio` & Zero-Orphan Teardown

- **Loopback Showcase Web App (`127.0.0.1:8091`, `studio/`):**
  - Defaults to **`LIVE BIGQUERY`** parameterized read-only execution (`>= 50 MiB` cap, masked project badge), falling back to visibly badged **`OFFLINE PREVIEW`** when unauthenticated.
  - **5 Tabs:** (1) SQL & Pipe Playground · (2) Document Explorer (GCS bucket allowlist, HTTP `422` SSRF protection) · (3) Hybrid Search + `AI.RANK` · (4) `TabFM` / `TimesFM 3.0` / Causal · (5) DLP -> Model Armor & ADK Workflow Graph.
  - Health endpoint: `GET /api/health` (`200 OK`), strict CSP headers, zero native browser alerts, zero unsafe `innerHTML`.
- **Mandatory Post-Class Teardown:**
  ```bash
  workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --all
  terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra destroy -auto-approve
  ```
  Confirm final line prints **`remaining_active: 0`**.
