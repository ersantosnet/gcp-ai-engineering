# Lesson 04.4 — Fine-Grained Access, Masking, RLS & Sovereignty

**Foundations & Go Deeper:** Frame column masking, row-level filters, and perimeter controls against prompt injection and data-exfiltration threats in [Threat Model for LLM Apps](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb).

## 🧠 Intuition First

Prompt instructions like *"Never show European rows to US analysts"* or *"Mask customer emails"* are **not** security controls. One clever prompt injection—or one misunderstood join—bypasses instructions written in prose.

True sovereignty enforces access at the **storage engine and network perimeter**, so even if an LLM writes `SELECT * FROM kc_ai_workshop.kc_banking_customers_pii`, BigQuery itself masks every restricted column, filters every unauthorized row, refuses cross-perimeter egress, and encrypts at-rest data with customer-owned keys. Knowledge Catalog then layers metadata gates on top so blocked queries stop at **`0 B` billed** before reaching BigQuery, while Cloud DLP v2 and Regional Model Armor catch anything remaining in free-text payloads.

```mermaid
flowchart TD
  Q["User / Conversational Agent Query"] --> VPCSC["Network Perimeter: VPC Service Controls (VPC-SC)"]
  VPCSC --> L1["Layer 1: Knowledge Catalog Metadata Gate (0 B on RESTRICTED_PII)"]
  L1 --> BQ["BigQuery Engine (CMEK at Rest)"]
  BQ --> CLS["Column-Level Security: Policy Tags + DataPolicy Dynamic Masking"]
  BQ --> RLS["Row-Level Security: CREATE ROW ACCESS POLICY"]
  CLS --> L2["Layer 2 -> 3: Cloud DLP v2 -> Regional Model Armor REP"]
  RLS --> L2
  L2 --> OUT["Least-Privilege Grounded Answer"]
```

## BigQuery `DataPolicy` Dynamic Data Masking

BigQuery **dynamic data masking** attaches a `DataPolicy` (`bigquerydatapolicy.googleapis.com/v1`) to a **Policy Tag** on sensitive columns (for example `email_address`, `synthetic_tax_id`, and `phone_number` on `kc_ai_workshop.kc_banking_customers_pii`). Users holding `roles/bigquerydatapolicy.maskedReader` query the table normally—running `COUNT(*)`, joins on `acct_id`, and aggregations—while BigQuery transforms restricted columns on the fly based on caller IAM role:

| Masking Rule (`predefinedExpression`) | Sample Input (Synthetic) | Output for `maskedReader` | Typical Column in `kc_banking_customers_pii` |
| :--- | :--- | :--- | :--- |
| **`EMAIL_MASK`** | `banking.synth1@example.com` | `XXXXX@example.com` | `email_address` |
| **`LAST_FOUR_CHARACTERS`** | `000-00-1001` | `XXXXXXX1001` | `synthetic_tax_id` |
| **`FIRST_FOUR_CHARACTERS`** | `+1-555-0101` | `+1-5XXXXXXX` | `phone_number` |
| **`SHA256`** | `banking.synth1@example.com` | Deterministic 64-hex digest | Pseudonymous cross-table join keys |
| **`DEFAULT_MASKING_VALUE`** | `Synthetic Customer 1` | `""` (empty string) or `0` | `full_name` |
| **`ALWAYS_NULL`** | Any non-null value | `NULL` | High-risk attributes with zero analyst utility |

Users holding **Fine-Grained Reader** (`roles/datacatalog.categoryFineGrainedReader`) read unmasked values; users holding neither role fail immediately with `Access Denied` on that column.

> [!IMPORTANT]
> **Policy-Tag Exemption Beyond the `2026-06-01` Data Catalog Deprecation:**
> Legacy Data Catalog tag templates, entries, and search deprecate on **`2026-06-01`** as workloads migrate to Knowledge Catalog (Dataplex Universal Catalog) aspects and entries. However, **Data Catalog Taxonomies and Policy Tags are explicitly exempt from the `2026-06-01` deprecation**—do **not** delete your policy-tag taxonomies or BigQuery `DataPolicy` bindings during a Knowledge Catalog migration.

### Building a BigQuery `DataPolicy` REST Payload

Because `google-cloud-bigquery-datapolicies` is not bundled by default in the core workshop wheelset, `demo.py` constructs validated `bigquerydatapolicy.googleapis.com/v1` REST payloads (and pairs cleanly with `bq` / Terraform `google_bigquery_datapolicy_data_policy`):

```python
data_policy_payload = {
    "dataPolicyId": "kc_ai_email_mask",
    "dataPolicyType": "DATA_MASKING_POLICY",
    "policyTag": (
        "projects/your-gcp-project-id/locations/us"
        "/taxonomies/<taxonomy-id>/policyTags/<email-tag-id>"
    ),
    "dataMaskingPolicy": {"predefinedExpression": "EMAIL_MASK"},
}
```

## Row-Level Security (`CREATE ROW ACCESS POLICY`)

