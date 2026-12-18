# 🎓 GCP AI Engineering Workshops (`workshops/`)

This directory contains **14 hands-on, production-grade AI & ML engineering workshops** (`298` interactive `.ipynb` notebooks across 10 notebook-bearing tracks + 4 pure-Python Google ADK packages; **446 standardized `.ipynb` notebooks** across the repository including [`../learning/`](../learning/README.md)) covering **Open Knowledge Format (OKF) v0.3, Attested Computations & Knowledge Catalog**, **Google Cloud Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents**, **Google Cloud Lakehouse Architecture, Governance, Federation & AI**, **AI-Native Application Architecture, Agent Skills (`SKILL.md`), Google Antigravity Harness Engineering & MCP Servers**, **Scikit-Learn 1.9**, **Apache Spark 4.0 ML**, **BigQuery AI / BQML / Unstructured Data / BigFrames**, **BigQuery Graph (ISO GQL)**, **Traditional MLOps on Gemini Enterprise Agent Platform**, **Google Cloud Model Armor**, and the **Google Agent Development Kit (ADK 2.x + Agents CLI)** curriculum.

---

## 🚀 5-Runtime Portability & One-Click Launch Badges (`298` Workshop Notebooks / `446` Repo Total)

Every `.ipynb` notebook in `workshops/` (`298`) and [`../learning/`](../learning/README.md) (`148`) follows a unified 3-cell beginning boilerplate for single-file portability across **Local `uv`**, **Consumer Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, and **BigQuery Studio**:

- **`Cell 0` (`tags=["license"]`, `cellView="form"`):** Collapsed comment-only Apache-2.0 Copyright & License header with **Eri Santos** LinkedIn attribution.
- **`Cell 1` (`markdown`):** Lesson `# H1` heading, non-floating HTML `<table>` one-click launch badge bar targeting the exact `main`-branch notebook path, and a single clickable `**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)` line:
  - **5 Badges** (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `Open in BigQuery Studio`, `View on GitHub`): `gcp-lakehouse-architecture` (`41`), `bigquery-ai-ml-bigframes` (`37`), `knowledge-catalog-conversational-ai` (`35`), `open-knowledge-format` (`29`), `apache-spark-ml` (`26`), `bigquery-graph` (`21`).
  - **4 Badges** (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `View on GitHub`): `agent-platform-mlops` (`25`), `model-armor` (`25`), `ai-native-harness-engineering` (`25`) — plus `20` `☁️ scale_on_gcp` notebooks in `learning/`.
  - **2 Badges** (`Open in Colab`, `View on GitHub`): `machine-learning` (`34`) — plus `128` CPU & `⚡` notebooks in `learning/`.
- **`Cell 2` (`tags=["setup"]`):** Zero-overhead local `uv` setup (`sys.path` + `.env` loader) that automatically sparse-checkouts the workshop directory when opened as a standalone file in remote cloud notebook runtimes, guards `auth.authenticate_user()` on `COLAB_ENTERPRISE`, and prints only masked project IDs (`eri***45`).

---

## 🗺️ Cross-Workshop Learning Path & Track Map

