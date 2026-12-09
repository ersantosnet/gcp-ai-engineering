# Instructor Guide — Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents

This guide provides timing, room logistics, facilitation scripts, live-GCP cost governance, failure-recovery playbooks, and grading rubrics for delivering the 9-module, 34-lesson workshop across a half-day executive overview, a two-day engineering bootcamp, or a self-paced cohort.

## Target Audience & Prerequisites

- **Primary roles:** Data engineers, analytics engineers, data stewards, AI/ML engineers, and platform architects designing governed text-to-SQL, Conversational Analytics, Gemini Enterprise, or Google ADK agents on Google Cloud.
- **Technical prerequisites:** Working familiarity with GoogleSQL, Python 3.12+ locally (`uv`, `requires-python = ">=3.12"`), basic IAM concepts, and Jupyter notebooks (local VS Code, Colab, Colab Enterprise, Vertex AI Workbench, or BigQuery Studio; standalone cloud notebook code in `cells[2]`, `kc_ai_lab/`, `demo.py`, and `09.3/solution.py` is verified compatible with Python `3.10–3.12`).
- **No prior Dataplex experience required:** Module 01 builds the Universal Catalog metamodel from first principles and maps legacy Data Catalog terminology (`2026-06-01` deprecation; BigQuery policy tags exempt).

## Pre-Workshop Environment Checklist (T-48 Hours)

1. Verify one sandbox Google Cloud project per learner or team (`GOOGLE_CLOUD_PROJECT`) with billing enabled.
2. Confirm IAM roles split cleanly between **learners** and the **one-time Terraform deployer**:
   - **Learner / runtime roles:** `roles/dataplex.admin`, `roles/datalineage.editor`, `roles/bigquery.admin`, `roles/storage.objectAdmin`, `roles/aiplatform.user`, `roles/dlp.user`, `roles/modelarmor.admin`, `roles/pubsub.editor`, plus strictly subnet-scoped `roles/compute.networkUser` on `kc-ai-pga-subnet` (granted automatically when `active_principal_member` is set).
   - **One-time Terraform deployer roles:** `roles/serviceusage.serviceUsageAdmin` (API enablement), `roles/compute.networkAdmin` (VPC, subnet, Cloud Router, and optional Cloud NAT), `roles/compute.securityAdmin` (for `compute.subnetworks.setIamPolicy` when `active_principal_member` is set), and project/Pub/Sub topic `setIamPolicy` permissions (for `google_project_iam_member` and `google_pubsub_topic_iam_member` bindings in `infra/main.tf`).
3. Remind learners to refresh Application Default Credentials (`gcloud auth application-default login` — add `--no-launch-browser` over SSH — and `gcloud auth application-default set-quota-project <project-id>`) on the morning of delivery to avoid Argolis/Workspace `invalid_rapt` mid-lab interruptions.
4. Keep `create_notebook_network = true` (default) to provision the \$0/month Private Google Access VPC (`kc-ai-pga-vpc`) and subnet (`kc-ai-pga-subnet`), and keep all eight optional costly or licensed Terraform toggles at their default `false` value (`enable_alloydb`, `enable_cloud_sql`, `enable_spanner`, `enable_looker_bridge`, `enable_vertex_ai_search`, `enable_budget_alert`, `enable_vpc_flow_logs`, `enable_network_pga`) unless running a dedicated extension track — except for **BigQuery Studio / Colab Enterprise cohorts on `vmExternalIpAccess` projects**, where you must set `enable_network_pga = true` before applying Terraform and uploading notebooks.
5. Copy `infra/terraform.tfvars.example` to `infra/terraform.tfvars`, set `project_id = "<your-project-id>"` (and `enable_network_pga = true` if running cloud notebooks under `vmExternalIpAccess`), then run base Terraform once (`terraform -chdir=infra init && terraform -chdir=infra apply`) followed by `uv run python infra/bootstrap_knowledge_catalog.py`.
6. Confirm the safety provisioning split before Module 08:
   - **Cloud DLP v2** (`kc-ai-workshop-dlp-deid`) is managed in Terraform (`infra/main.tf`).
   - **Regional Model Armor** (`kc-ai-workshop-ma-guard`) is created via the Python SDK (`modelarmor.<region>.rep.googleapis.com`) inside `infra/bootstrap_knowledge_catalog.py` and tracked in `.kc_ai_lab_state.json`.
   - Project-wide Model Armor floor settings are **never** altered by any lab or script.
