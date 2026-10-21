# 🎓 GCP AI Engineering Workshops (`workshops/`)

This directory contains **11 hands-on, production-grade AI & ML engineering workshops** covering **AI-Native Application Architecture, Agent Skills (`SKILL.md`), Google Antigravity Harness Engineering & MCP Servers**, **Scikit-Learn 1.9**, **Apache Spark 4.0 ML**, **BigQuery AI / BQML / BigFrames**, **BigQuery Graph (ISO GQL)**, **Traditional MLOps on Gemini Enterprise Agent Platform**, **Google Cloud Model Armor**, and the **Google Agent Development Kit (ADK 2.x + Agents CLI)** curriculum.

---

## 🗺️ Cross-Workshop Learning Path & Track Map

```mermaid
flowchart TD
    subgraph T1["Track 1: Data & Classical ML Foundations"]
        ML["1. machine-learning<br/>(Scikit-Learn 1.9 • 8 Modules / 34 Lessons)"]
        SPARK["2. apache-spark-ml<br/>(PySpark 4.0 ML & Connect • 6 Modules / 25 Lessons)"]
        ML --> SPARK
    end

    subgraph T2["Track 2: Warehouse AI & Graph Analytics"]
        BQAI["3. bigquery-ai-ml-bigframes<br/>(BigQuery AI, BQML, TabFM, TimesFM 3.0 & BigFrames • 7 Modules / 31 Lessons)"]
        BQG["4. bigquery-graph<br/>(ISO GQL, SQL/PGQ, Semantic Graphs & GraphRAG • 5 Modules / 20 Lessons)"]
        BQAI --> BQG
    end

    subgraph T3["Track 3: Google ADK 2.x & Agentic Systems"]
        ADKB["5. google-adk-basics<br/>(Agents, Tools, Schemas & Scoped State • 18 Lessons)"]
        ADKI["6. google-adk-intermediate<br/>(Workflow Graphs, Callbacks, Routing & HITL • 15 Lessons)"]
        ADKA["7. google-adk-advanced<br/>(Suspension, Caching, Plugins, Skills, Sandbox, Gateway & Model Armor • 23 Lessons)"]
        ADKC["8. google-adk-agentcli<br/>(agents-cli Scaffold, Eval, Deploy, Publish & Observe • 9 Modules)"]
        ADKB --> ADKI --> ADKA --> ADKC
    end

    subgraph T4["Track 4: Enterprise Platform MLOps"]
        MLOPS["9. agent-platform-mlops<br/>(Feature Store, Vector Search, Ray/Vizier, KFP v2, Endpoints & Monitoring • 6 Modules / 24 Lessons)"]
    end

    ML --> MLOPS
    BQAI --> MLOPS
    ADKA --> MLOPS
```

---

## 📚 Workshop Catalog & Verification Commands

Every workshop is 100% verifiable offline via the unified repository verification runner (`python3 tools/verify_workshop.py <workshop-name> --strict-docs`):