```mermaid
flowchart TD
    subgraph T1["Track 1: Data & Classical ML Foundations"]
        ML["1. machine-learning<br/>(Scikit-Learn 1.9 • 8 Modules / 34 Notebooks)"]
        SPARK["2. apache-spark-ml<br/>(Cloud-Native Spark 4.x AI • 7 Modules / 25 Lessons / 26 Notebooks)"]
        ML --> SPARK
    end

    subgraph T2["Track 2: Lakehouse, Warehouse AI & Graph Analytics"]
        LAKEHOUSE["12. gcp-lakehouse-architecture<br/>(Lakehouse Catalog, Iceberg v3, Medallion, Governance, Borderless Federation, Migration, AI & Studio :8092 • 10 Modules / 40 Lessons / 41 Notebooks)"]
        BQAI["3. bigquery-ai-ml-bigframes<br/>(BigQuery AI, Unstructured Data, BQML, TabFM, TimesFM 3.0, BigFrames, MCP & Studio :8091 • 9 Modules / 36 Lessons / 37 Notebooks)"]
        BQG["4. bigquery-graph<br/>(ISO GQL, SQL/PGQ, Semantic Graphs & GraphRAG • 5 Modules / 21 Notebooks)"]
        KCAI["13. knowledge-catalog-conversational-ai<br/>(Knowledge Catalog, OKF v0.2, Cross-Cloud, CA API, Gemini Enterprise, ADK 2.15 & Studio :8092 • 9 Modules / 34 Lessons / 35 Notebooks)"]
        OKF["14. open-knowledge-format<br/>(OKF v0.3, Attested Computations, Dual-Path Knowledge Catalog, Skills & ADK 2.15 • 7 Modules / 28 Lessons / 29 Notebooks)"]
        LAKEHOUSE --> KCAI --> OKF --> BQAI --> BQG
    end

    subgraph T3["Track 3: Google ADK 2.15 & Agentic Systems (90 Lessons • TheLook Analyst • adk_lab)"]
        ADKS["Shared: google-adk-shared<br/>(adk_lab Package, Fakes, Ledger & Base Terraform)"]
        ADKB["5. google-adk-basics<br/>(Stage 1: Vertex AI, BigQuery/MCP Tools, Firestore & First Deploy • 6 Modules / 23 Lessons)"]
        ADKI["6. google-adk-intermediate<br/>(Stage 2: Workflow Graphs, Delegation, DLP/Catalog Guardrails & HITL • 6 Modules + Appendix / 25 Lessons)"]
        ADKA["7. google-adk-advanced<br/>(Stage 3: A2A/MCP Servers, Runtime, Governance, Model Armor & Studio :8086 • 7 Modules / 26 Lessons)"]
        ADKC["8. google-adk-agentcli<br/>(Stage 4: agents-cli Lifecycle, GEPA Eval, WIF CI/CD, FinOps & Ops Console :8087 • 5 Modules / 16 Lessons)"]
        ADKS -.-> ADKB
        ADKS -.-> ADKI
        ADKS -.-> ADKA
        ADKS -.-> ADKC
        ADKB --> ADKI --> ADKA --> ADKC
    end

    subgraph T4["Track 4: Enterprise Platform MLOps, Security & AI-Native Harness"]
        MLOPS["9. agent-platform-mlops<br/>(Feature Store, Vector Search, Ray/Vizier, KFP v2, Endpoints & Monitoring • 25 Notebooks)"]
        ARMOR["10. model-armor<br/>(Prompt/Response Sanitization, SDP, FloorSettings, Gateways & Arena • 25 Notebooks)"]
        HARNESS["11. ai-native-harness-engineering<br/>(SKILL.md, AGENTS.md, 20k Rule Budget, 6-Event Hooks, Sidecars & FastMCP • 25 Notebooks)"]
    end

    ML --> MLOPS
    BQAI --> MLOPS
    ADKA --> MLOPS
    ADKA --> ARMOR
    ADKA --> HARNESS
```

---

## 📚 Workshop Catalog & Verification Commands

Every workshop is 100% verifiable offline via the unified repository verification runner (`python3 tools/verify_workshop.py <workshop-name> --strict-docs`):

