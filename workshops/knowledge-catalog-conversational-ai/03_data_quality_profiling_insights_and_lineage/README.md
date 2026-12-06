# Module 03 — Data Quality, Profiling, Insights & Lineage

Module 03 builds the **trust and observability layer** of Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog) over the 4-vertical `kc_ai_workshop` synthetic data mesh. Before a conversational analytics agent generates SQL or summarizes enterprise documents, it needs verifiable answers to four questions: what shape does the data have, does it pass quality contracts, what does it mean in business terms, and where did sensitive columns come from?

```mermaid
flowchart LR
  S1["BigQuery Tables & GCS ObjectTable"] --> L1["03.1 Data Profiling (Standard, Lightweight, Unstructured)"]
  S1 --> L2["03.2 Auto Data Quality (7 Dimensions & Trust Gate)"]
  L1 --> L3["03.3 Data Documentation & Enrichment Tasks"]
  L2 --> G["Layer 1 Metadata Gate (0 B on Failing DQ)"]
  S1 --> L4["03.4 Data Lineage (Streaming, OpenLineage v1, PII Trace)"]
  L3 --> C["AI-Ready Catalog Context (lookup_context)"]
  L4 --> G
  G --> C
```

## Module Learning Objectives

1. **Choose the right profiling scan mode (`03.1`):** Configure `DataScanServiceClient` for `STANDARD`, `LIGHTWEIGHT` (Preview), and `UNSTRUCTURED` (Preview via REST v1 fallback producing `graph-profile` aspects over `kc_ai_workshop.obj_governance_sops`), and unify billing through `DataScan.execution_identity`.
2. **Enforce rules-as-code and circuit-breaker gates (`03.2`):** Validate declarative Auto Data Quality YAML specs across all 7 quality dimensions using `dataplex_v1.DataQualitySpec.from_json`, then block queries against failing tables (`kc_ai_workshop.ins_claims_txn`) at `0 B` billed with `kc_ai_lab.safety.check_metadata_gate`.
3. **Automate business descriptions responsibly (`03.3`):** Build `DATA_DOCUMENTATION` scans (`dataplex_v1.DataDocumentationSpec`) and design governed **Enrichment Tasks** across the 4 maturity tiers (*Basic*, *Grounded*, *Automated*, *Self-learning*) using GCS SOP documents in `data/knowledge_signals/`.
4. **Trace column-level PII leakage (`03.4`):** Query `datalineage.googleapis.com` with `search_links` and `search_lineage_streaming`, emit custom **OpenLineage v1** events within the `5 MB` payload limit, and trace `contact_email` in `kc_ai_workshop.stg_pii_leak_demo` back to `kc_ai_workshop.kc_banking_customers_pii`.

## Lesson Directory

| Lesson | Primary APIs & Artifacts | Key Workshop Tables / Files | Files |
| :--- | :--- | :--- | :--- |
| **[03.1 — Data Profiling: Standard, Lightweight & Unstructured](./03.1_data_profiling_standard_lightweight_and_unstructured/README.md)** | `DataScanServiceClient`, `DataProfileSpec.Mode.LIGHTWEIGHT`, REST v1 `UNSTRUCTURED` (`graph-profile`), `ExecutionIdentity` | `retail_fct_orders_certified`, `obj_governance_sops` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[03.2 — Auto Data Quality, Rules-as-Code & Trust Gate](./03.2_auto_data_quality_rules_as_code_and_trust_gate/README.md)** | `DataQualitySpec.from_json`, `${data()}` SQL assertions, `check_metadata_gate`, `plot_dq_scorecard` | `retail_fct_orders_certified`, `ins_claims_txn`, `data/dq_rules/*.yaml` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| **[03.3 — Data Documentation, Insights & Enrichment Tasks](./03.3_data_documentation_insights_and_enrichment_tasks/README.md)** | `DataDocumentationSpec`, `GenerationScope`, 4-tier Enrichment Tasks (`85%` confidence / `<= 5pp` accuracy guard) | `fintech_loan_ledger`, `data/knowledge_signals/*` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[03.4 — Data Lineage, Streaming, OpenLineage & PII Trace](./03.4_data_lineage_streaming_openlineage_and_pii_trace/README.md)** | `LineageClient.search_links`, `search_lineage_streaming`, `process_open_lineage_run_event`, `DependencyType` | `stg_pii_leak_demo`, `kc_banking_customers_pii`, `fintech_acct_balances` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |

## SDK vs. REST v1 Verification Matrix

Every script in Module 03 runs offline with `--print-plan` or `--dry-run` to validate protobuf schemas and request payloads before touching Google Cloud.

| Capability | Installed SDK Support | Module 03 Approach |
| :--- | :--- | :--- |
| Standard & Lightweight Data Profiling | Supported (`google-cloud-dataplex==2.22.0`, `DataProfileSpec.Mode.LIGHTWEIGHT`) | Native `dataplex_v1.DataScanServiceClient` |
| Unstructured Data Profiling (`graph-profile`) | Preview (`UnstructuredDataProfileSpec` absent from `2.22.0`) | `kc_ai_lab.catalog_ops.build_unstructured_profile_rest_request` + `invoke_dataplex_rest_v1` |
| Auto Data Quality (`DataQualitySpec`) | Supported (`DataQualitySpec.from_json`, `template_reference`, `sql_assertion`) | Native `dataplex_v1.DataScanServiceClient` + local YAML validation |
| Data Documentation Scans | Supported (`dataplex_v1.DataDocumentationSpec`) | Native `dataplex_v1.DataScanServiceClient` |
| Enrichment Tasks | Preview (UI / REST orchestration) | Structured task spec builder, SOP grounding manifest, and auto-publish guard |
| Lineage Streaming & OpenLineage v1 | Supported (`google-cloud-datacatalog-lineage==0.7.1`) | Native `datacatalog_lineage_v1.LineageClient` |

## Quick Verification Commands

Run all offline contract checks from the workshop root without modifying cloud resources:

```bash
uv run python 03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/demo.py --dry-run
uv run python 03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/demo.py --dry-run
uv run python 03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/demo.py --dry-run
uv run python 03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/demo.py --dry-run
```

## Official Documentation References

| Topic | Documentation |
| :--- | :--- |
| Data Profiling Overview | [Data profiling overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview) |
| Auto Data Quality Overview | [Auto data quality overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) |
| Data Insights & Documentation | [Data insights for structured data](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) |
| Enrichment Tasks | [About enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks) |
| Data Lineage | [About data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
