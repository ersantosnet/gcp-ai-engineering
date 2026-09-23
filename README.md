# GCP AI Engineering — Workshops, Production Demos & Agentic Engineering

A comprehensive mono-repository of hands-on **Machine Learning**, **Google Agent Development Kit (ADK)**, and **BigQuery AI / Vertex AI** workshops, production-grade reference architectures, and **Agentic Engineering** workflows on Google Cloud.

---

## Repository Architecture

```text
gcp-ai-engineering/
├── GEMINI.md                                # Root Gemini context & modular rule imports
├── AGENTS.md                                # Open vendor-neutral AI agent specification
├── .gemini/
│   ├── rules/                               # Modular Markdown rules (auto-loaded by agents)
│   │   ├── 01-agentic-workflow-and-planning.md
│   │   ├── 02-grounding-and-Documentation Theme.md
│   │   ├── 03-python-ml-and-data-standards.md
│   │   └── 04-cloudtop-and-ui-standards.md
│   └── skills/                              # Workspace-scoped skills
│       └── wget-url-extractor/              # GNU wget --spider URL extractor to JSON for Documentation Theme
├── _agents/
│   ├── rules.json                           # Antigravity / Jetski rules discovery bridge
│   └── skills.json                          # Antigravity / Jetski skills discovery bridge
├── docs/
│   └── url-manifests/
│       ├── bigquery-docs-urls.json          # 1,453 BigQuery documentation URLs (6 Documentation Theme partitions)
│       ├── gemini-enterprise-agent-platform-urls.json # 749 Gemini Enterprise Agent Platform URLs (P1 & P2)
│       └── spark-ml-docs-urls.json          # 308 Apache Spark ML & PySpark ML URLs (1 consolidated Documentation Theme)
├── workshops/
│   ├── agent-platform-mlops/                # 6-Module, 24-Sub-Module Traditional MLOps on Gemini Enterprise Agent Platform Curriculum
│   ├── apache-spark-ml/                     # 6-Module, 24-Sub-Module Apache Spark ML & PySpark ML Curriculum (308 URLs)
│   ├── bigquery-ai-ml-bigframes/            # 7-Module, 30-Sub-Module BigQuery AI, BQML, Vector Search, BigFrames & MLOps Curriculum
│   ├── bigquery-graph/                      # 5-Module, 20-Sub-Module BigQuery Graph (ISO GQL, Semantic Measures & GraphRAG) Curriculum
│   ├── machine-learning/                    # 8-Module, 33-Lesson Applied Scikit-Learn 1.9 Curriculum
│   ├── google-adk-basics/                   # Foundational Google ADK agents, state, & tools
│   ├── google-adk-intermediate/             # Sequential, Parallel, Loop workflows, callbacks & memory
│   ├── google-adk-advanced/                 # Custom BaseAgent, MCP servers, context engineering & evals
│   └── google-adk-agentcli/                 # Agent CLI production scaffolding & deployment
└── demos/
    ├── ai-writer-books-articles/            # Multi-agent book & article authoring studio (ADK)
    └── da-unstructured-insights/            # BigQuery AI unstructured customer & revenue risk analytics
```

---

## 1. Workshops Catalog (`workshops/`)

