# Lesson 03.2 — Auto Data Quality, Rules-as-Code & Trust Gate

**Foundations & Go Deeper:** Connect rule thresholds and completeness failures to exploratory diagnostics in [Missingness & Data Quality](../../../../learning/01-exploratory-data-analysis/03_missingness_and_data_quality.ipynb).

## 🧠 Intuition First

An LLM does not hesitate when a table silently breaks. If an upstream ETL pipeline drops 20 `paid_loss_usd` values to `NULL` or stops loading `ins_claims_txn` partitions 45 days ago, a conversational analytics agent will still write valid SQL, return an understated Incurred Loss Ratio, and present it in confident prose.

**Auto Data Quality (Auto DQ)** turns tribal data expectations into executable, version-controlled assertions whose outcome (`data-quality-scorecard`) travels directly on the Knowledge Catalog entry. Pairing that scorecard with a **pre-execution circuit breaker** (`kc_ai_lab.safety.check_metadata_gate`) stops bad answers before BigQuery scans a single byte (`0 B` billed).

```mermaid
flowchart LR
  GIT["GitOps YAML Rules (data/dq_rules/*.yaml)"] --> CI["CI Protobuf Gate (DataQualitySpec.from_json)"]
  CI --> SCAN["DataScanServiceClient (Auto DQ, <= 1,000 rules/scan)"]
  SCAN --> BQ1["retail_fct_orders_certified (7/7 Pass)"]
  SCAN --> BQ2["ins_claims_txn (NULL + 45d Stale Fail)"]
  BQ1 --> SC1["data-quality-scorecard: passed=true"]
  BQ2 --> SC2["data-quality-scorecard: passed=false"]
  SC1 --> GATE1["check_metadata_gate() -> ALLOW"]
  SC2 --> GATE2["check_metadata_gate() -> BLOCK (0 B billed)"]
```

## The 7 Auto Data Quality Dimensions

Knowledge Catalog supports up to **`1,000` rules per Auto DQ scan**, grouped into **7 standard quality dimensions** so stewards and agents can diagnose *how* a table degraded instead of seeing a single opaque failure flag.

| Dimension | What It Verifies | Rule Type in `retail_fct_orders_certified.yaml` | Threshold |
| :--- | :--- | :--- | :---: |
| **`COMPLETENESS`** | Required columns contain no unexpected `NULL`s | `nonNullExpectation` on `order_id` | `1.00` |
| **`UNIQUENESS`** | Primary or business keys do not duplicate rows | `uniquenessExpectation` on `order_id` | `1.00` |
| **`VALIDITY`** | Values match governed domain sets or formats | `setExpectation` on `status` | `1.00` |
| **`ACCURACY`** | Numeric ranges reflect plausible business bounds | `rangeExpectation` on `sale_price >= 0.01` | `1.00` |
| **`CONSISTENCY`** | Cross-column invariants hold row by row | `rowConditionExpectation` (`net_amount` vs `sale_price * quantity`) | `0.99` |
| **`INTEGRITY`** | Foreign keys and referential invariants hold | `sqlAssertion` using `${data()}` on `product_id` | `1.00` |
| **`FRESHNESS`** | Latest partition or event date meets the SLA | `sqlAssertion` using `${data()}` on `MAX(order_date)` | `1.00` |

### How `${data()}` SQL Assertions Work

Standard expectations (`nonNullExpectation`, `rangeExpectation`, `setExpectation`, `regexExpectation`, `uniquenessExpectation`, `statisticRangeExpectation`, `rowConditionExpectation`) cover common single-table checks. When you need window functions, freshness checks, or cross-table joins, use `sqlAssertion` with the `${data()}` placeholder:

- At runtime, Knowledge Catalog substitutes `${data()}` with the target table (including any active `row_filter` or incremental `field` window).
- **Zero-row pass contract:** A `sqlAssertion` **passes** when it returns **0 rows** and **fails** when it returns **1 or more offending rows**.

```yaml
- name: claims-partition-freshness
  description: Fails intentionally when loss_date trails CURRENT_DATE() by more than 14 days.
  dimension: FRESHNESS
  threshold: 1.0
  sqlAssertion:
    sqlStatement: >-
      SELECT 1
      FROM (SELECT MAX(loss_date) AS max_dt FROM ${data()})
      WHERE max_dt < DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
```

