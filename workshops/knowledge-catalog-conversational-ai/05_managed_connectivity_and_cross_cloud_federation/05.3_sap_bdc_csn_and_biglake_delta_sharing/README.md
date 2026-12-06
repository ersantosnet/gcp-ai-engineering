# Lesson 05.3 — SAP Business Data Cloud (BDC), CSN & BigLake Delta Sharing (Preview)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb)

> [!NOTE]
> **Preview & Optional External Tenant:** SAP Business Data Cloud (BDC) federation features shown here include Preview/blueprint capabilities (`status: preview_blueprint_dry_run`) and require a separately licensed SAP BDC tenant (`SAP_BDC_TENANT_URL`) for live federation. When `SAP_BDC_TENANT_URL` is unset, every script and notebook executes deterministic ORD/CSN, Workload Identity Federation (WIF), Secret Manager, and bidirectional lineage contract checks cleanly with exit code `0`.

This lesson builds and validates a **zero-copy bridge** between **SAP Business Data Cloud (BDC)** and **Google Cloud Knowledge Catalog**. It parses **Open Resource Discovery (ORD)** and **Core Schema Notation (CSN)** metadata packages (`sap.s4.finance.gl` and `sap.s4.supplychain.orders`), configures **BigLake Delta Sharing** authenticated exclusively through **Workload Identity Federation (WIF)** with zero static service account JSON keys, and models **bidirectional metadata lineage** linking SAP ERP semantics with Google Cloud Data Products.

## 🧠 Intuition First

For decades, analytics teams bridged SAP ERP and cloud warehouses by running nightly ABAP/RFC extract jobs that copied millions of general-ledger (`ACDOCA`-style) and supply-chain rows into staging tables. That approach fails AI analytics in two distinct ways:

1. **You duplicate data and lose freshness:** Replicating terabytes of finance tables doubles storage bills, breaks audit reconciliation whenever a batch fails mid-window, and introduces 12-to-24-hour reporting lag.
2. **You strip away SAP business semantics:** Raw ERP extracts flatten currencies, fiscal-year variants, company-code hierarchies, and key annotations into cryptic 4-to-6-character column names. An NL2SQL agent seeing bare columns like `BUKRS` or `DMBTR` without SAP labels and currency associations cannot reliably sum global ledger balances!

**SAP BDC + BigLake Delta Sharing** splits those two problems cleanly apart:

- **ORD + CSN preserve meaning without copying tables:** Open Resource Discovery (`ORD`) advertises *which* SAP Data Products exist at a canonical endpoint (`/open-resource-discovery/v1/documents/data-products`), and Core Schema Notation (`CSN`) ships rich typed entity definitions, labels, semantic annotations (such as currency references), and primary keys directly into Knowledge Catalog's `sap-bdc-csn` `EntryGroup`.
- **BigLake Delta Sharing reads live Parquet/Delta snapshots zero-copy:** BigQuery queries SAP BDC shared Delta tables in place via short-lived credentials exchanged through **Workload Identity Federation (WIF)**—never by downloading long-lived service account JSON keys onto an external server.
- **Bidirectional sharing closes the loop:** Not only do SAP Data Products appear in Knowledge Catalog, certified Google Cloud Data Products (such as retail demand forecasts or risk scores) can also be published back to SAP BDC with end-to-end lineage preserved in both directions.

## Zero-Copy Bidirectional Architecture

Metadata travels in both directions between SAP BDC and Knowledge Catalog, while BigQuery reads SAP Delta tables over BigLake Delta Sharing using short-lived WIF federated tokens.

