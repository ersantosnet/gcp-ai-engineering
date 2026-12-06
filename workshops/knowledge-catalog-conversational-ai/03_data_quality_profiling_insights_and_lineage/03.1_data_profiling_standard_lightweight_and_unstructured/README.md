# Lesson 03.1 — Data Profiling: Standard, Lightweight & Unstructured

**Foundations & Go Deeper:** Before profiling production tables, review statistical missingness patterns and distribution diagnostics in [Missingness & Data Quality](../../../../learning/01-exploratory-data-analysis/03_missingness_and_data_quality.ipynb).

## 🧠 Intuition First

Think of **Data Profiling** as a blood test before prescribing a query plan. A column named `sale_price` or `paid_loss_usd` tells an LLM its label, not whether 8.3% of rows are `NULL`, whether `status` holds four clean strings or forty typos, or whether a GCS folder of PDFs discusses retail margins or actuarial reserves.

Running a full laboratory panel on every table every hour destroys your budget. Knowledge Catalog therefore offers **three profiling modes** matched to cost, latency, and modality:

1. **Standard Profiling (`STANDARD`):** Full statistical profile across structured BigQuery columns — null ratios, distinct counts, min/max, quartiles, averages, string lengths, and top-N frequencies — published as the `data-profile` catalog aspect and optionally exported to BigQuery.
2. **Lightweight Profiling (`LIGHTWEIGHT`, Preview):** Fast, low-cost structural statistics (verified in `google-cloud-dataplex==2.22.0` as `dataplex_v1.DataProfileSpec.Mode.LIGHTWEIGHT`) designed for wide staging estates where scanning full distributions on every refresh wastes BigQuery compute.
3. **Unstructured Profiling (`UNSTRUCTURED`, Preview):** Multimodal profile over a BigLake Object Table pointing to Cloud Storage files (`kc_ai_workshop.obj_governance_sops`), emitting a `graph-profile` aspect that extracts entities, document classes, and topic relationships across Markdown and PDF SOPs.

```mermaid
flowchart TD
  SRC1["BigQuery Table (retail_fct_orders_certified)"] --> STD["DataProfileSpec(mode=STANDARD)"]
  SRC2["Wide / Staging Tables (thelook_orders_copy)"] --> LGT["DataProfileSpec(mode=LIGHTWEIGHT, Preview)"]
  SRC3["BigLake ObjectTable (obj_governance_sops -> GCS SOPs)"] --> UNS["REST v1 Fallback (mode=UNSTRUCTURED, Preview)"]
  ID["DataScan.execution_identity (Service Agent / SA / User)"] --> STD
  ID --> LGT
  ID --> UNS
  STD --> ASP1["Catalog Aspect: data-profile + BQ Export"]
  LGT --> ASP1
  UNS --> ASP2["Catalog Aspect: graph-profile (Entities & Topics)"]
  ASP1 --> CTX["lookup_context() Grounding for AI Agents"]
  ASP2 --> CTX
```

## Comparing the Three Profiling Modes

Pick the lightest scan mode that satisfies the downstream consumer so profile costs scale linearly with table importance rather than raw byte volume.

| Mode | Availability & SDK Status (`2.22.0`) | Target Source | Output Aspect | Typical Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **`STANDARD`** | GA (`DataProfileSpec.Mode.STANDARD`) | BigQuery tables / Iceberg tables | `data-profile` | Certified GOLD tables feeding KPI agents and Auto DQ rule suggestions |
| **`LIGHTWEIGHT`** | Preview (`DataProfileSpec.Mode.LIGHTWEIGHT`) | BigQuery tables | `data-profile` | Broad estate triage, wide bronze/silver tables, frequent refresh checks |
| **`UNSTRUCTURED`** | Preview (`UnstructuredDataProfileSpec` absent from `2.22.0`; use REST v1) | BigLake Object Table (`obj_governance_sops`) | `graph-profile` | GCS Markdown/PDF SOPs, contracts, and runbooks powering RAG and enrichment |

## SDK vs. REST v1 Fallback for Unstructured Profiling

Always inspect installed client protos instead of assuming every Preview docs snippet exists in the Python wheel. In `google-cloud-dataplex==2.22.0`:

- `dataplex_v1.DataProfileSpec.Mode` defines `MODE_UNSPECIFIED`, `STANDARD`, and `LIGHTWEIGHT`.
- `dataplex_v1.UnstructuredDataProfileSpec` does **not** exist in `2.22.0`, and `DataProfileSpec.Mode` does not yet carry `UNSTRUCTURED`.
- Rather than hardcoding fragile ad-hoc HTTP calls in every notebook, reuse `kc_ai_lab.catalog_ops.build_unstructured_profile_rest_request` and `invoke_dataplex_rest_v1`, which enforce the `https://dataplex.googleapis.com/v1/` host guard and attach caller ADC plus `quota_project_id`.

