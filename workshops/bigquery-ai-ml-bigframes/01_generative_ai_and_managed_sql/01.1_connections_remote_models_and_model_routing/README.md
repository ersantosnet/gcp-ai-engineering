# Lesson 01.1 — Connections, Remote Models & Canonical Model Routing

**Module:** [Module 01 — Generative AI & Managed SQL](../README.md)
**Industry Vertical:** Retail & Global E-Commerce (`bigquery-public-data.thelook_ecommerce`, `bq_ai_workshop.v_ecommerce_products`, `bq_ai_workshop.support_tickets`)
**Runtime Contract:** BigQuery (`US`), Vertex AI `global` endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 01](../../lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](../../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Retail data engineering teams maintain product catalogs, merchant descriptions, and customer support tickets inside BigQuery while Vertex AI hosts the Gemini, open-weight, and custom HTTPS models needed to enrich those tables. Before writing a single generation query, two architectural decisions determine whether your platform runs cleanly or breaks in production:

1. **Authentication & Connection Governance:** Knowing when to omit `connection_id` for BigQuery's implicit default connection versus provisioning an explicit Cloud Resource Connection (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`) backed by a least-privilege service account (`roles/aiplatform.user`).
2. **Model Tier & Endpoint Routing:** Routing high-volume retail triage to `gemini-3.5-flash-lite`, balanced structured extraction to `gemini-3.8-flash`, multi-constraint merchandising audits to `gemini-4-argon` on the `global` location, while isolating regional Live API audio workloads (`gemini-3.8-live`) in `us-central1`.

Getting connections and remote model DDL right up front prevents the two most common onboarding failures in BigQuery AI: writing the illegal literal `connection_id => 'DEFAULT'` and calling retired Gemini model identifiers.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Distinguish BigQuery's implicit default connection (activated by omitting `connection_id`) from explicit Cloud Resource Connections required for `CREATE MODEL ... REMOTE` and centralized IAM governance.
2. Register and inspect persistent BigQuery remote models over active canonical Vertex AI endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`) using the BigQuery Models REST API (`bigquery.Client.list_models()` / `bq ls --models`) rather than a nonexistent `INFORMATION_SCHEMA.MODELS` view.
3. Choose among remote model variants—first-party Gemini, Vertex AI open/partner models, supervised tuned endpoints, and custom HTTPS endpoints—based on governance and latency requirements.
4. Route global text/multimodal models versus regional live-streaming endpoints deterministically using `bq_ai_lab.config.resolve_model_location()`.

## 🧠 Intuition First

### Model-Tier Routing & Latency-Cost Trade-Off

- **What it does:** Routes each SQL batch to the smallest canonical Gemini tier that satisfies the task's reasoning depth (`gemini-3.5-flash-lite` -> `gemini-3.8-flash` -> `gemini-4-argon`), while pinning remote models to a single governed Cloud Resource Connection.
- **Why you care:** Sending 100,000 routine retail SKU normalizations to a flagship reasoning model inflates token spend and tail latency by an order of magnitude with zero measurable accuracy gain over Flash-Lite or Flash.
- **Knob to turn:** Choose the `endpoint` argument in `AI.GENERATE` or `OPTIONS(endpoint = '...')` in `CREATE MODEL ... REMOTE`, and separate interactive vs. batch workloads across explicit remote model names.
- **Formula:**

$$C_{\text{route}} = \sum_{k \in \lbrace\text{lite}, \text{flash}, \text{pro}\rbrace} p_k \cdot N \cdot \left(\frac{\bar{t}_{\text{in}} \cdot R_{\text{in}, k} + \bar{t}_{\text{out}} \cdot R_{\text{out}, k}}{10^{6}}\right)$$

- **Python intuition:**

```python
import numpy as np

# Traffic mix: 70% Flash-Lite, 25% Flash, 5% Argon across 100,000 SKUs (200 in / 40 out tokens)
mix = np.array([0.70, 0.25, 0.05])
cost_per_sku = np.array([0.000031, 0.000054, 0.000650])  # illustrative blended per-row USD
blended_usd = float(100_000 * np.dot(mix, cost_per_sku))  # USD 6.77 vs USD 65.00 all-Pro
```

- **Worked example:** Suppose a retail catalog pipeline processes `100,000` product rows per night. Routing `70%` simple attribute cleanups to `gemini-3.5-flash-lite`, `25%` structured merchandising copy to `gemini-3.8-flash`, and only `5%` ambiguous compliance reviews to `gemini-4-argon` reduces total token spend by nearly `90%` compared to sending every row to `gemini-4-argon`, while keeping `100%` of requests inside the same BigQuery SQL governance boundary.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [LLM Internals & Generation](../../../../learning/11-llm-internals-and-generation/README.md) · [Gemini Generation Controls on GCP](../../../../learning/11-llm-internals-and-generation/07_scale_on_gcp_gemini_generation_controls.ipynb) · [Prompt & Context Engineering](../../../../learning/12-prompt-and-context-engineering/README.md)

## Architecture & Connection Governance

```mermaid
flowchart LR
    subgraph Caller["BigQuery SQL Caller"]
        Q1["Scalar AI.GENERATE - omit connection_id"]
        Q2["CREATE MODEL REMOTE - explicit connection"]
    end

    subgraph Auth["Authentication and IAM Plane"]
        A1["Implicit Default Connection or End-User Creds"]
        A2["Cloud Resource Connection SA - roles/aiplatform.user"]
    end

    subgraph Endpoints["Vertex AI Canonical Endpoints"]
        E1["global - gemini-3.5-flash-lite"]
        E2["global - gemini-3.8-flash"]
        E3["global - gemini-4-argon"]
        E4["us-central1 - gemini-3.8-live Audio"]
    end

    Q1 --> A1
    Q2 --> A2
    A1 --> E2
    A2 --> E1
    A2 --> E2
    A2 --> E3
    A2 -.->|"Regional Live SDK only"| E4
```

### Implicit Default Connection vs. Explicit Cloud Resource Connection

| Dimension | Implicit Default Connection (Omit `connection_id`) | Explicit Cloud Resource Connection (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`) |
| :--- | :--- | :--- |
| **Syntax in `AI.*` Calls** | Omit `connection_id` completely (`AI.GENERATE('...', endpoint => 'gemini-3.8-flash')`) | Pass `connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'` |
| **Remote Model DDL (`CREATE MODEL`)** | Not recommended for regulated multi-team governance | Required pattern (`REMOTE WITH CONNECTION \`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}\``) |
| **IAM Principal** | Project default connection or caller credentials | Dedicated service account managed in Terraform (`infra/main.tf`) with `roles/aiplatform.user` |
| **Open, Tuned & HTTPS Endpoints** | Limited to default first-party scalar paths | Full support for Vertex AI Model Garden open models, tuned endpoints, and HTTPS endpoints |
| **Audit & Cost Isolation** | Project-level default attribution | Connection-scoped IAM audit trail across retail, finance, and operations teams |

