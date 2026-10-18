---
description: Mandatory 3-Tier Grounding Hierarchy (NotebookLM first -> Official Docs/Web Search -> Pre-Training Memory), source attribution requirements, and NotebookLM skill integration.
trigger: always_on
---

# 02 — Grounding Hierarchy & NotebookLM Protocol

All technical design, curriculum authoring, code generation, and documentation in `gcp-ai-engineering` must follow the **3-Tier Grounding Hierarchy** to prevent hallucinated APIs or stale syntax.

## 1. The 3-Tier Grounding Hierarchy

Whenever researching APIs, designing plans, or generating code, consult sources in this strict order of precedence:

1. **Tier 1 (Primary Authority) — User's NotebookLM Knowledge Base:**
   - Always use the **`notebooklm` skill** ([`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md)) to list and query relevant NotebookLM notebooks (`notebooklm list`, `notebooklm ask -n <notebook_id> "..."`).
   - Whenever the user provides a documentation URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) to extract URLs for building a new NotebookLM, use the **`wget-url-extractor` workspace skill** ([`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md)) to spider and generate a structured `.json` URL manifest.
2. **Tier 2 (Secondary Fallback) — Official Documentation & Web Search:**
   - When a topic is not covered by an existing NotebookLM notebook (or to verify exact URL paths and latest library releases), use `search_web` and `read_url_content` against official documentation (e.g., `docs.cloud.google.com`, `scikit-learn.org`, `google.github.io/adk-docs/`).
3. **Tier 3 (Tertiary Fallback) — Pre-Training Memory:**
   - Use internal model pre-training knowledge only for general software engineering patterns, glue logic, or after verifying against Tier 1 and Tier 2.

## 2. Mandatory Source Attribution & Fallback Disclosure

- **Every Plan Must Disclose Grounding Tiers:**
  - Include a `## Source Attribution & Grounding Status` callout at the top of every plan explicitly stating which sections are grounded in **Tier 1 (NotebookLM)**, **Tier 2 (Official Docs / Web Search)**, and **Tier 3 (Pre-Training Memory)**.
- **Prominent Warning When NotebookLM Is Unavailable:**
  - If `notebooklm` CLI calls fail due to an expired token, first attempt to refresh from Chrome `Profile 1`:
    ```bash
    notebooklm login --browser-cookies 'chrome::Profile 1' --account erisantos@google.com
    ```
  - If authentication still fails, you **MUST** display a prominent warning banner at the top of your response and plan:
    ```markdown
    > [!WARNING]
    > **NotebookLM Grounding Unavailable:** Could not authenticate with NotebookLM (`notebooklm auth` / Chrome session expired). Falling back to Tier 2 (Official Documentation / Web Search) and Tier 3 (Pre-Training Memory). Run `notebooklm login --browser-cookies 'chrome::Profile 1' --account erisantos@google.com` to restore Tier 1 grounding.
    ```

## 3. Active Scikit-Learn 1.9 NotebookLM Registry