```python
from kc_ai_lab.catalog_ops import build_unstructured_profile_rest_request

rest_req = build_unstructured_profile_rest_request(
    project_id="your-gcp-project-id",
    location="us-central1",
    scan_id="kc-ai-profile-sops-unstructured",
    object_table_resource=(
        "//bigquery.googleapis.com/projects/your-gcp-project-id"
        "/datasets/kc_ai_workshop/tables/obj_governance_sops"
    ),
    execution_identity="serviceAccount:kc-scanner@your-gcp-project-id.iam.gserviceaccount.com",
)
```

## Unifying Scan Billing with `DataScan.execution_identity`

Enterprise platform teams often separate the **governance project** (where `DataScan` configs live) from the **domain project** (where BigQuery tables and slot reservations live). Setting `DataScan.execution_identity` (proto `dataplex_v1.ExecutionIdentity`) lets you explicitly choose which identity executes and bills the underlying scan job:

1. **`dataplex_service_agent`:** Default Google-managed Dataplex service agent. Simple for single-project sandboxes, but blurs per-team BigQuery chargeback.
2. **`service_account` (`email=...`):** Dedicated domain service account. Best for production FinOps because IAM least privilege, BigQuery reservation assignment, and audit logs bind to one domain identity.
3. **`user_credential`:** Runs using the invoking user's credentials for interactive ad-hoc scans without over-privileging a shared service account.

### Operational Sampling Cost Formula

For a table of size $B_{\text{table}}$ bytes scanned at sampling percentage $p \in (0, 100]$ with BigQuery on-demand rate $r$ (for example `\$6.25` per TiB), the estimated upper-bound full-column scan cost for a single `STANDARD` run is:

$$C_{\text{scan}} \approx \frac{B_{\text{table}} \cdot (p / 100)}{2^{40}} \cdot r$$

In Python, verify whether a scheduled scan fits your monthly FinOps ceiling before calling `create_data_scan`:

```python
def estimate_profile_cost_usd(table_bytes: int, sampling_percent: float, usd_per_tib: float = 6.25) -> float:
    return (table_bytes * (sampling_percent / 100.0) / (1024**4)) * usd_per_tib
```

Remember that `row_filter` (for example filtering on a recent partition date) and `include_fields` / `exclude_fields` reduce scanned bytes **before** statistical aggregation, whereas `sampling_percent` on unclustered BigQuery tables may still bill full column storage blocks when BigQuery reads whole stripes. Combine partition pruning via `row_filter` with column projection via `exclude_fields` for predictable savings.

## Step-by-Step Walkthrough

### 1. Construct `STANDARD` and `LIGHTWEIGHT` Scan Specs

Both structured modes use `dataplex_v1.DataScan` with `data_profile_spec=dataplex_v1.DataProfileSpec(...)`. Setting `catalog_publishing_enabled=True` writes the resulting `data-profile` aspect onto the table's `@bigquery` catalog entry so `lookup_context` surfaces real null rates and top values to agents.

```python
from google.cloud import dataplex_v1

std_scan = dataplex_v1.DataScan(
    display_name="Retail Certified Orders — Standard Profile",
    data=dataplex_v1.DataSource(
        resource=(
            "//bigquery.googleapis.com/projects/your-gcp-project-id"
            "/datasets/kc_ai_workshop/tables/retail_fct_orders_certified"
        )
    ),
    execution_spec=dataplex_v1.DataScan.ExecutionSpec(
        trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand())
    ),
    data_profile_spec=dataplex_v1.DataProfileSpec(
        sampling_percent=100.0,
        catalog_publishing_enabled=True,
        mode=dataplex_v1.DataProfileSpec.Mode.STANDARD,
        row_filter="order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 180 DAY)",
    ),
    execution_identity=dataplex_v1.ExecutionIdentity(
        dataplex_service_agent=dataplex_v1.ExecutionIdentity.DataplexServiceAgent()
    ),
)
```

### 2. Inspect Local & BigLake Unstructured Signals

In `infra/bootstrap_knowledge_catalog.py`, the workshop uploads four synthetic SOP files from `data/knowledge_signals/` (`insurance_loss_ratio_sop.md`, `fintech_delinquency_dictionary.md`, `healthcare_readmission_policy.md`, and `retail_net_realized_margin_sop.pdf`) to GCS and mounts them as the BigLake Object Table `kc_ai_workshop.obj_governance_sops`.

