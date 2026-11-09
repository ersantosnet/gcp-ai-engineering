---
description: Mandatory 3-Tier Grounding Hierarchy (NotebookLM first -> Official Docs/Web Search -> Pre-Training Memory), source attribution requirements, and NotebookLM skill integration.
trigger: always_on
---

# 02 — Grounding Hierarchy & NotebookLM Protocol

All technical design, curriculum authoring, code generation, and documentation in `gcp-ai-engineering` must follow the **3-Tier Grounding Hierarchy** to prevent hallucinated APIs or stale syntax.

## 1. The 3-Tier Grounding Hierarchy

Whenever researching APIs, designing plans, or generating code, consult sources in this strict order of precedence:

1. **Tier 1 (Primary Authority) — User's NotebookLM Knowledge Base (+ Installed Library Source Precedence):**
   - Always use the **`notebooklm` skill** ([`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md)) to list and query relevant NotebookLM notebooks (`notebooklm list`, `notebooklm ask -n <notebook_id> "..."`).
   - **Installed Library Source & Live Dry-Run Precedence Rule:** For exact API symbol existence, import paths, method signatures, and `@deprecated` status, the installed package source in the active `.venv` (`google-adk 2.12.*`, `scikit-learn 1.9.*`, `pyspark 4.2.*`) and live BigQuery `--dry_run` probes take precedence over NotebookLM answers whenever a notebook contains older snapshots.
   - Whenever the user provides a documentation URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) to extract URLs for building a new NotebookLM, use the **`wget-url-extractor` workspace skill** ([`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md)) to spider and generate a structured `.json` URL manifest.
2. **Tier 2 (Secondary Fallback) — Official Documentation & Web Search:**
   - When a topic is not covered by an existing NotebookLM notebook (or to verify exact URL paths and latest library releases), use `search_web` and `read_url_content` against official documentation (e.g., `docs.cloud.google.com`, `scikit-learn.org`, `adk.dev`).
3. **Tier 3 (Tertiary Fallback) — Pre-Training Memory:**
   - Use internal model pre-training knowledge only for general software engineering patterns, glue logic, or after verifying against Tier 1 and Tier 2.

## 2. Mandatory Source Attribution & Fallback Disclosure

- **Every Plan Must Disclose Grounding Tiers:**
  - Include a `## Source Attribution & Grounding Status` callout at the top of every plan explicitly stating which sections are grounded in **Tier 1 (NotebookLM)**, **Tier 2 (Official Docs / Web Search)**, and **Tier 3 (Pre-Training Memory)**.
- **Prominent Warning When NotebookLM Is Unavailable:**
  - If `notebooklm` CLI calls fail due to an expired token, first attempt to refresh from Chrome `Profile 1` (including sibling Google domains):
    ```bash
    notebooklm login --browser-cookies 'chrome::Profile 1' --include-domains=all --account erisantos@google.com
    ```
  - If authentication still fails, you **MUST** display a prominent warning banner at the top of your response and plan:
    ```markdown
    > [!WARNING]
    > **NotebookLM Grounding Unavailable:** Could not authenticate with NotebookLM (`notebooklm auth` / Chrome session expired). Falling back to Tier 2 (Official Documentation / Web Search) and Tier 3 (Pre-Training Memory). Run `notebooklm login --browser-cookies 'chrome::Profile 1' --include-domains=all --account erisantos@google.com` to restore Tier 1 grounding.
    ```

## 3. Active Scikit-Learn 1.9 NotebookLM Registry

For all Machine Learning tasks in [`workshops/machine-learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/machine-learning/) and [`learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/learning/), query these 5 partitioned NotebookLM notebooks:

