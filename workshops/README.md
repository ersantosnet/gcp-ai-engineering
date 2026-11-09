# 🎓 GCP AI Engineering Workshops (`workshops/`)

This directory contains **11 hands-on, production-grade AI & ML engineering workshops** (`188` interactive `.ipynb` notebooks across 7 notebook-bearing tracks + 4 pure-Python Google ADK packages; **334 standardized `.ipynb` notebooks** across the repository including [`../learning/`](../learning/README.md)) covering **AI-Native Application Architecture, Agent Skills (`SKILL.md`), Google Antigravity Harness Engineering & MCP Servers**, **Scikit-Learn 1.9**, **Apache Spark 4.0 ML**, **BigQuery AI / BQML / BigFrames**, **BigQuery Graph (ISO GQL)**, **Traditional MLOps on Gemini Enterprise Agent Platform**, **Google Cloud Model Armor**, and the **Google Agent Development Kit (ADK 2.x + Agents CLI)** curriculum.

---

## 🚀 5-Runtime Portability & One-Click Launch Badges (`188` Workshop Notebooks / `334` Repo Total)

Every `.ipynb` notebook in `workshops/` (`188`) and [`../learning/`](../learning/README.md) (`146`) follows a unified 3-cell beginning boilerplate for single-file portability across **Local `uv`**, **Consumer Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, and **BigQuery Studio**:

