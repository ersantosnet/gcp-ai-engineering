# Instructor Guide — Google ADK Basics (`google-adk-basics`)

> [Workshop README](./README.md) | [Setup Preflight](./m00_setup/verify_environment.py) | [Infrastructure Runbook](./infra/README.md) | [Lectures](./lectures/README.md) | [Architectures](./architectures/README.md) | [Cheatsheets](./cheatsheets/README.md) | [Slide Decks](./slides/README.md) | [References](./references/README.md)

This guide equips instructors, lab facilitators, and developer advocates to deliver **Google ADK Basics: ADK Foundations on Google Cloud** (Stage 1 of the **TheLook analyst** track over `bigquery-public-data.thelook_ecommerce`). The workshop is pure Python (zero Jupyter notebooks), runs **live on Google Cloud Vertex AI by default** with Terraform-managed infrastructure and a deterministic teardown ledger, and provides a `--offline` deterministic CI mode via `adk_lab` for air-gapped rehearsal or troubleshooting.

- **Target Audience:** Software engineers, data engineers, and cloud developers (Beginner, L100 to L200).
- **Runtime Baseline:** Python `3.12+`, `uv`, `google-adk==2.15.0`, editable `adk-lab`, Terraform `1.6+`.
- **Delivery Formats:** 1-Day Express Intensive (`7.5–8 hours`) or 2-Day Standard Delivery (`10–12 hours`).
- **Typical Live Cost:** <\$0.50 per learner across all live smoke and capstone lessons when teardown runs at day end (\$0.00 in `--offline` mode).

## 1. Pre-Class Bootstrap and Provisioning Checklist

Complete the 24-hour infrastructure check on your instructor project before learners arrive, and run the 30-minute rehearsal check right before doors open.

### 24 Hours Before Delivery

1. **Sync Python dependencies:**
   ```bash
   uv sync --directory workshops/google-adk-basics
   ```