| Partition | Notebook Title | Notebook ID | Primary Coverage |
| :--- | :--- | :--- | :--- |
| **P1** | `Scikit-Learn: Core & User Guides` | `ab0f0742-b5e2-4615-840a-3abea3d77ff7` | `Pipeline`, `ColumnTransformer`, `set_output(transform="pandas")`, `TunedThresholdClassifierCV`, cross-validation, metadata routing |
| **P2** | `Scikit-Learn: Supervised Learning & Examples` | `e0e1812b-a97e-4234-840a-c25fd8a04028` | Linear models, SVM, Decision Trees, Random Forests, `HistGradientBoostingClassifier` / `Regressor`, `CalibratedClassifierCV` |
| **P3** | `Scikit-Learn: Unsupervised Learning & Decomposition` | `2f1e3943-ddf9-4bd4-96df-30aa7fb29d3d` | `KMeans`, `DBSCAN`, `HDBSCAN`, `GaussianMixture`, `PCA`, `TSNE`, `IsolationForest`, `LocalOutlierFactor` |
| **P4** | `Scikit-Learn: Preprocessing, Pipelines & Metrics` | `cfcd4add-daa0-4799-a6bb-4d71b6f521bc` | Scalers, `TargetEncoder`, `OneHotEncoder`, `SimpleImputer`, `IterativeImputer`, `permutation_importance`, `PartialDependenceDisplay`, `PredictionErrorDisplay` |
| **P5** | `Scikit-Learn: Release Notes, Dev & Applications` | `9aaa2c80-cb83-4671-a340-343b4898c25a` | Release highlights (1.4–1.9), API deprecations, `free-threaded` CPython 3.13+ support, array API (`xp`) support |

## 4. Active BigQuery Documentation NotebookLM Registry

