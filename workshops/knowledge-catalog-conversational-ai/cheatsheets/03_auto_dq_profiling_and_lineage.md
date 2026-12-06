# Cheatsheet 03 — Auto Data Quality, Profiling & Streaming Lineage

## Profiling Modes (`DataScanServiceClient`)

| Mode | Status | Python SDK `2.22.0` Support | Output |
| :--- | :---: | :--- | :--- |
| `STANDARD` | GA | `dataplex_v1.DataProfileSpec` | Full column stats, quantiles, top-N |
| `LIGHTWEIGHT` | Preview | `dataplex_v1.DataProfileSpec.Mode.LIGHTWEIGHT` | Fast low-cost profiling |
| `UNSTRUCTURED` | Preview | **Absent — use REST v1 fallback** (`build_unstructured_profile_rest_request`) | `graph-profile` over BigLake ObjectTable |

- Set `DataScan.execution_identity` to unify BigQuery execution billing attribution.

## Auto Data Quality (`7` Dimensions, Up to `1,000` Rules / Scan)

| Dimension | Common Rule Type | Example Field |
| :--- | :--- | :--- |
| `COMPLETENESS` | `nonNullExpectation` | `order_id`, `paid_loss_usd` |
| `UNIQUENESS` | `uniquenessExpectation` | `order_id` |
| `VALIDITY` | `setExpectation` / `regexExpectation` | `status IN (...)` |
| `ACCURACY` | `rangeExpectation` | `sale_price >= 0.01` |
| `CONSISTENCY` | `rowConditionExpectation` | `ABS(net_amount - ROUND(sale_price * quantity, 2)) <= 0.02` |
| `INTEGRITY` | `sqlAssertion` (`${data()}`) | `product_id IS NULL OR product_id <= 0` |
| `FRESHNESS` | `sqlAssertion` (`${data()}`) | `MAX(loss_date) < DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)` |

- Validate YAML in CI with `dataplex_v1.DataQualitySpec.from_json(json.dumps(spec))`.
- Set `catalogPublishingEnabled: true` so `data-quality-scorecard` feeds Layer 1 AI trust gates.

## `DATA_DOCUMENTATION` & Enrichment Tasks

- 4 maturity tiers: **Basic -> Grounded -> Automated -> Self-learning**.
- Auto-publish guardrail: **`>= 85%` confidence** and **`<= 5pp` accuracy regression**.
- Scale bounds: up to **`500` target resources**, **`20–60 min`** runtime, **`250` proposals/batch**.

## Data Lineage (`google-cloud-datacatalog-lineage==0.7.1`)

| Method / Feature | Limit / Detail |
| :--- | :--- |
| `LineageClient.search_links` | Single-hop source/target lookup |
| `LineageClient.search_lineage_streaming` | Multi-hop streaming graph traversal up to **`100` hops** |
| `LineageClient.process_open_lineage_run_event` | OpenLineage v1 ingestion; **`5 MB` payload cap** |
| Retention & Compliance | **`30-day` retention**; **no CMEK** support |
| Column dependency kinds | `EXACT_COPY` (direct PII propagation) vs `OTHER` (transformed/aggregated) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