2. **Create your local `.env` file (never commit `.env`):**
   ```bash
   cp workshops/google-adk-basics/.env.example workshops/google-adk-basics/.env
   ```
   Set `GOOGLE_CLOUD_PROJECT=<your-project-id>`, `GOOGLE_CLOUD_LOCATION=global` (for Gemini 3.x/4 inference in `adk web` and `demo.py`), `GOOGLE_CLOUD_REGION=us-central1` (for regional Firestore, Cloud Run, and Agent Runtime deploys), `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and `ADK_ARTIFACTS_BUCKET=<your-project-id>-adk-basics`.
3. **Authenticate via keyless Application Default Credentials (zero service account JSON keys):**
   ```bash
   gcloud auth application-default login
   gcloud auth application-default set-quota-project <your-project-id>
   ```
4. **Run the pre-flight environment checker:**
   ```bash
   uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py
   ```
5. **Provision the Terraform foundation:**
   ```bash
   python3 workshops/google-adk-basics/infra/bootstrap.py --dry-run
   cp workshops/google-adk-basics/infra/terraform.tfvars.example workshops/google-adk-basics/infra/terraform.tfvars
   # Edit terraform.tfvars with project_id, region, and active_principal_member
   terraform -chdir=workshops/google-adk-basics/infra init
   terraform -chdir=workshops/google-adk-basics/infra validate
   uv run --directory workshops/google-adk-basics python infra/bootstrap.py --apply
   ```
   Verify optional Terraform toggles in `infra/variables.tf`: `enable_firestore = true` is enabled by default (uses Firestore Native's daily free tier), while `enable_vertex_ai_search`, `enable_cloud_sql`, and `enable_budget_alert` default to `false` to prevent unintended hourly charges.

### 30 Minutes Before Delivery

1. Verify offline gates and unit tests pass locally:
   ```bash
   python3 tools/verify_workshop.py google-adk-basics --strict-docs
   workshops/google-adk-basics/.venv/bin/pytest workshops/google-adk-basics/tests -q
   ```
2. Verify `adk web` launches cleanly on loopback and renders all 23 lessons in the dropdown:
   ```bash
   uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
   ```
3. Run one live smoke check (`l01_1`) to confirm Vertex AI quota and `gemini-3.8-flash` reachability:
   ```bash
   uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py
   ```
4. Open the three Marp slide decks (`slides/`) or render PDF/HTML handouts (Section 8).

## 2. Mandatory Google Cloud APIs and IAM Roles Verification Table

All APIs and roles below match `workshops/google-adk-shared/infra/modules/base/main.tf` and `workshops/google-adk-basics/infra/main.tf`.

| Category | API / Resource / Principal | Provisioning State | Required Roles & Purpose |
| :--- | :--- | :---: | :--- |
| **Base APIs** | `serviceusage.googleapis.com`, `cloudresourcemanager.googleapis.com`, `iam.googleapis.com`, `aiplatform.googleapis.com`, `bigquery.googleapis.com`, `bigquerystorage.googleapis.com`, `storage.googleapis.com`, `artifactregistry.googleapis.com`, `logging.googleapis.com`, `monitoring.googleapis.com`, `cloudtrace.googleapis.com` | Default (`base`) | Core Vertex AI Gemini, BigQuery TheLook queries, Cloud Storage artifacts, Artifact Registry, and Cloud Observability. |
| **Basics Extra APIs** | `firestore.googleapis.com`, `run.googleapis.com`, `cloudbuild.googleapis.com` | Default (`basics`) | Named Firestore Native sessions (`adk-basics-sessions`), remote Streamable HTTP MCP on Cloud Run, and Agent Runtime builds. |
| **Opt-In APIs** | `discoveryengine.googleapis.com` (`enable_vertex_ai_search`), `sqladmin.googleapis.com` (`enable_cloud_sql`), `billingbudgets.googleapis.com` (`enable_budget_alert`) | Disabled by default | Enable only when demonstrating live Vertex AI Search (`l03_4`), Cloud SQL Postgres 16 (`l04_3`), or Billing Budget Alerts. |
| **Keyless Runtime SA** | `adk-basics-rt@<project>.iam.gserviceaccount.com` (zero JSON keys) | Default (`base`) | `roles/aiplatform.user`, `roles/bigquery.jobUser`, `roles/bigquery.dataViewer`, `roles/bigquery.dataEditor` (scoped to `adk_workshop` and `agent_analytics`), `roles/storage.objectUser` (scoped to `<project>-adk-basics`), `roles/logging.logWriter`, `roles/monitoring.metricWriter`, `roles/cloudtrace.agent`, `roles/artifactregistry.reader`, `roles/datastore.user`, `roles/discoveryengine.viewer`, `roles/mcp.toolUser`. |
| **Participant Principal** | `active_principal_member` (e.g., `user:learner@example.com`) | Optional var | `roles/mcp.toolUser` (mandatory for Managed BigQuery MCP in `l05_3`) plus standard project roles (`roles/aiplatform.user`, `roles/bigquery.jobUser`, `roles/datastore.user`, `roles/storage.objectUser`). |
| **Org-Policy Storage** | Bucket `<project>-adk-basics` & BQ datasets `adk_workshop`, `agent_analytics` | Default (`base`) | Uniform Bucket-Level Access (`UBLA`), Public Access Prevention (`enforced`), 7-day object lifecycle TTL, and 7-day default BigQuery table expiration. |

## 3. Complete Reference Hub Matrix

Use this matrix to jump quickly between classroom slides, deep-dive lectures, architecture diagrams, and quick-reference cheatsheets during Q&A.

| Module Scope | Lecture (Theory & Worked Math) | Architecture ADR (Mermaid) | Cheatsheet (Lookup) | Marp Slide Deck |
| :--- | :--- | :--- | :--- | :--- |
| **Track Overview** | [Lectures Index](./lectures/README.md) | [00 Workshop Blueprint](./architectures/00_adk_basics_workshop_blueprint.md) | [Cheatsheets Index](./cheatsheets/README.md) | [Slides Index](./slides/README.md) |
| **`m01` Foundations** | [Lecture 01](./lectures/01_agent_foundations_on_vertex_ai.md) | [Arch 01](./architectures/01_agent_foundations_and_event_loop_topology.md) | [Cheatsheet 01](./cheatsheets/01_llm_agent_and_generate_content_config.md) | [Deck 01](./slides/01_foundations_and_structured_contracts_deck.md) |
| **`m02` Contracts** | [Lecture 02](./lectures/02_structured_contracts_and_validation.md) | [Arch 02](./architectures/02_structured_contracts_and_schema_validation_topology.md) | [Cheatsheet 02](./cheatsheets/02_runner_session_and_event_api.md) | [Deck 01](./slides/01_foundations_and_structured_contracts_deck.md) |
| **`m03` Cloud Tools** | [Lecture 03](./lectures/03_tools_and_grounding_on_google_cloud.md) | [Arch 03](./architectures/03_bigquery_grounding_and_code_execution_topology.md) | [Cheatsheet 03](./cheatsheets/03_tool_type_decision_matrix.md) | [Deck 02](./slides/02_tools_state_sessions_and_artifacts_deck.md) |
| **`m04` State & Artifacts** | [Lecture 04](./lectures/04_state_sessions_and_artifacts.md) | [Arch 04](./architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md) | [Cheatsheet 04](./cheatsheets/04_state_prefixes_and_service_uris.md) | [Deck 02](./slides/02_tools_state_sessions_and_artifacts_deck.md) |
| **`m05` MCP & Managed MCP** | [Lecture 05](./lectures/05_model_context_protocol_and_managed_mcp.md) | [Arch 05](./architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md) | [Cheatsheet 05](./cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md) | [Deck 03](./slides/03_mcp_config_testing_and_first_deploy_deck.md) |
| **`m06` Config, Test & Deploy** | [Lecture 06](./lectures/06_declarative_config_testing_and_first_deploy.md) | [Arch 06](./architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md) | [Cheatsheet 06](./cheatsheets/06_adk_cli_quick_reference.md) | [Deck 03](./slides/03_mcp_config_testing_and_first_deploy_deck.md) |

All verified external deep links are centralized in [`references/README.md`](./references/README.md).

## 4. Pacing Schedules: 1-Day Express vs. 2-Day Standard Delivery

### 4.1 1-Day Express Intensive (`7.5–8 Hours`)

Best for experienced Python/GCP cohorts who want the complete Stage 1 arc in one day. Mark `l01_3`, `l03_4`, and `l05_4` as guided self-study stretch labs.

| Block | Duration | Modules / Lessons | Slides & Instructor Focus |
| :--- | :---: | :--- | :--- |
| **09:00–09:45** | 45 min | `m00_setup` | ADC preflight, dual enterprise env vars, Terraform `bootstrap.py --apply`. |
| **09:45–11:00** | 75 min | `m01` (`l01_1`, `l01_2`, `l01_4`) | Deck 01 (S1–S8); `LlmAgent`, `event.is_final_response()`, `App`, `adk web`. |
| **11:00–11:45** | 45 min | `m02` (`l02_1`, `l02_2`) | Deck 01 (S9–S12); `output_schema` + `set_model_response`, root `input_schema` `ValidationError`. |
| **11:45–13:15** | 90 min | `m03` (`l03_1`, `l03_2`, `l03_3`, `l03_5`) | Deck 02 (S1–S6); BigQuery `WriteMode.BLOCKED`, `50 MiB` cap Break-It, `AgentTool`, `BuiltInCodeExecutor`. |
| **13:15–14:00** | 45 min | Lunch Break | Keep Cloudtop / `adk web` sessions idle (zero Vertex AI idle cost). |
| **14:00–15:15** | 75 min | `m04` (`l04_1`–`l04_4`) | Deck 02 (S7–S12); state scopes, `{key?}`, GCS `InstructionProvider`, `FirestoreSessionService`, `GcsArtifactService`. |
| **15:15–16:30** | 75 min | `m05` (`l05_1`–`l05_3`) | Deck 03 (S1–S6); FastMCP Stdio, Cloud Run Streamable HTTP, Managed BigQuery MCP (`roles/mcp.toolUser`). |
| **16:30–17:45** | 75 min | `m06` (`l06_1`–`l06_4`) + Teardown | Deck 03 (S7–S12); YAML `ToolConfig`, offline testing pyramid, Stage 1 Capstone `grade.py`, mandatory `teardown.py`. |

### 4.2 2-Day Standard Delivery (`10–12 Hours`, `5–6 Hours / Day`)

Recommended for public workshops and enterprise enablement so participants complete every exercise (`exercise.py`) and Stage 5 Break-It diagnostic.

#### Day 1 — Foundations, Contracts, and Google Cloud Tooling (`5.5–6 Hours`)

| Block | Duration | Modules / Lessons | Activities & Checkpoints |
| :--- | :---: | :--- | :--- |
| **D1-1** | 45 min | `m00_setup` | Verify ADC, dual enterprise env, Terraform `infra/bootstrap.py`, `adk_lab` 6-stage harness tour. |
| **D1-2** | 95 min | `m01_agent_foundations` (`l01_1`–`l01_4`) | Deck 01 (S1–S8); run all 4 demos live, complete `l01_1` exercise, inspect event trace in `adk web`. |
| **D1-3** | 70 min | `m02_structured_contracts` (`l02_1`–`l02_2`) | Deck 01 (S9–S12); trigger `BaseNode._validate_input_data()` `ValidationError` Break-It; complete `l02_2` exercise. |
| **D1-4** | 120 min | `m03_tools_on_google_cloud` (`l03_1`–`l03_5`) | Deck 02 (S1–S6); live `thelook_ecommerce` queries, `250 MiB` cap Break-It, `AgentTool`, Search, `BuiltInCodeExecutor`. |
| **D1-5** | 15 min | Day 1 Wrap & Hygiene | Run `infra/teardown.py --dry-run` to confirm zero unexpected ephemeral cloud resources. |

#### Day 2 — State, Persistence, MCP, Testing, and Stage 1 Capstone (`5.5–6 Hours`)

| Block | Duration | Modules / Lessons | Activities & Checkpoints |
| :--- | :---: | :--- | :--- |
| **D2-1** | 105 min | `m04_state_sessions_artifacts` (`l04_1`–`l04_4`) | Deck 02 (S7–S12); `{key?}` Break-It, GCS policy load, Firestore persistence inspection, `GcsArtifactService` versioning. |
| **D2-2** | 105 min | `m05_model_context_protocol` (`l05_1`–`l05_4`) | Deck 03 (S1–S6); Stdio FastMCP, Cloud Run Streamable HTTP `:8081`, Managed BigQuery MCP IAM CEL, `ToolboxToolset`. |
| **D2-3** | 115 min | `m06_config_testing_and_first_deploy` (`l06_1`–`l06_4`) | Deck 03 (S7–S12); YAML `ToolConfig`, `pytest` + `ScriptedLlm`, `adk deploy agent_engine`, Capstone `grade.py` (`100/100`). |
| **D2-4** | 25 min | Final Teardown & Track Bridge | Execute `infra/teardown.py`, verify `0` ledger entries, preview Stage 2 (`google-adk-intermediate`). |

## 5. Module-by-Module Live Demo Flow and Lab Checkpoints

Every lesson `demo.py` executes the standard 6-stage `adk_lab.demo` pipeline: **Stage 1 Preflight -> Stage 2 Build -> Stage 3 Run -> Stage 4 Inspect -> Stage 5 Break-It -> Stage 6 Cleanup**.

| Module | Live Instructor Command | On-Screen Highlight | Participant Pass Checkpoint |
| :--- | :--- | :--- | :--- |
| **`m00`** | `uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py` | Masked project output, enabled APIs, `gemini-3.8-flash` check. | Exit code `0` with zero placeholder errors. |
| **`m01`** | `uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/demo.py` | Stage 4 event table (`event.is_final_response()`), `RunConfig(max_llm_calls=12)`, then `adk web --host 127.0.0.1 --port 8000 .`. | Multi-turn memory retained across turn 2; `l01_1/solution.py --offline` passes. |
| **`m02`** | `uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/demo.py` | Stage 5 Break-It: plain-text input raises Pydantic `ValidationError` inside `BaseNode._validate_input_data()` before calling Vertex AI (`0` tokens billed). | Structured JSON response saved to `state[output_key]` in `l02_1`; `l02_2` Break-It caught cleanly. |
| **`m03`** | `uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/demo.py` | Real `thelook_ecommerce` top-categories query with `WriteMode.BLOCKED`, followed by Stage 5 Break-It rejecting `maximum_bytes_billed=5_000_000` (`< 10 MiB` floor). | `l03_1` & `l03_2` return grounded TheLook revenue metrics; `l03_5` executes Python deterministically. |
| **`m04`** | `uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/demo.py` | Session persisted in Firestore `adk-basics-sessions` and re-fetched via `await session_service.get_session(...)`; Stage 4 artifact version list in `l04_4`. | Updated `user:` state survives session reload; GCS artifact created and cleaned up in Stage 6. |
| **`m05`** | `uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/demo.py` | Authenticated call to `https://bigquery.googleapis.com/mcp` with `Authorization: Bearer` + `x-goog-user-project` and cached `tools/list`. | `l05_1` Stdio server and `l05_3` Managed BigQuery MCP return read-only table metadata and aggregates. |
| **`m06`** | `uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/demo.py` | Remote Agent Runtime deployment (`--python_version 3.12 --otel_to_cloud`), `adk_lab.ledger` entry recorded, then `grade.py --offline` 5x20 rubric (`100/100`). | Live `demo.py` deploys and cleans up; `grade.py --offline` scores `100/100` on `solution.py` (`< 100` on `exercise.py`); `teardown.py` clears the ledger cleanly. |