### Remote Model DDL Taxonomy

BigQuery supports four remote model registration patterns under `CREATE OR REPLACE MODEL ... REMOTE WITH CONNECTION`:

1. **First-Party Gemini Models (`OPTIONS (endpoint = 'gemini-3.8-flash')`):** Zero infrastructure to deploy; used with `AI.GENERATE_TEXT`, `AI.GENERATE_TABLE`, and governed enterprise batch jobs.
2. **Vertex AI Open / Partner Models:** Reference supported Model Garden endpoints (such as Llama or Mistral deployed to Vertex AI) via `OPTIONS (endpoint = '...')` over the same Cloud Resource Connection.
3. **Supervised Tuned Gemini Endpoints:** Point `endpoint` to your deployed Vertex AI tuned endpoint resource URI (`https://<region>-aiplatform.googleapis.com/v1/projects/<project>/locations/<region>/endpoints/<endpoint_id>`) when domain-specific retail taxonomy calibration is required.
4. **Custom HTTPS Endpoints:** Connect BigQuery SQL to arbitrary Vertex AI prediction endpoints or bespoke model servers via `OPTIONS (endpoint = 'https://...')` with explicit input/output column signatures.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Illegal `'DEFAULT'` Literal** | `AI.GENERATE('hi', connection_id => 'DEFAULT')` | Blocked by `bq_ai_lab.sql_guard` (`DEFAULT_CONNECTION_BANNED`) and `tools/bq_dry_run.py`. Always omit `connection_id` to use the default connection, or pass `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`. |
| **Retired Model Identifier** | Referencing deprecated legacy Gemini series in `OPTIONS (endpoint = ...)` | Blocked by `tools/check_retired_models.py --include-display-names` and `bq_ai_lab.sql_guard` (`RETIRED_MODEL_FORBIDDEN`). Pin active canonical models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`). |
| **Regional Live Misrouting** | Sending `gemini-3.8-live` to `location="global"` | `bq_ai_lab.config.resolve_model_location()` deterministically resolves `gemini-3.8-live` to `us-central1` while routing text/embedding models to `global`. |
| **Missing `roles/aiplatform.user`** | Connection SA lacks Vertex AI permission | Provision connections via `infra/main.tf` so the auto-created service account receives `roles/aiplatform.user` automatically. |
| **Public Project Billing Error** | Setting `bigquery.Client(project="bigquery-public-data")` | `bq_ai_lab.datasets.build_billing_project_kwargs(cfg)` always bills `cfg.project_id` even when querying `bigquery-public-data.thelook_ecommerce`. |
| **Querying Nonexistent `INFORMATION_SCHEMA.MODELS`** | `SELECT * FROM dataset.INFORMATION_SCHEMA.MODELS` | Returns `404 Not found`. BigQuery exposes registered models via the Models REST API (`bigquery.Client.list_models(dataset_id)` or `bq ls --models`), while `INFORMATION_SCHEMA.TABLES` lists tables and views. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook covering preflight routing, live remote model registration, `bigquery.Client.list_models()` inspection, and Break-It guardrail checks |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed models) covering dataset exploration, explicit remote model DDL, metadata audit, and default-connection scalar inference |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, and guarded execution with `bq_ai_lab.ledger` resource tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to register a `gemini-3.5-flash-lite` remote model and route high-volume retail SKU triage |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the routing and model registration TODOs are completed |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed models so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live assertions and deterministic FinOps cost summary |

```bash
# 1. Inspect rendered SQL and guardrail checks offline (zero credentials)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py \
  --print-plan

