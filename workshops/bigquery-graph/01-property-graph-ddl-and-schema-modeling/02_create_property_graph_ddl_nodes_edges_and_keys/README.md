# Sub-Module 01.2: CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties

> **Module:** [`01-property-graph-ddl-and-schema-modeling`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Author production-ready `CREATE OR REPLACE PROPERTY GRAPH` statements adhering to Google Cloud schema best practices: explicit `PROPERTIES(...)` column scoping, safe alphanumeric `AS alias` declarations, and Primary/Foreign Key (`KEY`, `SOURCE KEY`, `DESTINATION KEY`) join pruning.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart TD
    A["Source Tables with PRIMARY KEY NOT ENFORCED<br/>persons, accounts, account_transfers"] --> B["NODE TABLES (...)<br/>AS Person KEY(person_id) LABEL Person<br/>PROPERTIES(person_id, full_name, risk_tier)"]
    A --> C["EDGE TABLES (...)<br/>AS Transfers KEY(transfer_id)<br/>SOURCE KEY(src_account_id) REFERENCES Account(account_id)<br/>DESTINATION KEY(dst_account_id) REFERENCES Account(account_id)<br/>PROPERTIES(transfer_id, amount, fee_cost)"]
    B --> D["Optimized Property Graph Schema<br/>(Pruned Column Scans & Safe Aliases)"]
    C --> D
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Critical Rule: Scope `PROPERTIES(...)` Explicitly
- **Anti-Pattern (`PROPERTIES ALL COLUMNS`):** Exposing every column (such as raw audit payloads or high-dimensional `ARRAY<FLOAT64>` vectors) forces BigQuery to scan unnecessary columns during topology traversals.
- **Best Practice:** Always list only the exact columns needed for filtering and projection: `PROPERTIES (person_id, full_name, risk_tier, country)`.

### 2. Critical Rule: Always Declare Safe Alphanumeric Aliases (`AS alias`)
- If `AS alias` is omitted on a fully-qualified table (`project-id.dataset.table`), BigQuery defaults the element alias to the full table path containing dots and hyphens, which breaks flattened view column names (`Invalid field name`).
- Always provide clean alphanumeric aliases (`AS Person`, `AS Account`, `AS Transfers`).

### 3. Leveraging Primary & Foreign Key Constraints (`NOT ENFORCED`)
- Declaring `PRIMARY KEY (id) NOT ENFORCED` on source tables and mapping `KEY (...)`, `SOURCE KEY (...) REFERENCES ...`, and `DESTINATION KEY (...) REFERENCES ...` enables the BigQuery query optimizer to eliminate redundant joins and prune execution paths.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties`. |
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
| [Create and Manage Property Graphs (`graph-create`)](https://docs.cloud.google.com/bigquery/docs/graph-create) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [Property Graph Schema Overview (`graph-schema-overview`)](https://docs.cloud.google.com/bigquery/docs/graph-schema-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL DDL Reference: `CREATE PROPERTY GRAPH` (`graph-schema-statements`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-schema-statements) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