## 6. Troubleshooting Matrix

| Symptom / Error Message | Root Cause | Immediate Instructor Fix |
| :--- | :--- | :--- |
| `adk_lab.preflight` exits with code `2` (`Missing ADC or placeholder project`) | Live mode is default and refuses to fake cloud calls without valid ADC and `.env`. | Run `gcloud auth application-default login`, set `GOOGLE_CLOUD_PROJECT` in `.env`, or pass `--offline` for CI/air-gapped demos. |
| `DeprecationWarning: GOOGLE_GENAI_USE_VERTEXAI is deprecated` | `google-genai 2.34+` deprecates relying solely on `GOOGLE_GENAI_USE_VERTEXAI`, while `google-adk 2.15.0` still checks it internally. | Set **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` in `.env` (`AdkLabConfig.apply_warning_free_env()`). |
| `pydantic_core.ValidationError` on plain-text prompt in `l02_2` | Expected ADK `2.15.0` behavior: `BaseNode._validate_input_data()` validates root `input_schema` before invoking Gemini. | Pass a JSON object matching the Pydantic schema (this is the intentional Stage 5 Break-It lesson). |
| `ValueError: max_bytes_billed must be set >=10485760` | `BigQueryToolConfig` enforces BigQuery's `10 MiB` (`10 * 1024 * 1024` bytes) minimum billing floor, not decimal `10_000_000`. | Set `maximum_bytes_billed=50 * 1024 * 1024` (`52_428_800` bytes). |
| `HTTP 403` calling `https://bigquery.googleapis.com/mcp` in `l05_3` | Caller lacks `roles/mcp.toolUser`, omitted `x-goog-user-project`, or attempted API-key auth. | Grant `roles/mcp.toolUser` (via Terraform `active_principal_member`), pass OAuth Bearer token + `x-goog-user-project`, and never use API keys. |
| `ValueError: Exactly one of 'db_url' or 'db_engine' must be provided.` | Legacy tutorials passed `db_uri=`; ADK `2.15.0` accepts `**kwargs`, so `db_uri=` is ignored and `db_url=` is missing. | Replace with `DatabaseSessionService(db_url="sqlite+aiosqlite:///...")` or PostgreSQL async URL. |
| Session `state` appears empty immediately after `runner.run_async()` | Inspecting the local `Session` object returned by `create_session()` shows a stale snapshot. | Always re-fetch via `updated = await session_service.get_session(...)` after the event loop finishes. |
| `ValidationError` loading `root_agent.yaml` (`Extra inputs are not permitted [module]`) | `ToolConfig` uses `extra='forbid'` and does not accept a `module:` key. | Use dotted symbol paths in `name:` (`name: my_pkg.tools.fetch_kpi`) with optional `args:`. |
| Port binding error running local Streamable HTTP MCP alongside `adk web` | Both servers default to port `8000` if unconfigured. | Bind `adk web` to `127.0.0.1:8000` and the local remote-MCP server (`l05_2`, `MCP_HTTP_URL`) to `127.0.0.1:8081`. |
| `ValueError: Invalid agent name` in `adk web` or `AgentLoader` | Folder name starts with a digit or contains hyphens. | Keep all lesson paths valid Python identifiers (`mNN_slug/lNN_M_slug`) and never place `agent.py` in hub directories. |
| `adk deploy agent_engine` builds a Python `3.11` container or emits deprecated flag warnings | Default container Python is `3.11`, and `--trace_to_cloud` / `--staging_bucket` are deprecated in `2.15.0`. | Explicitly pass `--python_version 3.12 --otel_to_cloud` and omit deprecated flags. |

