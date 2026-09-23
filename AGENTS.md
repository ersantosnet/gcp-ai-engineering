# AGENTS.md — AI Coding Agent Instructions (`gcp-ai-engineering`)

This document follows the open [`AGENTS.md`](https://agents.md/) vendor-neutral specification and provides workspace-level instructions, architectural rules, and skill pointers for all AI coding agents operating in `gcp-ai-engineering`.

## 1. Modular Rule Files (`.gemini/rules/*.md`)

All detailed workspace rules live in [`.gemini/rules/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/) and are auto-loaded via [`GEMINI.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/GEMINI.md) and [`_agents/rules.json`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/_agents/rules.json):

| Rule File | Scope & Enforcement |
| :--- | :--- |
| [`.gemini/rules/01-agentic-workflow-and-planning.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/01-agentic-workflow-and-planning.md) | Pre-plan clarifying questions, autonomous read-only + `scratch/` script exploration, strict approval gate, and mandatory 8-part granular phased plan format (with per-phase Test Plans). |
| [`.gemini/rules/02-grounding-and-notebooklm.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/02-grounding-and-notebooklm.md) | 3-Tier Grounding Hierarchy (**Tier 1: NotebookLM** via `notebooklm` skill → **Tier 2: Official Docs / Web Search** → **Tier 3: Pre-Training Memory**), mandatory Source Attribution block, and `> [!WARNING] NotebookLM Grounding Unavailable` banner. |
| [`.gemini/rules/03-python-ml-and-data-standards.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/03-python-ml-and-data-standards.md) | `uv` package/environment management, Scikit-Learn 1.9 leakage-free `Pipeline` + `ColumnTransformer` standards, official doc link tables in lesson `README.md`s, and Google ADK conventions. |
| [`.gemini/rules/04-cloudtop-and-ui-standards.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/04-cloudtop-and-ui-standards.md) | Cloudtop + VS Code automated port forwarding (`127.0.0.1` on explicit ports), headless `matplotlib` in CLI scripts, and strict prohibition of native browser alerts (`window.alert`, `window.confirm`, `window.prompt`). |

---

## 2. Workspace Skills (`.gemini/skills/` & `_agents/skills.json`)

| Skill Name | Skill Path | Purpose |
| :--- | :--- | :--- |
| **`wget-url-extractor`** | [`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md) | Crawls any target documentation base URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) using GNU `wget --spider` recursive crawling ([`extract_urls_wget.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py)) and outputs a clean, deduplicated `.json` URL manifest pre-partitioned for NotebookLM creation. |
| **`notebooklm`** *(Global)* | [`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md) | Queries existing NotebookLM notebooks (`notebooklm list`, `notebooklm ask`) and creates/populates new NotebookLM notebooks from extracted URL manifests. |

---

## 3. Repository Structure & Commands

- **Workshops (`workshops/`):**
  - [`workshops/agent-platform-mlops/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/) — 6-Module, 24-Sub-Module Traditional MLOps on Gemini Enterprise Agent Platform curriculum (with `architectures/`, `cheatsheets/`, `lectures/`, `slides/` + 25 `.ipynb` notebooks & 48 `.py` scripts) grounded in NotebookLM Partitions `P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) and `P2` (`4c2513f7-3c12-47ec-8328-447594171368`).
  - [`workshops/apache-spark-ml/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/apache-spark-ml/) — 6-Module, 24-Sub-Module Apache Spark ML & PySpark ML (`pyspark.ml` & `pyspark.mllib`) curriculum grounded in consolidated NotebookLM `5d109c20-3294-4e42-9e5d-4b566ef57f6f` (308 URLs).
  - [`workshops/bigquery-ai-ml-bigframes/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/bigquery-ai-ml-bigframes/) — 7-Module, 30-Sub-Module BigQuery AI, BQML, Vector Search, BigFrames & MLOps curriculum grounded in NotebookLM Partition `P1` (`12841aa1-4b61-4955-9146-ed32fafadf02`).
  - [`workshops/bigquery-graph/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/bigquery-graph/) — 5-Module, 20-Sub-Module BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures `GRAPH_EXPAND`, and GraphRAG) curriculum grounded in NotebookLM Partitions `P2`, `P5`, and `P3` + `bigquery-graph` skill.
  - [`workshops/machine-learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/machine-learning/) — 8-Module, 33-Lesson Scikit-Learn 1.9 Applied ML curriculum (`uv run python ...`).
  - [`workshops/google-adk-basics/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-basics/) — Foundational Google Agent Development Kit (ADK) patterns.
  - [`workshops/google-adk-intermediate/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-intermediate/) — Multi-agent orchestration (`SequentialAgent`, `ParallelAgent`, `LoopAgent`), callbacks, and memory.
  - [`workshops/google-adk-advanced/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-advanced/) — Custom `BaseAgent`, MCP integration, context engineering, plugins, and evaluation.
  - [`workshops/google-adk-agentcli/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-agentcli/) — Agent CLI deployment and production scaffolding.
- **Demos (`demos/`):**
  - [`demos/ai-writer-books-articles/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/) — Multi-agent book and article authoring studio (`SequentialAgent` + `LoopAgent`).
  - [`demos/da-unstructured-insights/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/da-unstructured-insights/) — Unstructured customer sentiment and revenue risk intelligence using BigQuery AI (`AI.GENERATE`, `VECTOR_SEARCH`) + Streamlit.
