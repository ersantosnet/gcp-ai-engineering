# Setup (`m00_setup`) — Environment, Google Cloud Credentials, and Bootstrap

> **Estimated time:** 10–15 min | **Level:** Beginner (L100) | **Measured cost:** \$0.00 (offline and metadata preflight) | **Google Cloud services:** Vertex AI, BigQuery, Cloud Storage, Firestore, Service Usage

This setup directory verifies your local Python toolchain, Google Cloud Application Default Credentials (ADC), required Google Cloud APIs, Vertex AI Gemini model access, and public `bigquery-public-data.thelook_ecommerce` table visibility before you start Module 01.

> [!NOTE]
> `m00_setup/` intentionally contains **no** `__init__.py` or `agent.py` so ADK's `NestedAgentLoader` (`adk web`) ignores it and discovers only curriculum lessons (`m01`–`m06`).

## Prerequisites

- **Python:** `3.12+` (managed via `uv`)
- **Package Manager:** [`uv`](https://docs.astral.sh/uv/) (never install packages globally)
- **Google Cloud CLI:** `gcloud` authenticated with Application Default Credentials (`gcloud auth application-default login`)
- **Terraform (Optional for live `infra/` apply):** `terraform >= 1.6`

## 1. Sync Dependencies and Create `.env`

Copy `.env.example` to `.env` inside `workshops/google-adk-basics/` (git-ignored) and set your target project and region:

```bash
# Install pinned google-adk==2.15.* and editable adk-lab into workshops/google-adk-basics/.venv
uv sync --directory workshops/google-adk-basics

# Create your local workshop environment file (never commit .env)
cp workshops/google-adk-basics/.env.example workshops/google-adk-basics/.env
```

Confirm these core environment variables are configured in `workshops/google-adk-basics/.env`:

```dotenv
GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GEMINI_MODEL=gemini-3.8-flash
GEMINI_LITE_MODEL=gemini-3.5-flash-lite
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
```

`gemini-3.8-flash` and `gemini-3.5-flash-lite` are served on the Vertex AI `global` endpoint (`GOOGLE_CLOUD_LOCATION=global`), while regional Google Cloud resources (Firestore, Cloud Run, Artifact Registry, and Terraform `infra/`) default to `us-central1` (and public `bigquery-public-data.thelook_ecommerce` queries run in `US`). Setting **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` ensures zero SDK deprecation warnings on ADK 2.15 while routing all Gemini requests through Vertex AI. Keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` prevents prompt and SQL payloads from leaking into trace spans.

## 2. Run `verify_environment.py`

Run offline verification first (zero cloud calls) to validate local packages, the synthetic TheLook policy corpus under `data/thelook_policies/`, pricing metadata, and the Terraform bootstrap dry-run:

```bash
# Offline local verification (zero cloud calls)
uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py --offline

# Live Google Cloud preflight (ADC, enabled APIs, Gemini models, and zero-cost BigQuery metadata)
uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py

# Skip the BigQuery table metadata lookup if validating Vertex AI only
uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py --skip-bq-check
```

If live credentials or APIs are missing, `verify_environment.py` prints a sanitized diagnostic with remediation commands and exits with code `2` (zero silent fallbacks).

## 3. Infrastructure Bootstrap, Optional Budget Alerts, and Teardown

Inspect the planned Google Cloud resources before provisioning anything:

```bash
# Preview planned APIs, GCS bucket, BigQuery datasets, Artifact Registry, SA, and Firestore DB
uv run --directory workshops/google-adk-basics python infra/bootstrap.py --dry-run

# Apply base Terraform infrastructure for live execution
uv run --directory workshops/google-adk-basics python infra/bootstrap.py --apply --verify-apis

# Audit active resources tracked in the local teardown ledger (zero cloud deletions)
uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run
```

To receive billing alerts during live runs, set `enable_budget_alert = true` and `billing_account = "<your-billing-account-id>"` in `workshops/google-adk-basics/infra/terraform.tfvars`.

## Next Step

Continue to [Module 01 — Agent Foundations on Vertex AI](../m01_agent_foundations/README.md) or jump straight into [Lesson `l01_1`: Hello Agent on Vertex AI](../m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/README.md).

## Official Documentation

- [ADK Get Started](https://adk.dev/get-started/)
- [About Google ADK](https://adk.dev/get-started/about/)
- [ADK on Google Cloud](https://adk.dev/get-started/google-cloud/)
- [ADK Installation Guide](https://adk.dev/get-started/installation/)
- [ADK Python Quickstart](https://adk.dev/get-started/python/)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [Query a Public Dataset in BigQuery](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
