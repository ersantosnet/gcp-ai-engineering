# Sub-Module 05.3: Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 05.3: Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 05.3: Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 05.3: Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

---

## 1. Executive Summary

Configure Property Graphs for Gemini Conversational Analytics (`Chat with a Graph` & Data Agents) using semantic `OPTIONS(description, synonyms)` and `MEASURE` definitions so natural-language questions automatically compile to accurate GQL or `GRAPH_EXPAND` queries without join hallucinations.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    NL["User Natural-Language Prompt<br/>'Which division has the highest cloud spend across its teams?'"] --> CA["Gemini Conversational Analytics<br/>(Reads Graph Schema, Synonyms & Measures)"]
    CA -->|"Enterprise / Reservation"| GQL["Auto-Generated ISO GQL Query<br/>+ Interactive Visual Graph Path"]
    CA -->|"On-Demand Pricing"| GE["Auto-Generated GRAPH_EXPAND + AGG() Query"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Why Property Graphs Eliminate LLM Join Hallucinations (`graph-chat`)
When an LLM agent attempts to write multi-table SQL joins across 15 normalized relational tables, it frequently guesses wrong foreign keys or double-counts parent metrics during 1:N joins.
Connecting **Gemini Conversational Analytics** to a **BigQuery Property Graph (`graph-chat`)** solves both problems:
- **Explicit Join Topology:** `EDGE TABLES` (`SOURCE KEY` / `DESTINATION KEY`) pre-define the exact valid relationship paths.
- **Business Vocabulary Grounding:** `OPTIONS(description = "...", synonyms = [...])` maps domain terminology (`"division"`, `"org_unit"`) directly to `Department.dept_name`.
- **Grain-Locked Aggregations:** Pre-defined `MEASURE` columns ensure conversational answers use `AGG()` over `GRAPH_EXPAND` rather than hallucinating ungrouped `SUM()` calls.

### 2. Configuration Rules & Limitations
- Each Conversational Analytics chat or Data Agent session attaches to **one Property Graph** (`tables` and `graphs` cannot be mixed in the same agent data source configuration).

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents`. |
| [`demo.py`](./demo.py) | Python CLI validator supporting `--dry-run` (offline GQL AST & fixture verification) and `--live --project <PROJECT_ID>`. |
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Chat with a Property Graph in BigQuery (`graph-chat`)](https://docs.cloud.google.com/bigquery/docs/graph-chat) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Define Synonyms, Descriptions & Measures for Graph Chat (`graph-measures`)](https://docs.cloud.google.com/bigquery/docs/graph-measures) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
