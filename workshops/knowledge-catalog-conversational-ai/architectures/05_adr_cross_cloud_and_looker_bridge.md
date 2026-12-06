# ADR-05 — Cross-Cloud Managed Connectivity & Looker Core Auto-Sync

**Status:** Accepted · **Module:** `05_managed_connectivity_and_cross_cloud_federation`

## Context

Enterprise semantic definitions span `dbt Core / Cloud`, Databricks Unity Catalog, Snowflake Horizon, SAP Business Data Cloud (BDC), and Looker Core. Teaching all external connectors inside one dense lesson overloads learners, while requiring live paid licenses for every vendor breaks workshop reproducibility.

## Decision

1. **Dedicated 4-Lesson Cross-Cloud Module (`M05`):** Give `dbt Core` (`05.1`), Databricks Unity & Snowflake Horizon (`05.2`), SAP BDC zero-copy (`05.3`), and Looker Core & LookML auto-sync (`05.4`) separate `~30`-minute labs.
2. **Hands-On First, Deterministic Dry-Run for Licensed SaaS:** Execute `dbt Core` (`data/dbt_sample/manifest.json` + `catalog.json`) end-to-end into `metadataJobs` JSONL and OpenLineage v1 payloads locally. Gate live calls to Databricks, Snowflake, SAP BDC, and Looker behind optional environment variables (`DATABRICKS_HOST`, `SNOWFLAKE_ACCOUNT`, `SAP_BDC_TENANT_URL`, `LOOKER_INSTANCE_URI`) and run real JSON/LookML schema contract validation whenever unset.
3. **Zero-Copy & Keyless Federation:** Use Secret Manager for Unity OAuth M2M and Horizon key-pair credentials, **Workload Identity Federation (WIF)** + BigLake Delta Sharing for SAP BDC (`CSN`/ORD), and Looker Core's managed `~4-hour` auto-sync (`manage-looker-core-metadata`) with `<= 5` curated Explores per Explore Data Agent and dashboard `agent:` binding.

## Consequences

- **Positive:** 100% of learners complete schema, mapping, and LookML verification without external vendor licenses, while teams holding active tenants can enable live sync immediately.
- **Trade-off:** External SaaS runtime connectivity cannot be exercised in anonymous CI without dedicated tenant credentials.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
