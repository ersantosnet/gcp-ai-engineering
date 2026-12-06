# Lesson 03.4 — Analytics Hub, Differential Privacy Clean Rooms, Confidential Space, TCO & Break-It #6

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Spine:** `us-central1` · **Break-It Lab:** **#6** (Cross-Org RLS Side-Channel Leakage -> DP Clean Room Budget Exhaustion)
**Navigation:** [Module 03 README](../README.md) · [Prev: Lesson 03.3](../03.3_hybrid_medallion_data_products_approvals_and_modeling/README.md) · [Lecture 03](../../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) · [ADR 03](../../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [SQL (`demo.sql`)](./demo.sql)

## 🧠 Intuition First

Sharing data with colleagues inside your company is like lending a car inside your family: one set of house rules, shared insurance, and mutual accountability. Sharing sensitive customer records with an **external business partner** is completely different. If you hand an external organization SQL access protected only by **Row-Level Security (RLS)**, a clever query can ask for the total spend of all `100` customers in ZIP code `50309`, then ask for the total spend of `99` customers excluding Alice's birth month—subtracting the two answers recovers Alice's exact private spend without ever displaying her row!

Google Cloud provides a **three-tier zero-copy external sharing stack** matched to the threat model:

1. **BigQuery Sharing (Analytics Hub)** for trusted live zero-copy **Linked Datasets**, **Pub/Sub Stream Sharing**, and **Cloud Marketplace** listings—locked down preventively with **Custom Organization Policy CEL Constraints** so nobody accidentally publishes a public exchange.
2. **BigQuery Data Clean Rooms with Differential Privacy (`WITH DIFFERENTIAL_PRIVACY`)** for cross-organization SQL analytics—adding calibrated noise, clamping per-entity contributions, dropping tiny cohorts, and enforcing a hard cumulative **`epsilon_budget` / `delta_budget`** so repeated queries cannot subtract away privacy.
3. **Confidential Space** for cross-organization **multi-party ML and custom Python**—running mutually verified container code inside a hardware-encrypted **Trusted Execution Environment (TEE)** where even the cloud operator and workload runner cannot inspect raw records in memory.

> **Math Intuition & Go Deeper:** Connect calibrated noise, privacy-loss ratios, and cumulative probability bounds to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Probability and Information](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb).

## Learning Objectives

1. Design zero-copy **BigQuery Sharing (Analytics Hub)** architectures covering **Linked Datasets**, **Pub/Sub Stream Sharing**, **Cloud Marketplace**, and **Delta Sharing** interoperability.
2. Author **Custom Organization Policy CEL Constraints** on `analyticshub.googleapis.com/DataExchange` and `analyticshub.googleapis.com/Listing` blocking public exchanges, mandating Data Clean Rooms, and enforcing subscriber email audit logging.
3. Write compliant **`SELECT WITH DIFFERENTIAL_PRIVACY`** queries (`epsilon`, `delta`, `max_groups_contributed`, single `privacy_unit_column`, explicit clamping on `FLOAT64`/`INT64` columns) and **Data Clean Room `privacy_policy`** views with cumulative `epsilon_budget`/`delta_budget` and `join_restriction_policy`.
4. Contrast **Differential Privacy Data Clean Rooms** against **Confidential Space** hardware TEEs (AMD SEV / Intel TDX / NVIDIA Confidential Computing) and run the **deterministic 4-pattern Medallion TCO comparator** (`compare_medallion_patterns`).
5. Reproduce and remediate **Break-It #6**: cross-org RLS differencing/side-channel exposure replaced by cumulative DP Clean Room budget enforcement and exhaustion handling.

## External Zero-Copy Sharing & Privacy Decision Topology

```mermaid
flowchart TB
    Gold["Certified Gold DataProduct<br/>(us-central1)"]
    CEL["Custom Org Policy CEL Guard<br/>Deny DISCOVERY_TYPE_PUBLIC<br/>Require logLinkedDatasetQueryUserEmail"]
    Q1{"Untrusted org or<br/>entity-level PII risk?"}
    Q2{"SQL aggregates only<br/>or custom Python / ML?"}
    AH["Analytics Hub Linked Dataset<br/>Pub/Sub Stream / Marketplace / Delta Sharing"]
    DCR["BigQuery Data Clean Room View<br/>WITH DIFFERENTIAL_PRIVACY<br/>(epsilon_budget + delta_budget + join policy)"]
    CS["Confidential Space TEE<br/>(AMD SEV / Intel TDX + WIF Attestation<br/>+ Cloud KMS Key Release)"]

    Gold --> CEL
    CEL --> Q1
    Q1 -- "No (Trusted Partner)" --> AH
    Q1 -- "Yes" --> Q2
    Q2 -- "SQL Aggregates" --> DCR
    Q2 -- "Joint ML / Arbitrary Code" --> CS
```

