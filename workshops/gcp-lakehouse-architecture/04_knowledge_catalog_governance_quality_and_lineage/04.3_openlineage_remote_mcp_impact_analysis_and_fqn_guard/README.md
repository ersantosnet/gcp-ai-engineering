# Lesson 04.3 — OpenLineage, 3 Hosted Remote MCP Endpoints, Impact Analysis & Break-It #7 (`INFORMATION_SCHEMA` & `UpdateEntryLink`)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#7`
**Module:** [Module 04 — Knowledge Catalog Governance, Quality, Lineage & SDP](../README.md)
**Companions:** [Lecture 04](../../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) · [ADR 04](../../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Suppose an upstream payment service changes `total_usd` from dollars to cents—or a compliance officer asks which dashboards, Iceberg tables, and ML feature views in `us-central1` and `us-east4` inherited `synthetic_email` from `lakehouse_silver.customers`. Without a directed lineage graph, answering that question takes days of `grep` across SQL repos, Spark jobs, and notebooks.

Now add autonomous AI agents into the loop. An engineer points an agent at Knowledge Catalog and the Data Lineage API to inspect tables automatically—and hits **Break-It `#7`** twice in the same afternoon:

1. The agent extracts a table name from an audit query—`my-proj.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS`—and passes it straight to `CatalogServiceClient.get_entry()`. Because virtual `INFORMATION_SCHEMA` views are not cataloged as standard entries, the lookup explodes with `PermissionDenied: projects/<dataset> not found` and aborts the entire workflow.
2. A nightly relationship-sync job calls `UpdateEntryLink` (`PATCH`) to add one newly discovered join key to a `schema-join` `EntryLink`—unaware that `PATCH` **replaces the entire aspect without merging**—and silently wipes every human-verified join that grounded Conversational Analytics.

This lesson wires together **OpenLineage ingestion**, the **three hosted Knowledge Catalog Remote MCP endpoints**, **multi-region impact analysis & PII propagation tracing**, and the production code guards that permanently eliminate both halves of Break-It `#7`.

> **Math Intuition & Go Deeper:** Connect directed-graph reachability, traversal complexity, and MCP tool-contract design to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb), and [MCP and A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Construct and submit standard **OpenLineage** run events (`START`, `COMPLETE`, `FAIL`) via `AuthorizedSession` REST (`processOpenLineageRunEvent`) with `x-goog-user-project` attribution—without requiring an extra lineage GAPIC wheel.
2. Configure and scope read-only access across all **three hosted Knowledge Catalog Remote MCP endpoints** (`dataplex/mcp`, `dataplex/mcp/data-products`, and `datalineage/mcp` `search_lineage`).
3. Run multi-region downstream impact analysis and PII propagation tracing using both Python BFS (`lakehouse_lab.catalog_ops.search_lineage_rest()`) and GoogleSQL `WITH RECURSIVE` graph queries.
4. Reproduce and remediate **Break-It `#7a`**: block virtual `INFORMATION_SCHEMA` FQNs, path traversal, URL schemes, and cross-project lookups fail-closed via `validate_dataplex_fqn()` before any remote RPC fires.
5. Reproduce and remediate **Break-It `#7b`**: prevent `UpdateEntryLink` (`PATCH`) from wiping prior `dataplex-types.global.schema-join` links via deterministic read-modify-write merging.

## Lineage, Remote MCP & Guard Topology

```mermaid
flowchart LR
    subgraph Emit["Lineage Emitters"]
        BQ["BigQuery Auto-Lineage<br/>(CTAS / INSERT / MERGE / Views)"]
        EXT["Spark / dbt / Custom Python<br/>(OpenLineage RunEvent JSON)"]
    end

    subgraph API["Data Lineage & Catalog REST / MCP"]
        OL["datalineage.googleapis.com/v1<br/>:processOpenLineageRunEvent<br/>:searchLinks"]
        M1["dataplex.googleapis.com/mcp<br/>(Search + lookup_context)"]
        M2["dataplex.googleapis.com/mcp/data-products<br/>(Certified DataProducts)"]
        M3["datalineage.googleapis.com/mcp<br/>(search_lineage)"]
    end

    subgraph Guards["Break-It #7 Client Guards"]
        FQN["validate_dataplex_fqn()<br/>Fail-Closed on INFORMATION_SCHEMA"]
        RMW["merge_schema_join_aspect_rmw()<br/>Read -> Union -> Preserve USER -> PATCH"]
    end

    subgraph Consumers["SREs & AI Agents"]
        BFS["Impact Analysis &<br/>PII Propagation Tracer"]
        AGT["ADK Agent / IDE Client<br/>(Read-Only MCP Allowlist)"]
    end

    BQ --> OL
    EXT --> OL
    OL --> M3
    FQN --> M1
    FQN --> OL
    RMW --> M1
    M1 --> AGT
    M2 --> AGT
    M3 --> AGT
    OL --> BFS
```

## Deep-Dive Technical Mechanics

### 1. OpenLineage Ingestion & Lean `AuthorizedSession` REST

Google Cloud Data Lineage automatically captures BigQuery SQL jobs, Managed Service for Apache Spark jobs, Dataflow pipelines, and Cloud Composer runs. External or micro-ETL workloads (for example, Cloud Run Jobs running PyIceberg or DuckDB, dbt Core, Flink, or Trino) emit standard OpenLineage `RunEvent` payloads to:

```text
POST https://datalineage.googleapis.com/v1/projects/{project}/locations/{location}:processOpenLineageRunEvent
```

Because `google-cloud-datacatalog-lineage` (`datacatalog_lineage_v1`) is intentionally omitted from our minimal JVM-free `pyproject.toml`, `lakehouse_lab.catalog_ops.search_lineage_rest()` uses `google.auth.transport.requests.AuthorizedSession` with explicit `x-goog-user-project: <PROJECT_ID>` headers to call `:searchLinks` (`target` for upstream root cause; `source` for downstream blast radius). OpenLineage ingestion uses the exact same `AuthorizedSession` transport, and any `lineage-custom-constraints` CEL rule on `datalineage.googleapis.com/Process` (Lesson `04.2`) automatically validates `ProcessOpenLineageRunEvent`.

### 2. Three Hosted Knowledge Catalog Remote MCP Endpoints

| Remote MCP Endpoint | Short Path | Primary Scope | Representative Tools & Caps |
| :--- | :--- | :--- | :--- |
| `https://dataplex.googleapis.com/mcp` | `dataplex/mcp` | Catalog search, entry/aspect reads, LLM grounding | Entry lookup/search, `lookup_context` (soft `context_budget`, max `10` resources, `yaml`/`json`/`xml`) |
| `https://dataplex.googleapis.com/mcp/data-products` | `dataplex/mcp/data-products` | Curated domain `DataProducts` | List/get certified `DataProducts`, `DataAssets` (max `50`/product), contracts, and `AccessGroups` (max `3`) |
| `https://datalineage.googleapis.com/mcp` | `datalineage/mcp` | Upstream & downstream provenance | `search_lineage` across BigQuery, Iceberg, GCS, Spark, and OpenLineage-ingested nodes |

Enforce least-privilege IAM and read-only tool filters on every agent session connecting to these endpoints—agents assisting analysts should discover metadata and trace lineage without holding mutation roles on catalog entries.

### 3. Multi-Region Impact Analysis & PII Propagation Math

Model the cross-region lineage graph (spanning `us-central1` writable assets and replicated `us-east4` serving tables) as a directed graph $G = (V, E)$, where every edge $(u, v) \in E$ records data flowing from source $u$ into target $v$ (optionally carrying a column-level `propagates_pii` flag). The **downstream blast radius** of node $u$ is the count of distinct reachable targets:

$$B(u) = \lvert \text{Reach}^+(u) \rvert = \lvert \lbrace v \in V \setminus \lbrace u \rbrace : u \rightsquigarrow v \rbrace \rvert$$

Breadth-first search (BFS) with a `visited` set guarantees cycle safety (handling incremental self-`MERGE` jobs where $u \to u$ or replay loops) and executes in linear time $O(\lvert V \rvert + \lvert E \rvert)$.

```python
from collections import deque

edges = {
    "silver.customers": ["gold.regional_revenue_v", "gold.customer_360_us_east4"],
    "gold.customer_360_us_east4": ["ml.churn_features"],
}
seen, q = set(), deque(["silver.customers"])
while q:
    node = q.popleft()
    for nxt in edges.get(node, []):
        if nxt not in seen:
            seen.add(nxt)
            q.append(nxt)
blast_radius = len(seen)  # 3 downstream assets across 2 regions
```

### 4. Break-It #7: Failure Mechanisms & Permanent Fixes

#### Break-It #7a — `INFORMATION_SCHEMA` Lookup Crash

- **Failure symptom:** Passing `acme-lakehouse-prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS` (or lowercase `information_schema.tables`) into `CatalogServiceClient.get_entry()` throws `PermissionDenied: projects/<dataset> not found` (or `InvalidArgument` / `NotFound`), because virtual BigQuery metadata views are not registered as standard Knowledge Catalog entries and four-segment parsing can misalign project/dataset boundaries.
- **Root-cause fix (`lakehouse_lab.catalog_ops.validate_dataplex_fqn`):** Validate **every** candidate FQN fail-closed before constructing an entry resource path or issuing an RPC:
  1. Reject blank strings, whitespace, null bytes, backslashes, `..` (including double URL-encoded `%252e%252e`), slashes, and URL schemes (`://`).
  2. Enforce `2..4` valid identifier segments matching `^[A-Za-z0-9_-]{1,128}$`.
  3. Reject any segment where `seg.lower() == "information_schema"`.
  4. When `expected_project` is supplied, reject cross-project mismatches on 3- and 4-part FQNs.
- **Zero-RPC guarantee:** `fetch_dataplex_entry_guarded()` and `search_lineage_rest()` both call `validate_dataplex_fqn()` first and raise `ValueError` locally without invoking GAPIC or HTTP clients.

#### Break-It #7b — `UpdateEntryLink` `PATCH` Full-Replace Trap

- **Failure symptom:** Sending `UpdateEntryLink` (`PATCH`, `aspect_keys=["dataplex-types.global.schema-join"]`) with only a newly inferred join list **replaces the entire `schema-join` aspect payload without merging**. Existing steward-verified `USER` joins disappear silently, causing downstream Conversational Analytics queries to hallucinate wrong join keys or Cartesian products.
- **Root-cause fix (Read-Modify-Write Merge):**
  1. Call `LookupEntryLinks` / `GetEntryLink` to fetch the existing `schema-join` joins array.
  2. Index joins by canonical normalized key `(left_table, left_col, right_table, right_col)`.
  3. Merge incoming candidates while keeping the winner under `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`, unconditionally preserving any existing join with `userManaged: true`.
  4. Send the **complete merged aspect** inside `UpdateEntryLink`.

## Hands-On Execution Guide

Run these commands from the repository root:

```bash
# 1. Preview offline plan, OpenLineage payload, 3 MCP endpoints, & Break-It #7 checks ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run (us-central1 recursive lineage query)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/demo.py --sql-dry-run

# 3. Guarded LIVE-CORE execution (includes fail-closed FQN guard + lineage SQL)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/demo.py

# 4. Complete exercise.py / exercise.sql, then run solution.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook covering OpenLineage REST payloads, 3 hosted MCP configs, multi-region PII blast-radius BFS, and live **Break-It `#7`** cells (with `tags=["raises-exception"]` on the intentional fail-closed guard demo). |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI demonstrating OpenLineage `RunEvent` construction, 3 MCP endpoints, `AuthorizedSession` REST `searchLinks` contract, and both Break-It `#7` remedies. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` prints TODOs; default raises `NotImplementedError`) to implement `merge_schema_join_aspect_rmw()` and `trace_pii_blast_radius()`. |
| [`solution.py`](./solution.py) | Complete reference solution implementing cycle-safe multi-region PII BFS and non-destructive `UpdateEntryLink` read-modify-write merging. |
| [`demo.sql`](./demo.sql) | GoogleSQL defining a governed Gold lineage view plus a `WITH RECURSIVE` impact-analysis and PII-propagation traversal query. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` guidance to flag downstream tables inheriting PII columns across regions. |
| [`solution.sql`](./solution.sql) | Reference `WITH RECURSIVE` SQL tracing multi-hop PII propagation and grouping downstream exposure by target GCP region. |

## Production Verification Checklist

- [ ] Every agent and backend service calls `validate_dataplex_fqn()` before `CatalogServiceClient.get_entry()` or Data Lineage `:searchLinks`.
- [ ] All `UpdateEntryLink` (`PATCH`) callers perform read-modify-write merging and preserve `userManaged: true` joins.
- [ ] External pipelines send OpenLineage `START`/`COMPLETE`/`FAIL` payloads with `x-goog-user-project` and non-empty `origin.name` (passing Lesson `04.2` custom lineage org policy).
- [ ] Agent MCP configurations point to the three canonical endpoints (`dataplex/mcp`, `dataplex/mcp/data-products`, `datalineage/mcp`) with read-only tool allowlists.

## Official Documentation Links

- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Data Lineage MCP Server Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp)
- [Data Lineage `search_lineage` MCP Tool](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage)
- [About Knowledge Catalog Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
