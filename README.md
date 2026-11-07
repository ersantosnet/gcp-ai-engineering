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
│   │   ├── 02-grounding-and-notebooklm.md
│   │   ├── 03-python-ml-and-data-standards.md
│   │   └── 04-cloudtop-and-ui-standards.md
│   └── skills/                              # Workspace-scoped skills
│       ├── repo-notebook-creator/           # 5-runtime .ipynb scaffolder & upgrader across 334 notebooks (Apache-2.0, LinkedIn, GCP badges)
│       └── wget-url-extractor/              # GNU wget --spider URL extractor to JSON for NotebookLM
├── _agents/
│   ├── rules.json                           # Antigravity / Jetski rules discovery bridge
│   └── skills.json                          # Antigravity / Jetski skills discovery bridge
├── docs/
│   └── url-manifests/
│       ├── bigquery-docs-urls.json          # 1,453 BigQuery documentation URLs (6 NotebookLM partitions)
│       ├── gemini-enterprise-agent-platform-urls.json # 749 Gemini Enterprise Agent Platform URLs (P1 & P2)
│       ├── gemini-enterprise-docs-urls.json # 1,022 Gemini Enterprise documentation URLs (P1, P2 & P3)
│       ├── harness-skills-mcp-docs-urls.json # 73 Antigravity, Agent Skills (SKILL.md) & MCP specification URLs
│       ├── model-armor-docs-urls.json       # 64 Google Cloud Model Armor documentation URLs (1 consolidated partition)
│       └── spark-ml-docs-urls.json          # 308 Apache Spark ML & PySpark ML URLs (1 consolidated NotebookLM)
├── learning/                                # Applied AI Engineering, One Concept at a Time (21 folders 00–20, 146 5-runtime notebooks)
│   ├── shared/                              # learnkit helpers, linters, link checker, templates & offline LLM fixtures
│   ├── 00-math-for-ai/                      # Vectors/shapes, calculus, entropy/KL, bootstrap/FDR, SVD, float precision & vectorized processing
│   ├── 01-exploratory-data-analysis/        # EDA checklist, transformations, missingness, leakage, text/LLM EDA & data contracts
│   ├── 02-supervised-learning/              # kNN, linear/logistic, trees/boosting, metrics/calibration, CV & LLM routing cascades
│   ├── 03-unsupervised-learning/            # k-means, DBSCAN/HDBSCAN/GMM, PCA/t-SNE/UMAP, anomalies, topic discovery & intent mining
│   ├── 04-gradient-descent/                 # Finite differences, batch/SGD, micrograd autograd, AdamW/Muon, WSD schedules & 8-bug lab
│   ├── 05-deep-learning/                    # NumPy MLP backprop, PyTorch/Keras 3/Flax NNX, ResNets, CNNs, VAEs & ONNX Runtime artifacts
│   ├── 06-attention-and-transformers/       # Scaled dot-product, causal/padding masks, RoPE, TinyGPT, GQA/FlashAttention, MoE & scaling laws
│   ├── 07-tokenization/                     # UTF-8/bytes, BPE from scratch, WordPiece/Unigram/SentencePiece, glitch tokens & context budgets
│   ├── 08-embeddings/                       # PPMI/SVD, Skip-gram Word2Vec, InfoNCE/Matryoshka, Hybrid RRF search, IVF-PQ/HNSW & FineWeb-Edu
│   ├── 09-reinforcement-learning/           # Bandits/LinUCB, MDPs/Bellman, Q-learning/SARSA, DQN, PPO, Bradley–Terry/DPO & RLVR/GRPO
│   ├── 10-nlp-foundations/                  # N-grams/Kneser-Ney, TF-IDF/BM25, BIO NER, modern encoders, hybrid PII redaction & routing
│   ├── 11-llm-internals-and-generation/     # Logit Lens, calibration, temperature/top-p/min-p, KV cache/GQA, CFG/JSON FSM & RULER
│   ├── 12-prompt-and-context-engineering/   # Prompt anatomy, JSON schema/tool loops, coordinate ascent, context packing & cache economics
│   ├── 13-retrieval-augmented-generation/   # Naive RAG, layout/parent-child chunking, HyDE/RRF/MMR, RAG Triad evals, GraphRAG & CRAG
│   ├── 14-evaluation-and-llm-as-judge/      # Eval-driven dev, metrics zoo, position/length-debiased LLM judges, trajectory evals & CI gates
│   ├── 15-fine-tuning-and-post-training/    # Prompting vs RAG vs SFT, completion-only loss masking, LoRA/QLoRA/DoRA, TIES/DARE & evals
│   ├── 16-agents-and-tool-use/              # ReAct loop, parallel tool calling, Episodic/Semantic/Procedural memory, Supervisor/Handoff & MCP/A2A
│   ├── 17-inference-optimization-and-serving/ # TTFT/TPOT roofline, INT8/INT4/LLM.int8(), PagedAttention, speculative decoding & serving economics
│   ├── 18-guardrails-security-and-llmops/   # OWASP threat graph, CaMeL taint tracking, guardrail classifiers, OpenTelemetry GenAI & canary LLMOps
│   ├── 19-dataset-engineering-and-synthetic-data/ # FineWeb curation, additive rubric distillation, Cosmopedia/Evol-Instruct, 13-gram decontam & DPO debiasing
│   ├── 20-multimodal-ai/                    # ViT patchify/CLIP, LLaVA VLM connector, XY-cut document layout, STFT/Mel/CTC speech & ColPali MaxSim
│   └── capstones/                           # 4 cross-folder capstones (nano-ChatGPT, Support Copilot, Ask this repo, BigQuery Analytics)
├── workshops/                               # 11 workshops (188 5-runtime standardized .ipynb notebooks across 7 tracks + 4 ADK packages)
│   ├── ai-native-harness-engineering/       # 6-Module, 24-Lesson AI-Native Architecture, SKILL.md, Antigravity Harness & MCP Curriculum (25 notebooks)
│   ├── agent-platform-mlops/                # 6-Module, 24-Sub-Module Traditional MLOps on Gemini Enterprise Agent Platform Curriculum (25 notebooks)
│   ├── apache-spark-ml/                     # 6-Module, 24-Sub-Module Apache Spark ML & PySpark ML Curriculum (26 notebooks, 308 URLs)
│   ├── bigquery-ai-ml-bigframes/            # 7-Module, 30-Sub-Module BigQuery AI, BQML, Vector Search, BigFrames & MLOps Curriculum (32 notebooks)
│   ├── bigquery-graph/                      # 5-Module, 20-Sub-Module BigQuery Graph (ISO GQL, Semantic Measures & GraphRAG) Curriculum (21 notebooks)
│   ├── machine-learning/                    # 8-Module, 34-Lesson Applied Scikit-Learn 1.9 Curriculum (34 notebooks)
│   ├── model-armor/                         # 6-Module, 24-Lesson Google Cloud Model Armor Security & Governance Curriculum (25 notebooks)
│   ├── google-adk-basics/                   # Foundational Google ADK agents, state, & tools
│   ├── google-adk-intermediate/             # Sequential, Parallel, Loop workflows, callbacks & memory
│   ├── google-adk-advanced/                 # Custom BaseAgent, MCP servers, context engineering & evals
│   └── google-adk-agentcli/                 # Agent CLI production scaffolding & deployment
├── articles/                                # Applied AI Engineering essays & talk companions (articles/README.md)
│   ├── 01-golden-circle-for-ai/             # "The Golden Circle for AI, by Eri Santos": WHY-first context engineering, AGENTS.md, 30-min talk
│   └── 02-collaborative-adversarial-planning/ # "Collaborative Adversarial Planning for AI": multi-agent plan review (CAP), ledger, Antigravity recipe, DIY orchestrator
└── demos/                                       # Production Demos Catalog & Tag Index (demos/README.md)
    ├── personal-ai-coach-todo/                  # [#cost-optimization #serverless-free-tier #pwa #google-adk] StrideAI Life Coach, Habit & Collab To-Do (~$0.08-$0.40/mo)
    ├── adk-model-routing/                       # [#cost-optimization #adk-cost-reduction #latency-optimization] 3 ADK routing patterns (up to 94% savings)
    ├── adk-context-caching/                     # [#cost-optimization #adk-cost-reduction #context-caching] Implicit vs. Explicit ADK caching (up to 90% discount)
    ├── adk-langchain-a2a/                       # [#a2a-interoperability #cross-framework-agents] Bidirectional ADK (:8001) <-> LangChain (:8002) A2A
    ├── adk-subagent-permissions/                # [#zero-trust-security #least-privilege-iam] Tier 0/1/2 Cloud IAM separation & SA impersonation
    ├── adk-tools-showcase/                      # [#tool-engineering #human-in-the-loop] 5 ADK tool paradigms & confirmation guardrails
    ├── ai-writer-books-articles/                # [#multi-agent-orchestration #quality-assurance] SequentialAgent + LoopAgent authoring studio
    └── da-unstructured-insights/                # [#revenue-risk-intelligence #unstructured-analytics] BigQuery AI + Streamlit churn intelligence