## 1. BigQuery Sharing (Analytics Hub), Delta Sharing & Custom Org Constraints

- **Linked Datasets:** Publishers list BigQuery datasets, authorized views, routines, or ML models in a `DataExchange`. Subscribers mount a read-only **linked dataset** (live zero-copy pointer). Publishers pay storage; subscribers pay query compute in their own projects.
- **Pub/Sub Stream Sharing:** Lists live Pub/Sub topics inside Analytics Hub (`pubsubTopic.topic`, `pubsubTopic.dataAffinityRegions`) for zero-duplication streaming distribution.
- **Cloud Marketplace & Delta Sharing:** Monetize private or commercial data products on Cloud Marketplace, or use the open **Delta Sharing** protocol when external platforms (such as Databricks OpenSharing or SAP Business Data Cloud) consume zero-copy shares outside BigQuery.
- **Custom Organization Policy CEL Constraints:** Configured at org, folder, or project scope via Console or `gcloud org-policies set-custom-constraint` + `set-policy` for `analyticshub.googleapis.com/DataExchange` and `analyticshub.googleapis.com/Listing`:

```yaml
name: organizations/ORGANIZATION_ID/customConstraints/custom.denyPublicDataExchanges
resourceTypes:
- analyticshub.googleapis.com/DataExchange
methodTypes:
- CREATE
- UPDATE
condition: "resource.discoveryType == 'DISCOVERY_TYPE_PUBLIC'"
actionType: DENY
displayName: Reject public Analytics Hub DataExchanges
description: Enforce private-only DataExchange creation and updates.
```

Additional high-value CEL rules include requiring Data Clean Room exchanges (`has(resource.sharingEnvironmentConfig.dcrExchangeConfig)`), mandating subscriber email audit logging (`resource.logLinkedDatasetQueryUserEmail == true`), and denying `DISCOVERY_TYPE_PUBLIC` on `Listing` resources.

> [!NOTE]
> **Custom Constraint Operational Caveats:** Constraints evaluate **only on `CREATE` and `UPDATE`**—existing exchanges and listings are not retroactively blocked until modified. Use dry-run policies to audit existing assets, keeping in mind that **existing Data Clean Room listings are not evaluated during dry-run**, and `resource.bigqueryDataset.replicaLocations` values must be **lowercase**.

## 2. BigQuery Differential Privacy & Data Clean Rooms

BigQuery enforces mathematical differential privacy in SQL via `SELECT WITH DIFFERENTIAL_PRIVACY`:

- **Core options:** `epsilon` (higher `epsilon` adds less noise), `delta` (probability bound that privacy fails for a row), `max_groups_contributed` (caps `GROUP BY` buckets per entity—note BigQuery uses `max_groups_contributed`, **not** `kappa`), and **one and only one** groupable `privacy_unit_column`.
- **Supported aggregate functions only:** `AVG`, `COUNT(*)` / `COUNT(expr)`, `SUM`, and `PERCENTILE_CONT` (no multi-level aggregation). **`NUMERIC` and `BIGNUMERIC` arguments are disallowed**—cast monetary values to `FLOAT64` or integer cents (`INT64`).
- **Explicit vs. implicit clamping:** Always specify `contribution_bounds_per_group => (lo, hi)` (for `AVG`/`COUNT`/`SUM`) or `contribution_bounds_per_row => (lo, hi)` (for `PERCENTILE_CONT`). Omitting bounds invokes **implicit clamping**, which spends part of the query's `epsilon` budget inferring bounds, raises noise, and can fail or underreport on small tables.
- **Data Clean Room `privacy_policy` (DP enforcement GA; parameter-driven privacy budgeting Preview):**
  - `max_epsilon_per_query` (`0.001` to `1e+15`) and `epsilon_budget` (`0.001` to `1e+15`)
  - `delta_per_query` (`1e-15` to `1`) and `delta_budget` (`1e-15` to `1000`)
  - `join_restriction_policy`: `JOIN_ALL`, `JOIN_ANY`, `JOIN_BLOCKED`, or `JOIN_NOT_REQUIRED` plus `join_allowed_columns`.
  - **Budget exhaustion semantics:** In-progress queries deduct `epsilon`/`delta` **upfront** and **refund** it if the query fails or is cancelled. Once cumulative `epsilon_budget` or `delta_budget` hits exhaustion, the view rejects all further queries until the contributor updates it with `ALTER VIEW` or recreates it.