Column masking hides *attributes*; **row-access policies (RLS)** hide *records*. On `kc_ai_workshop.retail_fct_orders_certified`, grant EMEA regional analysts only rows where `region = 'EMEA'`, while preserving a full-access policy for the finance steward group:

```sql
CREATE OR REPLACE ROW ACCESS POLICY retail_emea_only
ON `kc_ai_workshop.retail_fct_orders_certified`
GRANT TO ('group:emea-retail-analysts@example.com')
FILTER USING (region = 'EMEA');
```

Notice the critical **default-deny switch**: the instant you attach the **first** row-access policy to a BigQuery table, **every principal not covered by any policy on that table sees `0` rows** (even project owners or conversational agent service accounts!). Always pair a restricted regional policy with an explicit `FILTER USING (TRUE)` policy for authorized full-table readers and pipeline service accounts, or attach a second `TRUE` policy **before** tightening regional rules.

### Operational Multi-Tenant Policy-Coverage Check

Suppose a table serves $G$ consumer groups, each mapped to a predicate $P_g(r)$, and a user belongs to subset $S \subseteq G$. BigQuery evaluates row-access policies **disjunctively** (union of allowed rows):

$$\text{Visible}(r, S) = \bigvee_{g \in S} P_g(r)$$

When $S = \emptyset$ (a user or agent service account appears in zero policies), the empty disjunction evaluates to `False` (`0` rows visible). Verify coverage in Python before applying RLS:

```python
visible_row = any(pred(row) for g, pred in policies.items() if g in caller_groups)
```

## VPC-SC, CMEK & Preview Sovereignty Compliance Matrix

Enterprise security teams evaluate **every** Knowledge Catalog capability individually rather than trusting a single product-wide checkbox. Use this verified compliance matrix when approving workloads for CMEK-mandated or VPC-SC-restricted projects:

| Capability | Stage | CMEK Supported? | Key Sovereignty / Perimeter Note |
| :--- | :--- | :---: | :--- |
| **Universal Catalog Core** (`Entry`, `Aspect`, Search, Glossaries) | GA | **Yes** | Supported inside VPC-SC perimeters with regional/multi-regional alignment (`cmek`, `vpc-sc`). |
| **BigQuery Tables, `DataPolicy` & RLS** | GA | **Yes** | Full CMEK, VPC-SC, regional data residency, and IAM enforcement at query runtime. |
| **Data Products** | GA / Preview parts | **Check region** | Dedicated VPC-SC guidance ([vpcsc-data-products](https://docs.cloud.google.com/knowledge-catalog/docs/vpcsc-data-products)); verify asset project perimeters. |
| **Data Lineage** (`datalineage.googleapis.com`) | GA | **No** | **No CMEK**; `30-day` retention. Never place PII or secrets in custom attributes or OpenLineage facets. |
| **Knowledge Studio** | Preview | **No** | Preview capability — exclude CMEK-mandated or regulated PII/PHI inputs. |
| **Context Sets** | Preview | **No** | Preview capability — store only curated non-PII semantic metadata (schemas, KPIs, verified SQL). |
| **Enrichment Tasks** | Preview | **No** | Preview capability — restrict GCS SOP signals to non-PII governance documentation. |
| **Governance Workflows** (`changeRequests`) | Preview | **No** | Preview capability — **no CMEK and no VPC-SC**; `90-day` TTL. Use GitOps PRs in strict perimeters. |

## Dynamic Masking & RLS SQL Patterns (`demo.sql`)

`demo.sql` demonstrates three valid GoogleSQL patterns checked by `tools/bq_dry_run.py`:

1. Creating a `CREATE OR REPLACE ROW ACCESS POLICY` on `kc_ai_workshop.retail_fct_orders_certified` for EMEA analysts alongside a steward `FILTER USING (TRUE)` policy (plus idempotent `DROP ROW ACCESS POLICY IF EXISTS` cleanup).
2. Creating a territory-scoped RLS policy on `kc_ai_workshop.ins_policy_master` (`territory = 'US-WEST'`).
3. Creating a custom SQL **masking-pattern view** (`kc_ai_workshop.v_banking_customers_masked`) applying `EMAIL_MASK`-style regex redaction, `LAST_FOUR_CHARACTERS` tax-ID masking, and `SHA256` pseudonymous join keys when demonstrating masking in sandboxes without Data Catalog taxonomy admin permissions—and explicitly noting why native BigQuery `DataPolicy` + Policy Tags remain preferred in production (because callers cannot bypass them via the base table).

## Step-by-Step Walkthrough

```bash
# Offline plan & compliance matrix audit (checks DataPolicy payloads, policy-tag exemption, CMEK/VPC-SC)
uv run python 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/demo.py --print-plan
uv run python 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/demo.py --dry-run

# Validate demo.sql GoogleSQL syntax offline
../../tools/.venv/bin/python ../../tools/bq_dry_run.py 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/demo.sql

# Live run: dry-runs RLS/masking check and verifies Layer 1 gate blocks kc_banking_customers_pii at 0 B
uv run python 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Locking out your own service account with a single RLS policy:** Adding `retail_emea_only` without a companion `FILTER USING (TRUE)` policy for your ETL pipeline and steward group makes Auto DQ scans and admin queries silently see **`0` rows**. **Guardrail:** Always deploy the full-access steward/scanner policy together with regional policies and test row counts before and after.
- **Break-It 2 — Deleting policy-tag taxonomies while cleaning up Data Catalog before `2026-06-01`:** Mistakenly deleting policy tags strips column-level security and dynamic masking off every protected BigQuery table. **Guardrail:** Preserve all policy-tag taxonomies—they are explicitly exempt from the `2026-06-01` deprecation.
- **Break-It 3 — Enabling Preview features inside a CMEK-mandated banking or healthcare project:** Assuming Knowledge Catalog's core GA CMEK coverage extends automatically to **Knowledge Studio**, **Context Sets**, **Enrichment Tasks**, **Governance Workflows**, or **Data Lineage** fails compliance audits. **Guardrail:** Run `audit_sovereignty_plan()` in CI to fail builds that combine `requires_cmek=True` with any non-CMEK capability without an explicit metadata-only exception.
- **Break-It 4 — Reusing a shared high-privilege service account for all end users in an AI agent:** If every regional analyst hits BigQuery through one service account holding `FILTER USING (TRUE)` and `categoryFineGrainedReader`, BigQuery RLS and `DataPolicy` cannot differentiate callers. **Guardrail:** Propagate end-user identity (OAuth 2.1 / user credentials) or partition agent service accounts per access group (see Modules 07 and 08).
- **Break-It 5 — Relying on `SHA256(email_address)` without salt for low-entropy identifiers:** Hashing a 9-digit tax ID (`synthetic_tax_id`) with unsalted `SHA256` is trivially brute-forceable via rainbow tables. **Guardrail:** Use `LAST_FOUR_CHARACTERS`, `ALWAYS_NULL`, or keyed Cloud DLP v2 cryptographic tokenization (`FPE` / `HMAC`) for low-entropy identifiers.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook generating BigQuery `DataPolicy` payloads, auditing the CMEK/VPC-SC matrix, and dry-running `demo.sql` | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first CLI building 4 masking policies, confirming the `2026-06-01` policy-tag exemption, and running zero-cost BQ dry-run | `uv run python demo.py --dry-run` |
| `demo.sql` | Validated GoogleSQL with paired steward + regional `CREATE OR REPLACE ROW ACCESS POLICY`, masked view pattern, and `DROP ... IF EXISTS` cleanup | Validate via `tools/bq_dry_run.py` |
| `exercise.py` | Learner stubs: `detect_rls_lockout`, `check_cmek_readiness`, `should_preserve_during_dc_deprecation` | Catch default-deny lockouts and all 5 non-CMEK capabilities |
| `solution.py` | Reference compliance checker verifying RLS coverage, CMEK posture, and policy-tag preservation | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and reports:

- `data_catalog_deprecation_date: "2026-06-01"` with `policy_tags_exempt: true`.
- `4` validated BigQuery `DataPolicy` REST payloads (`EMAIL_MASK`, `LAST_FOUR_CHARACTERS`, `FIRST_FOUR_CHARACTERS`, `DEFAULT_MASKING_VALUE`).
- `pii_metadata_gate`: `allowed: false`, `stage: "metadata_block"`, `bytes_billed: 0` on `kc_banking_customers_pii`.
- `no_cmek_capabilities`: `["data_lineage", "knowledge_studio", "context_sets", "enrichment_tasks", "governance_workflows"]`.

### Pre-Deployment Sovereignty Gate

Before releasing a governed conversational agent to production in a regulated vertical, verify three controls in sequence:

1. **Identity propagation:** Confirm end-user OAuth credentials (or per-group service accounts) reach BigQuery so `DataPolicy` and RLS evaluate the actual caller.
2. **Policy-tag continuity:** Verify Terraform never destroys Data Catalog policy-tag taxonomies while retiring legacy Data Catalog tag templates ahead of `2026-06-01`.
3. **Perimeter & CMEK sign-off:** Run `audit_sovereignty_plan()` against every enabled feature and document explicit metadata-only scope for `data_lineage` or any Preview capability.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| IAM roles & fine-grained access | [IAM and access control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) |
| Policy-compliant lakehouse access | [Enable policy-compliant lakehouse access](https://docs.cloud.google.com/knowledge-catalog/docs/enable-policy-compliant-lakehouse-access) |
| Customer-Managed Encryption Keys (CMEK) | [CMEK for Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/cmek) |
| VPC Service Controls perimeters | [VPC Service Controls](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc) |
| VPC-SC for Data Products | [VPC Service Controls for data products](https://docs.cloud.google.com/knowledge-catalog/docs/vpcsc-data-products) |
| Security, privacy & compliance | [Security, privacy, and compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Deprecations (`2026-06-01`, policy tags exempt) | [Deprecations](https://docs.cloud.google.com/knowledge-catalog/docs/deprecations) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
