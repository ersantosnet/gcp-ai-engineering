# AGENTS.md — AI Coding Agent Instructions (`gcp-ai-engineering`)

This document follows the open [`AGENTS.md`](https://agents.md/) vendor-neutral specification and provides workspace-level instructions, architectural rules, and skill pointers for all AI coding agents operating in `gcp-ai-engineering`.

## Why (read this first)

### Purpose
- We are building: a public, hands-on Applied AI Engineering curriculum (`learning/`), workshops (`workshops/`), demos (`demos/`), and talks (`articles/`) so that learners can learn, teach, and demo Google Cloud AI with confidence.
- Context: teaching & customer-demo material authored by Eri Santos, published on public GitHub.

### Stakes & End State
- Public repo: anything committed is world-readable, so zero secrets, credentials, or customer data, ever (see §4).
- Accuracy: learners and customers copy this code, so APIs must be grounded (NotebookLM → official docs → memory) and runnable, never hallucinated.
- Portability: learners use different environments, so notebooks must run on all 5 runtimes (Local `uv`, Colab, Colab Enterprise, Vertex AI Workbench, BigQuery Studio).
- Trade-off priorities: correctness > teachability/clarity > portability > brevity > polish.
- Non-goals: production hardening of demos (they are teaching artifacts; label shortcuts clearly instead).
- When in doubt: plan first and ask (see `.gemini/rules/01-agentic-workflow-and-planning.md`); prefer the clearer explanation over the cleverer code.

---

## 1. Modular Rule Files (`.gemini/rules/*.md`)

All detailed workspace rules live in [`.gemini/rules/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/) and are auto-loaded via [`GEMINI.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/GEMINI.md) and [`_agents/rules.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/_agents/rules.json):

| Rule File | Scope & Enforcement |
| :--- | :--- |
| [`.gemini/rules/01-agentic-workflow-and-planning.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/01-agentic-workflow-and-planning.md) | Pre-plan clarifying questions, autonomous read-only + `scratch/` script exploration, strict approval gate, and mandatory 8-part granular phased plan format (with per-phase Test Plans). |
| [`.gemini/rules/02-grounding-and-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02-grounding-and-notebooklm.md) | 3-Tier Grounding Hierarchy (**Tier 1: NotebookLM + Installed Library Source Precedence** → **Tier 2: Official Docs / Web Search** → **Tier 3: Pre-Training Memory**), core domain NotebookLM registries (Scikit-Learn, BigQuery & Data Governance, Apache Spark 4.2 `P1`–`P3` [Core/Connect/Streaming/PySpark, Spark SQL, Spark ML], Gemini Enterprise & Agent Platform `P1`–`P4`, ADK, Model Armor, Harness/MCP, and Data Agent Kit), mandatory Source Attribution block, and `> [!WARNING] NotebookLM Grounding Unavailable` banner. |
| [`.gemini/rules/02b-cloud-security-spark-and-github-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02b-cloud-security-spark-and-github-notebooklm.md) | Extended domain NotebookLM registries (kept `< 24 KB` per file): Google Cloud Security (`P1`–`P5`), Managed Service for Apache Spark & Open Lakehouse (`P1`, `P2`, `Lakehouse`, `Iceberg`, `Delta`), Google Cloud GitHub Repositories & Applied AI Blueprints (`P1`–`P7` across 16 official `GoogleCloudPlatform` / `google` repositories), and Multi-Cloud Databricks (`AWS`, `GCP`, `SAP`, `Azure`). |
| [`.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md) | Extended domain NotebookLM registries (kept `< 24 KB` per file): Google Cloud AI & ML (`P1`–`P4`: Colab Enterprise, Cloud Run/GKE AI, MCP, Gemini Cloud, AI Hypercomputer/TPU, Vertex AI Search, Document AI, EKG, Speech/Language/Translation/Vision/Video), Google Cloud Data Analytics (`P1`–`P5`: Dataflow, Pub/Sub, Managed Kafka, Cloud Composer/Airflow, Orchestration Pipelines, Dataform, Datastream, Data Fusion, Storage Transfer, Looker), Google Cloud Knowledge Catalog (`31534877-58f0-42f5-a70b-928ed3e6ec61`, `484` sources), and Google ADK 2.x (`adk.dev` & `google/adk-python` `P1`–`P4`, `1,731` sources). |
| [`.gemini/rules/03-python-ml-and-data-standards.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/03-python-ml-and-data-standards.md) | `uv` package/environment management, Scikit-Learn 1.9 leakage-free `Pipeline` + `ColumnTransformer` standards, official doc link tables in lesson `README.md`s, and Google ADK conventions. |
| [`.gemini/rules/04-cloudtop-and-ui-standards.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/04-cloudtop-and-ui-standards.md) | Cloudtop + VS Code automated port forwarding (`127.0.0.1` on explicit ports), headless `matplotlib` in CLI scripts, and strict prohibition of native browser alerts (`window.alert`, `window.confirm`, `window.prompt`). |

---

## 2. Workspace Skills (`.gemini/skills/` & `_agents/skills.json`)

| Skill Name | Skill Path | Purpose |
| :--- | :--- | :--- |
| **`repo-notebook-creator`** | [`.gemini/skills/repo-notebook-creator/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/repo-notebook-creator/SKILL.md) | Scaffolds, upgrades, and validates all `334` `.ipynb` notebooks (`188` in `workshops/` + `146` in `learning/` and `learning/.authoring/*.py` percent sources) across `learning/`, `workshops/`, and `demos/` via [`scaffold_notebook.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py) for **5-runtime single-file portability** (`Local uv`, `Consumer Google Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `BigQuery Studio`), enforcing collapsed Apache-2.0 `Cell 0` license headers, single clickable `Eri Santos` + LinkedIn attribution (`Cell 1`), tiered launch badges (`5` / `4` / `2`), `Cell 2` (`tags=["setup"]`) environment bootstrap & `COLAB_ENTERPRISE`-guarded masked GCP pre-flight, and `Q1`–`Q17` + `tools/check_notebooks.py` gates. |
| **`wget-url-extractor`** | [`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md) | Crawls any target documentation base URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) using GNU `wget --spider` recursive crawling ([`extract_urls_wget.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py)) and outputs a clean, deduplicated `.json` URL manifest pre-partitioned for NotebookLM creation. |
| **`notebooklm`** *(Global)* | [`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md) | Queries existing NotebookLM notebooks (`notebooklm list`, `notebooklm ask`) and creates/populates new NotebookLM notebooks from extracted URL manifests. |

---

## 3. Repository Structure & Commands

- **Applied AI Engineering Curriculum ([`learning/`](learning/README.md) — `146` 5-Runtime Standardized Notebooks):**
  - [`learning/README.md`](learning/README.md) & [`learning/roadmap.md`](learning/roadmap.md) — Concept-by-concept Applied AI Engineering curriculum (**👀 See → 🛠️ Build → 💥 Break → 🏭 Apply → ☁️ Scale**) across all 21 folders (`00-math-for-ai` through `20-multimodal-ai`, `146` notebooks total; **334 notebooks repository-wide** with `workshops/`), [`learning/capstones/`](learning/capstones/README.md), and [`learning/shared/learnkit/`](learning/shared/learnkit/). Every notebook features 5-runtime launch badges (`2` badges on `126` CPU/`⚡` labs, `4` badges on `20` `☁️ scale_on_gcp` labs) and `find_spec("learnkit")` + `tempfile.gettempdir()` remote bootstrap. Folders `01`–`20` each include 3 standalone ⚡ express notebooks (60 ⚡ notebooks total, verified with Q17 `--run-express-isolated`), full from-scratch NumPy/PyTorch builds with library parity assertions, runnable challenge & mini-project solutions, and 1 ☁️ Google Cloud scale notebook (`00-math-for-ai` provides 7 self-contained math primer notebooks).
- **Workshops (`workshops/` — `188` 5-Runtime Standardized Notebooks Across 7 Tracks + 4 ADK Packages):**
  - [`workshops/agent-platform-mlops/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/) — 6-Module, 24-Sub-Module Traditional MLOps on Gemini Enterprise Agent Platform curriculum (with `architectures/`, `cheatsheets/`, `lectures/`, `slides/` + `25` 4-badge `.ipynb` notebooks & 48 `.py` scripts) grounded in NotebookLM Partitions `P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`), `P2` (`4c2513f7-3c12-47ec-8328-447594171368`), `P3` (`0bece45c-d86a-4e9d-a4e7-8bb147a23f7d`), and `P4` (`0dbe592f-049e-433a-bbc2-3192d2c8dd2c`).
  - [`workshops/apache-spark-ml/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/apache-spark-ml/) — 6-Module, 24-Sub-Module Apache Spark ML & PySpark ML (`pyspark.ml` & `pyspark.mllib`) curriculum (`26` 4-badge `.ipynb` notebooks) grounded in consolidated NotebookLM `5d109c20-3294-4e42-9e5d-4b566ef57f6f` (308 URLs).
  - [`workshops/bigquery-ai-ml-bigframes/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/bigquery-ai-ml-bigframes/) — 7-Module, 30-Sub-Module BigQuery AI, BQML, Vector Search, BigFrames & MLOps curriculum (`32` 5-badge `.ipynb` notebooks incl. `Open in BigQuery Studio`) grounded in NotebookLM Partition `P1` (`12841aa1-4b61-4955-9146-ed32fafadf02`).
  - [`workshops/bigquery-graph/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/bigquery-graph/) — 5-Module, 20-Sub-Module BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures `GRAPH_EXPAND`, and GraphRAG) curriculum (`21` 5-badge `.ipynb` notebooks incl. `Open in BigQuery Studio`) grounded in NotebookLM Partitions `P2`, `P5`, and `P3` + `bigquery-graph` skill.
  - [`workshops/machine-learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/machine-learning/) — 8-Module, 34-Lesson Scikit-Learn 1.9 Applied ML curriculum (`34` 2-badge `.ipynb` notebooks, `uv run python ...`).
  - [`workshops/google-adk-basics/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-basics/) — Foundational Google Agent Development Kit (ADK 2.x) patterns, tools, and scoped session state (`user:`, `app:`, `temp:`), grounded in [`docs/url-manifests/google-adk-2x-urls.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/docs/url-manifests/google-adk-2x-urls.json) (`Google ADK 2.x` `P1` `cfcd4f01-160a-4ce1-a823-67726c97f470`, `P2` `461b15bb-21c2-4648-8ed9-c52e55d2c12f`, `P3` `2813ebd5-4741-476a-8406-f3b564b72971`, `P4` `226ff7f0-45eb-46a9-8c7b-abc0cd3ed46a`), installed `google.adk` 2.12.0+ package source, and Cloud Runtime NotebookLM `52c2b8dc-d9f0-430a-8db2-00cf11c6a825`.
  - [`workshops/google-adk-intermediate/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-intermediate/) — Multi-agent orchestration with ADK 2.0 `Workflow` (`FunctionNode`, `AgentNode`, `JoinNode`, `ParallelWorker`, `RequestInput` loop; plus legacy `SequentialAgent`, `ParallelAgent`, `LoopAgent` migration coverage), callbacks, and memory.
  - [`workshops/google-adk-advanced/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-advanced/) — Custom `BaseAgent`, MCP integration, context engineering (`ContextCacheConfig`, `EventsCompactionConfig`), global plugins (`BasePlugin`), `SkillToolset`, Agent Sandbox, Agent Gateway / Policy Engine / Model Armor governance, and evaluation.
  - [`workshops/google-adk-agentcli/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-agentcli/) — Agent CLI (`agents-cli scaffold create`) deployment and production scaffolding.
  - [`workshops/model-armor/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/model-armor/) — 6-Module, 24-Lesson Google Cloud Model Armor Security & Governance curriculum (`00_setup/` + 24 hands-on lessons, `25` 4-badge `.ipynb` notebooks, `architectures/`, `cheatsheets/`, `lectures/`, `slides/`, 100-point Red-Team vs. Blue-Team Capstone CTF `grade.py`, and Interactive Web Arena on `127.0.0.1:8088`) grounded in NotebookLM `1eea1bff-0654-47ca-8944-b662f612326a` (all 64 official URLs).
  - [`workshops/ai-native-harness-engineering/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/ai-native-harness-engineering/) — 6-Module, 24-Lesson AI-Native Application Architecture, Agent Skills (`SKILL.md`), Prompt & Context Systems, Agentic Workflows (`Workflow`, `run_workflow`, `swarm`, `A2A`, `A2UI`), Google Antigravity Harness Engineering (`AGENTS.md`, `20k` Rule Budget, 6-event `hooks.json`, Custom Agents, Plugins, Runnable AuxPane UI Sidecars), and Dual-Transport `FastMCP` Servers (`stdio` + `Streamable HTTP`) curriculum (`25` 4-badge `.ipynb` notebooks), including the installable `harness_pack/` plugin bundle and **SpecForge AI-Native Architecture Studio** on `127.0.0.1:8088`.
- **Articles & Talks ([`articles/README.md`](articles/README.md)):**
  - [`articles/01-golden-circle-for-ai/`](articles/01-golden-circle-for-ai/README.md) — **The Golden Circle for AI, by Eri Santos**: WHY-first context engineering (Purpose + Stakes & End State, every constraint carries its *because*), layered WHY placement (root/nested `AGENTS.md`, specs, ADK `static_instruction`), `Summary + Link` pattern, 2026 AGENTS.md research, 30-min talk outline with speaker notes (`talk-outline.md`), `exercises.md`, and `templates/` (`AGENTS.why-template.md`, `WHY.template.md`).
  - [`articles/02-collaborative-adversarial-planning/`](articles/02-collaborative-adversarial-planning/README.md) — **Collaborative Adversarial Planning (CAP) for AI, by Eri Santos**: 12-section plan contract (incl. regression risk analysis), human-as-chair vs. rubber stamp, independent multi-model/effort planners → anonymized + shuffled cross-review ledger (accept / reject / needs-info + evidence) → rubric scoring, ranking, convergence and synthesis; guardrails (self-preference, position bias, sycophancy); CAP-in-Antigravity recipe; `templates/` (`PLAN`, `LEDGER`, 3 prompts) and `scripts/cap_orchestrator.py` (PEP 723, `--dry-run` / `--self-test`, Gemini backend).
- **Demos ([`demos/README.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/README.md)):**
  - [`demos/personal-ai-coach-todo/`](demos/personal-ai-coach-todo/) — **[`#cost-optimization` `#serverless-free-tier` `#multi-agent-orchestration` `#human-in-the-loop` `#pwa` `#firestore` `#google-adk`]** Personal AI Life Coach, "Never Miss Twice" habit-discipline engine, seasonal home/vehicle maintenance radar, peer & capability-link collaborative task inbox, and Desktop/Mobile PWA (`:8085`) running at `~$0.08–$0.40/mo` on GCP Always Free Tier.
  - [`demos/adk-model-routing/`](demos/adk-model-routing/) — **[`#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#model-routing` `#semantic-routing` `#google-adk`]** Multi-pattern Model Routing in Google ADK (**Rule-Based `<1ms`**, **LLM-Based `500ms+`**, and **Semantic Vector Routing `~5ms`** via `gemini-embedding-001` 3072-d cosine similarity) across `gemini-2.5-flash-lite`, `gemini-2.5-flash`, and `gemini-2.5-pro` (up to **94% token cost savings**).
  - [`demos/adk-context-caching/`](demos/adk-context-caching/) — **[`#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#context-caching` `#ttft-reduction` `#google-adk`]** Implicit vs. Explicit Context Caching in Google ADK (`ContextCacheConfig` & Gemini `CachedContent` with up to **90% cached input token discount** and TTFT acceleration).
  - [`demos/adk-langchain-a2a/`](demos/adk-langchain-a2a/) — **[`#a2a-interoperability` `#cross-framework-agents` `#architecture-integration` `#microservice-agents` `#google-adk` `#langchain`]** Bidirectional Agent2Agent (A2A) protocol interoperability between Google ADK (`to_a2a`, `RemoteA2aAgent` on `:8001`) and LangChain / LangGraph (`AgentExecutor` on `:8002`) backed by a synthetic SQLite dataset and live A2A Inspector Web UI (`:8080`).
  - [`demos/adk-subagent-permissions/`](demos/adk-subagent-permissions/) — **[`#zero-trust-security` `#least-privilege-iam` `#access-governance` `#service-account-impersonation` `#a2a-interoperability` `#gemini-enterprise` `#google-adk`]** Multi-agent tiered IAM permissions on Gemini Enterprise Agent Platform (`root_router_agent` with Tier 0 delegating to `analyst_subagent` [Tier 1 read-only] and `admin_subagent` [Tier 2 read/write] via short-lived impersonated tokens or multi-engine A2A).
  - [`demos/adk-tools-showcase/`](demos/adk-tools-showcase/) — **[`#tool-engineering` `#human-in-the-loop` `#operational-safety` `#agent-extensibility` `#stateful-tools` `#google-adk`]** Side-by-side showcase of Google ADK's 5 core tool paradigms (`FunctionTool`, stateful `ToolContext` tool, `AgentTool` specialist wrapper, conditional `require_confirmation` + `LongRunningFunctionTool`, and dynamic `BaseToolset`) backed by a synthetic e-commerce dataset.
  - [`demos/ai-writer-books-articles/`](demos/ai-writer-books-articles/) — **[`#multi-agent-orchestration` `#quality-assurance` `#iterative-refinement` `#content-automation` `#sequential-loop-workflow` `#bounded-token-loop` `#google-adk`]** Multi-agent book and article authoring studio (`SequentialAgent` + `LoopAgent` + `exit_loop`).
  - [`demos/da-unstructured-insights/`](demos/da-unstructured-insights/) — **[`#revenue-risk-intelligence` `#unstructured-analytics` `#zero-etl-ai` `#cost-effective-analytics` `#vector-search` `#bigquery-ai` `#streamlit`]** Unstructured customer sentiment and revenue risk intelligence using BigQuery AI (`AI.GENERATE`, `VECTOR_SEARCH`) + Streamlit.

