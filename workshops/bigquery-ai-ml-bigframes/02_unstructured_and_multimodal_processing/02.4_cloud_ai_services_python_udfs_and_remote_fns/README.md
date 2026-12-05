# Lesson 02.4 — Cloud AI Services, Persistent Python UDFs & Cloud Run Remote Functions

**Module:** [Module 02 — Unstructured & Multimodal Processing](../README.md)
**Industry Vertical:** Insurance Claims, Financial Filings & Media (`bq_ai_workshop.insurance_claims_metadata`, `bq_ai_workshop.retail_multilingual_reviews`, `claims_call_center_001.wav`)
**Runtime Contract:** BigQuery (`US`), Cloud AI Service Remote Models (`CLOUD_AI_TRANSLATE_V3`, `CLOUD_AI_NATURAL_LANGUAGE_V1`, `CLOUD_AI_SPEECH_TO_TEXT_V2`), Persistent Dataset-Scoped `LANGUAGE python` UDFs (`python-3.11`), Cloud Run `REMOTE FUNCTION`, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 02](../../lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](../../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Not every unstructured data step should go to a generative LLM. Insurance claim adjusters need deterministic speech-to-text transcription of call-center WAV recordings (`ML.TRANSCRIBE`), regulated entity and sentiment scoring (`ML.UNDERSTAND_TEXT`), glossary-backed service-account translation (`ML.TRANSLATE` over `CLOUD_AI_TRANSLATE_V3`), and exact Python validation rules—such as normalizing policy identifiers, computing SHA-256 claim checksums, or parsing domain formats using pre-installed PyPI libraries.

BigQuery gives engineers three complementary extensibility layers directly inside GoogleSQL:

1. **Cloud AI Service Remote Models (`CREATE MODEL ... REMOTE WITH CONNECTION`):** Bind BigQuery SQL to specialized Google Cloud AI APIs (`CLOUD_AI_TRANSLATE_V3`, `CLOUD_AI_NATURAL_LANGUAGE_V1`, `CLOUD_AI_SPEECH_TO_TEXT_V2`, `CLOUD_AI_VISION_V1`) under least-privilege Cloud Resource Connection IAM (`roles/cloudtranslate.user`, etc.).
2. **Persistent BigQuery Python UDFs (`LANGUAGE python`):** Execute pure Python 3.11 code and pre-installed or GCS-packaged Python libraries directly inside BigQuery's managed sandbox with zero Cloud Run infrastructure to deploy. **Critical empirical rule:** BigQuery does **not** support `CREATE TEMP FUNCTION ... LANGUAGE python`; every Python UDF must be a persistent dataset-scoped routine (`CREATE OR REPLACE FUNCTION \`project.dataset.fn\`(...)`).
3. **Cloud Run Remote Functions (`REMOTE WITH CONNECTION`):** Escape hatch for custom containers, private VPC APIs, compiled C++/Rust binaries, or Object Table HTTP pipelines (`OBJ.GET_ACCESS_URL` passed to a Cloud Run worker).

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Contrast remote-model `ML.TRANSLATE` (`CLOUD_AI_TRANSLATE_V3`, Cloud Resource Connection with `roles/cloudtranslate.user`, batch & glossary governance) against inline GA `AI.TRANSLATE` (Lesson `01.3`, end-user credentials, no connection).
2. Invoke Cloud AI service remote models in GoogleSQL (`ML.TRANSLATE`, `ML.UNDERSTAND_TEXT`, and `ML.TRANSCRIBE` over GCS WAV Object Tables).
3. Author, register, and invoke persistent dataset-scoped BigQuery Python UDFs (`CREATE OR REPLACE FUNCTION ... LANGUAGE python OPTIONS (runtime_version = 'python-3.11', entry_point = '...')`) and track them in `bq_ai_lab.ledger` for clean teardown.
4. Decide cleanly between persistent `LANGUAGE python` UDFs and Cloud Run `REMOTE FUNCTION`s (including Object Table remote function integration) based on network egress, latency, and binary dependency needs.

## 🧠 Intuition First

### Latency & Infrastructure Overhead: In-Warehouse Python UDF vs. Cloud Run Remote Function

- **What it does:** Compares executing deterministic Python logic across $N$ rows inside BigQuery's managed `LANGUAGE python` runtime against batching HTTP requests (`max_batching_rows = B`) to a Cloud Run `REMOTE FUNCTION`.
- **Why you care:** A Cloud Run remote function introduces per-batch HTTPS round-trip latency, container cold starts, IAM invoker bindings, and VPC egress management. For pure Python string normalization, regex parsing, or standard-library/PyPI math, a persistent `LANGUAGE python` UDF eliminates container operations completely while keeping data inside BigQuery's managed sandbox.
- **Knob to turn:** Default to persistent `LANGUAGE python` UDFs for pure Python logic (`0` external hops), and reserve Cloud Run `REMOTE FUNCTION`s (tuning `max_batching_rows`) strictly for external API calls, custom binaries, or stateful microservices.
- **Formula:**

$$T_{\text{remote}} \approx T_{\text{cold}} + \left\lceil \frac{N}{B \cdot P_{\text{conc}}} \right\rceil \cdot \left(t_{\text{http}} + B \cdot t_{\text{row}}\right), \qquad T_{\text{pyudf}} \approx \frac{N}{P_{\text{slots}}} \cdot t_{\text{row}}$$

- **Python intuition:**

```python
import math

# Compare 50,000 rows: Remote Function (B=500, 20 parallel HTTP, 40ms RTT) vs in-warehouse PyUDF
n_rows, batch_size, conc, rtt_s = 50_000, 500, 20, 0.040
http_waves = math.ceil(n_rows / (batch_size * conc))   # 5 waves
network_overhead_s = http_waves * rtt_s                # +0.20s RTT plus cold start & container ops
```

- **Worked example:** Normalizing `50,000` insurance policy codes and calculating claim integrity digests requires only Python's standard `re` and `hashlib` modules. Running that logic in a persistent `LANGUAGE python` UDF executes directly inside BigQuery slots with zero Dockerfiles, zero Cloud Run endpoints, and zero network egress—saving hours of DevOps setup while keeping teardown automated via `bq_ai_lab.ledger`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [NLP Foundations on GCP (`10/07`)](../../../../learning/10-nlp-foundations/07_scale_on_gcp_nlp_services.ipynb) · [Audio & Speech Processing (`20/04`)](../../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb)

## Architecture & Extensibility Decision Path

```mermaid
flowchart TB
    Task["Unstructured or Custom Logic Requirement"] --> D1{"Standard Cloud AI API Fits?"}
    D1 -->|"Translation, NLU, Speech, Vision"| CloudAI["CREATE MODEL REMOTE - ML.TRANSLATE, ML.UNDERSTAND_TEXT, ML.TRANSCRIBE"]
    D1 -->|"Custom Python Logic"| D2{"Needs Outbound HTTP or Native Binary?"}
    D2 -->|"No - Pure Python or PyPI"| PyUDF["Persistent CREATE OR REPLACE FUNCTION LANGUAGE python"]
    D2 -->|"Yes - External API or Binary"| RemoteFn["Cloud Run REMOTE FUNCTION with max_batching_rows"]
    CloudAI --> Table["Enriched Insurance Claims Intelligence Table"]
    PyUDF --> Table
    RemoteFn --> Table
```

### `AI.TRANSLATE` (Lesson `01.3`) vs. `ML.TRANSLATE` (Lesson `02.4`)

| Dimension | `AI.TRANSLATE` (`01.3`, GA Scalar) | `ML.TRANSLATE` (`02.4`, GA Remote Model) |
| :--- | :--- | :--- |
| **DDL Required?** | None (call directly in `SELECT` or `\|> EXTEND`) | Requires `CREATE MODEL ... REMOTE` (`remote_service_type = 'CLOUD_AI_TRANSLATE_V3'`) |
| **Credential Model** | End-user caller credentials (no `connection_id`) | Cloud Resource Connection service account with **`roles/cloudtranslate.user`** |
| **Best Fit** | Ad-hoc SQL exploration, pipe-syntax analytics, interactive notebooks | Scheduled service-account batch pipelines, custom translation glossaries, centralized IAM governance |

### Persistent `LANGUAGE python` UDF vs. Cloud Run `REMOTE FUNCTION`

| Criterion | Persistent `LANGUAGE python` UDF | Cloud Run `REMOTE FUNCTION` |
| :--- | :--- | :--- |
| **DDL Rule** | **Dataset-scoped persistent routine only** (`CREATE OR REPLACE FUNCTION \`project.dataset.fn\``) — `CREATE TEMP FUNCTION` is rejected | Dataset-scoped routine with `REMOTE WITH CONNECTION` and `OPTIONS (endpoint = 'https://...', max_batching_rows = ...)` |
| **Infrastructure** | Zero external services; managed BigQuery Python 3.11 sandbox | Requires deploying and securing a Cloud Run / Cloud Functions HTTPS endpoint |
| **Libraries & Dependencies** | Pre-installed standard + scientific Python libraries (`python-libraries`) or GCS packages | Arbitrary container images, GPUs, C++/Rust binaries, private VPC connectors |
| **Object Table Processing** | Operates on metadata strings or parsed text columns | Passes signed `OBJ.GET_ACCESS_URL(ref, 'r')` payloads to Cloud Run workers (`object-table-remote-function`) |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Ephemeral Python UDF (`CREATE TEMP FUNCTION`)** | `CREATE TEMP FUNCTION norm(s STRING) RETURNS STRING LANGUAGE python ...` | Empirically verified BigQuery error (`CREATE TEMP FUNCTION with language "python" is not supported`), blocked upfront by `bq_ai_lab.sql_guard` (`PYTHON_UDF_TEMP_UNSUPPORTED`). Always deploy a persistent dataset-scoped `CREATE OR REPLACE FUNCTION` and register it in `bq_ai_lab.ledger`. |
| **Missing `roles/cloudtranslate.user` on Connection SA** | Calling `ML.TRANSLATE` (`CLOUD_AI_TRANSLATE_V3`) without granting `roles/cloudtranslate.user` | Terraform (`infra/main.tf`) grants `roles/cloudtranslate.user` to `bq_ai_conn`'s service account automatically. |
| **Unregistered Persistent Python Routines** | Creating persistent `LANGUAGE python` UDFs without teardown tracking | `bq_ai_lab.sql_guard` emits `PERSISTENT_PYTHON_UDF_LIFECYCLE` reminder; record every created routine in `bq_ai_lab.ledger` (`kind="bq_routine"`) and clean up via `teardown_bigquery_ai.py`. |
| **Forgetting `entry_point` Match** | `OPTIONS (entry_point = 'foo')` when Python defines `def bar(...)` | Ensure the Python function name inside `AS r"""..."""` matches `entry_point` verbatim. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook deploying Cloud AI remote models (`ML.TRANSLATE`, `ML.UNDERSTAND_TEXT`, `ML.TRANSCRIBE`), persistent `LANGUAGE python` UDFs, and testing the `CREATE TEMP FUNCTION` Break-It guard |
| [`demo.sql`](./demo.sql) | End-to-end SQL demo (`demo_cloud_translate_model`, `demo_cloud_nl_model`, `demo_claims_audio_objects` + `demo_cloud_speech_model`, persistent `demo_normalize_claim` Python UDF, plus commented Cloud Run `REMOTE FUNCTION` template) |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with `bq_ai_lab.ledger` routine tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge creating a persistent `solution_normalize_claim` Python UDF and combining it with `ML.UNDERSTAND_TEXT` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until persistent Python UDF + Cloud AI SQL steps are implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed models and persistent Python UDF) |
| [`solution.py`](./solution.py) | Complete Python reference solution verifying normalized policy codes and sentiment scores |

