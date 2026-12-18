# Cheatsheet 04 — Knowledge Catalog Path A vs. Path B, AIP-122 & IAM

## Path A (GA) vs. Path B (Preview) Decision Matrix

| Attribute | Path A — Custom `okf-concept-v03` `AspectType` (GA) | Path B — Managed Context Sets (Preview) |
| :--- | :--- | :--- |
| **Launch Stage** | Core Dataplex / Knowledge Catalog `v1` is **GA** (`requestBatchMetadataChange` is Preview). | **Preview** (launched Nov 24, 2026). |
| **OKF Version** | Native **OKF v0.3** (`okf-retail-v03` + `okf-concept-v03`). | **OKF v0.2** (`okf-retail-context-set`, `type="context-set"`, `bundle/`, `_links.yaml`, read-only `catalog.yaml`). |
| **Sync Tooling** | Pure-Python `dataplex_v1.CatalogServiceClient` (`push`/`pull`/`diff` + orphan detection) & GCS JSONL `metadataJobs`. | Scoped `@google-cloud/kcmd` (docs-only CLI preview), `curate-context`, Knowledge Studio. |
| **VPC-SC / CMEK / DRZ** | Supported (inherits GA project posture). | **Excluded** on Preview Knowledge Studio & enrichment tasks. |
| **AXT & Assured Workloads** | Supported per GA service terms. | **Excluded** (no Access Transparency or FedRAMP/CJIS/IL4-5/HIPAA) on Preview Knowledge Studio & enrichment tasks. |
| **When to Choose** | Regulated production workloads, native v0.3 trust/attestation metadata, Python-only 5-runtime portability. | Exploratory conversational context curation where Preview exclusions are acceptable and `okf_lab.migration` bridges v0.2↔v0.3. |

## OKF v0.3 → Knowledge Catalog Path A Field Mapping

| OKF v0.3 Field | Knowledge Catalog Destination | Constraint / Cap |
| :--- | :--- | :--- |
| `title`, `description` | Native `Entry.entry_source.display_name` / `description` | Indexed in `searchEntries` |
| `tags[]` | Native entry labels set to `"true"` | Max `128` chars per label; only `"true"` labels read back as tags |
| `resource` | Native `Entry.entry_source.resource` | Canonical asset URI |
| Markdown body | `dataplex-types.global.overview` (`overview.content`) | Max **`100 KiB`** |
| `type`, `generated`, `sources`, `verified`, `status`, `stale_after`, `superseded_by`, `x-*`, `trust_tier` | Custom aspect `okf-concept-v03` (`us-central1`) | `Aspect.data` max **`120 KB`** UTF-8 JSON (`schema` & `data-profile` exempt; `data-profile` max **`1 MB`**) |

- **Non-`.md` assets & relative links:** Native catalog sync carries Markdown concepts only; relative links stored verbatim resolve inside Git bundles, while cross-asset catalog joins use typed `EntryLink`s (`schema-join`, `definition`).
- **Git remains source of truth:** Deletes/renames orphan remote entries unless reconciled with `diff_bundle_vs_catalog()`.

## Exact AIP-122 Resource Naming Rules

| Resource ID | Allowed Characters | Workshop Example |
| :--- | :--- | :--- |
| `entryGroupId`, `aspectTypeId`, `glossaryId` | Lowercase letters, digits, **hyphens, and underscores** (`[a-z0-9_-]`, 1–63 chars; system groups start with `@`, e.g., `@bigquery`) | `okf-retail-v03`, `okf-concept-v03` *(uniform hyphens adopted)* |
| `entryLinkId`, `dataProductId`, `dataAssetId` | Strictly **hyphens only** (RFC-1034, no underscores) | `okf-orders-join`, `retail-margin-dp` |
| `dlp_template_id`, `model_armor_template_id` | Strictly **hyphens only** (`^[a-z][a-z0-9-]{0,62}$`) | `okf-workshop-dlp-deid`, `okf-workshop-ma-guard` |

## IAM Matrix & Critical Traps

| Surface / Role | Exact Capability | Operational Trap to Avoid |
| :--- | :--- | :--- |
| Project `roles/viewer` | Strict superset of `roles/dataplex.catalogViewer` **plus `dataplex.entryGroups.export`** | **No entry-level ACLs inside an `EntryGroup`!** Segregate confidentiality tiers into separate `EntryGroup`s. |
| `roles/dataplex.contentCreator` | Create context sets in a project | Creator receives `contentAdmin` on first `kcmd push`; teammates/agents get **no** inherited read access. |
| `roles/dataplex.contentViewer` | Discover context sets without reading entries | Cannot read entry contents or propose changes. |
| `roles/dataplex.contentUser` | View entries & propose changes in a context set | **Lacks `dataplex.entryLinks.get`** — always pair with `roles/dataplex.catalogViewer`. |
| `roles/dataplex.contentEditor` | Create, update, delete, and link entries in a context set | Scoped to a context set. |
| `roles/dataplex.contentAdmin` | Manage IAM permissions on or delete a context set | Grant explicitly to secondary stewards; do not leave single-owner creator lock-in. |
| `roles/dataplex.entryGroupOwner` / `entryOwner` | Pre-existing roles (not deprecated overall) | Context-set permissions are slated for removal from both roles; never grant them in new Terraform (`infra/main.tf` bans both). |
| `active_principal_member` network IAM | Subnet-scoped `roles/compute.networkUser` | Never grant project-wide `roles/compute.networkAdmin` or `roles/owner`. |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