---

## 4. Sensitive Files & Credential Leakage Prevention (Strict Public Git Hygiene)

All AI coding agents operating in `gcp-ai-engineering` must strictly enforce public Git credential hygiene to ensure zero credential or sensitive data leakage:

### 1. Zero Secrets Policy
- **NEVER** stage (`git add`), commit, or push any of the following to Git:
  - Local environment files: `.env`, `.env.*`, `.env.local`, `.env.*.local` (only `.env.example` is permitted).
  - GCP Service Account JSON keys (`*service_account*.json`, `*sa*.json`, `*credentials*.json`).
  - Private cryptographic keys or certificates (`*.key`, `*.pem`, `*.pkcs12`).
  - Real API keys, Bearer tokens, or OAuth secrets (`AIza...`, `ya29_...`, etc.).
  - Browser auth sessions, cookies (`*cookies*`, `.notebooklm/`).
  - Local ADK session and database state (`.adk/`, `**/*.sqlite3`, `*.db-journal`).
  - Personal identifiable information (PII) or confidential client datasets.

### 2. Mandatory Pre-Commit Inspection Protocol
Before staging files or proposing Git commits:
1. Run `git status -u` to inspect untracked files across all directories.
2. Run `git check-ignore -v <path>` on any newly created configuration file to guarantee it matches `.gitignore`.
3. Verify with `git diff --staged` that no hardcoded project secrets, real Service Account emails, or active credentials appear in the diff.

### 3. Template-Only Pattern (`.env.example`)
- Every workshop and demo directory requiring configuration MUST provide a committed, sanitized `.env.example` file.
- `.env.example` must contain only dummy placeholders (e.g., `GOOGLE_CLOUD_PROJECT=my-project-id`, `GEMINI_MODEL=gemini-3.8-flash`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).
- Active `.env` files created for local development must remain strictly ignored by both root and sub-project `.gitignore` files.

### 4. Immediate Remediation Protocol
If a sensitive file or key is ever detected in `git status` or staged:
1. Immediately unstage it using `git restore --staged <file>`.
2. Add its pattern to the local or root `.gitignore`.
3. Verify that `git check-ignore -v <file>` now successfully ignores the file.
4. If a secret was committed locally, immediately reset or amend the commit before pushing to remote (`git reset HEAD~1`).