```bash
# 1. Offline rendered SQL and guardrail audit (including persistent Python UDF check)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.4_cloud_ai_services_python_udfs_and_remote_fns/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.4_cloud_ai_services_python_udfs_and_remote_fns/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.4_cloud_ai_services_python_udfs_and_remote_fns/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Cloud AI Service Remote Models (`Statements 1–3`):** Registers `demo_cloud_translate_model` (`CLOUD_AI_TRANSLATE_V3`), `demo_cloud_nl_model` (`CLOUD_AI_NATURAL_LANGUAGE_V1`), and `demo_cloud_speech_model` (`CLOUD_AI_SPEECH_TO_TEXT_V2`) over `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`, plus an audio Object Table `demo_claims_audio_objects` over workshop WAV recordings.
2. **Service-Account Translation & NLU (`Statements 4–5`):** Calls `ML.TRANSLATE` (requiring `roles/cloudtranslate.user` on the connection SA) and `ML.UNDERSTAND_TEXT` (`ANALYZE_SENTIMENT`) over structured insurance claim notes and reviews, projecting both raw JSON results and explicit status checks.
3. **Speech-to-Text Transcription (`Statement 6`):** Runs `ML.TRANSCRIBE` over `demo_claims_audio_objects` with `recognition_config => (JSON '{"autoDecodingConfig": {}, "languageCodes": ["en-US"], "model": "chirp"}')` to turn call-center WAV audio into queryable SQL transcripts.
4. **Persistent BigQuery Python UDF (`Statements 7–8`):** Deploys a persistent dataset-scoped routine `CREATE OR REPLACE FUNCTION \`${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim\`(policy_id STRING, repair_usd FLOAT64)` with `LANGUAGE python OPTIONS (runtime_version = 'python-3.11', entry_point = 'normalize_claim')` and invokes it across `insurance_claims_metadata`.
5. **Cloud Run `REMOTE FUNCTION` Template & Ledger Teardown (`demo.sql` & `demo.py`):** Includes a production-ready `REMOTE WITH CONNECTION` reference DDL template (`max_batching_rows = 500`) for external API or Object Table HTTP workers, while `demo.py` registers every created model, Object Table, and persistent Python routine (`kind="bq_routine"`) in `bq_ai_lab.ledger`.