| # | Workshop Directory | Focus Area | Lessons / Sub-Modules | Notebooks (Badge Tier) | Reference Cheatsheet | Unified Verification Command |
| :---: | :--- | :--- | :---: | :---: | :--- | :--- |
| **1** | **[`machine-learning/`](./machine-learning/README.md)** | Applied Tabular ML, Leakage-Free Pipelines, Calibration, Explainability & `.skops` (`scikit-learn 1.9`) | **34** | **34** (`2` badges) | [`cheatsheets/README.md`](./machine-learning/cheatsheets/README.md) | `python3 tools/verify_workshop.py machine-learning --strict-docs` |
| **2** | **[`apache-spark-ml/`](./apache-spark-ml/README.md)** | Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering (Spark Connect, BigLake Iceberg v3, Delta UniForm, Lightning Engine Gluten/Velox, L4 GPU XGBoost/DDP/DeepSpeed/Ray, `VARIANT` RAG, Cloud DLP + Model Armor, Managed Spark MCP & ADK 2.x; 7 Lectures, 8 Architectures, 6 Cheatsheets, 3 Slide Decks) | **25** (`7` modules) | **26** (`5` badges) | [`cheatsheets/README.md`](./apache-spark-ml/cheatsheets/README.md) | `python3 tools/verify_workshop.py apache-spark-ml --strict-docs` |
| **3** | **[`bigquery-ai-ml-bigframes/`](./bigquery-ai-ml-bigframes/README.md)** | Cloud-Native BigQuery AI, Multimodal Unstructured Data (`ObjectRef`, `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`), `AI.GENERATE`/`IF`/`CLASSIFY`/`SCORE`/`AGG`/`TRANSLATE`, `CREATE AI INDEX`, `VECTOR_SEARCH` + `AI.RANK`, Classical BQML, `TabFM 1.1`, `TimesFM 3.0`, `AI.CAUSAL_EFFECT`, `BigFrames`, Lakehouse/GraphRAG Bridges, Cloud DLP + Regional Model Armor, Managed BigQuery MCP, ADK 2.x Capstone & **Showcase Studio (`:8091`)** (9 Lectures, 10 Architectures, 7 Cheatsheets, 3 Slide Decks) | **36** (`9` modules) | **37** (`5` badges) | [`cheatsheets/README.md`](./bigquery-ai-ml-bigframes/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-ai-ml-bigframes --strict-docs` |
| **4** | **[`bigquery-graph/`](./bigquery-graph/README.md)** | Zero-Copy `CREATE PROPERTY GRAPH`, ISO GQL, `GRAPH_TABLE`, `GRAPH_EXPAND` & GraphRAG | **20** | **21** (`5` badges) | [`cheatsheets/README.md`](./bigquery-graph/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-graph --strict-docs` |
| **5** | **[`google-adk-basics/`](./google-adk-basics/README.md)** | Stage 1 (`google-adk==2.15.0`): Vertex AI Gemini, Pydantic Schemas, `BigQueryToolset`, `VertexAiSearchTool`, Firestore Sessions, GCS Artifacts, Managed `McpToolset` & First Agent Runtime Deploy (6 Lectures, 7 Architectures, 6 Cheatsheets, 3 Slide Decks) | **23** (`6` modules) | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-basics/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-basics --strict-docs` |
| **6** | **[`google-adk-intermediate/`](./google-adk-intermediate/README.md)** | Stage 2 (`google-adk==2.15.0`): Compiled `Workflow` DAGs, Dynamic Parallel Workers, Delegation (`transfer_to_agent`, `NodeTool`), Callbacks, Cloud DLP + Knowledge Catalog Guardrails, Resumable HITL, `PubSubToolset`/`EventarcToolset` & Legacy Migration Appendix (6 Lectures, 7 Architectures, 6 Cheatsheets, 3 Slide Decks) | **25** (`6` modules + appendix) | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-intermediate/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-intermediate --strict-docs` |
| **7** | **[`google-adk-advanced/`](./google-adk-advanced/README.md)** | Stage 3 (`google-adk==2.15.0`): Custom `BaseAgent`, Durable Resumability, A2A/MCP Servers, Context Caching, PayGo/Flex FinOps, `BigQueryAgentAnalyticsPlugin`, `SkillToolset`, Sandbox, Agent Runtime Sessions/Memory/RAG, Agent Identity/Registry/Gateway, `ModelArmorPlugin`, Live Voice, A2UI & **Governance Studio (`:8086`)** (7 Lectures, 8 Architectures, 7 Cheatsheets, 3 Slide Decks) | **26** (`7` modules) | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-advanced/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-advanced --strict-docs` |
| **8** | **[`google-adk-agentcli/`](./google-adk-agentcli/README.md)** | Stage 4 (`google-agents-cli==1.15.0` + `google-adk==2.15.0`): Canonical `reference_app/`, Open Agent Skills, `scaffold create`/`enhance`, 5-Stage Quality Flywheel & GEPA, Org-Policy Terraform + WIF CI/CD, Agent Runtime / Cloud Run / GKE Autopilot, `publish gemini`, BigQuery `agent_events`, FinOps & **Ops Console (`:8087`)** (5 Lectures, 6 Architectures, 5 Cheatsheets, 3 Slide Decks) | **16** (`5` modules) | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-agentcli/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-agentcli --strict-docs` |
| **9** | **[`agent-platform-mlops/`](./agent-platform-mlops/README.md)** | Traditional MLOps on Gemini Enterprise Agent Platform (`FeatureOnlineStore`, `ScaNN`, `Ray`, `Vizier`, `KFP v2`, `Endpoints`, `Model Monitoring`) | **24** | **25** (`4` badges) | [`cheatsheets/05_cost_finops_pricing.md`](./agent-platform-mlops/cheatsheets/05_cost_finops_pricing.md) | `python3 tools/verify_workshop.py agent-platform-mlops --strict-docs` |
| **10** | **[`model-armor/`](./model-armor/README.md)** | Google Cloud Model Armor Security & Governance (`sanitizeUserPrompt`, `sanitizeModelResponse`, SDP Deidentify, FloorSettings, Exclusions, ADK/Vertex/LangChain/MCP/Apigee/GKE & Live Arena `:8088`) | **24** | **25** (`4` badges) | [`cheatsheets/README.md`](./model-armor/cheatsheets/README.md) | `python3 tools/verify_workshop.py model-armor --strict-docs` |
| **11** | **[`ai-native-harness-engineering/`](./ai-native-harness-engineering/README.md)** | AI-Native Architecture, Progressive Agent Skills (`SKILL.md`), Antigravity Harness (`AGENTS.md`, `20k` Rule Budget, 6-Event `hooks.json`, Sidecars), Dual-Transport `FastMCP` & SpecForge Studio (`:8088`) | **24** | **25** (`4` badges) | [`cheatsheets/01_master_8_primitive_decision_matrix.md`](./ai-native-harness-engineering/cheatsheets/01_master_8_primitive_decision_matrix.md) | `python3 tools/verify_workshop.py ai-native-harness-engineering --strict-docs` |
| **12** | **[`gcp-lakehouse-architecture/`](./gcp-lakehouse-architecture/README.md)** | L100-to-L400 Google Cloud Lakehouse Architecture (JVM-Free `lakehouse_lab/`, Iceberg v3 Binary Deletion Vectors, Dual-Location `us-central1` + `US` Public Datasets, IAM Agent Identity, VPC-SC, FOCUS FinOps, Managed DR, 4-Way Medallion & DP Clean Rooms, Knowledge Catalog / OpenLineage / Remote MCP / Cloud DLP v2, Managed Spark / Pub/Sub / Kafka / Dataflow Beam YAML, Dataform / Composer 3 / Orchestration Pipelines / Eventarc, Borderless Federation & SAP BDC, Zero-Downtime Migration, Unified Semantic Layer & Conversational Analytics, MLOps/AgentOps/AIOps, `15` Break-It Labs, ADK `2.15` Capstone & **Architecture Studio (`:8092`)**; 10 Lectures, 11 ADRs, 9 Cheatsheets, 4 Slide Decks) | **40** (`10` modules) | **41** (`5` badges) | [`cheatsheets/README.md`](./gcp-lakehouse-architecture/cheatsheets/README.md) | `python3 tools/verify_workshop.py gcp-lakehouse-architecture --strict-docs` |
| **13** | **[`knowledge-catalog-conversational-ai/`](./knowledge-catalog-conversational-ai/README.md)** | Cloud-Native Google Cloud Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents (`kc_ai_lab/`, 4-Vertical Synthetic Mesh `kc_ai_workshop`, Custom `AspectType`s, `lookup_context` YAML Compression, Business Glossaries, `schema-join`, `OKF v0.2` Context Sets & `@google-cloud/kcmd`, Standard/Lightweight/Unstructured Profiling, Auto DQ Trust Gate, `SearchLineageStreaming` & OpenLineage v1, Data Domains vs. Lake Zones, Data Products, `metadataFeeds`, `DataPolicy`/RLS, `dbt Core` / Unity / Horizon / SAP BDC / Looker Core Federation, `geminidataanalytics` `Chat` `v1` vs. `QueryData` `v1beta`, Gemini Enterprise OAuth `2.1`/`2.0` & `CheckGroundingClient`, 3 Remote MCP Endpoints, 5 Identifier-Safe `adk_agents/`, 3-Layer Metadata -> DLP v2 -> Regional Model Armor Safety, 4-Tier Paired Bootstrap Ablation, `billableTokenUsage` FinOps, 100-pt Capstone `grade.py` & **Showcase Studio (`:8092`)**; 9 Lectures, 10 ADRs, 7 Cheatsheets, 3 Slide Decks) | **34** (`9` modules) | **35** (`5` badges) | [`cheatsheets/README.md`](./knowledge-catalog-conversational-ai/cheatsheets/README.md) | `python3 tools/verify_workshop.py knowledge-catalog-conversational-ai --strict-docs` |
| **14** | **[`open-knowledge-format/`](./open-knowledge-format/README.md)** | Open Knowledge Format (OKF) v0.3 — Portable AI Knowledge, Attested Computations & Knowledge Catalog (`okf_lab/` 17-module pure-Python engine, YAML 1.2 `SafeLoader`, 5 First-Class Properties, Lossless `OKF v0.2` ↔ `v0.3` Migration, Zero-CDN Offline SVG `viz.html`, Deterministic `O(n)` GoogleSQL `sql_equality` Attestation, GA Path A `okf-retail-v03`/`okf-concept-v03` + Bulk `metadataJobs`/`metadataFeeds`/`changeRequests` & Preview Path B `okf-retail-context-set` + Docs-Only `@google-cloud/kcmd`, 3 Hosted Remote MCP Endpoints + MCP Toolbox, 2 Fresh Apache-2.0 `skills/`, 4 Separated ADK `2.15.0` `adk_agents/`, Apache Ossie `0.1.1` Pairing, Fail-Closed Trust -> DLP v2 -> Regional Model Armor Safety, 4-Tier Paired Bootstrap Ablation, Server-Free & 100-pt Anti-Cheater Capstone `grade.py`; 7 Lectures, 8 ADRs, 6 Cheatsheets, 3 Slide Decks) | **28** (`7` modules) | **29** (`5` badges) | [`cheatsheets/README.md`](./open-knowledge-format/cheatsheets/README.md) | `python3 tools/verify_workshop.py open-knowledge-format --strict-docs` |

> **Shared ADK Foundation ([`google-adk-shared/`](./google-adk-shared/README.md)):** All four Google ADK 2.15 workshops (`23 + 25 + 26 + 16 = 90` pure-Python lessons) share the installable `adk-lab` package (`preflight`, `ScriptedLlm`, offline GCP fakes, dated `pricing.json`, `fcntl`-locked teardown ledger, sanitizer) and the base Terraform module (`infra/modules/base/`).