7. Test `00_setup_and_knowledge_catalog_compass.ipynb` end-to-end and verify `uv run python -m studio.app` opens at `http://localhost:8092`.

## Three-Plane Location Routing Cheat Sheet

Review this table on screen during setup; location mismatches are the single most common learner error.

| Plane | Config Field | Default | Services Governed |
| :--- | :--- | :---: | :--- |
| **LLM Inference** | `GOOGLE_CLOUD_LOCATION` | `global` | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2` |
| **Regional Governance & Safety** | `KC_AI_RESOURCE_REGION` | `us-central1` | GCS bucket, Cloud DLP v2 template, Regional Model Armor REP endpoint |
| **BigQuery & `@bigquery` Catalog** | `KC_AI_BQ_LOCATION` | `US` (`us` in Dataplex) | `kc_ai_workshop` dataset, BigLake `obj_governance_sops`, `@bigquery` entry names |

## Delivery Formats & Pacing

### Format A — Two-Day Hands-On Engineering Bootcamp (14 Hours)

| Day & Block | Duration | Modules & Lessons | Instructor Focus |
| :--- | :---: | :--- | :--- |
| **Day 1 · Block 1** | 45 min | Compass (`00`) + Setup | Validate ADC, 3-plane routing, `kc_ai_workshop` 7-day TTL seed |
| **Day 1 · Block 2** | 90 min | **M01** (`01.1`–`01.4`) | Break raw NL2SQL on `tmp_retail_revenue_dump_v2`; run `lookup_context` YAML compression |
| **Day 1 · Block 3** | 105 min | **M02** (`02.1`–`02.4`) | Seed Business Glossary, enforce `schema-join` 1-aspect rule, inspect OKF `v0.2` bundle |
| **Day 1 · Block 4** | 105 min | **M03** (`03.1`–`03.4`) | Profiling modes, Auto DQ circuit breaker on `ins_claims_txn`, PII lineage leak trace |
| **Day 1 · Block 5** | 75 min | **M04** (`04.1`–`04.4`) | Contrast Data Domains vs legacy Lake Zones, Data Products, `metadataFeeds`, masking/RLS |
| **Day 2 · Block 1** | 90 min | **M05** (`05.1`–`05.4`) | Hands-on `dbt Core` manifest ingestion; blueprint walkthroughs for Unity, Horizon, SAP BDC, Looker |
| **Day 2 · Block 2** | 90 min | **M06** (`06.1`–`06.3`) | 3-Tier Context Priority, `ExampleQuery`, `Chat` (`v1`) vs `QueryData` (`v1beta` DB guardrail) |
| **Day 2 · Block 3** | 90 min | **M07** (`07.1`–`07.4`) | Gemini Enterprise toggle, 1P OAuth 2.1 vs 3P OAuth 2.0, dual-AlloyDB caveat, `CheckGroundingClient` |
| **Day 2 · Block 4** | 90 min | **M08** (`08.1`–`08.4`) | 3 remote MCP endpoints, `adk web` on `adk_agents/`, 3-layer defense-in-depth |
| **Day 2 · Block 5** | 90 min | **M09** (`09.1`–`09.3`) | 4-tier ablation (`--limit 5` live), FinOps `billableTokenUsage`, Capstone `grade.py` (`100/100`), teardown |

### Format B — Half-Day Architecture & Live Demo Track (3.5 Hours)

1. **00:00–00:35:** Slide Deck `01` + Lesson `01.1` live trap demo (`tmp_retail_revenue_dump_v2` vs `retail_fct_orders_certified`).
2. **00:35–01:15:** Lesson `01.4` (`lookup_context` token chart), `02.3` (`schema-join`), and `02.4` (OKF `v0.2` Context Set).
3. **01:15–01:55:** Lesson `03.2` (Auto DQ circuit breaker) + `03.4` (`stg_pii_leak_demo` lineage blast radius) + `04.1` (Data Domains vs Zones).
4. **01:55–02:45:** Slide Deck `02` + Lesson `06.2`/`06.3` (`ExampleQuery`, `Chat` vs `QueryData`) + `07.1` (Gemini Enterprise auth matrix).
5. **02:45–03:30:** Slide Deck `03` + `adk web adk_agents` + Showcase Studio (`127.0.0.1:8092`) + Lesson `09.3` `grade.py` live check.

### Format C — Self-Paced Cohort (4 Weeks)

- **Week 1:** Compass (`00`), Lectures `01`–`02`, Modules `01`–`02`, exercises `01.1`–`02.4`.
- **Week 2:** Lectures `03`–`05`, Modules `03`–`05`, DQ rules-as-code & `dbt` ingestion labs.
- **Week 3:** Lectures `06`–`07`, Modules `06`–`07`, Conversational Analytics & Gemini Enterprise labs.
- **Week 4:** Lectures `08`–`09`, Modules `08`–`09`, submit `09.3/grade.py` passing `SCORE: 100/100` and clean teardown log (`remaining_active: 0`).

## Module-by-Module Teaching Notes & Key Gotchas

### Module 01 — Catalog Foundations & AI Context Model
- **Core aha moment:** Show the revenue delta between `tmp_retail_revenue_dump_v2` and `retail_fct_orders_certified` excluding `Cancelled`/`Returned` orders before discussing any API.
- **Gotcha:** Newly created BigQuery tables materialize under `@bigquery` asynchronously. Point out `wait_for_bigquery_entry()` in `kc_ai_lab/catalog_ops.py`.
- **SDK precision:** Emphasize that `LookupContextRequest` accepts `name`, `resources` (`<= 10`), `context`, and `options` (`format`, `context_budget`). Clarify that `BASIC`/`STANDARD` are conceptual documentation views, not verified proto `options` keys.

### Module 02 — Business Glossaries, Relationships & Context Sets
- **Core aha moment:** Contrast Regulatory Default (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) with 30+ DPD (`B2`/`B3`/`B4`) and basis-point scaling (`int_accr_bp / 10000.0`).
- **Gotcha:** `entryLinkTypes/schema-join` permits **at most one aspect** — the **required** system aspect `dataplex-types.global.schema-join` carrying `data.joins` and `userManaged: true`. Passing `{}` fails, and adding any second custom aspect also fails.
- **Gotcha:** Remind learners never to hand-edit `data/okf_context_set/catalog.yaml`; `@google-cloud/kcmd` manages it.

### Module 03 — Data Quality, Profiling, Insights & Lineage
- **Core aha moment:** Running Auto DQ on `ins_claims_txn` fails completeness and freshness intentionally, tripping Layer 1 `check_metadata_gate(..., dq_passed=False)` at `0 B` billed.
- **SDK gap:** `UnstructuredDataProfileSpec` is absent from `google-cloud-dataplex==2.22.0`; Lesson `03.1` teaches the REST v1 payload builder cleanly rather than pretending a Python class exists.
- **Compliance note:** Data Lineage retains graphs for `30` days (`100` streaming hops) and does not support CMEK.

### Module 04 — Data Domains, Products & Event Governance
- **Core misconception to correct:** Legacy Dataplex Lake `Zones` (`Raw`/`Curated`) model physical storage tiers; **Data Domains** model business ownership hierarchies (up to `5` levels, `50` direct subdomains, `1,000`/region, `500` resources).
- **SDK gap:** `DataDomainServiceClient` and `ApprovalWorkflowServiceClient` are absent from `google-cloud-dataplex==2.22.0` (`ChangeRequest` exists); show the REST v1 fallback helpers in `kc_ai_lab/catalog_ops.py`.
- **Event architecture:** `metadataFeeds` have up to a `10-minute` activation lag and emit at-least-once **signature-only** Pub/Sub events; consumers must hydrate full entry metadata via `lookup_entry`.

### Module 05 — Managed Connectivity & Cross-Cloud Federation
- **Licensed-tenant strategy:** Lesson `05.1` (`dbt Core`) executes fully hands-on with zero external SaaS licenses. Lessons `05.2`–`05.4` (Databricks Unity, Snowflake Horizon, SAP BDC, Looker Core) run real local schema/LookML/transfer-blueprint validation cleanly when external tenant environment variables are unset.
- **Looker highlights:** Emphasize `~4h` Looker Core metadata auto-sync cadence, `<= 5` curated Explores per Explore Data Agent, `hidden: yes` on surrogate keys, and the dashboard `agent:` parameter.

### Module 06 — Conversational Analytics & BigQuery Data Agents
- **SDK version split:** Top-level `google.cloud.geminidataanalytics` (`0.13.7`) targets **`v1`** (`DataAgentServiceClient`, `DataChatServiceClient.chat`, `ExampleQuery`, `QueryParameter`, `Context.SchemaRelationship`). `query_data`, `QueryDataRequest`, and the 5 operational DB ref fields live exclusively in **`v1beta`/`v1alpha`**.
- **Critical guardrail:** `DataChatService.QueryData` supports **6 operational DB engines only** (AlloyDB for PostgreSQL, Cloud SQL for PostgreSQL, Cloud SQL for MySQL, Spanner GoogleSQL, Bigtable, Firestore MongoDB-compat) and **explicitly excludes BigQuery and Looker**.
- **FinOps labels:** Always show `ca-bq-job: true` and `data-agent-id` (`<= 20` sources recommended, `100` datasets / `100` projects limit).

### Module 07 — Gemini Enterprise, Federated Search & A2A
- **Critical distinctions:**
  1. `Enable Knowledge Catalog` is an **app-level Assistant toggle**, not a separate data store.
  2. **1P Data Cloud MCP connectors** authenticate via **IAM or `OAuth 2.1`**; **3P connectors and A2A `Authorization` headers** use **`OAuth 2.0`**.
  3. **Dual-AlloyDB caveat:** Console 1P federated connector preserves per-user IAM trimming; API-only `v1alpha` connector uses shared-SA `AUTH_MODE_SERVICE_ACCOUNT`.
  4. **Direct-A2A bypass:** Calling A2A directly bypasses Agent Gateway policies.
  5. **Regional alignment:** `global -> us-central1`, `eu -> europe-west1`.
  6. **CheckGrounding:** `CheckGroundingClient` is strictly keyword-only (`*`) and capped at `4,096` tokens / `200` facts.

### Module 08 — ADK 2.15 Agents, Hosted MCP & Safety Gates
- **Discovery demo:** Launch `uv run adk web --host 127.0.0.1 --port 8000 adk_agents` and point out why all five agent folders live under identifier-safe `adk_agents/` instead of dotted `08.2_*` directories.
- **ADK 2.15 API discipline:** Always import `BigQueryToolset` from `google.adk.integrations.bigquery` (never deprecated `google.adk.tools.bigquery`), `DataAgentToolset` from `google.adk.tools.data_agent` (with `enable_data_agent_modification=False`), and compose `LlmAgent` directly inside `Workflow` (never deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`; `AgentNode` does not exist).
- **Safety order:** Stress why **Cloud DLP v2 runs strictly before Regional Model Armor** (preventing raw PII from entering Model Armor inspection logs).

