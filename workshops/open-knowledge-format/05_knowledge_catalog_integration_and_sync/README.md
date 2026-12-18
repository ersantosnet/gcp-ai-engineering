# Module 05 — Knowledge Catalog Integration & Sync

Module 05 connects portable, Git-versioned **Open Knowledge Format (OKF v0.3)** bundles to **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)**. Git excels at peer review, diffing, and CI validation, while Knowledge Catalog provides centralized IAM-trimmed discovery across thousands of tables, token-budgeted context retrieval (`lookupContext`), Business Glossaries, verified join contracts (`schema-join`), event-driven Pub/Sub notifications (`metadataFeeds`), bulk GCS JSONL imports (`metadataJobs`), and managed Remote MCP endpoints.

**Workshop Hub:** [Open Knowledge Format (OKF v0.3) Workshop](../README.md) · **Lecture:** [Lecture 05](../lectures/05_knowledge_catalog_integration_and_sync.md) · **ADR:** [ADR-05](../architectures/05_adr_dual_path_knowledge_catalog_bridge.md) · **Cheatsheets:** [Path A vs. Path B & IAM](../cheatsheets/04_knowledge_catalog_path_a_vs_path_b_and_iam.md) · [Quotas, Remote MCP & CLI Preview](../cheatsheets/05_quotas_remote_mcp_and_cli_preview.md)

```mermaid
flowchart LR
    GIT["Git Repo: OKF v0.3 Bundle"] --> L51["05.1 Architecture, Path A vs Path B and Compliance Gate"]
    L51 --> L52["05.2 Bidirectional Sync, Orphan Diff and kcmd Preview"]
    L52 --> L53["05.3 Retrieval Triad, Glossaries, EntryLinks and IAM Traps"]
    L53 --> L54["05.4 Bulk metadataJobs, metadataFeeds, ChangeRequests and Remote MCP"]
    L54 --> M6["Module 06: Skills, Enrichment Agent, Ossie and Ecosystems"]
```

## Module Learning Objectives