For all BigQuery, BigQuery AI (`AI.GENERATE`, `VECTOR_SEARCH`), BQML, BigFrames, GQL, and BigQuery Data Governance tasks, query these partitioned NotebookLM notebooks (built from [`docs/url-manifests/bigquery-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/bigquery-docs-urls.json) and [`docs/url-manifests/bigquery-data-governance-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/bigquery-data-governance-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` | `12841aa1-4b61-4955-9146-ed32fafadf02` | **193** | `AI.GENERATE`, Gemini in BigQuery, `AI.GENERATE_EMBEDDING`, `VECTOR_SEARCH`, RAG, BigQuery ML (`CREATE MODEL`), BigFrames, Notebooks, Spark |
| **P2** | `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` | `91f3fc47-304e-490d-9412-2db96ebc2b5e` | **213** | GoogleSQL query syntax, functions, operators, `GRAPH_TABLE` / GQL property graphs, UDFs, stored procedures |
| **P3** | `BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2)` | `0b2c12b0-128c-46e7-9bf9-ab6234f1bbad` | **300** | BigQuery REST API v2 resources/methods, Reservation/Migration/Data Policy APIs, `bq` CLI reference, `INFORMATION_SCHEMA` |
| **P4** | `BigQuery Docs — P4: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 2/2)` | `911c47e6-cf0b-416b-bbf0-2770f6497909` | **268** | Remaining REST/RPC API endpoints, audit logs, quotas, error codes, release notes |
| **P5** | `BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)` | `8cba0931-7d32-44cc-860f-b097c9749084` | **300** | Architecture, batch/streaming ingestion, BigLake/Iceberg tables, partitioning & clustering |
| **P6** | `BigQuery Docs — P6: Core User Guides: Ingestion, Storage, Governance & Performance (Part 2/2)` | `aceddf15-4039-4b1e-b998-be0ee09ab9fa` | **179** | IAM security, column/row-level security, query optimization, slots/autoscaling, disaster recovery |
| **Gov** | `BigQuery Data Governance — Guides, Access Control, Sharing, Knowledge Catalog & API Reference` | `dc63e044-259f-4c57-8ed4-6d75f9fb9520` | **254** | Consolidated BigQuery `Govern` guides (`60`), discovery/profiling/labels & Conversational Analytics governance (`19`), Knowledge Catalog bridge guides (`8`; pair with `Knowledge Catalog (Formerly Dataplex)` `31534877-58f0-42f5-a70b-928ed3e6ec61` for deep catalog tasks), IAM/VPC-SC/SDP cross-links (`11`), GoogleSQL DCL/AEAD/DLP/DP & `INFORMATION_SCHEMA` governance views (`14`), and stable `DataPolicy` (`v1`/`v2`), `AnalyticsHub` (`v1`) & `AuditLogs` REST APIs (`142`) |

## 5. Active Apache Spark 4.2 & PySpark Documentation NotebookLM Registry

For all open-source Apache Spark `4.2` Core Engine, Spark Connect, Structured Streaming (incl. Real-Time Mode & TransformWithState), Spark Declarative Pipelines, PySpark User Guides & Module Hubs, Spark SQL / ANSI SQL Scripting / Data Sources / Built-In SQL Functions, and Apache Spark ML (`spark.ml` / `pyspark.ml`) & MLlib (`spark.mllib` / `pyspark.mllib`) tasks, query these 3 partitioned NotebookLM notebooks (built from [`docs/url-manifests/apache-spark-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/apache-spark-docs-urls.json), `625` HTTP-verified `200 OK` URLs, and [`docs/url-manifests/spark-ml-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/spark-ml-docs-urls.json); pair with Section 13 in `02b` for Google Cloud Managed Service for Apache Spark, Lightning Engine, BigLake & Iceberg):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Apache Spark 4.2 — P1: Core Engine, Spark Connect, Structured Streaming, Declarative Pipelines & PySpark Guides` | `119c4a08-bed7-4a00-98d5-5c3c85195a55` | **139** | All `47` Core/Cluster (`K8s`, `YARN`, `Standalone`, `Cloud`), `Configuration`, `Tuning`, `Security`, `Monitoring`, `Spark Connect`, `Structured Streaming` (`real-time-mode`, `transform-with-state`, Kafka/State), and `Declarative Pipelines` guides + all `45` PySpark Getting Started, User Guides, Arrow/UDF/UDTF/Python Data Source Tutorials, Pandas API on Spark & Migration guides + all `47` non-ML PySpark API Reference module hubs (`pyspark.sql/*`, `pyspark.ss/*`, `pyspark.pandas/*`, `pyspark.pipelines`, `pyspark.errors`, `pyspark.testing`) |
| **P2** | `Apache Spark 4.2 — P2: Spark SQL Reference, Data Sources & Built-In SQL Functions` | `d2133238-7bfc-4993-80f1-893d8d78ffff` | **179** | All `139` `sql-*.html` Spark SQL Programming Guide, Performance Tuning, Arrow, Pipe Syntax, Error Conditions, Data Sources (`Parquet`, `ORC`, `Avro`, `JSON`, `CSV`, `XML`, `Protobuf`, `JDBC`, `Hive`, `V2`), and ANSI SQL Syntax/DDL/DML/Query Reference + all `12` SQL Scripting `control-flow/*-stmt.html` pages + all `28` `/docs/latest/api/sql/*` Built-In SQL Function category pages (incl. `agg`, `window`, `datetime`, `variant`, `vector`, `st` geospatial, `sketch`) |
| **P3** | `Apache Spark ML & PySpark ML — Guides & Python API Reference` | `5d109c20-3294-4e42-9e5d-4b566ef57f6f` | **307** | All `31` `ml-*.html` DataFrame-based ML Guides (`Pipeline`, `Transformer`, `Estimator`, Features, Classification/Regression, Clustering, ALS, Tuning/CrossValidator) & `mllib-*.html` RDD MLlib Guides + `2` module hubs (`pyspark.ml.html`, `pyspark.mllib.html`) + all `274` live `pyspark.ml.*` / `pyspark.mllib.*` Python API Reference pages |

## 6. Active Gemini Enterprise Agent Platform Documentation NotebookLM Registry

For all Gemini Enterprise Agent Platform, ADK, Agent Studio, Agent Runtime, Sandbox, Memory Bank, Sessions, Governance/Gateways, Evaluation/Observability, MCP Server, Gemini / Partner Models / Model Garden / Tuning / Multimodal Live API / Vertex AI Workbench, and Traditional Vertex AI MLOps (Custom Training, Ray, Pipelines, Feature Store, Model Registry, Monitoring, Experiments & TensorBoard) tasks, query these 4 partitioned NotebookLM notebooks (built from [`docs/url-manifests/gemini-enterprise-agent-platform-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/gemini-enterprise-agent-platform-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference` | `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` | **430** | All Core User Guides (`agents/*`, `agents/codemender/*`, `build/adk`, `build/agent-garden`, `build/managed-agents`, `build/rag-engine`, `build/vector-search`, `scale/runtime`, `scale/sandbox`, `scale/memory-bank`, `scale/sessions`, `govern/policies`, `govern/gateways`, `govern/topology`, `optimize/evaluation`, `optimize/observability`, `agent-studio`) + `reference/mcp` (`57`), `reference/rpc` (`23`), and `reference/models` (`18`) |
| **P2** | `Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference` | `4c2513f7-3c12-47ec-8328-447594171368` | **332** | Agent-specific REST API Reference endpoints (`reasoningEngines`, `sessions`, `memories`, `sandbox`, `ragCorpora`, `evaluation`, `exampleStore`, `vector-search-2`) |
| **P3** | `Gemini Enterprise Agent Platform — P3: Gemini, Partner Models, Tuning, Live API & Notebooks` | `0bece45c-d86a-4e9d-a4e7-8bb147a23f7d` | **490** | All `357` `/models/*` Guides (Gemini 2.5/3.x, Partner/Open MaaS in Model Garden, Supervised/Preference/RL Fine-Tuning, Context Caching, Batch Prediction, Multimodal Live API, Imagen/Veo/Chirp/Lyria, Embeddings, Grounding) + all `133` `/notebooks/*` Vertex AI Workbench Managed Instances & Colab Enterprise Runtime Guides |
| **P4** | `Gemini Enterprise Agent Platform — P4: Machine Learning, MLOps, Pipelines & Feature Store` | `0dbe592f-049e-433a-bbc2-3192d2c8dd2c` | **384** | All `384` `/machine-learning/*` Guides (Custom Training, Distributed PyTorch/JAX, Ray on Vertex AI, Hyperparameter Tuning & NAS, Vertex AI Pipelines/KFP, Online & Batch Predictions, Feature Store, Model Registry, Model Monitoring, Explainable AI, Vertex AI Experiments & TensorBoard) |

## 7. Active Google Cloud Model Armor Documentation NotebookLM Registry

For all Google Cloud Model Armor (prompt/response sanitization, templates, floor settings, exclusion rules, SDP integration, and integrations with Gemini Enterprise, Agent Gateway, Agentspace, Vertex AI, Apigee, GKE, LangChain, and MCP) tasks, query this consolidated NotebookLM notebook (built from [`docs/url-manifests/model-armor-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/model-armor-docs-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Google Cloud Model Armor — Guides, Integrations & REST API Reference` | `1eea1bff-0654-47ca-8944-b662f612326a` | **64** | All `35` Core User Guides & Integrations (`overview`, `manage-templates`, `sanitize-prompts-responses`, `configure-floor-settings`, `configure-exclusion-rules`, `model-armor-gemini-enterprise-integration`, `model-armor-agent-gateway-integration`, `model-armor-vertex-integration`, `model-armor-mcp-google-cloud-integration`, `model-armor-langchain-integration`, `model-armor-apigee-integration`, `model-armor-gke-integration`, IAM, audit logging, monitoring) + all `29` REST API `v1` (`projects.locations.templates`, `FloorSetting`, `SanitizationResult`) & Client Library Reference pages |

## 8. Active Gemini Enterprise (`docs.cloud.google.com/gemini/enterprise/docs`) Documentation NotebookLM Registry

For all Gemini Enterprise (`docs.cloud.google.com/gemini/enterprise/docs`), Agents (`agents-overview`, `agent-gallery`, `a2ui-agents`), Workflow Builder (`workflow-builder/*`), AlphaEvolve (`alphaevolve/developer-guide/*`), Assistant (`assistant-chat`, `assistant-canvas`, `assistant-analyze`, `assistant-use-actions`), Use Cases (`use-cases/*`), Data Store & Action Connectors (`connectors/*`, including Custom MCP Server), and `DiscoveryEngine` REST API `v1` / RPC tasks, query these 3 partitioned NotebookLM notebooks (built from [`docs/url-manifests/gemini-enterprise-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/gemini-enterprise-docs-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Gemini Enterprise Docs — P1: Core Guides, Agents, Workflow Builder, AlphaEvolve & RPC` | `ede6b742-349a-488a-9fe7-9f6cf25521ae` | **221** | All `207` Core Guides (`agents-overview`, `agent-gallery`, `a2ui-agents`, `workflow-builder/*` [`26`], `alphaevolve/developer-guide/*` [`21`], `use-cases/*` [`30`], `assistant-*`, `access-notebooklm`, `apps-data-stores`, `ai-developer-tools-*`, `access-control`, `access-traces-and-spans`) + all `14` RPC Reference (`reference/rpc/*`) pages |
| **P2** | `Gemini Enterprise Docs — P2: Data Store & Action Connectors` | `daff8b84-d2c8-4dea-8b91-0c8e2314da7b` | **343** | All `343` Data Store & Action Connector guides (`connectors/*`: Google Drive, Gmail, Google Chat, Calendar, Jira, Confluence, GitHub, GitLab, SharePoint, OneDrive, Outlook, Dynamics 365, ServiceNow, Salesforce, Slack, Linear, Monday, Custom MCP Server, etc.) |
| **P3** | `Gemini Enterprise Docs — P3: REST API v1 & Shared Types Reference` | `924c42b5-bfb0-4930-914b-80c75b781bdc` | **458** | All `437` stable `v1` REST API endpoints (`reference/rest/v1/projects.locations.collections.engines.*`, `dataStores.*`, `agents.*`, `assistants.*`, `conversations.*`, `sessions.*`, `NotebooklmConfig`, etc.) + `20` `Shared.Types` + `1` REST root |

## 9. Active Google ADK 2.x (`adk.dev` & `google/adk-python`) Grounding Registry

For all Google Agent Development Kit (`workshops/google-adk-*`, `demos/adk-*`) tasks (full 4-partition table in **Section 19** of [`.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md), built from [`docs/url-manifests/google-adk-2x-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/google-adk-2x-urls.json), `1,731` `READY` URLs):
- **Tier 1 NotebookLM Suite (`P1`–`P4`):** **`P1`** `cfcd4f01-160a-4ce1-a823-67726c97f470` (`428`: `adk.dev` Docs, `.agents/skills` & `docs/guides`), **`P2`** `461b15bb-21c2-4648-8ed9-c52e55d2c12f` (`473`: Reference Samples, Notebooks & Integration Skills), **`P3`** `2813ebd5-4741-476a-8406-f3b564b72971` (`382`: Core Orchestration, `Workflow`, `Sessions`, `Live`, `A2A` & Runtime SDK), and **`P4`** `226ff7f0-45eb-46a9-8c7b-abc0cd3ed46a` (`448`: `Tools`, `Integrations`, `Evaluation`, `CLI` & `Telemetry` SDK) + installed `google.adk` `.venv` source & [`tools/adk_link_map.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/tools/adk_link_map.json) (pair with Section 6 `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` for Cloud Runtime/Governance).
- **Legacy Warning (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`):** Older `Google ADK + AI Engineering` (`495` pre-ADK-2.0 sources) is **stale** (`SequentialAgent`, `ParallelAgent`, and `LoopAgent` ARE `@deprecated` in ADK `2.x` in favor of graph-based `Workflow`; note `Workflow` cannot yet nest directly inside `LlmAgent.sub_agents`).

## 10. Active AI-Native Harness Engineering (`Antigravity`, `Agent Skills` & `MCP`) Grounding Registry

For all AI-Native Application Architecture, Agent Skills (`SKILL.md`), Antigravity Harness Engineering (`AGENTS.md`, `rules/*.md`, `hooks.json`, Custom Agents, Plugins, UI Sidecars, `run_workflow`, `swarm`), and Model Context Protocol (`FastMCP`, `stdio`, `Streamable HTTP`, `Agent Gateway`) tasks in [`workshops/ai-native-harness-engineering/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/ai-native-harness-engineering/), consult [`docs/url-manifests/harness-skills-mcp-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/harness-skills-mcp-docs-urls.json) (**73** deduplicated official URLs across `antigravity.google/docs/*`, `agentskills.io/*`, and `modelcontextprotocol.io/*`), the installed Antigravity / Jetski customization specs (`/usr/local/google/home/erisantos/.gemini/jetski/builtin/skills/jetski-customizations/`), and these Tier 1 NotebookLM notebooks:

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference` | `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` | **430** | `SKILL.md` & Skill Registry (`name <= 64`, `description <= 1024`, `.zip < 10 MB`, `/.agent/skills/`), ADK `SkillToolset` (`list_skills`, `load_skill`, `load_skill_resource`, `run_skill_script`), Policy Engine Natural Language Constraints (`ALLOW`/`DENY`/`DRY_RUN`), Stateless Streamable HTTP MCP (`2026-07-28`), `McpToolset`, Agent Gateway SPIFFE ABAC (`5,000` resources), `ContextCacheConfig`, `EventsCompactionConfig`, Agent Sandbox microVMs, and OWASP Agentic Top 10 (`ASI02`, `ASI03`, `ASI08`, `ASI10`) |
| **P2** | `Gemini Enterprise Docs — P1: Core Guides, Agents, Workflow Builder, AlphaEvolve & RPC` | `ede6b742-349a-488a-9fe7-9f6cf25521ae` | **221** | Custom MCP Server Data Stores & **Federated Query Mode** (`BigQuery`, `Spanner`, `Cloud SQL`, `AlloyDB`), Workflow Builder quotas (`100` nodes/flow, `1`-level subagent depth, `50` subagents/chat root, `20` skills/actions per node, `100` MCP servers/agent), `Request Info` & `Approval` HITL nodes, **A2UI (`v0.8` & `v0.9`)** Basic & Material component catalogs, Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`), and OpenTelemetry spans |

## 11. Active Google Cloud Data Agent Kit Documentation NotebookLM Registry

For all Google Cloud Data Agent Kit (DAK plugin installation, settings/configuration, IAM permissions, Google Cloud MCP servers, asset discovery/exploration, data querying/transformation, pipeline building, AI/ML model training, and indirect prompt injection mitigation) tasks, query this consolidated NotebookLM notebook (built from [`docs/url-manifests/data-agent-kit-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/data-agent-kit-docs-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Google Cloud Data Agent Kit — Guides, Skills, MCP & Reference` | `9388eb3d-0ebb-4534-a5c3-dbd53ca33300` | **16** | All `16` Official Cloud Docs Pages (`overview`, `install`, `configure`, `permissions`, `use-mcp-servers`, `find-explore-data`, `query-data`, `transform-data`, `build-pipelines`, `train-models`, `prompt-injection-risk`, `billing-questions`, `troubleshooting`, `reference-resources`, `resources`) |

## 12–19. Extended Domain Registries (`02b` & `02c`)

To keep every `.gemini/rules/*.md` file strictly below the `24,000`-byte per-file harness cap with zero line truncation:
- Sections **12** (`Google Cloud Security P1–P5`), **13** (`Managed Service for Apache Spark & Lakehouse`), **14** (`Google Cloud GitHub Repositories & Applied AI Blueprints P1–P7`), and **15** (`Multi-Cloud Databricks: AWS, GCP, SAP, Azure`) live in [`.gemini/rules/02b-cloud-security-spark-and-github-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02b-cloud-security-spark-and-github-notebooklm.md).
- Sections **16** (`Google Cloud AI & ML P1–P4`), **17** (`Google Cloud Data Analytics P1–P5`), **18** (`Google Cloud Knowledge Catalog`), and **19** (`Google ADK 2.x: adk.dev & google/adk-python P1–P4`) live in [`.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md).
