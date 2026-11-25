# Instructor Guide — Google ADK Agents CLI (Stage 4 Production Lifecycle)

Complete facilitator runbook for delivering **Google ADK Agents CLI** (`workshops/google-adk-agentcli/`), Stage 4 of the **TheLook Analyst** curriculum over `bigquery-public-data.thelook_ecommerce` on `google-adk==2.15.0` and `google-agents-cli==1.15.0`.

- **Quick Navigation:** [Workshop README](./README.md) | [Stage 3 Advanced](../google-adk-advanced/README.md) | [Shared `adk_lab` Package](../google-adk-shared/README.md) | [Infrastructure & Teardown](./infra/README.md) | [Lectures](./lectures/README.md) | [Architectures](./architectures/README.md) | [Cheatsheets](./cheatsheets/README.md) | [Slide Decks](./slides/README.md) | [References](./references/README.md)

## 1. Pre-Class Bootstrap, `agents-cli==1.15.0` Verification & GCP Provisioning Checklist

Run these checks at least 24 hours before class (or 30 minutes prior for self-paced cohorts) so every learner starts with verified ADC credentials, pinned `google-agents-cli==1.15.0`, and clean Terraform validation.

```bash
# 1. Sync isolated Python 3.12 virtual environment via uv (never use unmanaged global installers)
uv sync --directory workshops/google-adk-agentcli

# 2. Verify pinned agents-cli 1.15.0 binary and project metadata
workshops/google-adk-agentcli/.venv/bin/agents-cli --version
workshops/google-adk-agentcli/.venv/bin/agents-cli info --json

# 3. Authenticate Application Default Credentials and verify Vertex AI + BigQuery preflight
gcloud auth application-default login
uv run --directory workshops/google-adk-agentcli python -m adk_lab.preflight

# 4. Preview Terraform bootstrap offline ($0.00), then apply once per learner project
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run
terraform -chdir=workshops/google-adk-agentcli/infra validate
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --apply
```

### Vertex AI Global vs. Regional Environment Contract & Terraform L1 Override

Make sure learners distinguish **model location** (`global`) from **compute/infrastructure region** (`us-central1`) in `.env`:

- `GOOGLE_CLOUD_LOCATION=global` & `GEMINI_MODEL_LOCATION=global` for GA Gemini 3.x/4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`).
- `GOOGLE_CLOUD_REGION=us-central1` & `ADK_LAB_REGION=us-central1` for Agent Runtime, Cloud Run, GKE Autopilot, Artifact Registry, Cloud Build, BigQuery regional jobs, IAM, and `gemini-3.8-live`.
- `infra/main.tf` sets `user_project_override = true` and `billing_project = var.project_id` on both `provider "google"` and `provider "google-beta"` (L1) so Argolis and Enterprise ADC projects attribute quota cleanly; `infra/bootstrap.py` reads `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` rather than `GOOGLE_CLOUD_LOCATION=global`.

### Mandatory Google Cloud APIs & Keyless IAM Matrix (`infra/main.tf` + `modules/base`)

| Layer | Enabled APIs | Keyless Runtime SA (`adk-agentcli-rt`) IAM Roles | Default Toggle |
| :--- | :--- | :--- | :---: |
| **`modules/base`** | `serviceusage`, `cloudresourcemanager`, `iam`, `aiplatform`, `bigquery`, `bigquerystorage`, `storage`, `artifactregistry`, `logging`, `monitoring`, `cloudtrace` | `roles/aiplatform.user`, `roles/bigquery.jobUser`, `roles/bigquery.dataViewer`, `roles/logging.logWriter`, `roles/monitoring.metricWriter`, `roles/cloudtrace.agent`, `roles/artifactregistry.reader` | Enabled |
| **`agentcli` Root** | `cloudbuild`, `run`, `iap`, `agentregistry`, `iamcredentials`, `sts` | `roles/artifactregistry.writer`, `roles/cloudbuild.builds.builder`, `roles/run.developer` (zero static JSON keys!) | Enabled |
| **Opt-in WIF CI/CD** | *(uses `iamcredentials` + `sts`)* | `roles/iam.workloadIdentityUser` bound via `assertion.repository == '<owner/repo>'` | `enable_wif_cicd = false` |
| **Opt-in GKE Autopilot** | `compute.googleapis.com`, `container.googleapis.com` | Workload Identity mapping to `adk-agentcli-rt` inside `adk-agentcli-vpc` | `enable_gke_autopilot = false` |
| **Opt-in Budget Alert** | `billingbudgets.googleapis.com` | Project budget alert (`\$25` default; 50%/80%/100%) | `enable_budget_alert = false` |

### Explaining the Single `reference_app/` Temp-Copy Pedagogy

Highlight this architectural distinction at minute 5 so learners graduating from Stages 1–3 are never surprised:

- Unlike `google-adk-basics`, `google-adk-intermediate`, and `google-adk-advanced`, lessons `m01_spec_driven_scaffolding/` through `m05_publish_observe_operate/` intentionally contain **zero per-lesson `agent.py` or `__init__.py` files**.
- Agent code lives once in `workshops/google-adk-agentcli/reference_app/` alongside `agents-cli-manifest.yaml`.
- Each lesson's `demo.py` copies `reference_app/` into an isolated temporary directory before driving `agents-cli==1.15.0` commands (`--offline` validates commands, flags, manifests, and schemas at `\$0.00`; live runs deploy real cloud resources and record ledger entries).
- Learners inspect any stage interactively by running `agents-cli playground --host 127.0.0.1 --port 8080` inside `reference_app/`.

## 2. Complete Reference Hub & Visual Chart Matrix

| Hub | Files | Instructor Usage |
| :--- | :--- | :--- |
| **Lectures** ([Index](./lectures/README.md)) | `01_spec_driven_scaffolding_skills_and_inner_loop.md`, `02_quality_flywheel_eval_and_gepa_optimization.md`, `03_production_infrastructure_terraform_and_wif_cicd.md`, `04_deployment_targets_runtime_cloud_run_and_gke_gateway.md`, `05_publish_observability_online_eval_and_finops.md` | Pre-reading for deep internals, worked quantitative math, break-it forensics, and worked self-check Q&A |
| **Architectures** ([Index](./architectures/README.md)) | `00_agentcli_track_blueprint.md`, `01_`–`05_` module ADRs | Whiteboard/screen-share Mermaid flowcharts and sequence diagrams before each lab block |
| **Cheatsheets** ([Index](./cheatsheets/README.md)) | `01_agents_cli_command_matrix.md`, `02_eval_datasets_metrics_and_gepa.md`, `03_terraform_wif_cicd_and_deployment_targets.md`, `04_observability_agent_events_sql_and_traces.md`, `05_finops_billing_exports_budgets_and_teardown.md` | Keep open on learners' second monitor during hands-on `exercise.py` work |
| **Slide Decks** ([Index](./slides/README.md)) | `01_scaffolding_skills_and_quality_flywheel_deck.md`, `02_terraform_wif_cicd_and_multi_target_deploy_deck.md`, `03_publish_observability_finops_and_ops_console_deck.md` | 12-slide Marp decks ready for classroom projection or HTML/PDF handout export |
| **References** ([Index](./references/README.md)) | Module-grouped official documentation catalog covering the workshop manifest | Authoritative deep links paired with "when to read it" guidance |
| **Charts** (`assets/`) | `01_skills_progressive_disclosure_and_inner_loop_latency.png`, `02_quality_flywheel_gepa_pareto_and_eval_cost.png`, `03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png`, `04_deployment_targets_cost_latency_and_scaling_profile.png`, `05_observability_agent_events_p95_and_finops_attribution.png` | Reproducible dual-panel PNGs rendered headlessly via `assets/generate_charts.py` |

## 3. Dual Delivery Schedules (`9–11 Hours` Standard / `6.5 Hours` Express)

### Schedule A — 2-Day Standard Delivery (`9–11 Hours`, Full 16-Lesson Track)

| Block | Duration | Deck / Hub | Hands-On Lessons & Live Checkpoints |
| :--- | :---: | :--- | :--- |
| **Day 1 — Session 1** | `1.5 h` | Deck 01 (Slides 1–6), Arch 00–01 | Preflight (`adk_lab.preflight`), Terraform `bootstrap.py`, `l01_1`, `l01_2`, `l01_3` (`playground` `:8080`, `run --start-server`, `lint`) |
| **Day 1 — Session 2** | `2.0 h` | Deck 01 (Slides 7–12), CS 02 | `l02_1` (canonical `eval_cases` + 17 OOTB metrics), `l02_2` (`eval run --fail-under --qps`, `synthesize`, `analyze`, `compare`), `l02_3` (budget-capped GEPA CLI vs. Python `GEPARootAgentOptimizer`) |
| **Day 1 — Session 3** | `1.5 h` | Deck 02 (Slides 1–6), Arch 03 | `l03_1` (`scaffold enhance --dry-run` / `--from-adk-project`, 3-way `upgrade`, `terraform validate`), `l03_2` (keyless WIF `attribute_condition` & two-stage PR gating) |
| **Day 2 — Session 1** | `2.5 h` | Deck 02 (Slides 7–12), CS 03 | `l04_1` (live Agent Runtime deploy + `:streamQuery`), `l04_2` (live hardened Cloud Run deploy + `/health`, IAP, Pub/Sub OIDC), `l04_3` (GKE Autopilot TF validate + Preview GKE Agent Gateway CRD dry-run) |
| **Day 2 — Session 2** | `2.5 h` | Deck 03 (Slides 1–12), CS 04–05 | `l05_1` (`publish gemini --gemini-app-id` dry-run + Agent Registry), `l05_2` (OTel GenAI spans + `agent_events` `APPROX_QUANTILES` SQL), `l05_3` (Online Eval `5%` sampling), `l05_4` (Detailed/FOCUS/synthetic FinOps), `l05_5` Capstone + `grade.py` + **Ops Console `:8087` live demo** + **Teardown Sign-Off** |

### Schedule B — 1-Day Express Delivery (`6.5 Hours`, Platform & SRE Track)

| Block | Duration | Priority Lessons Executed Live / Interactive | Assigned as Self-Paced Follow-Up |
| :--- | :---: | :--- | :--- |
| **AM Block 1** | `1.5 h` | Preflight + `l01_2`, `l01_3` (Spec Gate, `reference_app/`, `run --start-server`, `lint`) | `l01_1` |
| **AM Block 2** | `1.5 h` | `l02_1`, `l02_3` (`eval run --fail-under`, 17 metrics, GEPA CLI vs. Python API) | `l02_2` (`eval submit`) |
| **PM Block 1** | `1.5 h` | `l03_2` (keyless WIF + two-stage PR), `l04_1` (Agent Runtime), `l04_2` (Cloud Run) | `l03_1`, `l04_3` (GKE Gateway dry-run) |
| **PM Block 2** | `2.0 h` | `l05_2` (`agent_events` SQL), `l05_4` (FinOps), `l05_5` Capstone + Ops Console `:8087` + Teardown | `l05_1`, `l05_3` |

### Module-by-Module Live Demo Flow & Instructor Talking Points

| Module | Live Demo Command / Checkpoint | Key Concept to Emphasize on Screen | Expected Classroom Outcome |
| :--- | :--- | :--- | :--- |
| **M01** (`l01_1`–`l01_3`) | `agents-cli info --json`, `scaffold create --prototype --region us-central1`, `run --start-server` | Show `84.3%` progressive disclosure savings (`agentskills.io`) and how `agents-cli-manifest.yaml` eliminates config drift; contrast `2.8s` cold boot vs. `0.45s` warm reuse | Learners run `agents-cli lint` (`\$0.00`) and open `playground` on `127.0.0.1:8080` |
| **M02** (`l02_1`–`l02_3`) | `agents-cli eval metric list`, `eval run --qps 10 --fail-under MULTI_TURN_TASK_SUCCESS=0.85` | Demonstrate exit code `1` on `--fail-under` breach; highlight why `GEPARootAgentPromptOptimizerConfig` requires explicit `optimizer_model="gemini-3.8-flash"` and why `SkillToolset` evolution needs Python `GEPARootAgentOptimizer` | Learners interpret `eval analyze` loss clusters and verify a budget-capped (`max_metric_calls=40`) `eval compare` diff |
| **M03** (`l03_1`–`l03_2`) | `agents-cli scaffold enhance . --dry-run`, `terraform -chdir=infra validate`, `infra/bootstrap.py --dry-run` | Show that `scaffold enhance` never touches `app/agent.py`, explain L1 `user_project_override = true` + `billing_project`, and trace keyless WIF OIDC (`assertion.repository`) cutting weekly CI eval spend by `80.0%` | Learners validate HCL offline and inspect `enable_wif_cicd` CEL conditions |
| **M04** (`l04_1`–`l04_3`) | `agents-cli deploy -d agent_runtime --no-wait`, `deploy --status`, `deploy -d cloud_run --iap`, `deploy -d gke --dry-run` | Contrast Agent Runtime active compute (`\$8.87/mo` at `100k` turns, idle unbilled) vs. Cloud Run (`--min-instances 0`, `/health`, zero `.env` in image, Pub/Sub OIDC) vs. Preview GKE Agent Gateway CRDs (max `1` ingress `CONTENT_AUTHZ`, up to `4` unordered egress policies) | Learners query live Agent Runtime and Cloud Run endpoints and dry-run GKE CRDs |
| **M05** (`l05_1`–`l05_5`) | `publish gemini --gemini-app-id` (dry-run), BigQuery `agent_events` `APPROX_QUANTILES` SQL, `grade.py --offline`, Ops Console `:8087` | Show ADK `2.15.0` OTel GenAI spans (`invocation` -> `invoke_agent` -> `generate_content` / `execute_tool`), `enable_otel_correlation=True`, `5%` Online Eval (`\$30/mo` vs. `\$600/mo`), Detailed & Preview FOCUS exports, and 10-category teardown | Learners achieve `100/100` on `l05_5/grade.py` and verify `0` active teardown entries |

### Pre-Class Learner Readiness Verification (Send 48 Hours Before Class)

Ask each participant to confirm these five items before Session 1 starts so classroom time stays focused on engineering rather than workstation setup:

1. **Tooling Installed:** Python `3.12`, `uv`, Node.js `18+` (`npx`), `gcloud` CLI, and Terraform `>= 1.5` available on `$PATH`.
2. **Vertex AI & BigQuery Project Ready:** An Argolis or sandbox GCP project with billing attached (supplied solely via local git-ignored `.env`, never committed).
3. **ADC Authenticated:** `gcloud auth application-default login` completed and `uv run --directory workshops/google-adk-agentcli python -m adk_lab.preflight` passing cleanly.
4. **Offline Fallback Verified:** `workshops/google-adk-agentcli/.venv/bin/pytest workshops/google-adk-agentcli/tests -q` passing in `< 30` seconds with zero network dependency.
5. **Cloudtop Port Forwarding Confirmed:** VS Code Remote SSH port forwarding enabled so `127.0.0.1:8080` (`playground`) and `127.0.0.1:8087` (Ops Console) open seamlessly in the learner's local browser.

## 4. Ops Console (`console/` `:8087`) Live Demo Script

Run this 8-minute live walkthrough at the climax of Module 05 to tie every Stage 4 capability together in one browser tab (VS Code Remote SSH automatically forwards `127.0.0.1:8087` from Cloudtop):

```bash
# 1. Verify the Ops Console test suite passes cleanly first (zero native browser dialogs)
workshops/google-adk-agentcli/.venv/bin/pytest workshops/google-adk-agentcli/tests/test_console.py -q

