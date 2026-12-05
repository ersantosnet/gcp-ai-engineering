# Cheatsheet 06: FinOps Cost Guardrails, Quotas, IAM, Org-Policy IaC & VPC-SC Checklist

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Infra Runbook](../infra/README.md) | [References](../references/README.md)

## 1. BigQuery AI & Unstructured Data Cost Model (`bq_ai_lab/pricing.json`)

Every workshop script and notebook enforces pre-flight estimation (`--sql-dry-run` / `AI.COUNT_TOKENS`) and hard query scan caps (`maximum_bytes_billed`) before live execution.

| Cost Component | Billing Rule / Floor | Workshop Guardrail |
| :--- | :--- | :--- |
| **BigQuery On-Demand Scan** | `$6.25 / TiB` scanned; **`10 MiB` minimum billed per referenced table** | `bq_ai_lab.config.MIN_BYTES_BILLED = 52_428_800` (`50 MiB` floor to handle multi-table joins safely); `DEFAULT_MAX_BYTES_BILLED = 104_857_600` (`100 MiB`). |
| **Public Dataset Billing Project** | Queries reading `bigquery-public-data.*` **always bill the caller's project** | `bq_ai_lab.datasets.build_billing_project_kwargs(cfg)` binds `project=cfg.project_id` and `location=cfg.bq_location` explicitly. |
| **Gemini Tokens (`AI.GENERATE*`)** | Billed per input + output token by model tier (`gemini-3.5-flash-lite` < `gemini-3.8-flash` < `gemini-4-argon`) | Pre-audit prompt sizes with `AI.COUNT_TOKENS`; use `optimization_mode => 'MINIMIZE_COST'` on `AI.IF` / `AI.CLASSIFY` with embeddings. |
| **Document AI Layout Parser (`AI.PARSE_DOCUMENT`)** | Billed strictly **per processed page**; **zero idle holding fee** for `bq-created-layout-parser` | Parse once with `schema: raw-docai`, persist parsed JSON or chunks in BigQuery, and reuse downstream. |
| **`AI.RANK` Cross-Encoder** | Billed per candidate record ranked (`semantic-ranker-default@latest`) | Always retrieve `top_k <= 50` / `LIMIT <= 50` via `VECTOR_SEARCH` before invoking `AI.RANK`. |
| **`TabFM 1.1` & `TimesFM 3.0`** | Compute/token metered per forward pass (`n_ensembles` scales cost linearly `1..32`) | Keep default `n_ensembles => 4` for dev iterations; validate caps (`<= 80,000` rows, `<= 128` cols) via `bq_ai_lab.sql_guard`. |

### Live-First CLI Modes Across All 36 Lesson Scripts

```bash
# 1. Offline SQL/config plan inspection (0 GCP calls, $0.00)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python <lesson>/demo.py --print-plan

# 2. Free live BigQuery dry-run byte & cost estimate ($0.00)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python <lesson>/demo.py --sql-dry-run

# 3. Live execution guarded by maximum_bytes_billed >= 50 MiB
workshops/bigquery-ai-ml-bigframes/.venv/bin/python <lesson>/demo.py
```

## 2. Hard Operational Limits & `bq_ai_lab.sql_guard` Enforcement