### Operational Formula: Cumulative Privacy Budget Composition

Under basic sequential composition across $q$ succeeded Clean Room queries with per-query parameters $(\varepsilon_k, \delta_k)$ against budgets $(E_{\max}, D_{\max})$:

$$
\sum_{k=1}^{q} \varepsilon_k \le E_{\max}, \qquad \sum_{k=1}^{q} \delta_k \le D_{\max}
$$

```python
import numpy as np

eps_queries = np.array([2.5, 2.5, 2.5, 2.5, 2.5])  # 5 queries at epsilon=2.5
cum_eps = np.cumsum(eps_queries)
budget = 10.0
print("Cumulative epsilon:", cum_eps)
print("Allowed:", cum_eps <= budget)  # [True True True True False] -> 5th rejected!
```

## 3. Differential Privacy Clean Rooms vs. Confidential Space (TEE)

| Dimension | BigQuery Data Clean Room (DP) | Confidential Space (Hardware TEE) |
| :--- | :--- | :--- |
| **Workload Scope** | SQL aggregations (`AVG`, `COUNT`, `SUM`, `PERCENTILE_CONT`), approved TVF query templates, entity resolution | Arbitrary containerized Python, Spark/C++, custom joins, and **multi-party ML training / inference** |
| **Protection Mechanism** | Statistical noise, contribution clamping, small-group suppression, cumulative `epsilon_budget`/`delta_budget` | Hardware-encrypted memory inside **Confidential VM** (**AMD SEV**, **Intel TDX**, or **Intel TDX + NVIDIA Confidential Computing**) |
| **Trust Separation** | Publisher (policy owner) vs. Subscriber (query runner) | Three mutually distrusting roles: **data collaborators**, **workload authors**, and **workload operators** |
| **Key Release / Auth** | IAM + Analytics Hub listing + `privacy_policy` + data egress controls | **Workload Identity Pool** attribute conditions verifying remote attestation tokens (**Google Cloud Attestation** or **Intel Trust Authority**) before Cloud KMS releases keys |
| **Output Precision** | Intentionally noisy aggregates (bounded by `epsilon`) | Exact outputs from the mutually inspected, signed container image |

> [!NOTE]
> **Client-Side Envelope Encryption Note (`STET`):** Optional split-trust encryption utilities such as `STET` may be paired with Confidential Space in specialized Cloud KMS key-splitting workflows. Because exact client flags depend on the target Confidential Space runtime image, verify `STET` compatibility via a dedicated empirical probe before committing to it in production runbooks.

## 4. Break-It #6 — Cross-Org RLS Side-Channel -> DP Clean Room Remediation

1. **The Failure (Cross-Org RLS):** Partner B receives Row-Level Security access on a shared cohort table. Even though individual rows are suppressed in a summary view, querying Cohort A (`N = 50` entities) and Cohort A minus one attribute filter (`N = 49` entities) recovers the single excluded entity's exact revenue (`sum_A - sum_B`)—and crafted predicates can also expose hidden values via error-oracle (divide-by-zero) or timing side channels.
2. **The Remediation (DP Clean Room + Budget Exhaustion):** Move the dataset to an Analytics Hub **Data Clean Room** protected by `differential_privacy_policy` (`privacy_unit_column = 'customer_id'`, `max_epsilon_per_query = 2.0`, `epsilon_budget = 6.0`, `delta_per_query = 1e-5`, `delta_budget = 5e-5`, `max_groups_contributed = 2`) and `join_restriction_policy`. Small cohorts are dropped, contributions are clamped, calibrated noise masks single-entity differences, and the `4th` query (`cumulative epsilon = 8.0 > 6.0`) is rejected cleanly upon budget exhaustion!