# 2. Launch Ops Console strictly on loopback 127.0.0.1:8087 (never 0.0.0.0)
uv run --directory workshops/google-adk-agentcli uvicorn console.app:app --host 127.0.0.1 --port 8087
```

1. **Deployment Status View:** Open `http://127.0.0.1:8087` and show active target status across Agent Runtime (`l04_1`), Cloud Run (`l04_2`), and dry-run GKE (`l04_3`) populated from `deployment_metadata.json` / fixtures.
2. **Latest Evaluation Scores View:** Walk through the most recent `eval run` results (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `SAFETY`) and show how a simulated `--fail-under` breach renders an accessible inline `role="alert"` banner with zero native popup dialogs.
3. **Cloud Trace & `agent_events` Drilldown:** Click a trace link built from correlated `agent_events.trace_id` (`enable_otel_correlation=True`) and point out the ADK `2.15.0` span hierarchy (`invocation` -> `invoke_agent` -> `generate_content` / `execute_tool`).
4. **FinOps Cost-per-Agent View:** Show spend attributed by `workshop` / `agent` labels across live Detailed/FOCUS BigQuery exports — or toggle seamlessly to `data/synthetic_billing_export_{detailed.json,focus.csv}` when presenting from an account without Billing Admin IAM.

## 5. Live-Delivery Troubleshooting Matrix (10 Concrete Failure Modes)

