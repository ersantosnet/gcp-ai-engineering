# Lesson 04.1 — Data Domains vs. Legacy Lake Zones

**Foundations & Go Deeper:** Connect organizational domain ownership and governance boundaries to production model and agent lifecycle controls in [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).

## 🧠 Intuition First

One of the costliest architecture mistakes during a Dataplex-to-Knowledge-Catalog upgrade is treating a **legacy Dataplex Lake `Zone` (`Raw` / `Curated`)** as a **Data Domain**.

Think of a hospital:

- **Legacy Lake `Zones` (`Raw` / `Curated`)** are like *storage rooms and sterilizers* — they describe **physical data layout and ingestion readiness** inside a Dataplex Lake (raw GCS landing buckets vs. curated BigQuery tables).
- **Data Domains (Preview)** are like *medical departments* (`Cardiology`, `Retail Merchandising`, `FinTech Lending`, `Actuarial Insurance`) — they describe **business ownership, accountability, and logical resource grouping** across projects, storage engines, and medallion tiers without moving or duplicating a single byte of storage.

When an executive asks a conversational analytics agent about *Net Realized Margin* or *30+ DPD delinquency*, the agent needs to discover assets inside the **Retail** or **FinTech** business domain—not guess which physical `Raw` or `Curated` lake zone an engineer mounted two years ago.

```mermaid
flowchart TD
  subgraph NEW["Knowledge Catalog Data Domains (Business Ownership, Preview)"]
    ROOT["Enterprise Mesh Root (Depth 1)"] --> RET["Retail Commerce (Depth 2)"]
    ROOT --> FIN["FinTech & Lending (Depth 2)"]
    ROOT --> INS["Insurance & Claims (Depth 2)"]
    ROOT --> HC["Healthcare Ops (Depth 2)"]
    RET --> RET_S["Digital Orders & Margin (Depth 3)"]
    FIN --> FIN_S["Credit Risk & Balances (Depth 3)"]
    RET_S -.->|"Logical Binding (<= 500 resources)"| T1["retail_fct_orders_certified (BQ)"]
    RET_S -.->|"Logical Binding"| T2["obj_governance_sops (GCS ObjectTable)"]
  end

  subgraph OLD["Legacy Dataplex Lakes & Zones (Physical Storage Layout — NOT Domains)"]
    LAKE["Legacy Dataplex Lake"] --> RAW["Raw Zone (GCS Landing / Staging)"]
    LAKE --> CUR["Curated Zone (Structured Tables)"]
  end
```

## Side-by-Side: Data Domains vs. Legacy Lake `Zones`

Keep these two primitives strictly distinct in architecture reviews, Terraform stacks, and migration plans.

| Attribute | Knowledge Catalog **Data Domains** (Preview) | Legacy Dataplex Lake **`Zones` (`Raw` / `Curated`)** |
| :--- | :--- | :--- |
| **Core Purpose** | Business ownership & federated data-mesh hierarchy | Physical storage organization inside a legacy Dataplex Lake |
| **Typical Names** | `retail-commerce`, `fintech-lending`, `insurance-claims`, `healthcare-ops` | `raw-landing-zone`, `curated-bq-zone` |
| **Hierarchy Depth** | Multi-level tree: up to **`5` nesting levels** | Flat 2-level container (`Lake -> Zone -> Asset`) |
| **Data Movement** | Zero data movement; logical bindings onto catalog resources | Attaches GCS buckets / BQ datasets into Lake asset boundaries |
| **Cross-Tier Grouping** | Groups certified tables, raw sources, SOPs, and glossary terms by owner | Splits one business unit's assets by processing stage (`Raw` vs `Curated`) |
| **Legacy Upgrade Path** | Recommended forward model in Knowledge Catalog (Dataplex Universal Catalog) | Legacy storage-management construct; do not model new org charts as Zones |
| **Python SDK (`2.22.0`)** | Preview (`DataDomainServiceClient` absent -> REST v1 fallback) | Legacy `DataplexServiceClient` (`create_lake`, `create_zone`) |

## Verified Data Domain Quotas & Scale Limits

Design your enterprise domain tree against all four published Preview guardrails before writing creation scripts:

| Limit | Maximum | Design Implication |
| :--- | :---: | :--- |
| **Nesting depth** | **`5` levels** | Reserve levels 1–3 for Line of Business -> Department -> Product Area; leave levels 4–5 for acquisitions or regional splits. |
| **Direct subdomains per domain** | **`50`** | If one division exceeds 50 teams, introduce an intermediate grouping layer rather than flattening everything under root. |
| **Total domains per region** | **`1,000`** | Co-locate related logical domains cleanly; avoid creating ephemeral per-PR or per-developer domains. |
| **Bound resources per domain** | **`500`** | Bind datasets, entry groups, or curated flagship tables rather than hundreds of temporary staging tables (`tmp_*`). |

### Operational Tree-Capacity Check

Even though a full `5`-level tree with branching factor `50` theoretically permits $\sum_{k=0}^{4} 50^k$ nodes, the **regional hard cap (`1,000` domains per region)** binds long before branching depth does:

$$N_{\text{domains}} \le 1{,}000 \quad \text{and} \quad d_{\max} \le 5 \quad \text{and} \quad b_{\max} \le 50$$

Enforce all four limits in your GitOps CI validator before issuing REST calls:

```python
assert depth <= 5 and max_direct_children <= 50 and total_domains <= 1000 and bound_resources <= 500
```

## REST v1 Fallback (`DataDomainServiceClient` Absent in `2.22.0`)

Checking `hasattr(dataplex_v1, "DataDomainServiceClient")` on `google-cloud-dataplex==2.22.0` returns `False`. Use `kc_ai_lab.catalog_ops.build_data_domain_rest_request` and `invoke_dataplex_rest_v1` to create root domains and subdomains cleanly against `https://dataplex.googleapis.com/v1`:

```python
from kc_ai_lab.catalog_ops import build_data_domain_rest_request

root_req = build_data_domain_rest_request(
    project_id="your-gcp-project-id",
    location="us-central1",
    domain_id="retail-commerce",
    display_name="Retail Commerce",
    description="Owns certified retail orders, product dimensions, and margin KPIs.",
)

sub_req = build_data_domain_rest_request(
    project_id="your-gcp-project-id",
    location="us-central1",
    domain_id="retail-digital-orders",
    display_name="Digital Orders & Margin",
    description="Subdomain responsible for retail_fct_orders_certified and Net Realized Margin.",
    parent_domain="projects/your-gcp-project-id/locations/us-central1/dataDomains/retail-commerce",
)
```

Notice why `kc_ai_lab.catalog_ops.invoke_dataplex_rest_v1` matters in production:

- It validates that `url.startswith("https://dataplex.googleapis.com/v1/")` to prevent SSRF or misconfigured hosts.
- It scopes caller ADC credentials to `cloud-platform` with `quota_project_id=cfg.project_id` so Argolis and corporate quota projects bill consistently.
- When `google-cloud-dataplex` ships a GA `DataDomainServiceClient`, you swap only the single helper in `kc_ai_lab/catalog_ops.py` without rewriting every lesson or pipeline.

## Mapping the 4-Vertical `kc_ai_workshop` Domain Tree

Instead of dumping all 16 workshop tables into a single `curated` lake zone, `demo.py` constructs a 3-level business domain hierarchy with clean stewardship boundaries:

1. **`enterprise-mesh`** (Depth 1 — Platform Governance): Root coordinating cross-vertical standards.
2. **`retail-commerce`** (Depth 2) -> **`retail-orders-margin`** (Depth 3): Binds `retail_fct_orders_certified` and `thelook_products_copy` (explicitly excluding `tmp_retail_revenue_dump_v2`).
3. **`fintech-lending`** (Depth 2) -> **`fintech-credit-risk`** (Depth 3): Binds `fintech_loan_ledger`, `fintech_acct_balances`, and `fintech_merchant_risk`.
4. **`insurance-claims`** (Depth 2): Binds `ins_policy_master` and tracks `ins_claims_txn` (quarantined by Module 03.2 DQ gate).
5. **`healthcare-ops`** (Depth 2): Binds 100% synthetic non-PHI `hc_encounters`, `hc_readmission_flags`, and `hc_provider_dim` (excludes `kc_banking_customers_pii` and `stg_pii_leak_demo`).