### 3. Run the Lesson Artifacts

```bash
# Offline schema validation & execution plan (0 cloud calls, exits 0)
uv run python 03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/demo.py --print-plan
uv run python 03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/demo.py --dry-run

# Live run (requires ADC + provisioned kc_ai_workshop; cleans up temporary scan in finally:)
uv run python 03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/demo.py
```

Complete the stubs in `exercise.py`, then compare your implementation against `solution.py`:

```bash
uv run python 03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Profiling `RESTRICTED_PII` columns and publishing top-N values to the catalog:** Enabling `catalog_publishing_enabled=True` on `kc_ai_workshop.kc_banking_customers_pii` without `exclude_fields` can copy synthetic emails or phone numbers into `topNValues` inside the catalog's `data-profile` aspect, bypassing table-level BigQuery controls for users holding `roles/dataplex.viewer`. **Guardrail:** Always pass `exclude_fields` for PII columns or disable `catalog_publishing_enabled` on restricted tables.
- **Break-It 2 — Region mismatch between `DataScan` and BigQuery dataset:** Creating a `DataScan` in `europe-west1` against a BigQuery dataset located in `US` fails with `INVALID_ARGUMENT`. **Guardrail:** Keep `DataScan` location aligned with `cfg.resource_region` (`us-central1` for `US` multi-region or `us-central1` datasets) and verify regional alignment before creation.
- **Break-It 3 — Preview REST v1 `400`/`403`/`404` on un-allowlisted projects:** Unstructured profiling (`mode: "UNSTRUCTURED"`) and `LIGHTWEIGHT` mode are Preview capabilities. **Guardrail:** Catch `HTTPError` / `InvalidArgument` / `PermissionDenied` cleanly, sanitize messages with `kc_ai_lab.sanitizer.sanitize_text`, and fail fast without leaving orphaned `DataScan` definitions (always delete temporary scans inside `finally:`).
- **Break-It 4 — Forgetting `sampling_percent` bounds:** `sampling_percent` must lie in `[0.0, 100.0]`; passing `120` or `-5` rejects the RPC. **Guardrail:** Validate `0.0 < sampling_percent <= 100.0` locally before RPC submission.
- **Break-It 5 — Missing BigLake connection permissions for `obj_governance_sops`:** Unstructured profiling fails if the BigQuery Cloud Resource connection service account lacks `roles/storage.objectViewer` on the SOP bucket. **Guardrail:** Provision via `infra/main.tf`, which grants `roles/storage.objectViewer` and `roles/aiplatform.user` to `kc_ai_conn`.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive 5-runtime notebook walking through all three scan modes | Open in Colab, Colab Enterprise, Workbench, BigQuery Studio, or VS Code |
| `demo.py` | Live-first CLI building `STANDARD`, `LIGHTWEIGHT`, and REST v1 `UNSTRUCTURED` specs | `uv run python demo.py --dry-run` (or omit flag for live self-cleaning scan) |
| `exercise.py` | Three learner stubs: `build_pii_safe_lightweight_scan`, `build_sop_unstructured_request`, `choose_profile_mode` | Fill in stubs without raising `NotImplementedError` |
| `solution.py` | Reference implementation validating PII exclusion and mode routing | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` with zero cloud calls and confirms:

- `sdk_has_unstructured_spec: false` (explaining why REST v1 fallback is invoked for `UNSTRUCTURED`).
- `standard_scan_mode: "STANDARD"` with `standard_catalog_publish: true`.
- `lightweight_scan_mode: "LIGHTWEIGHT"` at `sampling_percent: 25.0` bound to a domain service account via `DataScan.execution_identity`.
- `unstructured_rest_mode: "UNSTRUCTURED"` targeting `kc_ai_workshop.obj_governance_sops` and `local_sop_files: 4`.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Data profiling concepts & modes | [Data profiling overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview) |
| Creating & scheduling profile scans | [Use data profiling](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-profiling) |
| Profiling quickstart | [Quickstart: Generate a data profile](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-data-profile) |
| System aspects (`data-profile`, `graph-profile`) | [System aspect types](https://docs.cloud.google.com/knowledge-catalog/docs/system-aspect-types) |
| Cloud Storage discovery & Object Tables | [Cloud Storage discovery](https://docs.cloud.google.com/knowledge-catalog/docs/cloud-storage-discovery) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