| # | Symptom Observed in Class | Root Cause | Fast Facilitator Fix |
| :-: | :--- | :--- | :--- |
| 1 | `agents-cli deploy` rejects command syntax with unexpected argument | Learner typed a positional deploy target instead of `-d` / `--deployment-target` | Use `agents-cli deploy` (reads `agents-cli-manifest.yaml`) or pass `-d agent_runtime`, `-d cloud_run`, or `-d gke` |
| 2 | `publish` command flag rejected or docs mismatch | Learner used deprecated/invented flags (`--app-id` or wrong registration flag) | Use `agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --registration-type [adk\|a2a] --agent-card-url ...` (noting `publish gemini-enterprise` / `--gemini-enterprise-app-id` are hidden aliases) |
| 3 | Eval dataset or grading fails schema check | Dataset used `"cases"` root key or fabricated metric names instead of the 17 OOTB names | Use `"eval_cases"` + `"metrics_to_run"` from `agents-cli eval metric list` (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, etc.) |
| 4 | `agents-cli eval optimize` doesn't improve `SkillToolset` failures or errors on legacy model | CLI wraps prompt-only `GEPARootAgentPromptOptimizer`, and config defaults to a legacy model unless overridden | Set `"optimizer_model": "gemini-3.8-flash"` + `"max_metric_calls": 40`; switch to Python `GEPARootAgentOptimizer` to evolve `skill_instructions:<name>` |
| 5 | Cloud Run container fails startup probe or static guard rejects Dockerfile | App probed a reserved Cloud Run health route or copied `.env` into image | Serve `GET /health`, exclude `.env` in `.dockerignore`, and mount secrets exclusively via `--secrets` |
| 6 | `agent_events` rows arrive in BigQuery with `NULL` `trace_id` | `BigQueryLoggerConfig.enable_otel_correlation` defaults to `False` in ADK `2.15.0` | Instantiate `BigQueryLoggerConfig(table_id="agent_events", create_views=True, enable_otel_correlation=True, gcs_bucket_name=...)` |
| 7 | Learner runs `adk telemetry disable` expecting prompt redaction in Cloud Trace | `adk telemetry` controls CLI usage analytics only; `TelemetryConfig` is capture opt-in, not PII redaction | Set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` in `.env` |
| 8 | Terraform fails with `403 Quota project` or `invalid region: global` | Missing L1 `user_project_override = true` + `billing_project` or reading `GOOGLE_CLOUD_LOCATION=global` | Confirm L1 provider attributes in `infra/main.tf` and set `GOOGLE_CLOUD_REGION=us-central1` alongside `GOOGLE_CLOUD_LOCATION=global` |
| 9 | Learner lacks Cloud Billing Admin role during `l05_4` FinOps lab | Corporate or workshop sandbox restricts Cloud Billing export tables | Run `l05_4/demo.py` against `data/synthetic_billing_export_{detailed.json,focus.csv}` — zero IAM blockers |
| 10 | `demo.py` exits with code `2` or `OfflineModeRequiredError` | Live-by-default fail-closed guard detected missing ADC or placeholder `GOOGLE_CLOUD_PROJECT` | Run `gcloud auth application-default login` + update `.env`, or pass `--offline` for deterministic `\$0.00` verification |

## 6. R5 Safe Live Smoke Guardrails, Capstone Grading & Teardown Sign-Off

### Automated Capstone Grading & Verification Commands

Facilitators verify learner submissions and cohort environments with three deterministic commands before live sign-off:

```bash
# 1. Verify full 6-gate ADK Gold Standard suite (hubs, CLI lint, eval schemas, NestedAgentLoader)
python3 tools/verify_workshop.py google-adk-agentcli --strict-docs

