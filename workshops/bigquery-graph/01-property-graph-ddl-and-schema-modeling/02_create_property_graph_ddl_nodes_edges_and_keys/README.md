# Sub-Module 01.2: CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 01.2: CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 01.2: CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 01.2: CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`01-property-graph-ddl-and-schema-modeling`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Create and Manage Property Graphs (`graph-create`)](https://docs.cloud.google.com/bigquery/docs/graph-create) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Property Graph Schema Overview (`graph-schema-overview`)](https://docs.cloud.google.com/bigquery/docs/graph-schema-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL DDL Reference: `CREATE PROPERTY GRAPH` (`graph-schema-statements`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-schema-statements) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