### Production Design & Lifecycle Notes

- **Persistent Python UDF Governance:** Because BigQuery prohibits `CREATE TEMP FUNCTION ... LANGUAGE python`, organize team Python UDFs inside a dedicated versioned dataset (`bq_udfs_prod`) deployed through CI/CD, and register ephemeral workshop routines in `bq_ai_lab.ledger` for deterministic teardown.
- **Right-Size `max_batching_rows` on Cloud Run Remote Functions:** When calling an external Cloud Run service from SQL, tune `max_batching_rows` to balance HTTP request amortization against Cloud Run per-request timeout and container memory limits; never expose unauthenticated `--allow-unauthenticated` endpoints when `REMOTE WITH CONNECTION` provides signed IAM invoker tokens automatically.
- **Least-Privilege Service-Account Roles:** Keep `roles/cloudtranslate.user`, `roles/speech.client`, and `roles/run.invoker` scoped explicitly to the Cloud Resource Connection service account in Terraform (`infra/main.tf`) instead of granting broad project editor roles.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify every requirement:

- [ ] Uses persistent dataset-scoped `CREATE OR REPLACE FUNCTION \`${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim\`(...) LANGUAGE python`—never `CREATE TEMP FUNCTION`.
- [ ] Matches `OPTIONS (runtime_version = 'python-3.11', entry_point = '...')` verbatim with the Python `def` symbol inside `AS r"""..."""`.
- [ ] Combines the persistent Python UDF with `ML.UNDERSTAND_TEXT` (`solution_cloud_nl_model`) over `insurance_claims_metadata`.
- [ ] Records created models and routines in `bq_ai_lab.ledger` and passes `tools/bq_dry_run.py`, `--print-plan`, and `--sql-dry-run`.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Cloud AI Service Remote Models | [`CREATE MODEL` for Cloud AI Services](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-service) |
| `ML.TRANSLATE` Syntax | [`ML.TRANSLATE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-translate) |
| `ML.TRANSCRIBE` Syntax | [`ML.TRANSCRIBE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transcribe) |
| `ML.UNDERSTAND_TEXT` Syntax | [`ML.UNDERSTAND_TEXT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-understand-text) |
| BigQuery Python UDFs | [Python User-Defined Functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/user-defined-functions-python) |
| Python Libraries in BigQuery | [Pre-Installed & Custom Python Libraries](https://docs.cloud.google.com/bigquery/docs/python-libraries) |
| Remote Functions Overview | [Work with BigQuery Remote Functions](https://docs.cloud.google.com/bigquery/docs/remote-functions) |
| Remote Function Translation Tutorial | [Translate Text with a Cloud Run Remote Function](https://docs.cloud.google.com/bigquery/docs/remote-functions-translation-tutorial) |
| Object Table Remote Functions | [Analyze Object Tables with Remote Functions](https://docs.cloud.google.com/bigquery/docs/object-table-remote-function) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