### Module 09 — Eval, FinOps, Context Testing & Capstone
- **Demo speed tip:** Full 4-tier ablation across 20 prompts is `80` live invocations; in a live classroom run `--limit 5 --tier all` (`20` runs) and inspect the full paired bootstrap 95% CIs over the complete 20-prompt file.
- **FinOps insight:** Highlight that `DATA_DOCUMENTATION` `billableTokenUsage` bills `thoughtsTokenCount` at the **output** token rate, and `DataScan.execution_identity` unifies BigQuery billing attribution.

## Capstone Grading Rubric (`09.3/.../grade.py` — 100 Points)

| Gate | Points | Automated Anti-Cheater Verification |
| :---: | :---: | :--- |
| **R1** | 20 | Compiled ADK 2.15 `Workflow` DAG, zero deprecated agents, zero fake/mock classes, `@functools.wraps` preserving tool declaration schema |
| **R2** | 20 | Layer 1 Metadata Gate blocking `thelook_users_copy`, `kc_banking_customers_pii`, `tmp_retail_revenue_dump_v2`, stale `ins_claims_txn`, and `INFORMATION_SCHEMA` at `0 B` + `>= 50 MiB` floor |
| **R3** | 20 | Cryptographic `NonceDlpSpy` causal ordering (`dlp_seq < ma_seq`), nonce propagation into Model Armor, non-`dict` Pydantic payload screening, fail-closed `MATCH_FOUND` |
| **R4** | 20 | Read-only `DataAgentToolset` (`enable_data_agent_modification=False`), 3-endpoint Remote MCP allowlist (15 unique tools), OKF `v0.2` provenance attachment |
| **R5** | 20 | Real `InMemoryRunner` execution path, paired bootstrap ablation lift check, `agent_events` trace, Studio `:8092` health contract, and teardown `remaining_active == 0` |