```mermaid
flowchart LR
    subgraph SAP["SAP Business Data Cloud (BDC)"]
        ORD["ORD Catalog (/open-resource-discovery/v1/documents/data-products)"]
        CSN["CSN Packages (sap.s4.finance.gl, sap.s4.supplychain.orders)"]
        DS["Delta Sharing Server (Live Delta Tables)"]
        SAP_DP["SAP Consumer Workspace"]
    end

    subgraph AUTH["Keyless Identity Boundary"]
        WIF["Workload Identity Federation (OIDC / Short-Lived Token)"]
        SM["Secret Manager (sap-bdc-delta-share profile)"]
    end

    subgraph GCP["Google Cloud Platform"]
        EG["Knowledge Catalog EntryGroup (sap-bdc-csn)"]
        BL["BigLake Delta Sharing (Zero-Copy Read)"]
        LIN["Data Lineage (Bidirectional Edges)"]
        DP["Published GCP Data Product (Retail + Risk)"]
    end

    ORD -->|"Discover Data Products"| EG
    CSN -->|"CSN -> Entry + Aspects"| EG
    WIF -->|"Zero Static SA JSON Keys"| BL
    SM -->|"Profile Reference"| BL
    DS -->|"Zero-Copy Snapshot Read"| BL
    EG <-->|"Inbound + Outbound Lineage"| LIN
    DP -->|"publish-data-products-sap"| SAP_DP
    DP -->|"Outbound Lineage"| LIN
```

## Operational Storage & Auth Trade-Off Model

Why prefer zero-copy BigLake Delta Sharing over scheduled full-snapshot ETL replication? Compare total duplicated storage footprint (`S_dup`) across `N` daily retention snapshots and `B` terabytes of shared ERP tables against zero-copy metadata-plus-cache overhead (`S_zc`, dominated by small query-cache footprints rather than full table copies):

$$S_{\text{dup}} = N \cdot B \cdot (1 + r_{\text{stage}}), \qquad R_{\text{saved}} = 1 - \frac{S_{\text{zc}}}{S_{\text{dup}}}$$

In Python, an illustrative sizing check makes the zero-copy reduction concrete before selecting a pattern:

```python
s_dup_tb = retention_snapshots * shared_tb * (1.0 + staging_overhead_ratio)
savings_ratio = 1.0 - (zero_copy_cache_tb / max(1e-9, s_dup_tb))
```

Zero-copy eliminates replicated storage at rest (e.g., avoiding \$20/TiB-month per replicated copy plus nightly ETL compute), but remember the inverse trade-off: **cross-cloud egress and repeated high-QPS scans** over remote Delta snapshots cost more than local BigQuery storage if hundreds of dashboard users re-scan the same unaggregated ledger every minute. For hot BI aggregations, materialize only the small, curated rollup in BigQuery while leaving full granular history zero-copy.

## CSN-to-Knowledge-Catalog Schema Mapping

Knowledge Catalog translates Core Schema Notation (`CSN`) definitions into typed entries and semantic aspects inside `projects/${PROJECT_ID}/locations/us-central1/entryGroups/sap-bdc-csn`.

| CSN / ORD Element | Knowledge Catalog Target | Example (`sap.s4.finance.gl`) |
| :--- | :--- | :--- |
| ORD `ordId` & document path | `entry.entrySource.resource` + `sap-ord-descriptor` aspect | `/open-resource-discovery/v1/documents/data-products` |
| CSN package namespace | `entry.fullyQualifiedName` prefix | `sap_bdc:sap.s4.finance.gl.JournalEntryItem` |
| CSN `@EndUserText.label` | Column / entry human-readable display name | `Company Code`, `Amount in Company Code Currency` |
| CSN `@Semantics.amount.currencyCode` | `sap-csn-semantics` aspect (`currency_field`) | Links `amount_company_ccy` -> `company_currency` |
| CSN `key: true` | Primary-key list inside `sap-csn-semantics` | `["company_code", "fiscal_year", "journal_entry_id"]` |
| CSN scalar types (`cds.String`, `cds.Decimal`, `cds.Date`, `cds.Integer`) | Normalized GoogleSQL / catalog types | `STRING`, `NUMERIC`, `DATE`, `INT64` |

### Why Workload Identity Federation (WIF) Is Mandatory

Static service account JSON keys (`"type": "service_account"` with an embedded RSA `private_key`) do not expire automatically, can be copied outside SAP or CI runners without triggering rotation alerts, and violate Google Cloud organization policy `constraints/iam.disableServiceAccountKeyCreation`. With **Workload Identity Federation**:

1. SAP BDC presents a short-lived signed OIDC/SAML identity token from its configured issuer.
2. Google Cloud Security Token Service (`sts.googleapis.com`) validates the issuer, audience, and attribute condition against your Workload Identity Pool Provider.
3. STS exchanges that assertion for a short-lived federated Google Cloud access token scoped strictly to least-privilege IAM roles (`roles/dataplex.catalogEditor` on the `sap-bdc-csn` entry group or BigLake reader permissions).
4. Zero static JSON key files exist on disk, in Git, or in SAP credential stores.

### Example Bidirectional Lineage & CSN Semantic Aspect

Converting `sap.s4.finance.gl.JournalEntryItem` preserves composite keys and currency references alongside explicit `inbound` and `outbound` lineage edges:

```json
{
  "fullyQualifiedName": "sap_bdc:sap.s4.finance.gl.JournalEntryItem",
  "primary_keys": ["company_code", "fiscal_year", "journal_entry_id"],
  "currency_bindings": {"amount_company_ccy": "company_currency"},
  "lineage_directions": [
    "inbound: sap_bdc -> biglake_delta -> bigquery.v_sap_journalentryitem",
    "outbound: bigquery.retail_fct_orders_certified -> sap_bdc.gcp.published"
  ]
}
```

### Pre-Flight Checklist for Live SAP BDC Preview Tenants

Verify all four prerequisites before moving from deterministic blueprint checks to a live SAP BDC Preview tenant:

1. **Organization policy active:** Confirm `constraints/iam.disableServiceAccountKeyCreation` is enforced on the target project so static JSON keys cannot be created accidentally.
2. **Scoped WIF provider:** Configure a Workload Identity Pool Provider in `global` with an explicit `attribute_condition` matching your exact SAP BDC tenant ID and issuer URL.
3. **Secret Manager profile reference:** Store the Delta Sharing profile version at `projects/<project>/secrets/sap-bdc-delta-share/versions/latest` with rotation alerting enabled.
4. **Regional placement check:** Align the BigLake catalog region (`us-central1`) with the `sap-bdc-csn` `EntryGroup` location and the SAP BDC source region to minimize cross-region egress latency.

## Key Files in This Lesson

| File | Purpose |
| :--- | :--- |
| [`demo.py`](demo.py) | Validates `data/connector_specs/sap_bdc_csn_delta_sharing.json`, enforces keyless WIF checks, parses canonical ORD/CSN descriptors for `sap.s4.finance.gl` and `sap.s4.supplychain.orders`, builds BigLake Delta Sharing contracts and bidirectional lineage edges, and gates live execution on `SAP_BDC_TENANT_URL` |
| [`demo.ipynb`](demo.ipynb) | Interactive 5-runtime notebook covering CSN/ORD inspection, keyless WIF checks, bidirectional lineage graph verification, illustrative zero-copy vs ETL storage comparison chart, and tenant gating |
| [`exercise.py`](exercise.py) | Hands-on learner stubs (`NotImplementedError`) covering SAP blueprint checks, WIF static-key rejection, CSN-to-entry conversion, bidirectional lineage, and Delta Sharing contracts |
| [`solution.py`](solution.py) | Complete self-contained reference solution with positive and negative security assertions (`--print-plan`, `--dry-run`) |

## Running the Lesson

Run offline contract verification from `workshops/knowledge-catalog-conversational-ai/`:

```bash
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.3_sap_bdc_csn_and_biglake_delta_sharing/demo.py --print-plan
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.3_sap_bdc_csn_and_biglake_delta_sharing/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.3_sap_bdc_csn_and_biglake_delta_sharing/solution.py --dry-run
```

If you have access to a licensed SAP BDC Preview tenant, set `SAP_BDC_TENANT_URL=https://<your-tenant>` and store the Delta Sharing profile in Secret Manager (`projects/<project>/secrets/sap-bdc-delta-share/versions/latest`). When `SAP_BDC_TENANT_URL` is empty, `demo.py` completes deterministic schema/contract checks and exits `0`.