| Feature | Hard Limit / Operational Rule | `sql_guard.py` Enforcement |
| :--- | :--- | :--- |
| **`connection_id => 'DEFAULT'`** | Deprecated / rejected syntax in workshop SQL | Hard `error` — omit `connection_id` or pass an explicit Cloud resource connection ID. |
| **2-Arg `AI.IF` / `AI.SCORE`** | Multi-part prompts must be wrapped in a single `STRUCT` tuple | Hard `error` — rewrite as `AI.IF(('Prompt: ', col))` / `AI.SCORE(('Rubric: ', col))`. |
| **`CREATE AI INDEX` Conflict** | Mutually exclusive with `CREATE VECTOR INDEX` and autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` on the same table | Hard `error` when conflicting index metadata is present. |
| **`AI.PARSE_DOCUMENT` Regions** | Unsupported in **`europe-west2`** (London) and **`europe-west6`** (Zurich) | Hard `error` when `location` is `europe-west2` or `europe-west6`. |
| **`AI.PARSE_DOCUMENT` Length** | Max **`130` pages**; no page-range slicing | Warning on `> 130` pages or page-range requests; warning/error if `AI.CHUNK_DOCUMENT` receives `layout-v1` instead of `raw-docai`. |
| **`ObjectRef` Connections** | Max **`20` Cloud resource connections** per project/region; max **`5` external projects** | Validated statically by `validate_sql_guardrails()`. |
| **`AI.AGG` Groups & Output** | Watch `<= 1,000` groups and `10,000`-token aggregate output cap | Emits guardrail warning when unguarded high-cardinality grouping is detected. |
| **`TabFM 1.1` Bounds** | `<= 128` cols, `<= 80,000` training rows, `<= 10` classes, `1 <= n_ensembles <= 32` | Checked before execution; fall back to `BOOSTED_TREE_*` above bounds. |
| **`MINIMIZE_COST` Scope** | Restricted to `AI.IF` and `AI.CLASSIFY` when `embeddings =>` is supplied | Rejected on unsupported functions. |

## 3. Least-Privilege IAM & API Enablement Matrix

| Principal | Required Roles | Scope & Notes |
| :--- | :--- | :--- |
| **Workshop User / Runner ADC** | `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/bigquery.connectionUser`, `roles/storage.objectUser`, `roles/dlp.user`, `roles/modelarmor.user`, `roles/dataplex.viewer`, `roles/mcp.toolUser` | User ADC with `user_project_override = true` for DLP, Model Armor, and Dataplex quota attribution. |
| **BigQuery Connection SA (`bq_ai_conn`)** | `roles/aiplatform.user`, `roles/storage.objectViewer`, `roles/storage.objectUser`, `roles/cloudtranslate.user`, `roles/documentai.editor` *(first-run only)* | Auto-provisioned by `google_bigquery_connection.bq_ai_conn`. **Downgrade `roles/documentai.editor` to `roles/documentai.viewer`** in steady-state production once `bq-created-layout-parser` exists. |
| **Conversational Analytics / Data Agents** | `roles/cloudaicompanion.user`, `roles/bigquery.dataViewer`, `roles/bigquery.jobUser` | Required for BigQuery Data Agents (`Module 09.1`). |

## 4. Org-Policy-Compliant Terraform & VPC-SC Checklist (`infra/`)

Every infrastructure template under `workshops/bigquery-ai-ml-bigframes/infra/` enforces enterprise Google Cloud Organization Policies:

1. **Zero Static Service Account Keys:** `google_service_account_key` is strictly prohibited (`iam.disableServiceAccountKeyCreation` compliant). Authenticate via user ADC, Workload Identity Federation, or BigQuery Connection service accounts.
2. **Hardened GCS Storage:** `uniform_bucket_level_access = true` and `public_access_prevention = "enforced"` on `google_storage_bucket.workshop_assets`.
3. **Provider Quota Attribution:** Both `google` and `google-beta` (`>= 6.0`) set `user_project_override = true` and `billing_project = var.project_id`.
4. **Safe Service API Lifecycle:** Every `google_project_service` sets `disable_on_destroy = false` and `disable_dependent_services = false` so tearing down the workshop never breaks other workloads in the project.
5. **Opt-In Paid Networking:** Optional Spark PGA VPC/Subnet + Cloud Router + Cloud NAT stay behind `var.enable_spark_network = false` by default (`$0` idle NAT cost).
6. **VPC Service Controls (VPC-SC) & Dataplex Knowledge Catalog:**
   - Place `bigquery.googleapis.com`, `storage.googleapis.com`, `aiplatform.googleapis.com`, `documentai.googleapis.com`, `dlp.googleapis.com`, and `modelarmor.googleapis.com` inside the same service perimeter (or authorize ingress/egress rules for public sample buckets).
   - Use Dataplex Knowledge Catalog glossaries, column-level policy tags, and BigQuery Row-Level Security (`using-row-level-security-with-features`) before exposing tables to Data Agents or MCP servers.

## 5. Deterministic Owner-Scoped Teardown (`remaining_active: 0`)

```bash
# 1. Inspect ledger-tracked active resources without mutating cloud state
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run

# 2. Tear down a specific lesson/run owner tag or all tracked resources
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --all

# 3. Verify clean ledger state (final summary line prints: remaining_active: 0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run

# 4. Destroy Terraform-managed workshop dataset, connection, bucket, and DLP template
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra destroy -auto-approve
```

## 6. Official Documentation References

- [Control Generative AI Costs in BigQuery](https://docs.cloud.google.com/bigquery/docs/control-genai-costs)
- [Optimize AI Functions](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions)
- [Permissions for AI Functions](https://docs.cloud.google.com/bigquery/docs/permissions-for-ai-functions)
- [Create a Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection)
- [Gemini Security, Privacy & Compliance in BigQuery](https://docs.cloud.google.com/bigquery/docs/gemini-security-privacy-compliance)
- [Use Knowledge Catalog with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-knowledge-catalog)
- [Row-Level Security with Features](https://docs.cloud.google.com/bigquery/docs/using-row-level-security-with-features)