- **`Cell 0` (`tags=["license"]`, `cellView="form"`):** Collapsed comment-only Apache-2.0 Copyright & License header with **Eri Santos** LinkedIn attribution.
- **`Cell 1` (`markdown`):** Lesson `# H1` heading, non-floating HTML `<table>` one-click launch badge bar targeting the exact `main`-branch notebook path, and a single clickable `**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)` line:
  - **5 Badges** (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `Open in BigQuery Studio`, `View on GitHub`): `bigquery-ai-ml-bigframes` (`32`), `apache-spark-ml` (`26`), `bigquery-graph` (`21`).
  - **4 Badges** (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `View on GitHub`): `agent-platform-mlops` (`25`), `model-armor` (`25`), `ai-native-harness-engineering` (`25`) — plus `20` `☁️ scale_on_gcp` notebooks in `learning/`.
  - **2 Badges** (`Open in Colab`, `View on GitHub`): `machine-learning` (`34`) — plus `126` CPU & `⚡` notebooks in `learning/`.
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

    subgraph T2["Track 2: Warehouse AI & Graph Analytics"]
        BQAI["3. bigquery-ai-ml-bigframes<br/>(BigQuery AI, BQML, TabFM, TimesFM 3.0 & BigFrames • 7 Modules / 32 Notebooks)"]
        BQG["4. bigquery-graph<br/>(ISO GQL, SQL/PGQ, Semantic Graphs & GraphRAG • 5 Modules / 21 Notebooks)"]
        BQAI --> BQG
    end

    subgraph T3["Track 3: Google ADK 2.x & Agentic Systems"]
        ADKB["5. google-adk-basics<br/>(Agents, Tools, Schemas & Scoped State • 18 Lessons)"]
        ADKI["6. google-adk-intermediate<br/>(Workflow Graphs, Callbacks, Routing & HITL • 15 Lessons)"]
        ADKA["7. google-adk-advanced<br/>(Suspension, Caching, Plugins, Skills, Sandbox, Gateway & Model Armor • 23 Lessons)"]
        ADKC["8. google-adk-agentcli<br/>(agents-cli Scaffold, Eval, Deploy, Publish & Observe • 9 Modules)"]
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
| **2** | **[`apache-spark-ml/`](./apache-spark-ml/README.md)** | Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering (Spark Connect, BigLake Iceberg v3, Delta UniForm, Lightning Engine Gluten/Velox, L4 GPU XGBoost/DDP/DeepSpeed/Ray, `VARIANT` RAG, Cloud DLP + Model Armor, Managed Spark MCP & ADK 2.x; 7 Lectures, 8 Architectures, 6 Cheatsheets, 3 Slide Decks; `308/308` Spark ML URLs) | **25** (`7` modules) | **26** (`5` badges) | [`cheatsheets/README.md`](./apache-spark-ml/cheatsheets/README.md) | `python3 tools/verify_workshop.py apache-spark-ml --strict-docs` |
| **3** | **[`bigquery-ai-ml-bigframes/`](./bigquery-ai-ml-bigframes/README.md)** | `AI.GENERATE`, `AI.IF`/`CLASSIFY`/`SCORE`, `VECTOR_SEARCH`, `TabFM`, `TimesFM 3.0`, `BigFrames` & MLOps | **31** | **32** (`5` badges) | [`cheatsheets/README.md`](./bigquery-ai-ml-bigframes/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-ai-ml-bigframes --strict-docs` |
| **4** | **[`bigquery-graph/`](./bigquery-graph/README.md)** | Zero-Copy `CREATE PROPERTY GRAPH`, ISO GQL, `GRAPH_TABLE`, `GRAPH_EXPAND` & GraphRAG | **20** | **21** (`5` badges) | [`cheatsheets/README.md`](./bigquery-graph/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-graph --strict-docs` |
| **5** | **[`google-adk-basics/`](./google-adk-basics/README.md)** | `google-adk 2.x` Foundations, `FunctionTool`, `AgentTool`, Structured Schemas & Scoped State (`user:`, `app:`, `temp:`) | **18** | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-basics/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-basics --strict-docs` |
| **6** | **[`google-adk-intermediate/`](./google-adk-intermediate/README.md)** | ADK 2.0 `Workflow` Graphs (`FunctionNode`, `AgentNode`, `JoinNode`, `ParallelWorker`), Callbacks & HITL | **15** | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-intermediate/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-intermediate --strict-docs` |
| **7** | **[`google-adk-advanced/`](./google-adk-advanced/README.md)** | Graph Suspension (`RequestInput`), Context Caching/Compaction, `BasePlugin`, `SkillToolset`, `Agent Sandbox`, `Agent Gateway` & `Model Armor` | **23** | **0** (`.py` pkg) | [`cheatsheets/README.md`](./google-adk-advanced/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-advanced --strict-docs` |
| **8** | **[`google-adk-agentcli/`](./google-adk-agentcli/README.md)** | Production Lifecycle with `google-agents-cli` (`scaffold create`, `eval`, `deploy`, `publish`, `observe`) | **9** | **0** (`.py` pkg) | [`cheatsheets/`](./google-adk-agentcli/cheatsheets/agents_cli_cheatsheet.md) | `python3 tools/verify_workshop.py google-adk-agentcli --strict-docs` |
| **9** | **[`agent-platform-mlops/`](./agent-platform-mlops/README.md)** | Traditional MLOps on Gemini Enterprise Agent Platform (`FeatureOnlineStore`, `ScaNN`, `Ray`, `Vizier`, `KFP v2`, `Endpoints`, `Model Monitoring`) | **24** | **25** (`4` badges) | [`cheatsheets/05_cost_finops_pricing.md`](./agent-platform-mlops/cheatsheets/05_cost_finops_pricing.md) | `python3 tools/verify_workshop.py agent-platform-mlops --strict-docs` |
| **10** | **[`model-armor/`](./model-armor/README.md)** | Google Cloud Model Armor Security & Governance (`sanitizeUserPrompt`, `sanitizeModelResponse`, SDP Deidentify, FloorSettings, Exclusions, ADK/Vertex/LangChain/MCP/Apigee/GKE & Live Arena `:8088`) | **24** | **25** (`4` badges) | [`cheatsheets/README.md`](./model-armor/cheatsheets/README.md) | `python3 tools/verify_workshop.py model-armor --strict-docs` |
| **11** | **[`ai-native-harness-engineering/`](./ai-native-harness-engineering/README.md)** | AI-Native Architecture, Progressive Agent Skills (`SKILL.md`), Antigravity Harness (`AGENTS.md`, `20k` Rule Budget, 6-Event `hooks.json`, Sidecars), Dual-Transport `FastMCP` & SpecForge Studio (`:8088`) | **24** | **25** (`4` badges) | [`cheatsheets/01_master_8_primitive_decision_matrix.md`](./ai-native-harness-engineering/cheatsheets/01_master_8_primitive_decision_matrix.md) | `python3 tools/verify_workshop.py ai-native-harness-engineering --strict-docs` |