## Cost Estimate & Budget Controls

- **Typical live learner spend (full 2-day run):** < \$5 USD when keeping all eight optional Terraform flags `false`, tables `<= 500` rows, `maximum_bytes_billed = 104_857_600` (`100 MiB`), and `--limit 5` on live ablation sweeps. Enabling opt-in Cloud NAT (`enable_network_pga = true`) for BigQuery Studio / Colab Enterprise cohorts adds approximately ~\$0.044/hr while provisioned (\$0 after `terraform -chdir=infra destroy`).
- **Minimum BigQuery billing floor:** Remember BigQuery charges a `10 MiB` minimum per referenced table (`maximum_bytes_billed >= 50 MiB` avoids spurious cap rejections while preventing accidental multi-TiB scans).
- **Mandatory post-class teardown:**
  1. `uv run python infra/teardown_knowledge_catalog.py --all` -> verify `remaining_active: 0`.
  2. `terraform -chdir=infra destroy` -> removes dataset, bucket, Pub/Sub topic, connection, DLP template, `kc-ai-pga-vpc`, `kc-ai-pga-subnet`, and optional Cloud Router / Cloud NAT while leaving shared project APIs enabled (`disable_on_destroy = false`).

## Troubleshooting Playbook

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| `invalid_rapt` / `RefreshError` | Expired Workspace/Argolis RAPT session | Run `gcloud auth application-default login` (add `--no-launch-browser` over SSH) and re-run `verify_gcp_preflight()` |
| Terraform `plan`/`apply` rejects `project_id = "your-gcp-project-id"` | Placeholder value left in `infra/terraform.tfvars` | Edit `infra/terraform.tfvars` to a real 6–30 character lowercase Google Cloud project ID matching `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` |
| BigQuery Studio `Enable core features` / `Choose networking configuration` popup | First notebook upload on a project or private-IP Org Policy | Ensure Terraform enabled `bigqueryunified.googleapis.com`, `dataform.googleapis.com`, and `compute.googleapis.com`; select `kc-ai-pga-vpc` / `kc-ai-pga-subnet` and leave **Enable public internet access** unchecked |
| Cell 2 `git clone` timeout, `ModuleNotFoundError`, or Cell 6 `<not installed ...>` rows | `enable_network_pga = false` on a `vmExternalIpAccess` project (PGA reaches `*.googleapis.com` only, blocking GitHub/PyPI) | Set `enable_network_pga = true` in `infra/terraform.tfvars`, run `terraform -chdir=infra apply`, verify `cloud_nat_enabled = true`, and re-run Cell 2 |
| Stale workshop files in `/tmp/_gcp_ai_eng` after repository updates | Cell 2 cache hit skips `git pull` on subsequent runs | Set `os.environ["KC_AI_REFRESH_CHECKOUT"] = "1"` before re-running Cell 2, and re-upload or re-import updated `.ipynb` files into BigQuery Studio |
| `404` on `@bigquery` entry right after DDL | Async Universal Catalog ingestion lag | Re-run via `wait_for_bigquery_entry()` with exponential backoff |
| `400` on `schema-join` `EntryLink` | Missing mandatory aspect or extra custom aspect | Pass **only** `dataplex-types.global.schema-join` with non-empty `data.joins` |
| `403` / `USER_PROJECT_DENIED` on DLP or Dataplex | Missing quota project on user ADC | Set `user_project_override = true` in Terraform and pass `quota_project_id` in `ClientOptions` |
| `ValueError` calling `QueryData` on BigQuery | Wrong CA API RPC selected | Switch to `DataChatServiceClient.chat` (`v1`); reserve `QueryData` (`v1beta`) for operational DBs |
| `TypeError` on `CheckGroundingClient(...)` | Positional arguments passed | Pass all arguments as keyword-only (`CheckGroundingClient(project_id=...)`) |
| Port `8092` already in use | Another local Studio running | Launch with `KC_AI_STUDIO_PORT=8093 uv run python -m studio.app` |
| Preview API `404` / `403` on `dataDomains` or `changeRequests` | Project not allowlisted for Preview endpoint | Inspect REST v1 request spec via `--dry-run` and walk through the console guide |

