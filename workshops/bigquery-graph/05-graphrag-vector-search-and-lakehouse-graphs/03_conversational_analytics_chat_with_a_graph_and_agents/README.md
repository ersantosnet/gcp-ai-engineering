# Sub-Module 05.3: Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Chat with a Property Graph in BigQuery (`graph-chat`)](https://docs.cloud.google.com/bigquery/docs/graph-chat) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [Define Synonyms, Descriptions & Measures for Graph Chat (`graph-measures`)](https://docs.cloud.google.com/bigquery/docs/graph-measures) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