# 2. Execute all 16 offline demos, solutions, exercise stubs, and capstone grade.py
python3 tools/run_workshop_scripts.py --workshop google-adk-agentcli

# 3. Grade Stage 4 Capstone explicitly (100/100 on solution.py; rejects minimal cheater stubs < 100)
uv run --directory workshops/google-adk-agentcli python \
  m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py \
  --offline --target solution.py
```

### Per-Module Live Cost Budget & Smoke Timing Worksheet

Use this breakdown when estimating sandbox spend for cohorts (`adk_lab/pricing.json`, retrieved `2026-11-24`):

| Module | Live Smoke Included? | Expected Wall Time | Estimated Live Cost / Learner | Primary Cost Driver & Guardrail |
| :--- | :---: | :---: | :---: | :--- |
| **M01** (`l01_1`–`l01_3`) | Preflight | `2–4 min` | `<\$0.15` | `gemini-3.8-flash` inner-loop turns; `maximum_bytes_billed >= 10 MB` |
| **M02** (`l02_1`–`l02_3`) | Optional (`l02_3` off smoke) | `4–8 min` | `\$0.29` eval / `\$0.85` GEPA | `eval run --qps 10`; `max_metric_calls=40` cap on GEPA |
| **M03** (`l03_1`–`l03_2`) | TF validate + dry-run | `< 1 min` | `\$0.00` | `terraform validate` + `bootstrap.py --dry-run` (zero cloud mutations) |
| **M04** (`l04_1`–`l04_2`) | **Yes (`l04_3` OFF per R5)** | `6–10 min` | `<\$0.65` | Serialized Agent Runtime + Cloud Run deploy; immediate Stage 6 teardown |
| **M05** (`l05_1`–`l05_5`) | **`l05_2`, `l05_5` (`l05_1` OFF per R5)** | `4–6 min` | `<\$0.45` | `agent_events` ingestion (`~\$0.01`) + live smoke turns + synthetic billing |
| **Full Track Total** | **R5 Safe Smoke** | **`18–28 min`** | **`<\$2.50` (`\$0.00` offline)** | `RunConfig(max_llm_calls=12)` + 10-category `infra/teardown.py` |

### Mandatory R5 Safe Defaults for Live Smoke Runs

- **Included in `--live-gcp` smoke (`tests/live_smoke.txt`):** `l04_1` (Agent Runtime deploy + `:streamQuery`), `l04_2` (Cloud Run deploy + `/health`), `l05_2` (verify new correlated rows in `agent_events`), and Capstone `l05_5`. Serialize deploy-heavy runs to stay well below the `90 QPM` standard Agent Runtime quota.
- **Explicitly EXCLUDED from `--live-gcp` smoke:**
  - `l04_3` (GKE Autopilot): validated via `terraform validate` and Preview CRD dry-run only (`enable_gke_autopilot = false`).
  - `l05_1` (Gemini Enterprise publish): validated offline / `--dry-run` only so shared enterprise apps are never mutated.
  - `l02_3` (GEPA optimization): budget-capped (`max_metric_calls=40`) offline/interactive lab rather than CI smoke.
- **Per-Learner Cost Bounds:** `\$0.00` offline CI; `<\$2.50` complete live run guarded by `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed >= 10 MB`, `adk_lab/pricing.json` 90-day staleness alerts, and automatic Stage 6 teardown.

### End-of-Workshop Zero-Orphan Teardown Sign-Off & Slide Export

Never skip final teardown — idle Agent Runtime compute bills `\$0.00`, **but persisted Sessions and Memory Bank storage bill `\$0.30/GiB-month` until purged!**

```bash
# 1. Preview all ledger-tracked resources across all 10 teardown categories
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run

