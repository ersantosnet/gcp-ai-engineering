# Sub-Module 05.2: End-to-End Enterprise GraphRAG Pipeline: Vector Seed + GRAPH_TABLE Subgraph + AI.GENERATE

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Build a complete single-SQL **GraphRAG** pipeline that retrieves semantically relevant nodes via vector similarity, traverses multi-hop relational neighborhoods via `GRAPH_TABLE`, serializes the connected subgraph context, and invokes Gemini (`AI.GENERATE`) with structured schema enforcement.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    U["User Question<br/>'Assess supply-chain risk for liquid nitrogen cryogenic valves'"] --> V["Step 1: Vector Similarity Retrieval<br/>Top-K Seed Nodes ('SKU01', 'SKU02')"]
    V --> G["Step 2: GRAPH_TABLE Multi-Hop Expansion<br/>Connected Suppliers, Regions & Lead Times"]
    G --> A["Step 3: STRING_AGG Subgraph Context Serialization"]
    A --> LLM["Step 4: AI.GENERATE (Gemini 2.5 Flash)<br/>Grounded GraphRAG Risk Report + Node Citations"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Architecture of In-Warehouse GraphRAG in BigQuery
Traditional RAG retrieves flat text chunks that miss multi-hop dependencies (such as single-point-of-failure suppliers or circular ownership).
**BigQuery GraphRAG** executes all 4 stages inside a single SQL query:
1. **Vector Seed Retrieval:** Rank candidate entry nodes (`Product`) using `ML.DISTANCE` or `VECTOR_SEARCH`.
2. **Multi-Hop Subgraph Expansion:** Join seed nodes into `GRAPH_TABLE` to traverse `1..K` hops across `SuppliedBy`, `Owns`, or `Transfers` edges.
3. **Subgraph Context Assembly:** Aggregate the connected nodes, edge properties, and paths into a structured prompt context string (`STRING_AGG`).
4. **Grounded Synthesis (`AI.GENERATE`):** Pass the assembled subgraph context to Gemini with `output_schema` to return a grounded risk assessment and cited node IDs.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `End-to-End Enterprise GraphRAG Pipeline: Vector Seed + GRAPH_TABLE Subgraph + AI.GENERATE`. |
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
| [Search a Graph & Build GraphRAG Pipelines (`graph-search`)](https://docs.cloud.google.com/bigquery/docs/graph-search) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: `GRAPH_TABLE` SQL Queries (`graph-sql-queries`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-sql-queries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