| Workshop | Path | Description & Key Topics |
| :--- | :--- | :--- |
| **Traditional MLOps on Gemini Enterprise Agent Platform** | [`workshops/agent-platform-mlops/`](workshops/agent-platform-mlops/README.md) | Complete **6-Module, 24-Sub-Module** curriculum (`126` files total: `architectures/`, `cheatsheets/`, `lectures/`, `slides/` + `25` `.ipynb` notebooks & `48` `.py` scripts) grounded in **Theme:** `Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference` and `P2: Agent, Session, Memory, Sandbox & RAG REST API Reference`. Covers dual-plane Feature Store (`FeatureOnlineStore` vs Memory Bank vs RAG Engine vs Vector Search 2.0), Sandbox-executed training (`scale/sandbox`) & Model Registry vs Agent Registry, Online Prediction vs Agent Runtime (`reasoningEngines`), continuous drift/quality evaluation (`optimize/evaluation` + `optimize/observability`), Policy Engine & Gateways (`govern/policies`, `govern/gateways`), and Hybrid Predictive-Agentic MLOps pipelines. |
| **Apache Spark ML & PySpark ML (`spark.ml` & `spark.mllib`)** | [`workshops/apache-spark-ml/`](workshops/apache-spark-ml/README.md) | Complete **6-Module, 24-Sub-Module** curriculum grounded 100% in the **308 official URLs** (**Theme:** `Apache Spark ML & PySpark ML — Guides & Python API Reference`). Covers DataFrame `Pipeline` / `Estimator` / `Transformer`, `vector_to_array`, `pyspark.ml.linalg` & `stat`, all 57 `pyspark.ml.feature` extractors/transformers/LSH (`HashingTF`, `IDF`, `Word2Vec`, `TargetEncoder`, `RobustScaler`, `SQLTransformer`, `RFormula`, `PCA`, `MinHashLSH`), `LogisticRegression` / `LinearSVC` / `FMClassifier` / `GBTClassifier` / `MLP`, `GLR` / `AFTSurvivalRegression` / `IsotonicRegression`, `KMeans` / `BisectingKMeans` / `GaussianMixture` / `LDA` / `PIC`, `ALS` recommendations, `FPGrowth` / `PrefixSpan`, `CrossValidator`, `TorchDistributor`, GCP Dataproc Serverless (`F.broadcast()`, `SparkXGBClassifier`), and RDD `pyspark.mllib` migration. Includes 25 interactive `.ipynb` notebooks and Dual-Mode `uv` execution (`local[*]` + GCP Dataproc). |
| **BigQuery AI, BQML, Vector Search, BigFrames & MLOps** | [`workshops/bigquery-ai-ml-bigframes/`](workshops/bigquery-ai-ml-bigframes/README.md) | Complete **7-Module, 30-Sub-Module** curriculum grounded 100% in the **193 official URLs** of Documentation Partition `P1` (`BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`). Covers `AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH` (`IVF`/`TREE_AH` + hybrid search), `BOOSTED_TREE`/`ARIMA_PLUS_XREG`/`TimesFM`, `ML.EXPLAIN_PREDICT`, `bigframes.pandas` / `bigframes.ml`, BigLake Iceberg, Apache Spark Stored Procedures, and **Module 07: End-to-End BigQuery MLOps** (`ML.FEATURES_AT_TIME`, `MODEL_TYPE='TRANSFORM_ONLY'`, `MODEL_REGISTRY='VERTEX_AI'`, `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`, Dataform SQLX, and Vertex AI Pipelines). Every sub-module includes `README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, and `exercise_and_solution.sql`. |
| **BigQuery Graph (ISO GQL, Semantic Measures & GraphRAG)** | [`workshops/bigquery-graph/`](workshops/bigquery-graph/README.md) | Complete **5-Module, 20-Sub-Module** curriculum grounded 100% in the **28 official BigQuery Graph URLs** across Documentation Partitions `P2`, `P5` + the `bigquery-graph` skill. Covers `CREATE PROPERTY GRAPH` DDL, PK/FK join pruning, standalone ISO GQL (`MATCH`, `OPTIONAL MATCH`, `LET`, `FILTER`, `NEXT`), quantified multi-hop paths (`{m, n}`, `TRAIL`, `ACYCLIC`, `ANY SHORTEST`), `GRAPH_TABLE` SQL integration, Semantic Graphs (`MEASURE` + `GRAPH_EXPAND` + `AGG()`), `TO_JSON(p)` visualization, and End-to-End **GraphRAG** (`VECTOR_SEARCH` + `GRAPH_TABLE` + `AI.GENERATE`). Includes 21 interactive `demo.ipynb` notebooks. |
| **Applied Machine Learning (Scikit-Learn 1.9)** | [`workshops/machine-learning/`](workshops/machine-learning/README.md) | Complete **8-Module, 33-Lesson** curriculum grounded in official Scikit-Learn 1.9 documentation. Covers data prep, leakage-free `Pipeline` + `ColumnTransformer`, `.set_output(transform="pandas")`, `TargetEncoder`, `HistGradientBoostingClassifier` / `Regressor`, `TunedThresholdClassifierCV`, `CalibratedClassifierCV`, `HDBSCAN`, `IsolationForest`, and `permutation_importance`. Every lesson includes a `README.md` with official docs links, a standalone `demo.py`, and an executed `demo.ipynb`. |
| **Google ADK — Basics** | [`workshops/google-adk-basics/`](workshops/google-adk-basics/README.md) | Foundational Agent Development Kit (ADK) building blocks: single agents, function tools, `BuiltInCodeExecutor`, `GoogleSearchTool`, `VertexAiSearchTool`, structured outputs (`output_schema`), and session state (`state_00_session_state`). |
| **Google ADK — Intermediate** | [`workshops/google-adk-intermediate/`](workshops/google-adk-intermediate/README.md) | Multi-agent orchestration patterns: `SequentialAgent`, `ParallelAgent`, `LoopAgent`, conditional branching, lifecycle callbacks (`before_agent`, `before_model`, `before_tool`), artifacts, and long-term memory services. |
| **Google ADK — Advanced** | [`workshops/google-adk-advanced/`](workshops/google-adk-advanced/README.md) | Advanced agent engineering: custom deterministic orchestration (`BaseAgent`), Model Context Protocol (`MCPToolset` client & custom MCP servers), context caching/compaction, global plugins, task delegation (`AgentTool`), and automated evaluation (`adk eval`). |
| **Google ADK — Agent CLI** | [`workshops/google-adk-agentcli/`](workshops/google-adk-agentcli/README.md) | Scaffolding, packaging, evaluating, and deploying production agents with `agents-cli`. |

---

## 2. End-to-End Demos (`demos/`)

| Demo Application | Path | Architecture & Capabilities |
| :--- | :--- | :--- |
| **AI Writer — Books & Articles Studio** | [`demos/ai-writer-books-articles/`](demos/ai-writer-books-articles/) | Multi-agent editorial pipeline built with Google ADK (`SequentialAgent` + iterative critique/revision `LoopAgent`) for researching, outlining, drafting, and fact-checking long-form technical articles and book chapters. |
| **Unstructured Customer & Revenue Insights** | [`demos/da-unstructured-insights/`](demos/da-unstructured-insights/README.md) | End-to-end data & AI analytics application combining **BigQuery AI** (`AI.GENERATE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`) with an interactive **Streamlit** dashboard to detect churn risk and product defects across support tickets, call transcripts, and CRM telemetry. |

---

## 3. Agentic Engineering Rules & Workspace Skills

This repository enforces a structured **Agentic Engineering & Grounding Protocol** defined in [`GEMINI.md`](GEMINI.md), [`AGENTS.md`](AGENTS.md), and [`.gemini/rules/`](.gemini/rules/):

1. **Plan-Before-Execution & Granular Phased Testing ([`01-agentic-workflow-and-planning.md`](.gemini/rules/01-agentic-workflow-and-planning.md)):**
   - Agents ask clarifying questions before planning, freely run read-only diagnostics or `scratch/` scripts to verify assumptions, and produce an **8-part implementation plan** with a **Test Plan at the end of every phase**.
   - Plans are never executed without explicit approval unless requested in the same prompt.
2. **3-Tier Grounding Hierarchy ([`02-grounding-and-Documentation Theme.md`](.gemini/rules/02-grounding-and-Documentation Theme.md)):**
   - **Tier 1:** **Documentation Theme** (via the `Documentation Theme` skill) → **Tier 2:** **Official Documentation / Web Search** → **Tier 3:** **Pre-Training Memory**.
   - Every plan includes a **Source Attribution & Grounding Status** block and displays a prominent warning banner if Documentation Theme authentication is unavailable.
3. **Workspace Skill — `wget-url-extractor` ([`.gemini/skills/wget-url-extractor/SKILL.md`](.gemini/skills/wget-url-extractor/SKILL.md)):**
   - Extracts all sub-page URLs from any documentation base URL (such as `https://docs.cloud.google.com/bigquery/docs/`) using **GNU `wget --spider`** recursive crawling and writes a clean, deduplicated `.json` manifest pre-partitioned into 300-URL chunks for creating Documentation Theme notebooks:
     ```bash
     python3 .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py \
       --url "https://docs.cloud.google.com/bigquery/docs/" \
       --output "docs/url-manifests/bigquery-docs-urls.json"
     ```
4. **Cloudtop, VS Code & UI Standards ([`04-cloudtop-and-ui-standards.md`](.gemini/rules/04-cloudtop-and-ui-standards.md)):**
   - Designed for **Cloudtop + VS Code Remote SSH** automated port forwarding (`127.0.0.1` on unprivileged ports `8000`–`8999`, `5173`, `8501`).
   - Strictly prohibits blocking browser native alerts (`window.alert()`, `window.confirm()`, `window.prompt()`) in favor of non-blocking toast notifications, inline banners, or accessible modals.

---

## 4. Quickstart

### Running the Machine Learning Workshop (`workshops/machine-learning/`)
```bash
# Run any lesson script using the uv virtual environment
workshops/machine-learning/.venv/bin/python \
  workshops/machine-learning/04-pipelines-and-column-transformers/03-pandas-output-and-set-config/demo.py
```

### Running Google ADK Agents (`workshops/google-adk-*`)
```bash
# Launch the interactive ADK Web UI (auto-forwarded by VS Code on port 8000)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000
```