## 7. Deterministic Post-Class Teardown and Zero-Orphan Sign-Off Protocol

> [!WARNING]
> **Agent Runtime Session Storage Billing:** While Vertex AI Agent Runtime does not bill idle compute between turns, unpurged Sessions and Memory Bank storage incur \$0.30 / GiB-month continuously until deleted. Always execute `infra/teardown.py` at the end of every live workshop day.

Run the following sign-off sequence before closing the workshop project:

1. **Preview all tracked ephemeral resources without calling GCP:**
   ```bash
   python3 workshops/google-adk-basics/infra/teardown.py --dry-run
   ```
2. **Execute deterministic ledger teardown (purges Agent Runtime sessions, deletes reasoning engines, Cloud Run MCP services, Firestore session docs, and temporary GCS prefixes):**
   ```bash
   uv run --directory workshops/google-adk-basics python infra/teardown.py
   ```
3. **Confirm zero active ledger entries remain:**
   ```bash
   python3 workshops/google-adk-basics/infra/teardown.py --dry-run
   ```
   Confirm the output reports `0` active resources in `.adk_lab_state.json`.
4. **Spot-check Cloud Run and Agent Runtime consoles/CLIs:**
   ```bash
   gcloud run services list --region us-central1 --filter="metadata.labels.workshop=google-adk"
   ```