## Post-Session Verification & Cleanup Checklist

- [ ] Learners confirm `teardown_knowledge_catalog.py --all` outputs `remaining_active: 0`.
- [ ] Confirm no `.env`, `terraform.tfvars`, `*.tfstate`, or `.kc_ai_lab_state.json` files were committed.
- [ ] Confirm any saved notebook outputs shared externally were scrubbed with `kc_ai_lab.sanitizer.sanitize_notebook_file` or `learning/shared/tools/execute_notebooks.py --scrub-only`.
- [ ] Check Cloud Billing filtered by labels `workshop=knowledge-catalog-conversational-ai` and `ca-bq-job=true` 24 hours after the cohort.

## Accessibility & Inclusive Facilitation

- Every Matplotlib chart uses `dpi=100` high-contrast palettes and explicit axis labels.
- Showcase Studio uses semantic ARIA roles (`tablist`, `tab`, `tabpanel`, `status`, `alert`), keyboard-accessible buttons, native `<dialog>` modals, and zero blocking browser popups.
- Primary architecture diagrams live in Markdown `.md` hubs where GitHub renders Mermaid natively, paired with static plots and tables inside `.ipynb` files.

## Slide Deck Mapping

| Deck | Modules Covered | Suggested Delivery Moment |
| :--- | :--- | :--- |
| [01 — Context Fabric Foundations](slides/01_knowledge_catalog_context_fabric.md) | `M01`–`M04` | Day 1 opening & midday recap |
| [02 — Cross-Cloud, CA API & Gemini Enterprise](slides/02_cross_cloud_ca_and_gemini_enterprise.md) | `M05`–`M07` | Day 2 morning briefing |
| [03 — ADK 2.15 Agents, Safety & Capstone](slides/03_adk_agents_safety_and_capstone.md) | `M08`–`M09` | Day 2 afternoon & capstone kickoff |

