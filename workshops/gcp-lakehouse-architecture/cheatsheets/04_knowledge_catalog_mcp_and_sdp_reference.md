# Cheatsheet 04 — Knowledge Catalog, OpenLineage, Remote MCP & SDP Reference

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `04` (`04.1`–`04.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 04](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) | [ADR 04](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Operational reference for **Knowledge Catalog** (formerly Dataplex Universal Catalog), automated discovery, glossaries, AI Data Insights, `schema-join` relationships, Metadata Change Feeds, Profiling & `GraphProfile`, Auto Data Quality, OpenLineage, the three Knowledge Catalog Remote MCP endpoints, fail-closed `INFORMATION_SCHEMA` FQN validation, and Sensitive Data Protection (`SDP` / Cloud DLP v2).

## 1. Discovery, Glossaries, Insights & Metadata Change Feeds

| Capability | API / Spec / Mechanism | Key Limit or Contract |
| :--- | :--- | :--- |
| **Automated Discovery** | GCS & BigLake asset scans registering Entries and EntryGroups | Co-locate EntryGroups in `us-central1` matching writable Lakehouse tables. |
| **Business Glossaries** | Hierarchical Glossary -> Category -> Term; bulk import/export via JSON `metadataJobs` + Google Sheets round-trip sync | Link Terms to columns via EntryLinks to standardize semantic grounding across BI and AI agents. |
| **Managed Connectivity** | Pre-built connectors for `dbt`, Databricks Unity Catalog, SAP CSN, Snowflake, Hive, and relational catalogs | Imports external technical metadata into unified Knowledge Catalog search without moving table bytes. |
| **AI Data Insights** | `DataDocumentationSpec` (works over BigQuery, Iceberg, Hive, and SAP BDC entries) | Generates table/column descriptions, join hints, and representative SQL queries automatically. |
| **Data Relationships (`schema-join`)** | EntryLinks capturing foreign-key/join cardinality | **Strict Precedence:** `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` (human-curated joins always override inferred ones). |
| **Metadata Change Feeds** | Pub/Sub stream of catalog mutation events | **`10`-minute activation** delay · **signature-only** payloads (fetch current entry via API) · **at-least-once** delivery (implement idempotent deduplication). |
| **Metadata Export** | `export-metadata` batch job | Emits Hive-partitioned `.jsonl` files (up to **`1M` entries per file**) for backup, search indexing, or BigQuery audit joins. |

## 2. Profiling, `GraphProfile`, Auto Data Quality & Custom Constraints

| Capability | Modes / Spec | Operational Limits & Rules |
| :--- | :--- | :--- |
| **Serverless Data Profiling** | `STANDARD` (full column stats, quantiles, top-N) vs. `LIGHTWEIGHT` (fast schema/nullness summary) | Run `LIGHTWEIGHT` on high-churn Silver partitions; `STANDARD` on certified Gold `DataProducts`. |
| **Unstructured Profiling (`GraphProfile`)** | `UnstructuredDataProfileSpec` | **REST-only** API invocation · **`140` scans/day** cap; outputs entity/relationship `GraphProfile` metadata over GCS document corpora. |
| **Auto Data Quality (`DataScan`)** | Policy-as-Code YAML rules (`nonNullExpectation`, `rangeExpectation`, `setExpectation`, `sqlAssertion`, `rowConditionExpectation`) | Supports sampling, incremental row filters, failure threshold actions (Pub/Sub alert / BigQuery failure-export table), and blocking CI/CD or Composer 3 gates. |
| **AI Metadata Enrichment Agents** | `build-agent-to-enrich-metadata` pattern | Drafts descriptions/tags from profiling stats + sample headers; route bulk commits through `ApprovalWorkflowService` rather than direct unreviewed overwrite. |
| **Custom Org Policy Constraints** | `dataplex.googleapis.com` and `datalineage.googleapis.com` CEL constraints | Up to **`20` custom constraints per resource** (for example, requiring owner aspects or approved regions on DataProducts and EntryGroups). |

### Sample Auto Data Quality Rule Snippet (Policy-as-Code YAML)

```yaml
rules:
  - column: order_id
    dimension: COMPLETENESS
    threshold: 1.0
    nonNullExpectation: {}
  - column: amount_usd
    dimension: VALIDITY
    threshold: 0.995
    rangeExpectation:
      minValue: "0"
      maxValue: "1000000"
      strictMinEnabled: false
  - dimension: INTEGRITY
    threshold: 1.0
    sqlAssertion:
      sqlStatement: "SELECT * FROM ${data()} WHERE ship_date < order_date"
```

## 3. OpenLineage, Three Remote MCP Endpoints & Fail-Closed Guards

### Knowledge Catalog & Data Lineage Remote MCP Fleet

All three remote MCP servers require **`roles/mcp.toolUser`** alongside underlying `roles/dataplex.*` or `roles/datalineage.*` IAM permissions and pass `x-goog-user-project: <PROJECT_ID>`:

| Remote MCP Endpoint | Primary Tools / Surface | Typical Agentic Workflow |
| :--- | :--- | :--- |
| **`https://dataplex.googleapis.com/mcp`** | Search entries, inspect aspects, fetch glossary terms, call `lookupContext` | Grounding Conversational Analytics, ADK `2.15` agents, and data discovery tools. |
| **`https://dataplex.googleapis.com/mcp/data-products`** | Discover, inspect, and resolve certified `DataProducts` and `AccessGroups` | Domain-level product recommendation and self-service access request routing. |
| **`https://datalineage.googleapis.com/mcp`** | `search_lineage` (upstream provenance + downstream blast radius) | Pre-change schema impact analysis, PII propagation tracing, and AIOps root-cause analysis. |

### OpenLineage Ingestion

- **Native auto-lineage:** BigQuery, Dataflow, Managed Spark, Dataform, and Cloud Composer 3 emit lineage automatically once `datalineage.googleapis.com` is enabled.
- **Custom/external engines:** Emit OpenLineage `START`/`COMPLETE`/`FAIL` JSON payloads via **`processOpenLineageRunEvent`** for Trino, Flink, DuckDB, `dbt`, or Cloud Run Jobs micro-ETL.
- **Multi-region impact analysis:** Trace `source -> process -> target` hops across `us-central1` and cross-region replicas to detect downstream Gold tables, dashboards, and Feature Views before breaking DDL.

### Break-It `#7`: Two Catalog Runtime Traps

1. **`INFORMATION_SCHEMA` `PermissionDenied` Crash:** Passing a BigQuery `INFORMATION_SCHEMA` virtual view FQN (for example, `my-proj.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS`) to `CatalogServiceClient.get_entry()` raises `PermissionDenied` / `NotFound` errors. **Fix:** Always call `lakehouse_lab.catalog_ops.validate_dataplex_fqn(fqn)` first — it fails closed (`(False, reason)`) on `information_schema` segments, `..` traversal, blanks, or cross-project mismatches before issuing any RPC.
2. **`UpdateEntryLink` `PATCH` Full-Replace Trap:** Updating an `EntryLink` via `PATCH` replaces the full aspect/reference collection if omitted fields are not preserved — always perform a read-modify-write cycle (`get` -> merge -> `patch` with explicit `update_mask` / `etag`).
3. **Async Eventual Consistency Lag:** Newly created BigQuery or Iceberg tables can take several seconds to sync into Knowledge Catalog; apply bounded exponential backoff retries when querying `get_entry()` immediately after DDL.

## 4. Sensitive Data Protection (`SDP` / Cloud DLP v2) & `DataPolicy` v2

### Multi-Cloud SDP Discovery

| Target Platform | Scope & Sampling | Automated Governance Output |
| :--- | :--- | :--- |
| **BigQuery & BigLake / Iceberg** | Organization, folder, project, or dataset schedule | Table & column Data Profiles with sensitivity score, data risk score, and predicted InfoTypes. |
| **Cloud Storage (`GCS`)** | Structured (Parquet/CSV/Avro) and unstructured objects | Bucket & file-store profiles identifying PII sprawl in Bronze landing zones. |
| **Vertex AI / Agent Platform Datasets** | Training corpora and feature sources | Pre-training PII checks before model fine-tuning or RAG indexing. |
| **Amazon S3 (Cross-Cloud)** | Multi-cloud discovery (up to **`30 GB`** sampling per configuration) | Classifies borderless S3 Iceberg/Parquet buckets prior to federation or CDC migration. |

### Dynamic Masking (`DataPolicy` v2), Crypto & Policy Tags

| Capability | Supported Modes / Rule | Watchpoint |
| :--- | :--- | :--- |
| **`DataPolicy` v2 Masking** | `ALWAYS_NULL`, `DEFAULT_MASKING_VALUE`, `SHA256`, `FIRST_FOUR_CHARACTERS`, `LAST_FOUR_CHARACTERS`, `EMAIL_MASK`, `DATE_YEAR_MASK`, plus custom masking routines | Assign `roles/bigquerydatapolicy.maskedReader` to analysts; privileged stewards hold `roles/datacatalog.categoryFineGrainedReader`. |
| **Format-Preserving / Deterministic Encrypt** | `DLP_DETERMINISTIC_ENCRYPT` / Cloud KMS wrapped keys | Enables privacy-preserving equality joins on pseudonymized customer IDs without exposing raw values. |
| **Compute Delegation (Spark-BQ Connector)** | Spark reads BigQuery tables via Storage Read API respecting Policy Tags, masking, and RLS | Never bypass masked BigQuery tables by granting raw GCS object reads to Spark workers. |
| **Cross-Location Policy Tags (Break-It `#8`)** | Policy Tag taxonomies are **location-scoped** (`us-central1` vs. `US` vs. `EU`). | **`taxonomies:import`** preserves taxonomy structure/IDs across locations **without syncing IAM bindings** (`categoryFineGrainedReader` / `maskedReader`). Automate IAM binding replication in Terraform right after import. |
| **DLP Findings Count Formula** | `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` | Always sum across all `transformation_summaries` and nested `results` (never take `len(summaries)`), and always invoke **Cloud DLP v2 strictly before Regional Model Armor**. |

## Official Documentation

- [Lakehouse Knowledge Catalog Insights Support](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [Knowledge Catalog Business Glossary](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) · [Metadata Change Feeds](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Data Profiling Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview) · [Auto Data Quality](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) · [Policy-as-Code Data Quality](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow)
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) · [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) · [Data Lineage MCP (`search_lineage`)](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage)
- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