# 2. Estimate bytes scanned and billing floor for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py \
  --sql-dry-run

# 3. Execute live against BigQuery with >= 50 MiB byte guardrail
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Public-Data Billing Isolation (`Statement 1`):** Queries `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products` (backed by `bigquery-public-data.thelook_ecommerce`) while always billing `cfg.project_id` through `bq_ai_lab.datasets.build_billing_project_kwargs(cfg)`.
2. **Explicit Remote Model Registration (`Statements 2–3`):** Creates `demo_gemini_flash_remote` (`gemini-3.8-flash`) and `demo_gemini_lite_remote` (`gemini-3.5-flash-lite`) bound to `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`. In `demo.py`, both models are appended to `bq_ai_lab.ledger` (`kind="bq_model"`) so automated teardown cleans them up cleanly.
3. **Catalog & Models API Audit (`Statement 4` & `demo.py`):** Queries `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` for backing retail tables/views in SQL, and lists registered remote models programmatically via `bigquery.Client.list_models(f"{cfg.project_id}.{cfg.bq_dataset}")` (because BigQuery exposes models through the Models REST API / `bq ls --models` rather than an `INFORMATION_SCHEMA.MODELS` view).
4. **Implicit Default vs. Explicit Connection Comparison (`Statement 5`):** Invokes two side-by-side `AI.GENERATE` expressions on the same `5` retail products—one omitting `connection_id` completely (implicit default connection) and one binding `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` with `gemini-3.5-flash-lite`—proving both paths succeed while locking output budgets (`max_output_tokens: 32–48`).
5. **Deterministic Endpoint Location Routing (`demo.py`):** Prints `resolve_model_location()` across every canonical model ID so teams see `global` for text/embedding models and `us-central1` for `gemini-3.8-live`.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify that your solution satisfies every check:

- [ ] Uses distinct `solution_` object prefixes (`solution_gemini_lite_remote`) so it never overwrites `demo_` models.
- [ ] Passes `tools/bq_dry_run.py` with zero `DEFAULT_CONNECTION_BANNED` or `RETIRED_MODEL_FORBIDDEN` findings.
- [ ] Routes batch retail triage to `gemini-3.5-flash-lite` with `temperature <= 0.2` and an explicit `max_output_tokens` ceiling.
- [ ] Records created remote models in `bq_ai_lab.ledger` and runs `--sql-dry-run` before live execution.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| BigQuery AI Overview | [Introduction to AI and ML in BigQuery](https://docs.cloud.google.com/bigquery/docs/ai-introduction) |
| End-to-End AI Applications | [AI Application Architecture Overview](https://docs.cloud.google.com/bigquery/docs/ai-application-overview) |
| Generative AI in BigQuery | [Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) |
| Default Connections | [Configure and Use Default Connections](https://docs.cloud.google.com/bigquery/docs/default-connections) |
| Cloud Resource Connections | [Create a Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection) |
| Remote Model Tutorial | [BigQuery ML Remote Model Tutorial](https://docs.cloud.google.com/bigquery/docs/bigquery-ml-remote-model-tutorial) |
| Remote Model DDL (Gemini) | [`CREATE MODEL` for Remote Vertex AI Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model) |
| Remote Model DDL (Open Models) | [`CREATE MODEL` for Open Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-open) |
| Remote Model DDL (Tuned Models) | [`CREATE MODEL` for Supervised Tuned Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-tuned) |
| Remote Model DDL (HTTPS Endpoints) | [`CREATE MODEL` for Custom HTTPS Endpoints](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-https) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
