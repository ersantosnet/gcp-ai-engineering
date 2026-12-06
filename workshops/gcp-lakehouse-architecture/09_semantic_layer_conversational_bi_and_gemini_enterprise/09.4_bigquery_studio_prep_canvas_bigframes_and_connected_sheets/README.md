# Lesson 09.4 — BigQuery Studio Data Preparation, Data Canvas, BigFrames & Governed Last-Mile BI

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../README.md)
**Companions:** [Lecture 09](../../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) · [ADR 09](../../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

You can spend six months building Zero-Trust IAM, row-level security (`FILTER USING`), Cloud DLP / `DataPolicy` v2 dynamic masking, and automated OpenLineage—only to lose every single control the moment an analyst downloads `customers_export_final_v3.csv` to a laptop and attaches it to a spreadsheet. Once rows leave the warehouse, revoked IAM roles cannot touch that CSV, masking stops evaluating per viewer, and lineage ends at a blank wall.

**BigQuery Studio** and **governed last-mile BI** keep every persona—data engineers, business analysts, Python data scientists, and spreadsheet-first finance teams—working **inside** the governed execution plane:

1. **BigQuery Studio Data Preparation:** AI-assisted visual transforms (trim, type cast, null handling, deduplication, quality rules) that compile to SQL and emit automated Knowledge Catalog lineage.
2. **BigQuery Studio Data Canvas:** Visual DAG exploration connecting natural-language SQL prompts, catalog join hints, inline visualizations, and one-click export to versioned SQL or notebooks.
3. **Colab Enterprise & BigFrames over Iceberg:** Lazy pandas-compatible DataFrame code pushed down to BigQuery SQL over writable `us-central1` tables or isolated read-only `US` public datasets (`ga4_obfuscated_sample_ecommerce` under `gs://lakehouse-public-data`)—with `bigframes` imported lazily inside runtime functions to avoid eager startup overhead and upstream NumPy deprecation warnings.
4. **Connected Sheets & Looker Studio Pro:** Live in-database pivots, formulas, Apps Script automation, and self-service dashboards that evaluate BigQuery RLS, `DataPolicy` v2 dynamic masking, and LookML access grants per viewer with zero CSV sprawl.

> **Sibling Deep-Dive Workshop:** For extended `bigframes.ml`, `AI.GENERATE`, `VECTOR_SEARCH`, and multimodal DataFrame labs, see the sibling [BigQuery AI, ML & BigFrames Workshop](../../../bigquery-ai-ml-bigframes/README.md).

> **Math Intuition & Go Deeper:** Connect lazy columnar pushdown, vectorized projection/filter pruning, and join billing floors to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Structure an auditable **BigQuery Studio Data Preparation** pipeline specification (AI-assisted visual transforms, validation rules, error table routing, and automated Knowledge Catalog lineage).
2. Design a multi-node **BigQuery Studio Data Canvas** DAG separating upstream Silver joins, Gold aggregations, and visual chart nodes without duplicating physical storage.
3. Author dual-location-safe **Colab Enterprise / BigFrames** helpers (with lazy `import bigframes.pandas as bpd` inside runtime helpers) targeting writable `us-central1` Iceberg/BigQuery tables and isolated read-only `US` `ga4_obfuscated_sample_ecommerce` public Iceberg sessions.
4. Configure **Connected Sheets** (for BigQuery and **Looker 25.20+** Explore actions quick link + System Activity `History` Explore auditing) and **Looker Studio Pro** (BI Connectors, `--linked-lsp-project-number`, and the **VPC Service Controls perimeter caveat**).
5. Verify that **Cloud DLP / `DataPolicy` v2 dynamic masking** and **Row-Level Security** remain enforced across spreadsheet and BI viewer refreshes without creating ungoverned CSV extracts.

## Studio & Last-Mile BI Topology

```mermaid
flowchart LR
    subgraph Storage["Governed Tables (Strict Dual-Location)"]
        REG["Writable us-central1 Spine<br/>(BQ Native + Managed Iceberg +<br/>P.C.N.T + RLS + DataPolicy v2)"]
        PUB["Read-Only US Public Datasets<br/>(gs://lakehouse-public-data<br/>ga4_obfuscated_sample_ecommerce)"]
    end

    subgraph Studio["BigQuery Studio Native Surfaces"]
        PREP["Data Preparation<br/>(AI Visual Transforms +<br/>Auto OpenLineage)"]
        CANV["Data Canvas<br/>(DAG Exploration + NL-to-SQL)"]
        BF["Colab Enterprise / BigFrames<br/>(Lazy SQL Pushdown)"]
    end

    subgraph LastMile["Governed Last-Mile BI (No CSVs)"]
        LML["Looker LookML<br/>(Access Grants + History Explore)"]
        CSH["Connected Sheets<br/>(Pivots, Formulas, Apps Script,<br/>Looker 25.20+ Quick Link)"]
        LSP["Looker Studio Pro<br/>(BI Connectors; Blocked If<br/>Looker Inside VPC-SC)"]
    end

    REG --> PREP --> CANV
    REG --> BF
    PUB -. "US-Only Session" .-> BF
    REG --> LML
    LML --> CSH
    REG --> CSH
    LML --> LSP
    REG --> LSP
```

## Deep-Dive Technical Mechanics

### 1. BigQuery Studio Data Preparation & Data Canvas

- **Data Preparation:** Accelerates Bronze-to-Silver hygiene through Gemini-suggested visual steps (trimming whitespace, standardizing currency codes, imputing or routing malformed rows to an error table, filtering canceled test records, and deduplicating by `order_id`). Every preparation compiles into transparent GoogleSQL, can be scheduled as a BigQuery pipeline, and emits table/column provenance directly into **Knowledge Catalog Data Lineage**—eliminating undocumented desktop spreadsheet cleanup.
- **Data Canvas:** Replaces sprawling multi-tab SQL scratchpads with a **directed acyclic graph (DAG)** canvas. Analysts search Knowledge Catalog tables in place, prompt Gemini (`gemini-3.8-flash` on the backend) to generate joins and aggregations, branch alternative hypotheses into parallel chart nodes, and export validated DAGs into production `.sql` files or Colab Enterprise notebooks.

### 2. Colab Enterprise & Lazy-Imported BigFrames over Iceberg

**BigFrames** (`bigframes.pandas`) compiles pandas-style `.groupby()`, `.merge()`, and `.filter()` calls into BigQuery SQL executed inside Colossus/Dremel slots rather than pulling millions of rows into local Python RAM.

Follow two engineering rules when embedding BigFrames inside reusable workshop or production modules:

1. **Lazy Import Inside Runtime Functions:** Import `bigframes.pandas` inside the live execution function (never at top-level module scope). Keeping `bigframes` lazy eliminates import latency during offline CLI `--print-plan` runs and isolates upstream `bigframes 2.54.0` NumPy timedelta `DeprecationWarning` messages when running strict warning checks.
2. **Strict Dual-Location Session Isolation:** Set `bpd.options.bigquery.location = "us-central1"` for writable workshop tables (`lakehouse_gold.*`, `P.C.N.T` `gold_orders`, `managed_iceberg_orders`). Use a **separate** read-only `bpd.options.bigquery.location = "US"` session when exploring Borderless Lakehouse Public Datasets such as `ga4_obfuscated_sample_ecommerce` under `gs://lakehouse-public-data`—never attempt a cross-location merge. Always apply `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor) and bill your caller `GOOGLE_CLOUD_PROJECT`.

### 3. Connected Sheets & Looker Studio Pro (Preserving Masking & RLS)

| Surface | Governance & Audit Mechanism | Automation & Licensing Details | Critical Boundary |
| :--- | :--- | :--- | :--- |
| **Connected Sheets for BigQuery** | Runs SQL under viewer's own IAM identity; enforces `FILTER USING` RLS & `DataPolicy` v2 (`EMAIL_MASK`, `SHA256`, `ALWAYS_NULL`) | Native Sheets pivot tables, charts, formulas, scheduled refreshes, Apps Script & Google Sheets API | Avoid *Extract* limits bypassing downstream row controls; cap query scans via BigQuery slot/byte limits |
| **Connected Sheets for Looker** | Queries governed LookML views, dimensions, measures & saved Looks; audited in Looker System Activity **`History`** Explore | **Looker 25.20+**: **Connected Sheets** quick link (Public Preview) in **Explore actions** gear menu (Looker-hosted original or public/hybrid Looker Google Cloud core) | Inherits LookML access grants & user attributes on every refresh |
| **Looker Studio Pro (Data Studio Pro)** | Enabled via **BI Connectors**; the **Looker connector** surfaces certified LookML Explores in self-service reports | Complimentary Pro licenses linked on Looker (Google Cloud core) via `gcloud` (`--linked-lsp-project-number`); private-connection instances link via instance ID | **VPC-SC caveat:** Looker connector **cannot** connect to Looker instances inside a VPC Service Controls perimeter |

### 4. Operational Sizing: Pushdown Network Transfer vs. CSV Extract

Compare bytes crossing the network for an interactive BigFrames / Connected Sheets pushdown aggregation versus a naive CSV export over $N$ rows of width $w$ bytes returning $G \ll N$ grouped summary rows:

$$R_{\text{reduction}} = \frac{N \cdot w}{G \cdot w_{\text{agg}}}$$

With $N = 10^7$ rows (`256 B` each = `2.56 GB`) summarized into $G = 40$ regional tier rows (`64 B` each = `2.56 KB`), in-database pushdown shrinks wire transfer by **`1,000,000x`** while keeping raw rows inside BigQuery's RLS and DLP perimeter. Check BigQuery's `10 MiB` per-table billing floor (`lakehouse_lab.medallion_model.bigquery_join_billing_floor`) alongside transfer savings:

```python
from lakehouse_lab.medallion_model import bigquery_join_billing_floor
transfer_reduction = (10_000_000 * 256) / (40 * 64)
floor = bigquery_join_billing_floor(table_actual_bytes=[4_096, 65_536])
```

### 5. Reference Lazy BigFrames & Looker Studio Pro License Commands

Always keep `bigframes` imports inside live runtime helpers and isolate writable `us-central1` sessions from read-only `US` public dataset sessions:

```python
def load_regional_summary(project_id: str, dataset: str, max_bytes_billed: int = 104_857_600) -> object:
    import bigframes.pandas as bpd  # Lazy import keeps offline CLI startup clean

    bpd.close_session()
    bpd.options.bigquery.project = project_id
    bpd.options.bigquery.location = "us-central1"
    bpd.options.bigquery.ordering_mode = "partial"
    bpd.options.compute.maximum_bytes_billed = max(max_bytes_billed, 52_428_800)
    df = bpd.read_gbq(f"{project_id}.{dataset}.bi_connected_sheets_orders_v", max_results=1_000)
    return df.groupby(["region", "customer_tier"], as_index=False)["total_usd"].sum().to_pandas()
```

When linking complimentary Looker Studio Pro (Data Studio Pro) licenses to a **Looker (Google Cloud core)** instance outside a VPC Service Controls perimeter, reference the target project number via placeholder (never hardcode real 12-digit project numbers in shared docs):

```bash
gcloud looker instances update <LOOKER_INSTANCE_ID> \
  --region=us-central1 \
  --linked-lsp-project-number=<PROJECT_NUMBER>
```

### 6. Last-Mile BI Governance Verification Checklist

Before granting broad business-user access to any Gold view or LookML Explore, verify five production controls:

1. **Viewer-Identity Execution:** Confirm Connected Sheets and Looker Studio Pro evaluate queries under the end viewer's OAuth / IAM identity rather than a shared over-privileged service account.
2. **Row-Level Security (`FILTER USING`):** Test with two distinct synthetic principals (for example, `region-us-central1-analysts@acme.example.com` vs. `region-europe-west4-analysts@acme.example.com`) that each viewer sees strictly authorized rows.
3. **Dynamic Masking (`DataPolicy` v2 / Cloud DLP):** Verify readers holding `roles/bigquerydatapolicy.maskedReader` receive masked values (`EMAIL_MASK`, `SHA256`, or `ALWAYS_NULL`) without breaking pivot grouping on non-PII columns (`region`, `customer_tier`, `channel`).
4. **CSV Export & Extract Discipline:** Disable ungoverned local downloads on restricted views, and audit Connected Sheets for Looker traffic inside Looker's System Activity **`History`** Explore.
5. **VPC-SC Perimeter Compatibility:** Confirm Looker instances inside a VPC Service Controls perimeter serve users via native Looker Explores/dashboards or Connected Sheets (never the Looker Studio Looker connector, which cannot traverse a VPC-SC perimeter into Looker).

### 7. Studio & Last-Mile Troubleshooting Matrix

| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| **BigFrames NumPy `DeprecationWarning` on CLI startup** | Eager top-level `import bigframes.pandas` | Move `import bigframes.pandas as bpd` inside the live runtime helper |
| **`Not found: Dataset ... in location US`** | Single BigFrames session switched across `US` public (`ga4_obfuscated_sample_ecommerce`) and `us-central1` writable tables | Call `bpd.close_session()` and bind separate single-location sessions |
| **Looker connector fails in Looker Studio Pro** | Looker instance resides inside a VPC Service Controls perimeter | Serve regulated dashboards in native Looker UI or use perimeter-compliant BigQuery authorized views |
| **Missing Connected Sheets menu item in Looker** | Instance runs Looker `< 25.20` or uses unsupported private-only configuration | Upgrade to Looker `25.20+` (Looker-hosted original or public/hybrid Google Cloud core) or connect via instance ID from Google Sheets |

## Hands-On Lab Files & Execution

| File | Purpose | Offline / Live Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook covering Data Preparation spec, Data Canvas DAG validation, lazy-imported `bigframes` dual-location helper (`us-central1` + `US` `ga4_obfuscated_sample_ecommerce` config), Connected Sheets / Looker Studio Pro VPC-SC check, and masking-safe view query | Open in Jupyter, Colab, Colab Enterprise, Workbench, or BigQuery Studio |
| [`demo.sql`](./demo.sql) | Builds a governed last-mile Gold view (`bi_connected_sheets_orders_v`) combining Data Preparation cleaning transforms with viewer-safe email masking (`EMAIL_MASK`-aligned pattern) and regional summary query | `tools/.venv/bin/python tools/bq_dry_run.py .../demo.sql` |
| [`demo.py`](./demo.py) | Builds Data Preparation & Data Canvas specs, verifies lazy `bigframes` isolation (zero top-level import!), checks Connected Sheets / Looker Studio Pro VPC-SC compatibility, and runs guarded BigQuery SQL when live | `python demo.py --print-plan` / `python demo.py --sql-dry-run` / `python demo.py` |
| [`exercise.py`](./exercise.py) & [`exercise.sql`](./exercise.sql) | Implement `validate_bi_surface_governance()` (blocks CSV exports & flags Looker Studio Pro inside VPC-SC) and `build_bigframes_session_plan()` (dual-location + `>= 50 MiB` cap), plus masked BI summary SQL | `python exercise.py --print-plan` (default raises `NotImplementedError`) |
| [`solution.py`](./solution.py) & [`solution.sql`](./solution.sql) | Complete reference implementation passing governance, masking, and dual-location assertions | `python solution.py --print-plan` / `python solution.py` |

## Official Documentation Links

- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [BigQuery Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)
- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