```

---

## 1. Workshops Catalog (`workshops/`)

All **334 curriculum and workshop `.ipynb` notebooks** across [`workshops/`](workshops/README.md) (`188` notebooks) and [`learning/`](learning/README.md) (`146` notebooks) are standardized for **5-runtime single-file portability** across **Local `uv`**, **Consumer Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, and **BigQuery Studio** — featuring a collapsed Apache-2.0 `Cell 0` license header, tiered one-click HTML launch badges (`5` badges on BigQuery tracks, `4` badges on Google Cloud / Vertex / Spark / Model Armor / Harness tracks & `learning/` `☁️` labs, `2` badges on CPU-only `machine-learning` & `learning/` CPU/`⚡` labs), clickable **Eri Santos** LinkedIn attribution, and a zero-overhead `Cell 2` (`tags=["setup"]`) environment bootstrap with masked GCP pre-flight.

| Workshop | Path | Description & Key Topics |
| :--- | :--- | :--- |
| **AI-Native Application Architecture, Agent Skills (`SKILL.md`), Antigravity Harness Engineering & MCP Servers** | [`workshops/ai-native-harness-engineering/`](workshops/ai-native-harness-engineering/README.md) | Complete **6-Module, 24-Sub-Module** curriculum (`20` Reference Hub files in `architectures/`, `cheatsheets/`, `lectures/`, `slides/`, `25` 4-badge `.ipynb` notebooks, `72` `.py` scripts, installable `harness_pack/` Antigravity plugin bundle, and **SpecForge AI-Native Architecture Studio** on `127.0.0.1:8088`). Covers 64-token KV prefix cache alignment, grammar-constrained outputs, capability taint tracking, DAG `Workflow` vs. Agent vs. `run_workflow` vs. `swarm` vs. `A2A`/`A2UI (v0.8/v0.9)` ($p^k$ reliability math), 3-tier `SKILL.md` progressive disclosure & ADK `SkillToolset`, Antigravity's 7-level discovery hierarchy & `20,000`-token `defaultRulesBudget`, executable 6-event `hooks.json` handlers, runnable AuxPane UI Sidecars (`sidecar.json` + `agentapi`), dual-transport `FastMCP` (`stdio` + `Streamable HTTP`), 4-way CLI/Skills/MCP benchmarks, Zero-Copy Federated Query Mode, and 8-Primitive Pareto tradeoff optimization. |
| **Google Cloud Model Armor Security & Governance** | [`workshops/model-armor/`](workshops/model-armor/README.md) | Complete **6-Module, 24-Lesson** curriculum (`00_setup/` + `24` hands-on lessons, `20` Reference Hub files in `architectures/`, `cheatsheets/`, `lectures/`, `slides/`, `25` 4-badge `.ipynb` notebooks, 100-point Red-Team vs. Blue-Team Capstone CTF `grade.py`, and Interactive Web Arena on `127.0.0.1:8088`) grounded in all **64 official Model Armor URLs**. Covers `sanitizeUserPrompt`, `sanitizeModelResponse`, Sensitive Data Protection (SDP) inspection & de-identification, hierarchical `FloorSetting`s, exclusion rules, and integrations across Gemini Enterprise, Agent Gateway, ADK, Vertex AI, LangChain, MCP, Apigee, and GKE. |
| **Traditional MLOps on Gemini Enterprise Agent Platform** | [`workshops/agent-platform-mlops/`](workshops/agent-platform-mlops/README.md) | Complete **6-Module, 24-Sub-Module** curriculum (`126` files total: `architectures/`, `cheatsheets/`, `lectures/`, `slides/` + `25` 4-badge `.ipynb` notebooks & `48` `.py` scripts) grounded in **Theme:** `Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference` and `P2: Agent, Session, Memory, Sandbox & RAG REST API Reference`. Covers dual-plane Feature Store (`FeatureOnlineStore` vs Memory Bank vs RAG Engine vs Vector Search 2.0), Sandbox-executed training (`scale/sandbox`) & Model Registry vs Agent Registry, Online Prediction vs Agent Runtime (`reasoningEngines`), continuous drift/quality evaluation (`optimize/evaluation` + `optimize/observability`), Policy Engine & Gateways (`govern/policies`, `govern/gateways`), and Hybrid Predictive-Agentic MLOps pipelines. |
| **Apache Spark ML & PySpark ML (`spark.ml` & `spark.mllib`)** | [`workshops/apache-spark-ml/`](workshops/apache-spark-ml/README.md) | Complete **6-Module, 24-Sub-Module** curriculum grounded 100% in the **308 official URLs** (**Theme:** `Apache Spark ML & PySpark ML — Guides & Python API Reference`). Covers DataFrame `Pipeline` / `Estimator` / `Transformer`, `vector_to_array`, `pyspark.ml.linalg` & `stat`, all 57 `pyspark.ml.feature` extractors/transformers/LSH (`HashingTF`, `IDF`, `Word2Vec`, `TargetEncoder`, `RobustScaler`, `SQLTransformer`, `RFormula`, `PCA`, `MinHashLSH`), `LogisticRegression` / `LinearSVC` / `FMClassifier` / `GBTClassifier` / `MLP`, `GLR` / `AFTSurvivalRegression` / `IsotonicRegression`, `KMeans` / `BisectingKMeans` / `GaussianMixture` / `LDA` / `PIC`, `ALS` recommendations, `FPGrowth` / `PrefixSpan`, `CrossValidator`, `TorchDistributor`, GCP Dataproc Serverless (`F.broadcast()`, `SparkXGBClassifier`), and RDD `pyspark.mllib` migration. Includes `26` 4-badge interactive `.ipynb` notebooks and Dual-Mode `uv` execution (`local[*]` + GCP Dataproc). |
| **BigQuery AI, BQML, Vector Search, BigFrames & MLOps** | [`workshops/bigquery-ai-ml-bigframes/`](workshops/bigquery-ai-ml-bigframes/README.md) | Complete **7-Module, 30-Sub-Module** curriculum grounded 100% in the **193 official URLs** of Documentation Partition `P1` (`BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`). Covers `AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH` (`IVF`/`TREE_AH` + hybrid search), `BOOSTED_TREE`/`ARIMA_PLUS_XREG`/`TimesFM`, `ML.EXPLAIN_PREDICT`, `bigframes.pandas` / `bigframes.ml`, BigLake Iceberg, Apache Spark Stored Procedures, and **Module 07: End-to-End BigQuery MLOps** (`ML.FEATURES_AT_TIME`, `MODEL_TYPE='TRANSFORM_ONLY'`, `MODEL_REGISTRY='VERTEX_AI'`, `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`, Dataform SQLX, and Vertex AI Pipelines). Includes `32` 5-badge (`Open in BigQuery Studio`) `.ipynb` notebooks, `.sql` scripts, and `.py` runners. |
| **BigQuery Graph (ISO GQL, Semantic Measures & GraphRAG)** | [`workshops/bigquery-graph/`](workshops/bigquery-graph/README.md) | Complete **5-Module, 20-Sub-Module** curriculum grounded 100% in the **28 official BigQuery Graph URLs** across Documentation Partitions `P2`, `P5` + the `bigquery-graph` skill. Covers `CREATE PROPERTY GRAPH` DDL, PK/FK join pruning, standalone ISO GQL (`MATCH`, `OPTIONAL MATCH`, `LET`, `FILTER`, `NEXT`), quantified multi-hop paths (`{m, n}`, `TRAIL`, `ACYCLIC`, `ANY SHORTEST`), `GRAPH_TABLE` SQL integration, Semantic Graphs (`MEASURE` + `GRAPH_EXPAND` + `AGG()`), `TO_JSON(p)` visualization, and End-to-End **GraphRAG** (`VECTOR_SEARCH` + `GRAPH_TABLE` + `AI.GENERATE`). Includes `21` 5-badge (`Open in BigQuery Studio`) interactive `.ipynb` notebooks. |
| **Applied Machine Learning (Scikit-Learn 1.9)** | [`workshops/machine-learning/`](workshops/machine-learning/README.md) | Complete **8-Module, 34-Lesson** curriculum grounded in official Scikit-Learn 1.9 documentation. Covers data prep, leakage-free `Pipeline` + `ColumnTransformer`, `.set_output(transform="pandas")`, `TargetEncoder`, `HistGradientBoostingClassifier` / `Regressor`, `TunedThresholdClassifierCV`, `CalibratedClassifierCV`, `HDBSCAN`, `IsolationForest`, and `permutation_importance`. Every lesson includes a `README.md` with official docs links, a standalone `demo.py`, and a 2-badge `demo.ipynb` (`34` notebooks). |
| **Google ADK — Basics** | [`workshops/google-adk-basics/`](workshops/google-adk-basics/README.md) | Foundational Agent Development Kit (ADK) building blocks: single agents, function tools, `BuiltInCodeExecutor`, `GoogleSearchTool`, `VertexAiSearchTool`, structured outputs (`output_schema`), and session state (`state_00_session_state`). |
| **Google ADK — Intermediate** | [`workshops/google-adk-intermediate/`](workshops/google-adk-intermediate/README.md) | Multi-agent orchestration patterns: `SequentialAgent`, `ParallelAgent`, `LoopAgent`, conditional branching, lifecycle callbacks (`before_agent`, `before_model`, `before_tool`), artifacts, and long-term memory services. |
| **Google ADK — Advanced** | [`workshops/google-adk-advanced/`](workshops/google-adk-advanced/README.md) | Advanced agent engineering: custom deterministic orchestration (`BaseAgent`), Model Context Protocol (`MCPToolset` client & custom MCP servers), context caching/compaction, global plugins, task delegation (`AgentTool`), and automated evaluation (`adk eval`). |
| **Google ADK — Agent CLI** | [`workshops/google-adk-agentcli/`](workshops/google-adk-agentcli/README.md) | Scaffolding, packaging, evaluating, and deploying production agents with `agents-cli`. |

---

## Articles & Talks ([`articles/README.md`](articles/README.md))

Long-form essays with talk-ready companions (slide-per-section outline with speaker notes, exercises, and copy-paste templates):

- **[01 — The Golden Circle for AI, by Eri Santos](articles/01-golden-circle-for-ai/README.md)**: why agents need the **WHY** (Purpose + Stakes & End State), why it is *context engineering delivered through the harness*, and why it belongs at the top of `AGENTS.md`. Includes a [30-minute talk outline](articles/01-golden-circle-for-ai/talk-outline.md), [exercises](articles/01-golden-circle-for-ai/exercises.md), and [`AGENTS.md` WHY template](articles/01-golden-circle-for-ai/templates/AGENTS.why-template.md).
- **[02 — Collaborative Adversarial Planning for AI, by Eri Santos](articles/02-collaborative-adversarial-planning/README.md)**: always review a complete 12-section plan (with **regression risk analysis**); be the **chair**, not the rubber stamp; have multiple agents plan independently, cross-review anonymized plans (accept / reject / needs-info ledger), score, rank and iterate to convergence. Includes a [30-minute talk outline](articles/02-collaborative-adversarial-planning/talk-outline.md), [exercises](articles/02-collaborative-adversarial-planning/exercises.md), plan/ledger/prompt templates, and a [DIY orchestrator](articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py) with a no-key `--dry-run`.

---

## 2. End-to-End Demos ([`demos/README.md`](demos/README.md))

See the **[Quick Lookup by Operational Goal & Tag Matrix in `demos/README.md`](demos/README.md#-quick-lookup-by-operational-goal--tag)** to filter demos by FinOps cost reduction, latency optimization, zero-trust IAM, or A2A interoperability.

| Demo Application | Path | Tags (FinOps, Value & Pattern) | Architecture & Capabilities |
| :--- | :--- | :--- | :--- |
| **StrideAI — Personal AI Life Coach & Collaborative To-Do PWA** | [`demos/personal-ai-coach-todo/`](demos/personal-ai-coach-todo/README.md) | `#cost-optimization` `#serverless-free-tier` `#multi-agent-orchestration` `#human-in-the-loop` `#pwa` `#firestore` `#google-adk` | Personal AI Life Coach, "Never Miss Twice" habit engine (`grace_misses_per_week=1`), home/vehicle maintenance radar, peer & SHA-256 capability-link task inbox, two-way Google Calendar sync, and responsive Desktop/Mobile PWA (`:8085`) at `~$0.08–$0.40/mo` on GCP Always Free Tier. |
| **Google ADK — Model Routing (`Rule` / `LLM` / `Semantic`)** | [`demos/adk-model-routing/`](demos/adk-model-routing/README.md) | `#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#model-routing` `#semantic-routing` `#google-adk` | Benchmarks **Rule-Based (`<1ms`)**, **LLM-Based (`500ms+`)**, and **Semantic Vector Routing (`~5ms` via `gemini-embedding-001`)** across `gemini-2.5-flash-lite`, `flash`, and `pro` for up to **94% input token cost savings**. |
| **Google ADK — Context Caching (`Implicit` vs. `Explicit`)** | [`demos/adk-context-caching/`](demos/adk-context-caching/README.md) | `#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#context-caching` `#ttft-reduction` `#google-adk` | Benchmarks **Uncached** vs. **Gemini Implicit Caching** (up to **90% cached token discount**) vs. **ADK Explicit Caching** (`ContextCacheConfig` & `CachedContent` with `60-min` TTL) to minimize token spend and TTFT on large corpora. |
| **Bidirectional Google ADK ↔ LangChain A2A Interop** | [`demos/adk-langchain-a2a/`](demos/adk-langchain-a2a/README.md) | `#a2a-interoperability` `#cross-framework-agents` `#architecture-integration` `#microservice-agents` `#google-adk` `#langchain` | Bidirectional cross-framework communication (`ADK :8001 <-> LangChain :8002`) over open **Agent2Agent (A2A)** JSON-RPC (`message/send`) backed by a synthetic SQLite e-commerce dataset and Live A2A Inspector Web UI (`:8080`). |
| **Google ADK — Tiered Sub-Agent IAM Permissions** | [`demos/adk-subagent-permissions/`](demos/adk-subagent-permissions/README.md) | `#zero-trust-security` `#least-privilege-iam` `#access-governance` `#service-account-impersonation` `#a2a-interoperability` `#gemini-enterprise` `#google-adk` | Enforces 3-tier Cloud IAM separation (`Tier 0` root router with `0` data access delegating to `Tier 1` read-only and `Tier 2` read/write sub-agents) via Service Account Impersonation or Multi-Engine A2A (`AGENT_IDENTITY`). |
| **Google ADK — 5 Tool Engineering Paradigms Showcase** | [`demos/adk-tools-showcase/`](demos/adk-tools-showcase/README.md) | `#tool-engineering` `#human-in-the-loop` `#operational-safety` `#agent-extensibility` `#stateful-tools` `#google-adk` | Side-by-side reference implementation of `FunctionTool`, stateful `ToolContext`, `AgentTool` specialist delegation, confirmation-gated `LongRunningFunctionTool`, and dynamic `BaseToolset`. |
| **AI Writer — Books & Articles Studio** | [`demos/ai-writer-books-articles/`](demos/ai-writer-books-articles/README.md) | `#multi-agent-orchestration` `#quality-assurance` `#iterative-refinement` `#content-automation` `#sequential-loop-workflow` `#bounded-token-loop` `#google-adk` | Multi-agent editorial pipeline built with Google ADK (`SequentialAgent` + iterative critique/revision `LoopAgent` with `exit_loop`) for researching, outlining, drafting, and fact-checking long-form articles and book chapters. |
| **Unstructured Customer & Revenue Insights** | [`demos/da-unstructured-insights/`](demos/da-unstructured-insights/README.md) | `#revenue-risk-intelligence` `#unstructured-analytics` `#zero-etl-ai` `#cost-effective-analytics` `#vector-search` `#bigquery-ai` `#streamlit` | End-to-end data & AI analytics application combining **BigQuery AI** (`AI.GENERATE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`) with an interactive **Streamlit** dashboard to detect churn risk and product defects. |