# 2. Tear down Agent Runtime engines (+ Sessions/Memory Bank purge), Cloud Run, Pub/Sub, caches, and ephemeral tables
uv run --directory workshops/google-adk-agentcli python infra/teardown.py

# 3. Confirm 0 active entries remain in .adk_lab_state.json
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run

# 4. Optional: destroy base Terraform stack after class completes
terraform -chdir=workshops/google-adk-agentcli/infra destroy

# 5. Export Marp slide decks to PDF handouts in /tmp (never commit exported binaries)
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/01_scaffolding_skills_and_quality_flywheel_deck.md --pdf -o /tmp/agentcli_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md --pdf -o /tmp/agentcli_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/03_publish_observability_finops_and_ops_console_deck.md --pdf -o /tmp/agentcli_deck03.pdf
```

## 7. Frequently Asked Enterprise Architect Questions

1. **When should a team use `agents-cli==1.15.0` vs. the core `adk` CLI directly?**
   Use `agents-cli` as the opinionated outer lifecycle wrapper (`scaffold create`/`enhance`/`upgrade`, `eval run --fail-under`, `infra cicd`, manifest-driven `deploy`, `publish gemini`), and drop down to `adk` (`adk web`, `adk deploy`, `adk optimize`, `adk telemetry`) or ADK `2.15.0` Python APIs (`GEPARootAgentOptimizer`, `TelemetryConfig`, `BigQueryAgentAnalyticsPlugin`) when fine-grained runtime customization or `SkillToolset` evolution is needed.
2. **How do we adopt `agents-cli==1.15.0` on an existing ADK repo without rewriting it?**
   Run `agents-cli scaffold enhance . --from-adk-project --dry-run` to generate a minimal `agents-cli-manifest.yaml` referencing your existing package without overwriting Python modules.
3. **What if our organization enforces VPC Service Controls or private DNS peering?**
   Pass `--network-attachment`, `--dns-peering-domain` (such as `'my-internal.corp.example.com.'`), `--dns-peering-project`, and `--dns-peering-network` on `agents-cli deploy`, or deploy behind Cloud Run `--ingress internal-and-cloud-load-balancing` / GKE Autopilot Private Google Access (`adk-agentcli-vpc`).
4. **How should learners run `l05_4` if their corporate GCP account blocks Cloud Billing Admin?**
   Point out `workshops/google-adk-agentcli/data/synthetic_billing_export_detailed.json` and `synthetic_billing_export_focus.csv`: both `l05_4` and the Ops Console (`127.0.0.1:8087`) analyze these exact Detailed and Preview FOCUS schemas locally with zero Billing Admin IAM required.
5. **Can we keep `reference_app/` deployed after class for stakeholder demos?**
   Yes — pass `--keep` to `l04_1/demo.py` or `l04_2/demo.py` to skip Stage 6 teardown, then run `uv run --directory workshops/google-adk-agentcli python infra/teardown.py` once the stakeholder demo concludes so `\$0.30/GiB-month` session storage and warm instances are purged cleanly.
6. **Which loopback ports must be free on Cloudtop during live facilitation?**
   Reserve `127.0.0.1:8080` for `agents-cli playground` (`l01_3`), `127.0.0.1:8000` if demonstrating core `adk web`, and `127.0.0.1:8087` for the Stage 4 Ops Console (`console/`); VS Code Remote SSH auto-forwards all three unprivileged ports to your local browser automatically.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
