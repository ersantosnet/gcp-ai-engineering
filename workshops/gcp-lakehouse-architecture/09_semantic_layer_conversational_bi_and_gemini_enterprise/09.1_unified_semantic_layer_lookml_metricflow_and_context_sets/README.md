# Lesson 09.1 — Unified Semantic Layer: Looker LookML, dbt MetricFlow & Knowledge Studio Context Sets

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../README.md)
**Companions:** [Lecture 09](../../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) · [ADR 09](../../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Suppose three teams query the exact same Gold table (`lakehouse_bronze.orders_raw` joined to `lakehouse_silver.customers`) before a quarterly board review:

- Finance's Looker dashboard computes `SUM(total_usd - refund_usd)` filtered to `status = 'COMPLETED'`.
- Analytics Engineering's dbt model sums `total_usd` across `status IN ('COMPLETED', 'SHIPPED')`.
- An AI assistant reads raw table metadata and returns `SUM(total_usd)` across every row including canceled orders.

Every query hits the same storage, passes IAM checks, and returns within two seconds—yet the board sees three different numbers for *Net Revenue*. The table schema tells you column types (`NUMERIC`, `STRING`), never business intent.

A **unified semantic layer** eliminates that ambiguity by separating **business meaning** from physical SQL storage and keeping all three consumption layers aligned on one canonical definition:

1. **Looker LookML** governs interactive BI queries, symmetric-aggregate joins, caching (`datagroup`), and materialization (**Persistent Derived Tables** / PDTs).
2. **dbt MetricFlow** versions transformation-coupled semantic models in Git and publishes them into Knowledge Catalog via **Managed Connectivity** (`metadataJobs` `IMPORT`).
3. **Knowledge Studio `Context Sets`** hermetically package schemas, join paths, metric formulas, SOPs, and reviewed learnings (`EntryGroup.type = "context-set"`) so BigQuery Conversational Analytics, Gemini Enterprise, and MCP agents retrieve one bounded payload via `projects.locations.lookupContext` (or the `lookup_context` Remote MCP tool).

> **Math Intuition & Go Deeper:** Connect token-budget allocation, semantic retrieval vectors, and columnar scan amortization to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Linear Algebra for Embeddings](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [MCP & A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Model governed BigQuery and four-part Lakehouse Iceberg (`P.C.N.T`) tables in **Looker LookML** using models, Explores, SQL and native (`explore_source`) PDTs, incremental PDTs, aggregate tables, `materialized_view: yes`, `datagroup` triggers, and OAuth **PDT Overrides**.
2. Import **dbt Core / dbt Cloud and MetricFlow** semantic models, metrics, tests, source freshness, and `schema-join` links into **Knowledge Catalog** via `gcloud alpha dataplex dbt metadata-jobs create` / `metadataJobs` `IMPORT`.
3. Construct a **Knowledge Studio `Context Set`** (`EntryGroup.type = "context-set"`) across all five system slots: `agents`, `table-context` (`assets/*`), `concept` (`documents/concepts/*`), `knowledge-base` (`documents/policies/*`), and `learnings` (`documents/learnings/*`).
4. Size and build `projects.locations.lookupContext` (and `lookup_context` Remote MCP) payloads obeying the **`10`-resource ceiling**, soft **`context_budget`** token target, and `yaml`/`json`/`xml` serialization options.
5. Run automated cross-layer **metric-drift detection** across GoogleSQL views, LookML measures, MetricFlow YAML, and Context Set `concept` entries before promoting changes to production.

## Semantic Alignment Topology

```mermaid
flowchart LR
    subgraph Physical["Governed Tables (us-central1)"]
        ORD["lakehouse_bronze.orders_raw<br/>& lakehouse_silver.customers"]
        PCNT["Lakehouse Iceberg REST<br/>(P.C.N.T gold_orders)"]
        VIEW["Gold Semantic View<br/>(sem_orders_metrics_v)"]
    end

    subgraph Authoring["Semantic Definitions"]
        LML["Looker LookML<br/>(model + explore + PDT +<br/>datagroup + PDT Overrides)"]
        MF["dbt + MetricFlow<br/>(manifest / catalog /<br/>run_results / sources.json)"]
        CTX["Knowledge Studio Context Set<br/>(EntryGroup.type = context-set)"]
    end

    subgraph Gate["CI Drift & Budget Gate"]
        DRIFT["Cross-Layer Metric<br/>Contract Comparator"]
        PACK["lookupContext Budget Packer<br/>(<= 10 resources, soft budget)"]
    end

    subgraph Clients["Consumers"]
        BI["Looker Explores &<br/>Connected Sheets"]
        MCP["lookup_context MCP<br/>(yaml / json / xml)"]
    end

    ORD --> VIEW
    PCNT --> VIEW
    VIEW --> LML
    VIEW --> MF
    MF -- "metadataJobs IMPORT" --> CTX
    VIEW --> CTX
    LML --> DRIFT
    MF --> DRIFT
    CTX --> DRIFT
    CTX --> PACK --> MCP
    LML --> BI
```

## Deep-Dive Technical Mechanics

### 1. Looker LookML Primitives on BigQuery & Lakehouse

LookML (*Looker Modeling Language*) is a dependency language that defines dimensions, measures, calculations, and table joins independent of SQL dialect. Separating query structure (joins) from query content (selected columns, aggregates, and filters) lets Looker compile safe ad-hoc GoogleSQL on every interaction:

- **Models:** Each model file targets a single BigQuery connection (service account, OAuth, or Application Default Credentials, including BigQuery QuickStart Connection in Looker Google Cloud core), controls access grants, includes view files, and defines join relationships (`many_to_one`, `one_to_one`, `one_to_many`) using scoped `project_id.dataset_name.table_name` references.
- **Explores:** Curated starting points exposing approved dimensions, `dimension_group` time frames, measures, and `synonyms` while concealing raw technical keys via `hidden: yes`. For rapid prototyping without Git or LookML, **Self-service Explores** connect directly to BigQuery tables or uploaded files, whereas certified company KPIs stay in Git-managed LookML.
- **Persistent Derived Tables (PDTs):** Both SQL-based and LookML-based **native derived tables** (`explore_source`) can materialize into a BigQuery scratch schema (`Temp Project` and `Temp Database`). Persistence strategies include trigger-based (`datagroup_trigger`, `sql_trigger_value`, `interval_trigger`), duration-based (`persist_for`), and database-managed `materialized_view: yes`. BigQuery supports **incremental PDTs** (appending only fresh rows on trigger) and **aggregate tables** for aggregate awareness.
- **OAuth PDT Overrides:** When a BigQuery connection authenticates interactive queries with user OAuth, the background Looker regenerator has no interactive token; you must specify a separate BigQuery service account in **PDT Overrides** to rebuild PDTs on schedule.
- **Datagroups:** Declared with `datagroup`, combining `sql_trigger`, `interval_trigger`, and `max_cache_age` to tie ETL completion watermarks directly to cache invalidation, PDT regeneration, and scheduled content deliveries.

### 2. dbt MetricFlow Ingestion via Knowledge Catalog

Teams authoring transformations and **MetricFlow** semantic models in dbt Core or dbt Cloud avoid duplicate cataloging by running Knowledge Catalog Managed Connectivity:

```bash
gcloud alpha dataplex dbt metadata-jobs create dbt-semantic-sync \
  --location=us-central1 \
  --entry-group=dbt-semantic-layer \
  --manifest-uri="gs://<GCS_BUCKET>/dbt/manifest.json" \
  --catalog-uri="gs://<GCS_BUCKET>/dbt/catalog.json"
```

Under the hood, `projects.locations.metadataJobs.create` (`type: "IMPORT"`) parses `manifest.json`, `catalog.json`, `run_results.json`, and `sources.json`, creating catalog entries for dbt models, MetricFlow semantic models and metrics, test results, source freshness, exposures, and `reference` / `schema-join` `EntryLinks`.

### 3. Knowledge Studio Context Sets & Enrichment Tasks

**Knowledge Studio** (Preview) provides three interfaces: **New chat** (over an interactive **Context graph**), **Context sets**, and **Enrichments** (automated mining of schemas, SQL query logs, SOPs, and wikis that emits human-reviewed `changeRequests`).

A **Context Set** is a Knowledge Catalog entry group configured with `EntryGroup.type = "context-set"`, storing `document` and `query-template` system entries across five structured paths:

| Slot | Entry Path | Entry Type / Link | Grounding Content |
| :--- | :--- | :--- | :--- |
| **Root Index** | `agents` | `document` | Domain boundaries, routing rules, canonical table map |
| **Table Context** | `assets/*` | `entryLinkTypes/reference` | Table/column semantics, primary keys, certified joins, DQ score |
| **Business Concept** | `documents/concepts/*` | `document` | Authoritative KPI formulas, status exclusions, fiscal windows |
| **Knowledge Base** | `documents/policies/*` | `document` | SOPs, privacy rules, currency conversion policies |
| **Learnings** | `documents/learnings/*` | `document` | Human-approved query-correction notes from prior eval runs |

### 4. `lookupContext` REST & Remote MCP Token-Budget Sizing

Both the REST method `POST https://dataplex.googleapis.com/v1/projects/{project}/locations/{location}:lookupContext` (always passing `x-goog-user-project`) and the hosted `lookup_context` tool on `https://dataplex.googleapis.com/mcp` share three hard contracts:

- **Maximum `10` resources per call** (passing `> 10` resources fails validation—batch or rank candidate assets first).
- **Serialization formats:** `yaml` (most token-efficient for LLMs), `json`, or `xml`.
- **Soft `context_budget`:** Guides payload compression across schemas, discovered joins, golden queries, profiles, and Auto-DQ status.

Compute deterministic priority-ordered allocation before every call:

$$T_{\text{total}} = T_{\text{index}} + \sum_{i=1}^{\min(m, 10)} \left(T_{\text{schema}, i} + T_{\text{joins}, i} + T_{\text{concepts}, i} + T_{\text{golden}, i}\right) \le B_{\text{soft}}$$

Pair the formula with a compact Python budget check (implemented in `demo.py`):

```python
total_tokens = index_tokens + sum(item["estimated_tokens"] for item in packed[:10])
assert len(packed) <= 10 and total_tokens <= soft_budget
```

| Format | Relative Token Footprint (Illustrative) | Best Fit |
| :--- | :---: | :--- |
| **`yaml`** | `1.00x` (baseline) | Default for `gemini-3.8-flash` conversational grounding |
| **`json`** | `1.22x` | Programmatic parsing, strict schema validation, diffing |
| **`xml`** | `1.35x` | Structured tag-delimited system prompts |

## Hands-On Lab Files & Execution

| File | Purpose | Offline / Live Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook with LookML, MetricFlow, Context Set builder, token-budget packer, and live BigQuery semantic view validation | Open in Jupyter, Colab, Colab Enterprise, Workbench, or BigQuery Studio |
| [`demo.sql`](./demo.sql) | Creates `us-central1` Gold semantic view (`sem_orders_metrics_v`), PDT-equivalent watermark query, and certified `net_revenue_usd` + `gross_revenue_usd` parity check | `tools/.venv/bin/python tools/bq_dry_run.py .../demo.sql` |
| [`demo.py`](./demo.py) | Builds LookML/MetricFlow/Context Set specs, validates `lookupContext` REST request (`AuthorizedSession` + `x-goog-user-project`), checks metric drift, and executes guarded BigQuery SQL when live | `python demo.py --print-plan` / `python demo.py --sql-dry-run` / `python demo.py` |
| [`exercise.py`](./exercise.py) & [`exercise.sql`](./exercise.sql) | Implement priority-based `pack_context_budget()` (`<= 10` resources, soft cap) and `detect_metric_drift()` across LookML, MetricFlow, and Context Sets, plus complete regional KPI SQL | `python exercise.py --print-plan` (default raises `NotImplementedError`) |
| [`solution.py`](./solution.py) & [`solution.sql`](./solution.sql) | Complete reference implementation passing all drift and budget assertions | `python solution.py --print-plan` / `python solution.py` |

## Official Documentation Links

- [Knowledge Catalog About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)
- [Knowledge Studio Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
