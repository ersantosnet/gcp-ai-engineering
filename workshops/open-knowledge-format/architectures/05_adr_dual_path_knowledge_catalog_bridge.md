# ADR-05 — Dual-Path Knowledge Catalog Bridge & Hosted Remote MCP

**Status:** Accepted · **Module:** [`05_knowledge_catalog_integration_and_sync`](../05_knowledge_catalog_integration_and_sync/README.md) · **Security Controls:** `F-06`, `F-07`, `F-08`

## Context

Enterprise teams want Git-versioned OKF v0.3 bundles indexed inside **Google Cloud Knowledge Catalog** for IAM-trimmed search, `lookupContext` token compression, Business Glossaries, `schema-join` relationships, Data Products, Pub/Sub change notifications, and hosted MCP access. However, two integration paths exist today with different launch stages, OKF versions, IAM models, and compliance boundaries: GA Universal Catalog APIs (`dataplex_v1`) versus Preview Context Sets (`type="context-set"`, OKF v0.2, `@google-cloud/kcmd`, Knowledge Studio). Meanwhile, bundling a custom local FastMCP server or auto-executing third-party Node CLIs introduces unnecessary attack surface and package-collision risks.

## Decision

1. **Support Both Paths with an Explicit Compliance Gate (`okf_lab/catalog_bridge.py`):**
   - **GA Path A (`okf-retail-v03` + `okf-concept-v03`):** Map native OKF v0.3 fields (`title`, `description`, `tags` as `"true"` labels `<= 128` chars, `resource`) plus a custom `okf-concept-v03` `AspectType` (`type`, `generated`, `sources`, `verified`, `status`, `stale_after`, `superseded_by`, `x-*`, `trust_tier`) anchored to `cfg.resource_region` (`us-central1`). Enforce `Aspect.data <= 120 KB` (noting `schema` and `data-profile` `1 MB` exemptions) and `overview.content <= 100 KiB`. Implement idempotent pure-Python `push`/`pull`/`diff` with explicit orphan detection.
   - **Preview Path B (`okf-retail-context-set`):** Bridge via `okf_lab.migration` (lossless OKF v0.3↔v0.2), reading tool-managed `catalog.yaml` strictly read-only. Gate Preview adoption with `check_preview_compliance_gate()`, blocking Preview Path B / Knowledge Studio whenever a workload requires **VPC-SC, CMEK, DRZ, Access Transparency (AXT), or Assured Workloads**.
2. **Accurate AIP-122 Naming & IAM Segregation:**
   - Adopt uniform hyphenated IDs across workshop resources (`okf-retail-v03`, `okf-concept-v03`, `okf-retail-context-set`) while documenting exact API rules: `entryGroupId` and `aspectTypeId` accept `[a-z0-9_-]`, whereas `entryLinkId`, `dataProductId`, and `dataAssetId` are strictly hyphens-only.
   - Segregate confidentiality tiers by `EntryGroup` because Knowledge Catalog has no entry-level ACLs and `roles/viewer` includes `entryGroups.export`. For Context Sets, pair `roles/dataplex.contentUser` with `roles/dataplex.catalogViewer` (for `dataplex.entryLinks.get`) and document that `kcmd push` grants `contentAdmin` only to the creator.
3. **Bulk Safety & Quota Discipline (`F-08`):**
   - `build_metadata_import_job_spec()` enforces `< 1 GiB`/file and `<= 3 GB`/job, rejects empty file lists or zero-byte JSONL files (blocking accidental `FULL` wipes), and requires explicit `confirm_full_wipe=True` plus `entry_group_id in allowed_entry_groups`.
   - `build_batch_change_request()` caps operations at `<= 250` (`requestBatchMetadataChange`) and marks `transactional_rollback=False` with dependency ordering (`delete_links -> delete_entries -> upsert_entries -> upsert_links`).
   - `lookup_entry_context()` enforces `1 <= len(resources) <= 10`; `wait_for_bigquery_entry()` retries async `@bigquery` registration lag with injectable exponential backoff.
4. **Server-Free MCP & Docs-Only CLI Preview (`F-07`):**
   - Omit any local FastMCP server (`mcp_server/okf_mcp.py`). Consume Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools, `MCP-Protocol-Version: 2026-07-28`, dynamic `header_provider`, positive `ANALYST_READONLY_MCP_ALLOWLIST`) plus local **MCP Toolbox `v0.31.0+`** (`toolbox --prebuilt dataplex --stdio`, exposing `search_aspect_types` — not `list_aspect_types`).
   - Keep `@google-cloud/kcmd` strictly as a docs-only `command_builder()` argv previewer (`executed: False`, zero `subprocess` execution) with an explicit supply-chain warning against the unrelated unscoped `kcmd` / `cengler/kcmd` Kafka CLI.

## Consequences

- **Positive:** Regulated workloads stay on GA Path A with full VPC-SC/CMEK/DRZ/AXT/Assured Workloads posture; notebooks run across all `5` Python runtimes without Node.js/Bun dependencies; zero accidental `FULL` import wipes or package-confusion executions.
- **Trade-off:** Preview Context Set push/pull flows are demonstrated via offline fixtures and preview command builders rather than invoking an unverified npm binary in CI.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