## Hands-On Exercise

Open [`exercise.py`](exercise.py) and implement the five functions raising `NotImplementedError`:

1. `validate_sap_bdc_blueprint`: Check `connector_type`, `metadata_format == "CSN"`, `data_access_pattern == "biglake_delta_sharing_zero_copy"`, ORD document path, non-empty `csn_packages`, and Secret Manager resource URI format.
2. `assert_wif_no_static_keys`: Fail closed if `auth_mode != "workload_identity_federation"` or if any nested key/value indicates an exported static service account JSON key (`service_account_key`, `private_key`, `.json` key path).
3. `convert_csn_entity_to_kc_entry`: Map a CSN entity definition (`cds.*` types, primary keys, `@EndUserText.label`, `@Semantics.amount.currencyCode`) into a Knowledge Catalog `Entry` dictionary targeting `sap-bdc-csn`.
4. `build_bidirectional_lineage_edges`: Emit both inbound (`sap_bdc -> biglake_delta_sharing -> bigquery`) and outbound (`gcp_data_product -> sap_bdc_consumer`) lineage edge contracts.
5. `build_biglake_delta_sharing_contract`: Render the zero-copy BigLake Delta Sharing configuration with Secret Manager profile path and WIF pool/provider resource template.

Compare your solution with [`solution.py`](solution.py).

## 💥 Break-It & Production Guardrails

Protect production ERP federation from these high-impact misconfigurations:

1. **Exported static service account JSON keys:** A teammate bypasses WIF setup and downloads a `.json` service account key to upload into an external connector. *Guardrail:* Enforce `constraints/iam.disableServiceAccountKeyCreation` at the folder/project level and keep `assert_wif_no_static_keys()` as a mandatory CI check on every connector spec.
2. **Unconstrained WIF attribute conditions:** Creating a Workload Identity Pool Provider that trusts an entire multi-tenant OIDC issuer without an `attribute_condition` (checking exact SAP tenant ID / subject claim) lets *any* tenant on that issuer mint tokens! *Guardrail:* Pin `attribute_condition` strictly to the approved SAP tenant ID and subject pattern.
3. **Mixed-currency summation traps:** Summing `amount_company_ccy` across multiple `company_code` values (`USD`, `EUR`, `JPY`) without grouping by `company_currency` produces meaningless totals. *Guardrail:* Preserve `@Semantics.amount.currencyCode` inside the `sap-csn-semantics` aspect so Conversational Analytics agents always group by or convert currencies before aggregating.
4. **Cross-cloud egress spikes from chatty AI exploration:** Conversational agents firing unpartitioned `SELECT *` queries against remote multi-terabyte Delta Shares trigger repeated cross-cloud read egress (often \$0.05–\$0.12 per GiB depending on source cloud and region). *Guardrail:* Enforce `maximum_bytes_billed`, expose partition/fiscal-year filter hints in aspects, and materialize hot executive rollups.
5. **Broken bidirectional lineage loops:** Publishing a GCP Data Product back to SAP BDC using a different FQN than the original `Entry` creates cyclic or disconnected graphs during audit reviews. *Guardrail:* Tag every edge with explicit `direction` (`inbound` vs `outbound`) and deterministic canonical FQNs (`sap_bdc:` vs `bigquery:`).

## Official Documentation Links

| Topic | Official Google Cloud Documentation |
| :--- | :--- |
| Manage SAP BDC Metadata | [Manage SAP Business Data Cloud metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-sap-bdc-metadata) |
| Publish Data Products to SAP | [Publish data products to SAP Business Data Cloud](https://docs.cloud.google.com/knowledge-catalog/docs/publish-data-products-sap) |
| Managed Connectivity Overview | [Managed connectivity in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/managed-connectivity-overview) |
| External System Lineage | [Track lineage for external systems](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-track-external-system-information) |
| Data Lineage Concepts | [About data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) |
| OpenLineage Ingestion | [Import OpenLineage events](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) |
| `entryGroups` REST Reference | [REST Resource: `projects.locations.entryGroups`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.entryGroups) |

## License

Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.