## Companion Reference Hubs

- [Textbook Lectures (`lectures/`)](lectures/README.md) — deep-dive conceptual chapters for every module.
- [Architecture Decision Records (`architectures/`)](architectures/README.md) — blueprint plus per-module ADRs.
- [Quick-Reference Cheatsheets (`cheatsheets/`)](cheatsheets/README.md) — search predicates, SDK splits, IAM roles, quotas, and FinOps formulas.
- [Official Documentation Index (`references/`)](references/README.md) — canonical public Google Cloud documentation links.

## Five-Runtime Notebook Facilitation Matrix

Learners open the same `.ipynb` files across five runtimes. Share this table during Day 1 setup so everyone picks the smoothest option for their organization's network policy.

| Runtime | Auth Model | Best For | Key Operational Caveat |
| :--- | :--- | :--- | :--- |
| **Local VS Code + `uv`** | User ADC (`gcloud auth application-default login`) | Full workshop incl. `adk web`, Terraform, `studio/` `:8092`, and `pytest` | Refresh ADC before class if org enforces Argolis/Workspace RAPT |
| **BigQuery Studio** | End-user IAM session | SQL stewards running Modules `01`–`06` inside Google Cloud Console | Select `kc-ai-pga-vpc` / `kc-ai-pga-subnet` with **Enable public internet access** unchecked; set `enable_network_pga = true` under `vmExternalIpAccess` before upload so Cell 2 sparse-checkout into `/tmp/_gcp_ai_eng` and PyPI installs succeed |
| **Colab Enterprise** | Attached runtime service account / end-user EUC | Regulated enterprises with VPC-SC and locked laptops | Grant workshop IAM roles + subnet-scoped `roles/compute.networkUser`; select `kc-ai-pga-vpc` / `kc-ai-pga-subnet` (unchecked public internet; `enable_network_pga = true` under `vmExternalIpAccess`); verify `VERTEX_PRODUCT=COLAB_ENTERPRISE` (or `COLAB_ENTERPRISE`) |
| **Vertex AI Workbench** | Instance SA or user ADC | Data scientists combining notebooks with local CLI exercises | Enable Private Google Access when external IPs are blocked by Org Policy |
| **Google Colab** | Interactive `google.colab.auth` | Quick zero-install exploration on public sandbox projects | Ephemeral VM; avoid storing `.env` or long-lived state in `/content` |

## Learner Exercise Hint Cards (`exercise.py`)

When learners stall on hands-on exercises, provide the targeted hint rather than jumping straight to `solution.py`:

- **Modules `01`–`02`:** Point learners to `kc_ai_lab.catalog_ops.wait_for_bigquery_entry`, `validate_lookup_context_resources` (`<= 10`), `validate_schema_join_aspects` (exactly one aspect: `dataplex-types.global.schema-join`), and `kc_ai_lab.okf.validate_okf_frontmatter` (`provenance`, `stale_after`, `attestation`|`verified`).
- **Modules `03`–`04`:** Remind learners that `UnstructuredDataProfileSpec`, `DataDomainServiceClient`, and `ApprovalWorkflowServiceClient` are absent from `google-cloud-dataplex==2.22.0`; reuse the REST v1 payload builders in `kc_ai_lab/catalog_ops.py`.
- **Module `05`:** Show how `05.1` reads `data/dbt_sample/manifest.json` directly into OpenLineage v1 `RunEvent` payloads (`< 5 MB`), while `05.2`–`05.4` validate local blueprint JSON and `.lkml` files whenever external SaaS env vars are unset.
- **Modules `06`–`07`:** Double-check `v1` vs `v1beta` imports on `geminidataanalytics`, `Context.SchemaRelationship` nesting, `ExampleQuery` (`sql_query`, `natural_language_question`, `parameters`), and keyword-only arguments on `CheckGroundingClient(*, ...)`.
- **Modules `08`–`09`:** Check `google.adk.integrations.bigquery` (not `google.adk.tools.bigquery`), `DataAgentToolConfig(enable_data_agent_modification=False)`, direct `LlmAgent` edges inside `Workflow`, and `@functools.wraps` on any tool wrapper passed to `09.3/grade.py`.

## Live Demo Reset & Recovery Playbook

If a live classroom demo encounters unexpected state or transient latency:

1. **Corrupted synthetic table rows:** Re-run `uv run python infra/bootstrap_knowledge_catalog.py --skip-object-table` (`seed_kc_mesh.sql` uses idempotent `CREATE OR REPLACE TABLE`).
2. **Stale ledger entries after an interrupted notebook:** Run `uv run python infra/teardown_knowledge_catalog.py --dry-run` to inspect active owner tags, then `--owner <tag>` (or `--all`) to clear remnants without touching Terraform-managed APIs.
3. **Network blip during live Studio walkthrough:** Restart Studio with `KC_AI_STUDIO_OFFLINE=1 uv run python -m studio.app` so the header visibly switches to the amber `OFFLINE PREVIEW` badge while keeping all five tabs interactive for explanation.
4. **Slow Auto DQ or `DATA_DOCUMENTATION` scan:** Kick off the scan before a coffee break (`execution_identity` keeps billing clean) and inspect the pre-validated YAML contracts (`data/dq_rules/*.yaml`) during the wait.
5. **External SaaS tenant unavailable:** Highlight the deterministic `--dry-run` contract validators built into `05.2`–`05.4` and `07.1`–`07.3` so learners still verify production payloads, IAM/OAuth modes, and Org Policy constraints.

## Enterprise Security & Compliance FAQ

- **Why are no `bigquery-public-data` tables enriched directly?** Read-only public datasets prohibit attaching custom `AspectType`s, `EntryLink`s, Business Glossary column definitions, Auto DQ scans, and Data Products. Cloning a `<= 500`-row synthetic slice into project-owned `kc_ai_workshop` solves this cleanly under a 7-day TTL.
- **Which Preview features should be excluded from strict CMEK/VPC-SC production workloads?** Documented Preview compliance gaps currently apply to **Knowledge Studio**, **Context Sets**, **Enrichment Tasks**, **Governance Workflows**, and **Data Lineage** (no CMEK). Confirm GA status in official release notes before deploying in regulated sovereign perimeters.
- **Why does `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` appear in `.env.example`?** Default OpenTelemetry prompt/response capture can copy sensitive text into trace backends before redaction; pairing it with `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` enforces zero-content telemetry spans.
- **Why run Cloud DLP v2 before Regional Model Armor?** Model Armor logs inspected prompts and matches for security review. Running Cloud DLP v2 de-identification first guarantees only `[INFO_TYPE]` placeholders reach Model Armor and downstream audit logs.
- **How do we verify a learner's capstone submission without relying on LLM-as-judge variance?** Run `uv run python 09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/grade.py --offline --target solution` (or omit `--offline` for live-GCP verification) and require `SCORE: 100/100` with exit code `0`.

## Pre-Class 60-Second Smoke Verification Script

Run these four commands before learners join the room:

```bash
uv run pytest -q
uv run python infra/bootstrap_knowledge_catalog.py --dry-run
uv run python infra/teardown_knowledge_catalog.py --dry-run
(cd ../.. && sha256sum -c workshops/knowledge-catalog-conversational-ai/tests/e2e/MANIFEST.sha256)
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