For all Machine Learning tasks in [`workshops/machine-learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/machine-learning/), query these 5 partitioned NotebookLM notebooks:

| Partition | Notebook Title | Notebook ID | Primary Coverage |
| :--- | :--- | :--- | :--- |
| **P1** | `Scikit-Learn 1.9 — P1: Core & User Guides` | `d0fc2eb6-b02f-4e6f-a60d-3a60e2a89811` | `Pipeline`, `ColumnTransformer`, `set_output(transform="pandas")`, `TunedThresholdClassifierCV`, cross-validation, metadata routing |
| **P2** | `Scikit-Learn 1.9 — P2: Supervised Learning` | `c8505f06-e794-4ef6-88f2-4a2b308e5917` | Linear models, SVM, Decision Trees, Random Forests, `HistGradientBoostingClassifier` / `Regressor`, `CalibratedClassifierCV` |
| **P3** | `Scikit-Learn 1.9 — P3: Unsupervised & Decomposition` | `07a14f66-e745-4191-a217-1d7a9bc82bc9` | `KMeans`, `DBSCAN`, `HDBSCAN`, `GaussianMixture`, `PCA`, `TSNE`, `IsolationForest`, `LocalOutlierFactor` |
| **P4** | `Scikit-Learn 1.9 — P4: Preprocessing, Metrics & Inspection` | `8a885c48-2ff0-4c9a-9025-8356b43d69d8` | Scalers, `TargetEncoder`, `OneHotEncoder`, `SimpleImputer`, `IterativeImputer`, `permutation_importance`, `PartialDependenceDisplay`, `PredictionErrorDisplay` |
| **P5** | `Scikit-Learn 1.9 — P5: Releases, Dev & Examples` | `bf5fc5a8-6348-41b3-b2b2-a65445721156` | Release highlights (1.4–1.9), API deprecations, `free-threaded` CPython 3.13+ support, array API (`xp`) support |

## 4. Active BigQuery Documentation NotebookLM Registry

For all BigQuery, BigQuery AI (`AI.GENERATE`, `VECTOR_SEARCH`), BQML, BigFrames, and GQL tasks, query these 6 partitioned NotebookLM notebooks (built from [`docs/url-manifests/bigquery-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/bigquery-docs-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` | `12841aa1-4b61-4955-9146-ed32fafadf02` | **193** | `AI.GENERATE`, Gemini in BigQuery, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`, RAG, BigQuery ML (`CREATE MODEL`), BigFrames, Notebooks, Spark |
| **P2** | `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` | `91f3fc47-304e-490d-9412-2db96ebc2b5e` | **213** | GoogleSQL query syntax, functions, operators, `GRAPH_TABLE` / GQL property graphs, UDFs, stored procedures |
| **P3** | `BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2)` | `0b2c12b0-128c-46e7-9bf9-ab6234f1bbad` | **300** | BigQuery REST API v2 resources/methods, Reservation/Migration/Data Policy APIs, `bq` CLI reference, `INFORMATION_SCHEMA` |
| **P4** | `BigQuery Docs — P4: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 2/2)` | `911c47e6-cf0b-416b-bbf0-2770f6497909` | **268** | Remaining REST/RPC API endpoints, audit logs, quotas, error codes, release notes |
| **P5** | `BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)` | `8cba0931-7d32-44cc-860f-b097c9749084` | **300** | Architecture, batch/streaming ingestion, BigLake/Iceberg tables, partitioning & clustering |
| **P6** | `BigQuery Docs — P6: Core User Guides: Ingestion, Storage, Governance & Performance (Part 2/2)` | `aceddf15-4039-4b1e-b998-be0ee09ab9fa` | **179** | IAM security, column/row-level security, query optimization, slots/autoscaling, disaster recovery |

## 5. Active Apache Spark ML & PySpark ML Documentation NotebookLM Registry

For all Apache Spark ML (`spark.ml`), MLlib (`spark.mllib`), and PySpark ML (`pyspark.ml`) tasks, query this consolidated NotebookLM notebook (built from [`docs/url-manifests/spark-ml-docs-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/spark-ml-docs-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Apache Spark ML & PySpark ML — Guides & Python API Reference` | `5d109c20-3294-4e42-9e5d-4b566ef57f6f` | **308** | All `ml-*.html` DataFrame-based ML Guides (`Pipeline`, `Transformer`, `Estimator`, Features, Classification/Regression, Clustering, ALS, Tuning/CrossValidator), `mllib-*.html` RDD MLlib Guides, and all 277 `pyspark.ml` / `pyspark.mllib` Python API Reference pages |

## 6. Active Gemini Enterprise Agent Platform Documentation NotebookLM Registry

For all Gemini Enterprise Agent Platform, ADK, Agent Studio, Agent Runtime, Sandbox, Memory Bank, Sessions, Governance/Gateways, Evaluation/Observability, and MCP Server tasks, query these 2 partitioned NotebookLM notebooks (built from [`docs/url-manifests/gemini-enterprise-agent-platform-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/gemini-enterprise-agent-platform-urls.json)):

| Partition | Notebook Title | Notebook ID | URL Count | Primary Coverage |
| :--- | :--- | :--- | :---: | :--- |
| **P1** | `Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference` | `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` | **417** | All Core User Guides (`build/adk`, `build/agent-garden`, `build/managed-agents`, `build/rag-engine`, `build/vector-search`, `scale/runtime`, `scale/sandbox`, `scale/memory-bank`, `scale/sessions`, `govern/policies`, `govern/gateways`, `optimize/evaluation`, `optimize/observability`, `agent-studio`, `codemender`) + `reference/mcp` (`57`), `reference/rpc` (`23`), and `reference/models` (`18`) |
| **P2** | `Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference` | `4c2513f7-3c12-47ec-8328-447594171368` | **332** | Agent-specific REST API Reference endpoints (`reasoningEngines`, `sessions`, `memories`, `sandbox`, `ragCorpora`, `evaluation`, `exampleStore`, `vector-search-2`) |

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