5. **Optional full Terraform destroy (removes `adk-basics-sessions` Firestore DB, `<project>-adk-basics` bucket, and `adk_workshop` / `agent_analytics` datasets when class concludes):**
   ```bash
   terraform -chdir=workshops/google-adk-basics/infra destroy
   ```
6. **Confirm workshop repository health before committing or archiving:**
   ```bash
   python3 tools/verify_workshop.py google-adk-basics --strict-docs
   ```

## 8. Cohort Cost, Quota, and Classroom Q&A Playbook

Instructors delivering to 10–50 learners should verify Vertex AI QPM quotas and budget expectations in advance using the dated rates in `workshops/google-adk-shared/adk_lab/pricing.json`.

### Cohort Cost and Quota Planning

| Cohort Size | Est. Vertex AI + BigQuery Spend | Firestore Daily Ops (`adk-basics-sessions`) | Recommended Project Isolation Strategy |
| :---: | :---: | :---: | :--- |
| **1 Learner (Self-Study)** | \$0.15–\$0.45 | `~400` reads / `~300` writes (`< 2%` free tier) | Single personal or sandbox GCP project with `infra/teardown.py` at session end. |
| **15 Learners (Team Lab)** | \$2.25–\$6.75 | `~6,000` reads / `~4,500` writes (`< 25%` free tier) | Dedicated per-learner projects preferred; shared project works if each learner sets a distinct `owner_tag`. |
| **30 Learners (Full Class)** | \$4.50–\$13.50 | `~12,000` reads / `~9,000` writes (`<= 45%` free tier) | One sandbox project per learner to isolate Agent Runtime deployments (`90` QPM deploy quota) and IAM grants. |