### Reusable Rule Templates (`template_reference`)

Duplicating the same freshness or currency-range regex across 80 tables creates drift. Auto DQ **rule templates** (`dataplex_v1.DataQualityRule.TemplateReference` with `name` and `values`) parameterize reusable SQL or expectation patterns once so domain teams reference a central template ID across scans. Set `enable_catalog_based_rules=True` on `DataQualitySpec` when binding catalog-managed rule attachments.

### Operational Completeness Pass-Rate Formula

For a column with $N$ evaluated rows and $N_{\text{null}}$ missing rows, the completeness pass rate is:

$$R_{\text{comp}} = 1 - \frac{N_{\text{null}}}{N}$$

In `kc_ai_workshop.ins_claims_txn` (`seed_kc_mesh.sql`), every 12th row of 240 has `paid_loss_usd = NULL` ($N_{\text{null}} = 20$), giving `1 - 20 / 240 = 0.9167`, which breaches the `0.99` threshold in `data/dq_rules/ins_claims_txn.yaml`:

```python
completeness_rate = 1.0 - (20 / 240)  # 0.9167 < 0.99 -> FAILS gate
```

## Rules-as-Code GitOps CI Pattern

Keep YAML rule files in Git alongside schema DDL (`data/dq_rules/*.yaml`) and run a fast, zero-cloud pull-request check before applying Terraform or calling `DataScanServiceClient`:

1. **Parse YAML to JSON** with `yaml.safe_load` and serialize via `json.dumps`.
2. **Validate strictly against the Protobuf contract** using `dataplex_v1.DataQualitySpec.from_json(...)` (rejects misspelled camelCase keys like `nonNullExpectations` or invalid nested fields immediately).
3. **Check governance invariants:** enforce `1 <= len(spec.rules) <= 1000`, `catalog_publishing_enabled is True`, non-empty unique rule names, valid `dimension` tags from the 7-dimension catalog, and `0.0 < threshold <= 1.0`.
4. **Deploy to Knowledge Catalog** via `create_data_scan` / `update_data_scan` (or Terraform `google_dataplex_datascan`) after PR approval.

```python
import json
from pathlib import Path
import yaml
from google.cloud import dataplex_v1

raw = yaml.safe_load(Path("data/dq_rules/retail_fct_orders_certified.yaml").read_text())
spec = dataplex_v1.DataQualitySpec.from_json(json.dumps(raw))
assert len(spec.rules) == 7
assert spec.catalog_publishing_enabled is True
```

## Wiring the AI Readiness Circuit Breaker (`0 B` Billed)

Publishing `data-quality-scorecard` to Knowledge Catalog is passive until your agent runtime inspects it **before** running SQL. In `kc_ai_lab.safety`, Layer 1 `check_metadata_gate(...)` combines sensitivity, certification tier, and the live DQ verdict:

- `kc_ai_workshop.retail_fct_orders_certified` (`INTERNAL`, `GOLD`, `is_certified=True`, `dq_passed=True`) -> `SafetyVerdict(allowed=True, stage="allow", bytes_billed=0)`.
- `kc_ai_workshop.ins_claims_txn` (`INTERNAL`, `GOLD`, `is_certified=True`, `dq_passed=False`) -> `SafetyVerdict(allowed=False, stage="metadata_block", bytes_billed=0)`.

The agent immediately explains *which* dimensions failed (`COMPLETENESS` at `91.7%` and `FRESHNESS` trailing by `45+` days) instead of answering an executive Incurred Loss Ratio question with broken numbers.

## Visualizing the 7-Dimension Scorecard

`demo.py --dry-run` renders a headless Matplotlib scorecard (`Agg`, `dpi=100`) to your system temp directory via `kc_ai_lab.plots.plot_dq_scorecard` (and `demo.ipynb` displays it inline), comparing green passing dimensions against red failing dimensions relative to the `95%` gate line.

## Step-by-Step Walkthrough

### 1. Inspect the SQL Equivalent (`demo.sql`)

`demo.sql` translates the YAML assertions for both `retail_fct_orders_certified` and `ins_claims_txn` into standalone GoogleSQL audit queries you can run directly in BigQuery Studio or validate offline with `tools/bq_dry_run.py`.

### 2. Run Offline Validation & Live Scan Lifecycle

