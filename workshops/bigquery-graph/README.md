# 🕸️ BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures & GraphRAG) Mastery Workshop


> ⏱️ **Estimated Time:** 90–120 mins (Module) | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures & GraphRAG) Mastery Workshop** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures & GraphRAG) Mastery Workshop**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **BigQuery Graph (`CREATE PROPERTY GRAPH`, ISO GQL, Semantic Measures & GraphRAG) Mastery Workshop**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](./00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

Welcome to the **BigQuery Graph Mastery Workshop** (`workshops/bigquery-graph/`), grounded **100%** in the **28 official BigQuery Graph & GQL documentation pages** (**Theme:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax`) and the Google Cloud **`bigquery-graph` Skill**.

---

## 🌟 Pedagogical Architecture: The 5-File Sub-Module Bundle

Every lesson across all **5 Modules (20 Sub-Modules)** is self-contained in its own directory and includes **5 engineering deliverables** (plus the 1-click root setup notebook [`00_setup_graph_environment.ipynb`](./00_setup_graph_environment.ipynb)):

1. 📓 **`demo.ipynb` (Unified Interactive BigQuery Studio / Colab Enterprise Notebook)**:
   - Cloud-native Jupyter Notebook designed to upload directly into **BigQuery Studio (`Upload to Colab Enterprise`)** or open in VS Code / Vertex AI Workbench.
   - Combines the architectural lecture walkthrough, **`%%bigquery`** and **`%%bigquery --graph`** SQL/GQL magic cells, `TO_JSON(p)` / NetworkX / Matplotlib topology visualizations, and a dedicated **Hands-On Exercise (`TODO`) + Complete Reference Solution** section at the bottom.
2. 📖 **`README.md` (Deep Technical Lecture & Documentation Index)**:
   - Architectural deep dive into ISO/IEC 39075:2024 (GQL) and ISO/IEC 9075-16:2023 (SQL/PGQ) execution in BigQuery.
   - Visual **Mermaid graph topology & execution diagrams**.
   - Production best practices (`PROPERTIES(...)` scoping, safe alphanumeric `AS alias`, PK/FK join pruning, directional traversals with `UNION ALL`, `FILTER EXISTS { GRAPH ... }` subqueries, and `GRAPH_EXPAND` + `AGG()` semantic measures).
   - **`## Official BigQuery Graph Documentation References`** table with direct clickable links to the underlying `https://docs.cloud.google.com/bigquery/docs/...` pages.
3. 🗄️ **`demo.sql` (Annotated GoogleSQL & ISO GQL Live Demo)**:
   - Production-ready GQL & SQL scripts querying the workshop's three property graphs (`FinGraph`, `CommerceGraph`, and `OrgHierarchyGraph` in `bq_graph_workshop`).
4. 🐍 **`demo.py` (Executable Python CLI Validator with Offline Dry-Run Mode)**:
   - Runnable immediately on Cloudtop (`python3 demo.py --dry-run`) to validate GQL syntax guardrails and simulate graph traversals offline, or with `--live --project <PROJECT_ID>` against a live Google Cloud project.
5. 🛠️ **`exercise.sql` & `solution.sql`**:
   - Hands-on graph engineering problem with guided `TODO` starter blocks and a verified reference solution.

---

## 🏛️ The Three Workshop Property Graphs (`bq_graph_workshop`)

```mermaid
flowchart LR
    subgraph FinGraph["1. FinGraph (FinTech AML & Fraud Ring Network)"]
        P["Person<br/>KEY(person_id)"] -->|"Owns"| A["Account<br/>KEY(account_id)"]
        A -->|"Transfers (amount, fee_cost)"| A
        P -->|"UsesDevice"| D["Device<br/>KEY(device_id)"]
        A -->|"PaidMerchant"| M["Merchant<br/>KEY(merchant_id)"]
    end

    subgraph CommerceGraph["2. CommerceGraph (E-Commerce & GraphRAG Knowledge Graph)"]
        C["Customer<br/>KEY(customer_id)"] -->|"Purchased (rating)"| PR["Product<br/>KEY(product_id)<br/>+ description_embedding"]
        PR -->|"SuppliedBy"| S["Supplier<br/>KEY(supplier_id)"]
    end

    subgraph OrgHierarchyGraph["3. OrgHierarchyGraph (Tree Semantic Graph for GRAPH_EXPAND)"]
        DEPT["Department<br/>KEY(dept_id)<br/>+ MEASURE(SUM(budget_usd))"] -->|"HasTeam"| TEAM["Team<br/>KEY(team_id)<br/>+ MEASURE(COUNT(emp_id))"]
    end
```

---

## 🗺️ Complete 5-Module, 20-Sub-Module Curriculum

### [Module 01: Property Graph Architecture, DDL & Schema Modeling](./01-property-graph-ddl-and-schema-modeling/README.md)
| Lesson | Sub-Module Directory | Core BigQuery Graph Capabilities |
| :---: | :--- | :--- |
| **01.1** | [`01_graph_overview_iso_standards_and_architecture`](./01-property-graph-ddl-and-schema-modeling/01_graph_overview_iso_standards_and_architecture/README.md) | ISO GQL (`ISO/IEC 39075:2024`) & SQL/PGQ (`ISO/IEC 9075-16:2023`), zero-copy logical graph views over tables, BigQuery Graph (OLAP) vs. Spanner Graph (OLTP). |
| **01.2** | [`02_create_property_graph_ddl_nodes_edges_and_keys`](./01-property-graph-ddl-and-schema-modeling/02_create_property_graph_ddl_nodes_edges_and_keys/README.md) | `CREATE OR REPLACE PROPERTY GRAPH`, `NODE TABLES`, `EDGE TABLES`, `SOURCE KEY` / `DESTINATION KEY`, safe alphanumeric `AS alias`, explicit `PROPERTIES(...)` scoping, PK/FK constraints. |
| **01.3** | [`03_self_referential_hierarchies_and_multi_label_schemas`](./01-property-graph-ddl-and-schema-modeling/03_self_referential_hierarchies_and_multi_label_schemas/README.md) | Reusing physical tables as both Node & Edge tables (`NO PROPERTIES` logical edges vs. explicit edges), `DEFAULT LABEL OPTIONS`, multi-label OR expressions (`\|`). |
| **01.4** | [`04_visual_graph_modeler_and_information_schema_governance`](./01-property-graph-ddl-and-schema-modeling/04_visual_graph_modeler_and_information_schema_governance/README.md) | BigQuery Studio Visual Graph Modeler (`graph-modeler`), `INFORMATION_SCHEMA.PROPERTY_GRAPHS`, and Cloud Audit Logs (`PropertyGraphCreation`/`Change`/`Deletion`). |

### [Module 02: Standalone GQL Pattern Matching & Linear Composition](./02-gql-pattern-matching-and-linear-composition/README.md)
| Lesson | Sub-Module Directory | Core GQL Query Capabilities |
| :---: | :--- | :--- |
| **02.1** | [`01_standalone_gql_match_optional_match_and_return`](./02-gql-pattern-matching-and-linear-composition/01_standalone_gql_match_optional_match_and_return/README.md) | Standalone `GRAPH <project>.<dataset>.<graph>` syntax, `MATCH`, `OPTIONAL MATCH`, inline property filters `{id: 'A1'}` vs. `WHERE`, `RETURN DISTINCT`, comma-separated equijoins. |
| **02.2** | [`02_linear_statement_composition_let_filter_with_and_next`](./02-gql-pattern-matching-and-linear-composition/02_linear_statement_composition_let_filter_with_and_next/README.md) | Working-table pipeline operators (`LET`, `FILTER`, `WITH`, `ORDER BY`, `LIMIT`) and multi-linear query chaining with `NEXT`. |
| **02.3** | [`03_gql_functions_operators_subqueries_and_conditionals`](./02-gql-pattern-matching-and-linear-composition/03_gql_functions_operators_subqueries_and_conditionals/README.md) | `LABELS(x)`, `ELEMENT_ID(x)`, `SAME(a, b)`, `SOURCE_NODE_ID(e)`, `DESTINATION_NODE_ID(e)`, `CASE` conditionals, and `FILTER EXISTS { GRAPH ... }` subqueries. |
| **02.4** | [`04_graph_query_optimization_and_anti_patterns`](./02-gql-pattern-matching-and-linear-composition/04_graph_query_optimization_and_anti_patterns/README.md) | Starting traversals from low-cardinality anchors, explicit label pruning, replacing slow undirected (`-`) traversals with directional `UNION ALL`, single vs. chained `MATCH`. |

### [Module 03: Multi-Hop Path Finding, Quantifiers & `GRAPH_TABLE` SQL Integration](./03-multi-hop-paths-quantifiers-and-graph-table/README.md)
| Lesson | Sub-Module Directory | Core Multi-Hop & SQL Integration Capabilities |
| :---: | :--- | :--- |
| **03.1** | [`01_quantified_path_patterns_and_group_variables`](./03-multi-hop-paths-quantifiers-and-graph-table/01_quantified_path_patterns_and_group_variables/README.md) | Bounded variable-length quantifiers (`-[e:Transfers]->{1,4}`), group variables as `ARRAY`, horizontal aggregations (`SUM(e.amount)`, `ARRAY_LENGTH(e)`). |
| **03.2** | [`02_path_modes_walk_trail_simple_and_acyclic`](./03-multi-hop-paths-quantifiers-and-graph-table/02_path_modes_walk_trail_simple_and_acyclic/README.md) | Controlling cycle behavior with Path Modes (`WALK`, `TRAIL`, `ACYCLIC`), `IS_SIMPLE(p)` predicate, and detecting circular AML round-tripping rings. |
| **03.3** | [`03_search_prefixes_any_shortest_and_any_cheapest`](./03-multi-hop-paths-quantifiers-and-graph-table/03_search_prefixes_any_shortest_and_any_cheapest/README.md) | Partitioned path search prefixes (`ALL`, `ANY`, `ANY SHORTEST`, `ANY CHEAPEST` with `COST`), and path extraction (`PATH_LENGTH`, `PATH_FIRST`, `PATH_LAST`, `NODES`, `EDGES`). |
| **03.4** | [`04_graph_table_columns_and_relational_sql_joins`](./03-multi-hop-paths-quantifiers-and-graph-table/04_graph_table_columns_and_relational_sql_joins/README.md) | `FROM GRAPH_TABLE(... COLUMNS(...))`, combining graph pattern output with relational SQL `JOIN`s, `GROUP BY` rollups, and correlated table parameters. |

### [Module 04: Semantic Graphs, Measures (`GRAPH_EXPAND`) & Graph Visualization](./04-semantic-graphs-measures-and-visualization/README.md)
| Lesson | Sub-Module Directory | Core Semantic Graph & Visualization Capabilities |
| :---: | :--- | :--- |
| **04.1** | [`01_semantic_graphs_measures_and_metadata_options`](./04-semantic-graphs-measures-and-visualization/01_semantic_graphs_measures_and_metadata_options/README.md) | Defining `MEASURE(SUM(col)) AS alias` with mandatory underlying dimension properties, and enriching properties/labels with `OPTIONS(description, synonyms)`. |
| **04.2** | [`02_flattening_hierarchies_with_graph_expand_and_agg`](./04-semantic-graphs-measures-and-visualization/02_flattening_hierarchies_with_graph_expand_and_agg/README.md) | Querying tree-structured semantic graphs via `FROM GRAPH_EXPAND(...)`, grain-locked `AGG(measure_col)` preventing join fan-out overcounting, `CALL BQ.SHOW_GRAPH_EXPAND_SCHEMA`. |
| **04.3** | [`03_interactive_graph_visualization_to_json_and_notebooks`](./04-semantic-graphs-measures-and-visualization/03_interactive_graph_visualization_to_json_and_notebooks/README.md) | Serializing nodes, edges, and full paths with `TO_JSON(p)` (`LIMIT 500`), BigQuery Studio graph viewer, `%%bigquery --graph` in Colab Enterprise notebooks, and NetworkX plotting. |
| **04.4** | [`04_enterprise_graph_visualization_integrations`](./04-semantic-graphs-measures-and-visualization/04_enterprise_graph_visualization_integrations/README.md) | Connecting external visual intelligence & GPU graph platforms (`Graphistry` + Louie.ai, `G.V()`, `Kineviz GraphXR`, `Linkurious Enterprise`) to BigQuery Graph. |

### [Module 05: GraphRAG, Semantic Vector Search & Lakehouse Iceberg Graphs](./05-graphrag-vector-search-and-lakehouse-graphs/README.md)
| Lesson | Sub-Module Directory | Core GraphRAG & Lakehouse Capabilities |
| :---: | :--- | :--- |
| **05.1** | [`01_semantic_graph_search_embeddings_and_vector_search`](./05-graphrag-vector-search-and-lakehouse-graphs/01_semantic_graph_search_embeddings_and_vector_search/README.md) | Combining autonomous embeddings (`AI.EMBED`), `VECTOR_SEARCH` / `AI.SEARCH`, and full-text `SEARCH` with `GRAPH_TABLE` k-hop neighborhood expansion (`graph-search`). |
| **05.2** | [`02_end_to_end_enterprise_graphrag_with_gemini`](./05-graphrag-vector-search-and-lakehouse-graphs/02_end_to_end_enterprise_graphrag_with_gemini/README.md) | End-to-End **GraphRAG**: semantic entry-node retrieval via `VECTOR_SEARCH`, multi-hop relational context traversal via `GRAPH_TABLE`, and grounded reasoning with `AI.GENERATE`. |
| **05.3** | [`03_conversational_analytics_chat_with_a_graph_and_agents`](./05-graphrag-vector-search-and-lakehouse-graphs/03_conversational_analytics_chat_with_a_graph_and_agents/README.md) | Chat with a Graph (`graph-chat`): configuring Gemini Conversational Analytics & Data Agents over Property Graphs using descriptions, synonyms, and measures. |
| **05.4** | [`04_borderless_lakehouse_property_graphs_over_apache_iceberg`](./05-graphrag-vector-search-and-lakehouse-graphs/04_borderless_lakehouse_property_graphs_over_apache_iceberg/README.md) | Building zero-ETL `CREATE PROPERTY GRAPH` definitions directly over BigLake Managed/External **Apache Iceberg** tables (`graph-iceberg`) and Spanner Graph federation. |

---

## Verify This Workshop

Run the unified verification suite for `bigquery-graph` from the repository root:

```bash
uv run --project tools verify-workshop bigquery-graph
```