### High-Frequency Classroom Questions and Concise Answers

- **"Why are there no Jupyter notebooks in the ADK track?"** Production agents deploy as Python packages (`agent.py`, `pyproject.toml`, Docker/Agent Runtime). Authoring pure Python with `adk web` and `demo.py` eliminates notebook-to-package translation debt and lets ADK's `NestedAgentLoader` discover all 23 lessons directly.
- **"Why does `l01_1` fail when ADC is missing instead of falling back to mock output?"** Silent fallback hides broken IAM or billing setups until production. Live mode is the default and exits with code `2` plus setup guidance; `--offline` explicitly enables `ScriptedLlm` and `adk_lab.fakes` with `[offline]` prefixes.
- **"Why do we set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`?"** In `google-genai 2.34+` paired with `google-adk 2.15.0`, setting both flags routes calls through Vertex AI cleanly with zero deprecation warnings.
- **"Can I combine `output_schema` with `BigQueryToolset` in ADK 2.15?"** Yes. ADK `2.x` injects an internal `set_model_response` tool so Gemini executes BigQuery tools first and then emits the Pydantic-validated JSON payload into `state[output_key]`.
- **"Why does `adk telemetry disable` not stop Cloud Trace spans?"** `adk telemetry` controls CLI usage analytics only. Agent span payload privacy is controlled separately by `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `--otel_to_cloud`.

### Air-Gapped or Venue Wi-Fi Contingency Runbook

If conference Wi-Fi blocks OAuth redirects or corporate proxies interfere with Vertex AI endpoints:

1. Switch the cohort to deterministic offline mode (`--offline`) across every `demo.py`, `solution.py`, and `grade.py` script (\$0.00 cloud cost, zero network calls).
2. Run the full offline verification sweep so learners still observe real ADK `Runner` event loops, Pydantic `ValidationError` Break-It paths, BigQuery byte-cap checks, and Stage 1 Capstone rubric grading:
   ```bash
   python3 tools/run_workshop_scripts.py --workshop google-adk-basics
   workshops/google-adk-basics/.venv/bin/pytest workshops/google-adk-basics/tests -q
   ```
3. Keep one instructor hotspot connected to live GCP so you can project live `adk web`, Firestore console state, and `l06_3` Agent Runtime deployment while participants follow offline.

## 9. Marp Slide Rendering, Official References, and License

Render all three presentation decks to HTML or PDF using Marp CLI (or preview directly inside VS Code with the Marp extension):

```bash
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/01_foundations_and_structured_contracts_deck.md --pdf -o /tmp/adk_basics_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/02_tools_state_sessions_and_artifacts_deck.md --pdf -o /tmp/adk_basics_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/03_mcp_config_testing_and_first_deploy_deck.md --pdf -o /tmp/adk_basics_deck03.pdf
```

For official Google Cloud and ADK `2.15.0` documentation links, consult [`references/README.md`](./references/README.md).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
