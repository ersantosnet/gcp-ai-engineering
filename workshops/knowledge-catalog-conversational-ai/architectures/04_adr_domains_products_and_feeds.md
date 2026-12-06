# ADR-04 — Data Domains vs. Lake Zones, Data Products & `metadataFeeds`

**Status:** Accepted · **Module:** `04_data_domains_products_and_event_governance`

## Context

Teams migrating from legacy Dataplex Lakes often model `Raw` and `Curated` storage stages as Data Domains, collapsing business accountability into physical ingestion buckets. In addition, polling catalog APIs to detect metadata drift wastes quota and introduces stale LLM context caches.

## Decision

1. **Strict Separation of Data Domains & Lake Zones:** Model `DataDomain` hierarchies around business ownership (up to `5` nesting levels, `50` direct subdomains, `1,000`/region, `500` resources) and keep `Raw`/`Curated` explicitly documented as legacy Lake `Zones`. Because `DataDomainServiceClient` and `ApprovalWorkflowServiceClient` are absent from `google-cloud-dataplex==2.22.0`, expose validated REST v1 helpers (`build_data_domain_rest_request`, `build_change_request_rest_request`).
2. **Data Product Contracts:** Package consumer-facing assets via `DataProductServiceClient` (`<= 50` assets/product, `<= 3` access groups) with `refresh-cadence` SLAs, Gemini `overview` aspects, and HITL Governance Workflow `changeRequests` (`90-day` TTL).
3. **Event-Driven Signature Hydration:** Subscribe to `metadataFeeds` on Pub/Sub (`kc-ai-metadata-feeds`), designing consumers for `10-minute` activation lag, at-least-once delivery, and **signature-only** payloads that hydrate current entry data via `CatalogServiceClient.lookup_entry`.
4. **Fine-Grained Access & Compliance Transparency:** Enforce BigQuery `DataPolicy` dynamic masking (using exempt policy tags) and row-access policies for sensitive columns while explicitly marking Preview CMEK/VPC-SC/DRZ gaps on Governance Workflows and Knowledge Studio.

## Consequences

- **Positive:** Scales ownership cleanly across federated enterprise teams and keeps agent context caches fresh without continuous polling.
- **Trade-off:** Consumers must implement idempotent event deduplication and backoff against transient hydration errors.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