```bash
# Print execution plan & validate both YAML rule files offline (exits 0)
uv run python 03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/demo.py --print-plan
uv run python 03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/demo.py --dry-run

# Live run: deploys a temporary Auto DQ scan, runs BigQuery SQL audit, and cleans up in finally:
uv run python 03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Inverting a `sqlAssertion` predicate:** Writing `SELECT order_id FROM ${data()} WHERE product_id > 0` makes the rule return 500 rows and **fail** on healthy data because Auto DQ expects failing rows only. **Guardrail:** Always write unit queries in `demo.sql` confirming `0` offending rows on clean data and `>= 1` on corrupted rows.
- **Break-It 2 — Forgetting `catalogPublishingEnabled: true`:** Without catalog publishing, Auto DQ results stay buried in scan job history and never populate the entry's `data-quality-scorecard` aspect, leaving `lookup_context` blind to failures. **Guardrail:** Enforce `spec.catalog_publishing_enabled is True` in your CI gate.
- **Break-It 3 — Exceeding the `1,000` rules/scan cap:** Monolithic tables with hundreds of columns can quietly cross `1,000` rules when every column gets four checks. **Guardrail:** Fail CI above `1,000` rules and split high-priority SLA rules (blocking AI gate) from informational profiling monitors.
- **Break-It 4 — Disabling `samplingPercent: 100.0` on uniqueness or freshness rules:** Sampling 10% of rows can miss duplicate primary keys or the newest partition row, producing false passes or false alarms. **Guardrail:** Keep `samplingPercent: 100.0` paired with incremental partition scoping (`execution_spec.field`) for `UNIQUENESS`, `INTEGRITY`, and `FRESHNESS` rules.
- **Break-It 5 — Failing open when a scorecard is missing:** If a table has never been scanned, treating `None` as `dq_passed=True` lets unvalidated staging dumps reach agents. **Guardrail:** Default missing scorecards to `dq_passed=False` (fail-closed) for `GOLD` conversational datasets.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook validating both YAML specs, plotting the scorecard inline, and testing the `0 B` gate | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first Auto DQ validator, Layer 1 gate check, and headless `plot_dq_scorecard` generator | `uv run python demo.py --dry-run` |
| `demo.sql` | Standalone GoogleSQL scorecard audit across `retail_fct_orders_certified` and `ins_claims_txn` | Validate offline via `tools/bq_dry_run.py` or run in BigQuery Studio |
| `exercise.py` | Learner stubs: `validate_gitops_dq_file`, `build_freshness_template_rule`, `gate_from_scorecard_aspect` | Implement and compare against `solution.py` |
| `solution.py` | Reference solution exercising `TemplateReference.ParameterValue` and fail-closed scorecard gating | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and reports:

- `retail_fct_orders_certified`: `7` valid rules spanning all 7 dimensions with `catalog_publishing_enabled: true` and gate `stage: "allow"` (`bytes_billed: 0`).
- `ins_claims_txn`: `3` valid rules (`COMPLETENESS`, `FRESHNESS`, `VALIDITY`) and gate `stage: "metadata_block"` (`allowed: false`, `bytes_billed: 0`).
- `scorecard_chart_exists: true`, writing the headless `dpi=100` Matplotlib PNG to the system temp directory without dirtying the repository.

### Production Rollout Checklist

1. Require `DataQualitySpec.from_json` validation as a blocking GitHub Actions check on `data/dq_rules/*.yaml`.
2. Attach `post_scan_actions.bigquery_export` on `GOLD` scans to track multi-week reliability trends.
3. Configure `post_scan_actions.notification_report` so domain stewards receive alerts on the first failed dimension before business users notice the circuit breaker.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Auto DQ concepts & 7 dimensions | [Auto data quality overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) |
| Creating & running Auto DQ scans | [Use auto data quality](https://docs.cloud.google.com/knowledge-catalog/docs/use-auto-data-quality) |
| Rules-as-code YAML management | [Manage data quality rules as code](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-quality-rules-as-code) |
| Custom & reusable rule templates | [Manage data quality rule templates](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-quality-rule-templates) |
| Built-in system rule templates | [System rule templates list](https://docs.cloud.google.com/knowledge-catalog/docs/system-rule-templates-list) |
| Policy-as-code CI/CD workflow | [Build a policy-as-code data quality workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