| # | Workshop Directory | Focus Area | Lessons / Sub-Modules | Reference Cheatsheet | Unified Verification Command |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **1** | **[`machine-learning/`](./machine-learning/README.md)** | Applied Tabular ML, Leakage-Free Pipelines, Calibration, Explainability & `.skops` (`scikit-learn 1.9`) | **34** | [`cheatsheets/README.md`](./machine-learning/cheatsheets/README.md) | `python3 tools/verify_workshop.py machine-learning --strict-docs` |
| **2** | **[`apache-spark-ml/`](./apache-spark-ml/README.md)** | Distributed Feature Engineering, `pyspark.ml.Pipeline`, Spark Connect ML & Dataproc Serverless (`PySpark 4.0+`) | **25** | [`cheatsheets/README.md`](./apache-spark-ml/cheatsheets/README.md) | `python3 tools/verify_workshop.py apache-spark-ml --strict-docs` |
| **3** | **[`bigquery-ai-ml-bigframes/`](./bigquery-ai-ml-bigframes/README.md)** | `AI.GENERATE`, `AI.IF`/`CLASSIFY`/`SCORE`, `VECTOR_SEARCH`, `TabFM`, `TimesFM 3.0`, `BigFrames` & MLOps | **31** | [`cheatsheets/README.md`](./bigquery-ai-ml-bigframes/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-ai-ml-bigframes --strict-docs` |
| **4** | **[`bigquery-graph/`](./bigquery-graph/README.md)** | Zero-Copy `CREATE PROPERTY GRAPH`, ISO GQL, `GRAPH_TABLE`, `GRAPH_EXPAND` & GraphRAG | **20** | [`cheatsheets/README.md`](./bigquery-graph/cheatsheets/README.md) | `python3 tools/verify_workshop.py bigquery-graph --strict-docs` |
| **5** | **[`google-adk-basics/`](./google-adk-basics/README.md)** | `google-adk 2.x` Foundations, `FunctionTool`, `AgentTool`, Structured Schemas & Scoped State (`user:`, `app:`, `temp:`) | **18** | [`cheatsheets/README.md`](./google-adk-basics/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-basics --strict-docs` |
| **6** | **[`google-adk-intermediate/`](./google-adk-intermediate/README.md)** | ADK 2.0 `Workflow` Graphs (`FunctionNode`, `AgentNode`, `JoinNode`, `ParallelWorker`), Callbacks & HITL | **15** | [`cheatsheets/README.md`](./google-adk-intermediate/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-intermediate --strict-docs` |
| **7** | **[`google-adk-advanced/`](./google-adk-advanced/README.md)** | Graph Suspension (`RequestInput`), Context Caching/Compaction, `BasePlugin`, `SkillToolset`, `Agent Sandbox`, `Agent Gateway` & `Model Armor` | **23** | [`cheatsheets/README.md`](./google-adk-advanced/cheatsheets/README.md) | `python3 tools/verify_workshop.py google-adk-advanced --strict-docs` |
| **8** | **[`google-adk-agentcli/`](./google-adk-agentcli/README.md)** | Production Lifecycle with `google-agents-cli` (`scaffold create`, `eval`, `deploy`, `publish`, `observe`) | **9** | [`cheatsheets/`](./google-adk-agentcli/cheatsheets/agents_cli_cheatsheet.md) | `python3 tools/verify_workshop.py google-adk-agentcli --strict-docs` |
| **9** | **[`agent-platform-mlops/`](./agent-platform-mlops/README.md)** | Traditional MLOps on Gemini Enterprise Agent Platform (`FeatureOnlineStore`, `ScaNN`, `Ray`, `Vizier`, `KFP v2`, `Endpoints`, `Model Monitoring`) | **24** | [`cheatsheets/05_cost_finops_pricing.md`](./agent-platform-mlops/cheatsheets/05_cost_finops_pricing.md) | `python3 tools/verify_workshop.py agent-platform-mlops --strict-docs` |
| **10** | **[`model-armor/`](./model-armor/README.md)** | Google Cloud Model Armor Security & Governance (`sanitizeUserPrompt`, `sanitizeModelResponse`, SDP Deidentify, FloorSettings, Exclusions, ADK/Vertex/LangChain/MCP/Apigee/GKE & Live Arena `:8088`) | **24** | [`cheatsheets/README.md`](./model-armor/cheatsheets/README.md) | `python3 tools/verify_workshop.py model-armor --strict-docs` |
| **11** | **[`ai-native-harness-engineering/`](./ai-native-harness-engineering/README.md)** | AI-Native Architecture, Progressive Agent Skills (`SKILL.md`), Antigravity Harness (`AGENTS.md`, `20k` Rule Budget, 6-Event `hooks.json`, Sidecars), Dual-Transport `FastMCP` & SpecForge Studio (`:8088`) | **24** | [`cheatsheets/01_master_8_primitive_decision_matrix.md`](./ai-native-harness-engineering/cheatsheets/01_master_8_primitive_decision_matrix.md) | `python3 tools/verify_workshop.py ai-native-harness-engineering --strict-docs` |