1. **Choose GA Path A vs. Preview Path B rigorously (`05.1`):** Map OKF v0.3 fields into `EntryGroup` `okf-retail-v03` and custom `AspectType` `okf-concept-v03` (`us-central1`) under exact AIP-122 naming and payload caps (`120 KB` `Aspect.data`, `100 KiB` `overview.content`), and enforce `check_preview_compliance_gate()` whenever VPC-SC, CMEK, DRZ, Access Transparency (AXT), or Assured Workloads is required.
2. **Synchronize bundles idempotently without Node supply-chain risk (`05.2`):** Run pure-Python `dataplex_v1` `push`/`pull`/`diff` with orphan detection (`1,500` write / `6,000` read req/min quotas), preview `@google-cloud/kcmd` commands safely via `command_builder()` (avoiding the unrelated unscoped `kcmd` Kafka CLI collision), bridge OKF `v0.2`↔`v0.3` without touching read-only `catalog.yaml`, and bound Preview Knowledge Studio rollouts (`500` targets / `100` `AgentTask`s / `0.85` & `5 pp`).
3. **Retrieve governed context and neutralize IAM / FQN traps (`05.3`):** Chain `searchEntries` (`500`/`100`) -> `lookupContext` (`<= 10` entries) -> `entries.get(view=ALL)`, apply Business Glossary (`5,000`/`200`/`3`), `schema-join` (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`), and Data Product (`1,000`/`10`/`50`/`3`) rules, segregate `EntryGroup` IAM (`roles/viewer` export and `contentUser` + `catalogViewer` traps), handle async `@bigquery` lag retries, and enforce `INFORMATION_SCHEMA` / cross-project FQN guards paired with [`demo.sql`](./05.3_lookup_context_glossaries_and_entry_links/demo.sql).
4. **Scale to bulk jobs, event feeds, and server-free Remote MCP (`05.4`):** Guard bulk GCS JSONL `metadataJobs` (`IMPORT` `< 1 GiB`/file, `3 GB`/job, empty-file `FULL` wipe block `F-08`; `EXPORT` `1M` entries/file, `10 GB`/org/day exported, `100 GB`/org/day scanned), consume Pub/Sub `metadataFeeds` (`10 min` activation delay), seed drafts with `DATA_DOCUMENTATION` scans, batch non-transactional `changeRequests` (`<= 250` ops), and wire Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools) plus local MCP Toolbox `v0.31.0+` (`search_aspect_types`).

## Lesson Directory

| Lesson | Core APIs & Security Controls | Key Fixtures & Artifacts | Files |
| :--- | :--- | :--- | :--- |
| **[05.1 — OKF to Knowledge Catalog Architecture & Mapping](./05.1_okf_to_knowledge_catalog_architecture_and_mapping/README.md)** | `map_okf_doc_to_catalog_entry`, `map_catalog_entry_to_okf_doc`, `check_preview_compliance_gate` | `data/bundles/acme_retail_v03/`, `okf-retail-v03`, `okf-concept-v03`, `okf-retail-context-set` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[05.2 — Bidirectional Sync, `@google-cloud/kcmd` & Connector Workflows](./05.2_bidirectional_sync_kcmd_and_connector_workflows/README.md)** | `diff_bundle_vs_catalog`, `push_bundle_to_catalog`, `pull_bundle_from_catalog`, `command_builder`, `migrate_v02_to_v03` (`F-07`) | `data/bundles/acme_retail_v03/`, `data/bundles/acme_retail_v02_context_set/` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[05.3 — `lookupContext`, Glossaries, `EntryLink`s & IAM Traps](./05.3_lookup_context_glossaries_and_entry_links/README.md)** | `lookup_entry_context`, `wait_for_bigquery_entry`, `check_fqn_allowed`, `canonicalize_googlesql`, `SCHEMA_JOIN_PRECEDENCE` (`F-06`) | `demo.sql`, `acme_retail_v03`, `@bigquery` async retry & IAM Break-It suite | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| **[05.4 — Bulk `metadataJobs`, Feeds, Hosted MCP & `changeRequests`](./05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/README.md)** | `build_metadata_import_job_spec` (`F-08`), `build_batch_change_request`, `HOSTED_MCP_ENDPOINTS`, `ANALYST_READONLY_MCP_ALLOWLIST`, `MCP_TOOLBOX_PREBUILT_TOOL` | `15`-tool Remote MCP inventory, MCP Toolbox `search_aspect_types`, docs-only `kcmd mcp` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Quick Offline Verification Commands

Run every Module 05 lesson offline (`--dry-run`, zero GCP charges, zero network traffic):

```bash
cd workshops/open-knowledge-format
uv run python 05_knowledge_catalog_integration_and_sync/05.1_okf_to_knowledge_catalog_architecture_and_mapping/demo.py --dry-run
uv run python 05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/demo.py --dry-run
uv run python 05_knowledge_catalog_integration_and_sync/05.3_lookup_context_glossaries_and_entry_links/demo.py --dry-run
uv run python 05_knowledge_catalog_integration_and_sync/05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/demo.py --dry-run
```

## Official Documentation Links

| Topic | Official Reference |
| :--- | :--- |
| Knowledge Catalog Introduction | [Knowledge Catalog Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) |
| Context Sets & Knowledge Studio | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) · [Knowledge Studio](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio) |
| Quotas, Naming & IAM | [Quotas](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) · [Resource Naming (AIP-122)](https://docs.cloud.google.com/knowledge-catalog/docs/guidelines-resources) · [IAM & Access Control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) |
| Bulk Jobs, Feeds & Remote MCP | [Import Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/import-metadata) · [Metadata Change Feeds](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) · [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) |
| Upstream OKF Catalog Connector | [`connectors/gcp-knowledge-catalog.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