---

## 3. Agentic Engineering Rules & Workspace Skills

This repository enforces a structured **Agentic Engineering & Grounding Protocol** defined in [`GEMINI.md`](GEMINI.md), [`AGENTS.md`](AGENTS.md), and [`.gemini/rules/`](.gemini/rules/):

1. **Plan-Before-Execution & Granular Phased Testing ([`01-agentic-workflow-and-planning.md`](.gemini/rules/01-agentic-workflow-and-planning.md)):**
   - Agents ask clarifying questions before planning, freely run read-only diagnostics or `scratch/` scripts to verify assumptions, and produce an **8-part implementation plan** with a **Test Plan at the end of every phase**.
   - Plans are never executed without explicit approval unless requested in the same prompt.
2. **3-Tier Grounding Hierarchy ([`02-grounding-and-notebooklm.md`](.gemini/rules/02-grounding-and-notebooklm.md)):**
   - **Tier 1:** **NotebookLM** (via the `NotebookLM` skill) → **Tier 2:** **Official Documentation / Web Search** → **Tier 3:** **Pre-Training Memory**.
   - Every plan includes a **Source Attribution & Grounding Status** block and displays a prominent warning banner if NotebookLM authentication is unavailable.
3. **Workspace Skills — `wget-url-extractor` & `repo-notebook-creator` ([`.gemini/skills/`](.gemini/skills/)):**
   - **[`wget-url-extractor/SKILL.md`](.gemini/skills/wget-url-extractor/SKILL.md):** Extracts all sub-page URLs from any documentation base URL (such as `https://docs.cloud.google.com/bigquery/docs/`) using **GNU `wget --spider`** recursive crawling and writes a clean, deduplicated `.json` manifest pre-partitioned into 300-URL chunks for creating NotebookLM notebooks:
     ```bash
     python3 .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py \
       --url "https://docs.cloud.google.com/bigquery/docs/" \
       --output "docs/url-manifests/bigquery-docs-urls.json"
     ```
   - **[`repo-notebook-creator/SKILL.md`](.gemini/skills/repo-notebook-creator/SKILL.md):** Scaffolds and upgrades all **334 `.ipynb` notebooks** across `learning/` (`146`), `workshops/` (`188`), and `demos/` for **5-runtime single-file portability** (`Local uv`, `Consumer Google Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `BigQuery Studio`) with collapsed Apache-2.0 `Cell 0` license headers, clickable **Eri Santos** LinkedIn attribution, tiered one-click launch badges (`5` / `4` / `2`), `Cell 2` (`tags=["setup"]`) environment bootstrap & masked GCP pre-flight, and `Q1`–`Q17` validation.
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