## Step-by-Step Walkthrough

```bash
# Offline plan & quota validation: verifies depth, fan-out, regional cap, resource cap & REST v1 URLs
uv run python 04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/demo.py --print-plan
uv run python 04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/demo.py --dry-run

# Live run (Preview): checks existing domains via REST v1 and optionally creates/deletes a temp domain
uv run python 04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Naming Data Domains `bronze`, `silver`, `gold` or `raw`, `curated`:** Modeling storage layers as Data Domains recreates legacy Dataplex Lake `Zones` under a new API and breaks owner accountability because nobody owns "all bronze tables across the company." **Guardrail:** Keep medallion tier in a catalog Aspect (`governance-tier = GOLD`) and reserve Data Domains strictly for business ownership.
- **Break-It 2 — Creating a 6-level org-chart hierarchy:** Mirroring HR reporting lines (`Exec -> SVP -> VP -> Director -> Manager -> Squad`) hits the **`5`-level nesting ceiling** and forces painful re-parenting during every reorg. **Guardrail:** Model durable business capabilities (`fintech-lending`, `insurance-claims`) capped at depth 3–4 in CI.
- **Break-It 3 — Binding temporary `tmp_*` or PII-leak staging views into a business domain:** Binding `tmp_retail_revenue_dump_v2` or `stg_pii_leak_demo` pollutes domain-scoped search and exposes uncertified assets to domain consumers. **Guardrail:** Reject `TRAP_TABLES` and `RESTRICTED_TABLES` in your domain-binding validator unless explicitly assigned to a dedicated quarantined security domain.
- **Break-It 4 — Calling `DELETE` on a parent domain before deleting subdomains:** Parent deletion fails while child subdomains or resource bindings exist. **Guardrail:** Tear down domain trees in **reverse topological order** (deepest depth first) inside `finally:`.
- **Break-It 5 — Assuming Preview `dataDomains` endpoints are enabled in every project:** Un-allowlisted or un-migrated projects can return HTTP `403` or `404` on `/v1/.../dataDomains`. **Guardrail:** Catch HTTP errors gracefully, scrub project identifiers with `sanitize_text`, and run offline quota checks in CI regardless of Preview enrollment.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook comparing Data Domains vs. legacy Lake Zones and testing quota/antipattern guards | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first REST v1 CLI validating the 3-level 4-vertical tree against all 4 published quotas | `uv run python demo.py --dry-run` (pass `--create-temp` live to test create + delete in `finally:`) |
| `exercise.py` | Learner stubs: `classify_legacy_vs_domain`, `compute_domain_teardown_order`, `check_domain_quotas` | Implement deepest-first teardown and all 4 quota checks |
| `solution.py` | Reference classifier, cycle-safe topological teardown orderer, and quota checker | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and confirms:

- `sdk_has_data_domain_client: false` (documenting why `build_data_domain_rest_request` handles Preview REST v1 calls).
- `tree_stats`: `total_domains: 7`, `max_depth: 3` (`<= 5`), `max_direct_subdomains: 4` (`<= 50`), and `total_bound_tables: 9` (`<= 500`, zero trap or `RESTRICTED_PII` tables).
- `rest_requests_count: 7` emitted in parent-before-child order with `parentDomain` attached on child subdomains.

### Migration Checklist from Legacy Dataplex Lakes

1. Inventory existing `Raw` / `Curated` Lake `Zones` and label their physical medallion stage as a catalog Aspect (`governance-tier`), **not** as a Data Domain.
2. Map each dataset and flagship certified table to one accountable business owner group.
3. Validate the proposed domain tree in GitOps CI against `depth <= 5`, `direct_subdomains <= 50`, `domains_per_region <= 1,000`, and `resources <= 500` before applying REST v1 calls.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Data domains architecture & quotas | [Data domains overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview) |
| Creating domains & subdomains | [Create data domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-create) |
| Managing domain hierarchies | [Manage data domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-manage) |
| Domain resource bindings overview | [Data domains binding overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview) |
| Adding resources to data domains | [Manage resources in data domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-resources) |
| Upgrading from legacy Dataplex Lakes | [Upgrade to Dataplex Universal Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/upgrade-dataplex-universal-catalog) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
