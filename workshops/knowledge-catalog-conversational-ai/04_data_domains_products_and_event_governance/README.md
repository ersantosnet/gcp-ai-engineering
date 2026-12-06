# Module 04 — Data Domains, Products & Event-Driven Governance

Module 04 builds the **organizational, contractual, event-driven, and security-enforcement layer** of Google Cloud Knowledge Catalog across the 4-vertical `kc_ai_workshop` data mesh. Once Module 03 establishes table-level quality and lineage, Module 04 answers four enterprise scaling questions: who owns each vertical, how are assets packaged with SLAs and approvals, how do downstream AI caches react when metadata changes, and how do database-level masking and residency rules enforce sovereignty?

```mermaid
flowchart LR
  DOM["04.1 Data Domains (vs Legacy Lake Zones)"] --> PROD["04.2 Data Products & ChangeRequests (<= 50 Assets, <= 3 Access Groups)"]
  PROD --> FEED["04.3 metadataFeeds -> Pub/Sub (Signature-Only + Hydration)"]
  FEED --> CACHE["Idempotent LLM Context Cache Invalidation"]
  PROD --> FGAC["04.4 Fine-Grained Access (DataPolicy Masking, RLS, VPC-SC, CMEK)"]
  FGAC --> AGENTS["Sovereign Conversational Analytics & ADK Agents"]
```

## Module Learning Objectives

1. **Separate business ownership from physical storage (`04.1`):** Design **Data Domains** and subdomains (Preview: `5` nesting levels, `50` direct subdomains, `1,000`/region, `500` resources) via `build_data_domain_rest_request` and avoid conflating them with legacy Dataplex Lake **`Zones` (`Raw` / `Curated`)**.
2. **Package governed Data Products with approval workflows (`04.2`):** Build `DataProduct` and `DataAsset` resources via `dataplex_v1.DataProductServiceClient` (`<= 50` assets/product, `<= 3` access groups), attach `refresh-cadence` and `overview` contracts, and submit **Governance Workflow** change requests (`90-day` TTL) using `dataplex_v1.ChangeRequest` and `build_change_request_rest_request`.
3. **Automate reactive governance (`04.3`):** Configure `metadataFeeds` (`CatalogServiceClient.create_metadata_feed`) to publish at-least-once, **signature-only** Pub/Sub notifications to `kc-ai-metadata-feeds` (`10-min` activation lag), then hydrate entries via `lookup_entry` / `get_entry` with idempotent deduplication to invalidate stale LLM context caches.
4. **Enforce fine-grained access and sovereignty (`04.4`):** Combine BigQuery `DataPolicy` dynamic data masking (leveraging the **policy-tag exemption** beyond Data Catalog's `2026-06-01` deprecation), `CREATE ROW ACCESS POLICY` row-level security, VPC-SC perimeters, and CMEK boundaries—including explicit Preview compliance limits.

## Lesson Directory

| Lesson | Primary APIs & Artifacts | Key Workshop Resources | Files |
| :--- | :--- | :--- | :--- |
| **[04.1 — Data Domains vs. Legacy Lake Zones](./04.1_data_domains_vs_legacy_lake_zones/README.md)** | REST v1 `dataDomains` (`build_data_domain_rest_request`), hierarchy quotas (`5` levels / `50` sub / `1,000` region / `500` resources) | 4-vertical domain tree (`retail`, `fintech`, `insurance`, `healthcare-ops`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[04.2 — Data Products, Contracts & Governance Workflows](./04.2_data_products_contracts_and_governance_workflows/README.md)** | `DataProductServiceClient`, `DataProduct`, `DataAsset`, `ChangeRequest`, REST v1 `changeRequests` (`90-day` TTL) | `retail_fct_orders_certified`, `thelook_products_copy`, `fintech_loan_ledger` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[04.3 — Event-Driven Governance with Metadata Feeds](./04.3_event_driven_governance_with_metadata_feeds/README.md)** | `CatalogServiceClient.create_metadata_feed`, `MetadataFeed`, Pub/Sub signature-only hydration via `lookup_entry` | Pub/Sub topic `kc-ai-metadata-feeds` (`infra/main.tf`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[04.4 — Fine-Grained Access, Masking, RLS & Sovereignty](./04.4_fine_grained_access_masking_rls_and_sovereignty/README.md)** | BigQuery `DataPolicy` masking, policy-tag exemption (`2026-06-01`), `CREATE ROW ACCESS POLICY`, VPC-SC & CMEK | `kc_banking_customers_pii`, `retail_fct_orders_certified`, `ins_policy_master` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |

## SDK vs. REST v1 Verification Matrix

| Capability | Installed SDK Support (`google-cloud-dataplex==2.22.0`) | Module 04 Approach |
| :--- | :--- | :--- |
| Data Domains (Preview) | `DataDomainServiceClient` absent from `2.22.0` | `kc_ai_lab.catalog_ops.build_data_domain_rest_request` + `invoke_dataplex_rest_v1` |
| Data Products & Data Assets | Native (`dataplex_v1.DataProductServiceClient`) | Native SDK client with `<= 50` asset / `<= 3` access-group guards |
| Governance Workflows (`ChangeRequest`, Preview) | `dataplex_v1.ChangeRequest` proto present; `ApprovalWorkflowServiceClient` absent from `2.22.0` | Proto validation + `build_change_request_rest_request` REST v1 fallback |
| Metadata Change Feeds | Native (`CatalogServiceClient.create_metadata_feed`, `MetadataFeed`) | Native SDK client + idempotent Pub/Sub hydration handler |
| BigQuery `DataPolicy` & RLS | `google-cloud-bigquery` for GoogleSQL RLS; REST/gcloud for `DataPolicy` | Validated `demo.sql` RLS & masking patterns + REST payload builder |

## Quick Verification Commands

```bash
uv run python 04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/demo.py --dry-run
uv run python 04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/demo.py --dry-run
uv run python 04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/demo.py --dry-run
uv run python 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/demo.py --dry-run
```

## Official Documentation References

| Topic | Documentation |
| :--- | :--- |
| Data Domains Overview | [Data domains overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview) |
| Data Products Overview | [Data products overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) |
| Governance Workflows | [About governance workflows](https://docs.cloud.google.com/knowledge-catalog/docs/about-governance-workflows) |
| Metadata Change Feeds | [Metadata change feeds overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) |
| IAM, CMEK & VPC-SC | [IAM and access control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) · [CMEK](https://docs.cloud.google.com/knowledge-catalog/docs/cmek) · [VPC Service Controls](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