## 5. Deterministic 4-Pattern Medallion TCO Comparator

> **Deterministic Analytical Model Notice:** All numbers and charts generated by `lakehouse_lab.medallion_model.compare_medallion_patterns()` and `lakehouse_lab.plots.plot_medallion_comparison()` use dated public list-price reference rates from `lakehouse_lab/pricing.json` (`as_of: 2026-11-26`, GCS Standard `\$0.02/GiB-month` = `\$20.48/TiB-month`). They represent a **deterministic analytical model** for architectural sensitivity analysis—not live Google Cloud billing exports.

For a `100 TiB` Bronze enterprise lakehouse (`3` tiers, `5%` daily churn, `30`-day retention):

| Pattern | Effective Total (TiB) | Amplification | Ref. Storage (`USD`/mo) | When Selected |
| :--- | :---: | :---: | :---: | :--- |
| **Pure Physical** | `370.00` | `3.70x` | `\$7,577.60` | Strict per-tier WORM, EKM/CMEK, or separate VPC-SC perimeters |
| **Copy-on-Write** | `175.00` | `1.75x` | `\$3,584.00` | High QA sandbox count, short-lived clones, or atomic Iceberg WAP |
| **Hybrid Default** | `164.63` | `1.65x` | `\$3,371.52` | Default enterprise pattern: WORM Bronze + logical Silver + certified Gold `DataProducts` |
| **Pure Logical** | `100.00` | `1.00x` | `\$2,048.00` | Low-concurrency internal analytics inside one trust domain |

## 6. Files in This Lesson & How to Run

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating Analytics Hub CEL YAML, reproducing Break-It `#6` differencing vs. DP budget ledger (including failed-query refund), rendering the deterministic 4-pattern TCO bar chart, and inspecting `WITH DIFFERENTIAL_PRIVACY` SQL |
| [`demo.sql`](./demo.sql) | Pure `us-central1` GoogleSQL seeding synthetic partner table (`FLOAT64` amounts!), creating a Data Clean Room `privacy_policy` view, and running explicit-clamping `SELECT WITH DIFFERENTIAL_PRIVACY` |
| [`demo.py`](./demo.py) | CLI driver (`--print-plan`, `--sql-dry-run`, live `LIVE-CORE` run) with `PrivacyBudgetTracker` & CEL constraint checker |
| [`exercise.sql`](./exercise.sql) / [`exercise.py`](./exercise.py) | Hands-on lab: implement `evaluate_clean_room_session()` enforcing single-query caps, upfront deduction, failure refund, budget exhaustion, and TCO ranking (`exercise.py` raises `NotImplementedError`) |
| [`solution.sql`](./solution.sql) / [`solution.py`](./solution.py) | Complete reference solution with `PERCENTILE_CONT` explicit `contribution_bounds_per_row` DP query and full budget + CEL validator |

```bash
# Run from the repository root:
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.4_analytics_hub_dp_clean_rooms_confidential_space_and_tco/solution.py --print-plan
```

## 7. Hands-On Exercise Brief

1. In [`exercise.py`](./exercise.py), implement `evaluate_clean_room_session(max_epsilon_per_query, epsilon_budget, delta_per_query, delta_budget, query_requests)` where each query has `epsilon`, `delta`, and `succeeded` (`bool`): reject queries exceeding per-query limits or remaining budget, deduct upfront, **refund** when `succeeded=False`, and return final remaining budgets plus per-query verdicts.
2. In [`exercise.sql`](./exercise.sql), author a `SELECT WITH DIFFERENTIAL_PRIVACY` query computing clamped `SUM` and `PERCENTILE_CONT(..., 0.5, contribution_bounds_per_row => (0, 500))` over `l034_partner_transactions` (using `FLOAT64`, never `NUMERIC`).

## Official Documentation References

- [Analytics Hub Custom Organization Policy Constraints](https://docs.cloud.google.com/bigquery/docs/analytics-hub-custom-constraints)
- [BigQuery Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms)
- [BigQuery Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy)
- [BigQuery Row-Level Security (Single-Org Scope)](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [Confidential Space Documentation](https://docs.cloud.google.com/confidential-computing/confidential-space/docs)
- [Delta Sharing Protocol Overview](https://docs.delta.io/delta-sharing/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
