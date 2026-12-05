# Instructor Delivery Guide — BigQuery AI, ML, Unstructured Data & BigFrames Mastery

Welcome to the Instructor Delivery Guide for **`workshops/bigquery-ai-ml-bigframes/`**. This cloud-native, live-first L100-to-L400 curriculum spans **9 multi-industry modules**, **36 hands-on lessons**, **37 live-executed five-badge notebooks** (`00_setup_and_bigquery_ai_compass.ipynb` plus 36 `demo.ipynb`), an interactive 5-tab **`BigQuery AI Showcase Studio`** (`127.0.0.1:8091`), Org-Policy-compliant Terraform under `infra/`, and a 100-point anti-cheater Google ADK 2.x graph `Workflow` capstone (`09.3/grade.py`).

**Quick Navigation:** [Workshop README](./README.md) · [Setup & Compass Notebook](./00_setup_and_bigquery_ai_compass.ipynb) · [Infrastructure Runbook](./infra/README.md) · [Showcase Studio](./studio/README.md) · [Cheatsheets](./cheatsheets/README.md) · [Marp Slides](./slides/README.md) · [Official References](./references/README.md)

## 1. Pre-Class Bootstrap, Terraform Provisioning & Billing Guardrails

Run this pre-flight sequence **24 hours before class** and verify again **30 minutes before kickoff** to confirm APIs, IAM bindings, GCS multimodal fixtures, seeded BigQuery tables, and safety templates are active.

### 1.1 Environment Sync & Org-Policy-Compliant Provisioning

```bash
# 1. Sync the dedicated Python 3.12 virtual environment
uv sync --directory workshops/bigquery-ai-ml-bigframes

# 2. Configure local gitignored .env from the sanitized template (never commit .env)
cp workshops/bigquery-ai-ml-bigframes/.env.example workshops/bigquery-ai-ml-bigframes/.env

# 3. Validate Terraform formatting and apply Org-Policy-compliant baseline infrastructure
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra fmt -check
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra init
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra apply -auto-approve \
  -var="project_id=my-project-id" \
  -var="enable_spark_network=false"

# 4. Preview bootstrap offline, then seed GCS multimodal fixtures, BigQuery tables & Regional Model Armor template
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/bootstrap_bigquery_ai.py --dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/bootstrap_bigquery_ai.py \
  --project my-project-id --owner-tag cohort_day1
```

### 1.2 Mandatory Billing Guardrails & Live-First CLI Modes

Every lesson script (`demo.py`, `solution.py`) and `bq_ai_lab.sql_runner` enforces predictable cloud spend:

| Guardrail Layer | Exact Setting / CLI Mode | Cost & Safety Effect |
| :--- | :--- | :--- |
| **Offline Plan Render** | `python <lesson>/demo.py --print-plan` | Renders exact parameterized SQL and config offline (`$0.00`, zero GCP calls). |
| **Free Live Dry-Run** | `python <lesson>/demo.py --sql-dry-run` | Calls BigQuery `QueryJobConfig(dry_run=True, use_query_cache=False)` to report exact bytes and estimated USD (`$0.00`). |
| **Live Bytes-Billed Cap** | `MIN_BYTES_BILLED = 52_428_800` (`50 MiB` floor), `DEFAULT_MAX_BYTES_BILLED = 104_857_600` (`100 MiB`) | Accounts for BigQuery's `10 MiB` minimum per referenced table across multi-table joins while blocking runaway scans. |
| **Caller Billing Project** | `build_billing_project_kwargs(cfg)` | Queries against `bigquery-public-data.*` always bill the participant's configured `GOOGLE_CLOUD_PROJECT`. |
| **Token & Cost Pre-Audit** | `AI.COUNT_TOKENS` + `bq_ai_lab.pricing.estimate_workload_cost` | Audits prompt token volumes before running full-table `AI.GENERATE` batches; `bq-created-layout-parser` carries zero idle holding fee. |
| **Opt-In Paid Infra** | `enable_spark_network = false` by default | Avoids idle Cloud NAT / VPC hourly charges during standard deliveries. |

### 1.3 Mandatory GCP APIs & Least-Privilege IAM Matrix

| Service / Capability | Enabled API | Required Roles & Operational Notes | Modules |
| :--- | :--- | :--- | :---: |
| **BigQuery Core, Connections & Storage API** | `bigquery.googleapis.com`, `bigquerystorage.googleapis.com`, `bigqueryconnection.googleapis.com`, `biglake.googleapis.com` | User: `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/bigquery.connectionUser` | `00`–`09` |
| **Vertex AI Gemini & Embeddings** | `aiplatform.googleapis.com` | Connection SA (`bq_ai_conn`): `roles/aiplatform.user` | `01`–`09` |
| **Document AI Layout Parser (`AI.PARSE_DOCUMENT`)** | `documentai.googleapis.com` | Connection SA / User: `roles/documentai.editor` **on first run** to auto-provision `bq-created-layout-parser`; downgrade to `roles/documentai.viewer` in steady-state production | `02`, `03`, `06`, `09` |
| **Cloud Storage Multimodal Assets** | `storage.googleapis.com` | Connection SA: `roles/storage.objectViewer` & `roles/storage.objectUser` (UBLA + enforced public-access prevention; zero static SA JSON keys) | `02`, `03`, `06`, `07`, `09` |
| **Cloud Translation, Vision, Speech & NL** | `translate.googleapis.com`, `vision.googleapis.com`, `speech.googleapis.com`, `language.googleapis.com` | Connection SA: `roles/cloudtranslate.user` (`ML.TRANSLATE` in `02.4`; scalar `AI.TRANSLATE` uses end-user credentials with no connection) | `01`, `02` |
| **Cloud DLP v2 & Regional Model Armor** | `dlp.googleapis.com`, `modelarmor.googleapis.com` | User/Runner with `user_project_override = true`: `roles/dlp.user`, `roles/modelarmor.user`; templates `bq-ai-workshop-dlp-deid` & `bq-ai-workshop-ma-guard` | `08`, `09`, `studio/` |
| **Dataplex Knowledge Catalog & Managed MCP** | `dataplex.googleapis.com` | User/Agent: `roles/dataplex.viewer`, `roles/mcp.toolUser`, `roles/cloudaicompanion.user` (Data Agents) | `08`, `09` |

## 2. Region Routing Matrix, Launch Stages & Preview Fallbacks

### 2.1 Region & Endpoint Routing Matrix

| Component | Recommended Workshop Location | Critical Regional Rules & Exclusions |
| :--- | :---: | :--- |
| **BigQuery Datasets, Connections & Tables** | `US` *(or `EU`)* | Keep GCS staging bucket (`my-project-id-bq-ai-workshop`), BigQuery dataset (`bq_ai_workshop`), and Cloud resource connection (`bq_ai_conn`) co-located in `US`. |
| **`AI.PARSE_DOCUMENT` (Document AI Layout Parser)** | `US` or `EU` | Supported in `US`/`EU` multi-regions and US/EU single regions **EXCEPT `europe-west2` (London) and `europe-west6` (Zurich)**. Max `130` pages per document; no page-range slicing. |
| **Gemini 3 / 4 Text & Multimodal Embeddings** | `global` | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`. |
| **Gemini Live API (Voice / Audio Streaming)** | `us-central1` | `gemini-3.8-live` requires regional routing (`bq_ai_lab.config.resolve_model_location`). |
| **Cloud DLP v2 & Regional Model Armor** | `us-central1` | Regional Model Armor MUST target **`modelarmor.us-central1.rep.googleapis.com`** (`modelarmor.{region}.rep.googleapis.com`); never mutate project-wide floor settings. |

### 2.2 Verified Launch Stages & Preview-to-GA Fallback Matrix

All core GenAI and unstructured SQL functions (`AI.GENERATE*`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.COUNT_TOKENS`, `AI.TRANSLATE`, `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, `AI.EMBED`, `AI.SIMILARITY`, `AI.RANK`, `OBJ.*`, `ML.DETECT_CHANGE_POINTS`, and `|>` pipe syntax) are verified **GA** in `US`. When a participant project hits an Argolis or organization allowlist restriction on a **Preview** capability, use the built-in GA fallback cleanly:

| Preview Feature | Affected Lessons | Automatic / Instructor GA Fallback |
| :--- | :---: | :--- |
| **`CREATE AI INDEX` & `AI.SEARCH`** | `03.2`, `03.4` | `GENERATED ALWAYS AS (AI.EMBED(...))` + `CREATE VECTOR INDEX (... OPTIONS(index_type='TREE_AH'))` + hybrid `VECTOR_SEARCH(..., lexical_search_columns => [...])` |
| **`TabFM 1.1` (`AI.PREDICT` / `AI.EVALUATE`)** | `04.3`, `09.3` | `CREATE MODEL ... OPTIONS(model_type='BOOSTED_TREE_CLASSIFIER')` + `ML.EVALUATE` / `ML.PREDICT` on identical split |
| **`AI.CAUSAL_EFFECT`** | `04.4` | `CONTRIBUTION_ANALYSIS` (`ML.GET_INSIGHTS`) + `AI.KEY_DRIVERS(..., interest_label_col => '...')` |
| **`TimesFM 2.5` & `TimesFM 3.0` (`AI.FORECAST`, `AI.DETECT_ANOMALIES`)** | `05.1`, `05.2`, `09.3` | `ARIMA_PLUS` / `ARIMA_PLUS_XREG` + `ML.FORECAST` + `ML.DETECT_ANOMALIES` + `ML.EXPLAIN_FORECAST` |
| **Specialized Forms Beyond `AI.PARSE_DOCUMENT`** | `02.2`, `02.4` | `ML.PROCESS_DOCUMENT` backed by `REMOTE_SERVICE_TYPE = 'CLOUD_AI_DOCUMENT_V1'` |

## 3. Interactive 5-Tab `BigQuery AI Showcase Studio` Walkthrough (`127.0.0.1:8091`)

Launch the loopback FastAPI + static SPA showcase during kickoff, architecture recaps, and capstone demos. VS Code Remote SSH automatically forwards port `8091` when the startup URL prints to stdout.

```bash
# Start Showcase Studio strictly on 127.0.0.1:8091 (override with BQ_AI_STUDIO_PORT if needed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python -m studio.app

# Verify health endpoint from a second terminal (always /api/health or /health)
curl -s http://127.0.0.1:8091/api/health
```

- **Live vs. Offline Mode Badge:** When valid GCP credentials are present, the top bar displays **`LIVE BIGQUERY`** (with masked project ID such as `my-***id`) and runs parameterized read-only SQL guarded by `>= 50 MiB` caps. When unauthenticated, it gracefully switches to a clearly badged **`OFFLINE PREVIEW`** backed exclusively by `studio/preview_fixtures.py` (never imported by lesson scripts).
- **Recommended 10-Minute Live Demo Flow:**
  1. **Tab 1 (`SQL & Pipe Playground`):** Run `AI.TRANSLATE` + `AI.CLASSIFY` + pipe syntax (`|>`) on retail reviews and inspect the pre-flight token & cost estimate.
  2. **Tab 2 (`Document Explorer`):** Inspect `layout-v1` vs. `raw-docai` chunking on `sec_10k_acme_q4.pdf`, then submit an `http://169.254.169.254/...` URI to demonstrate deterministic HTTP `422` SSRF & GCS allowlist rejection.
  3. **Tab 3 (`Hybrid Search + AI.RANK`):** Contrast Stage 1 bi-encoder `VECTOR_SEARCH` top-50 candidates against Stage 2 cross-encoder `AI.RANK` top-5 reranked passages.
  4. **Tab 4 (`Foundation ML & Forecasting`):** Compare `TabFM 1.1` vs. `BOOSTED_TREE_CLASSIFIER`, inspect `TimesFM 3.0` multivariate covariate bands, and review `AI.CAUSAL_EFFECT` lift.
  5. **Tab 5 (`Safety Gate & ADK 2.x Workflow`):** Submit a banking narrative containing both synthetic PII (`555-0199`, `user@example.com`) and a prompt-injection string to prove **Cloud DLP v2 de-identifies FIRST** and **Regional Model Armor blocks SECOND**, then inspect the compiled ADK 2.x `Workflow` graph preview.

## 4. Pacing Schedules (1-Day Executive, 3-Day Intensive & 5-Day Deep-Dive)

### 4.1 1-Day Executive & Architect Showcase (`7 Hours`)

| Time Block | Focus | Live Demos & Artifacts |
| :---: | :--- | :--- |
| `09:00–10:00` | Warehouse-Native AI Strategy, FinOps & Studio Kickoff | `00_setup_and_bigquery_ai_compass.ipynb`, [Architecture 00](./architectures/00_gold_standard_workshop_blueprint.md), Showcase Studio (`:8091`) |
| `10:00–11:30` | Managed GenAI SQL, Pipe Syntax & Unstructured Document AI | [Deck 01](./slides/01_genai_sql_multimodal_and_rag_deck.md), Demos `01.2`, `01.3`, `02.2` (`AI.PARSE_DOCUMENT` -> `AI.CHUNK_DOCUMENT`) |
| `11:30–12:30` | Two-Stage Multimodal PDF RAG (`VECTOR_SEARCH` -> `AI.RANK`) | Demo `03.4` & `03.5` + Showcase Studio Tab 3 |
| `13:30–15:00` | BQML `TRANSFORM`, `TabFM 1.1`, `TimesFM 3.0` & BigFrames | [Deck 02](./slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md), Demos `04.3`, `05.2`, `06.4` + Studio Tab 4 |
| `15:15–16:30` | Safety Gates (DLP -> Model Armor), Managed MCP & ADK 2.x Capstone | [Deck 03](./slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md), Demos `08.4`, `09.2`, `09.3/grade.py` + Studio Tab 5 |
| `16:30–17:00` | Q&A & Live Zero-Orphan Teardown | `infra/teardown_bigquery_ai.py --all` (`remaining_active: 0`) |

### 4.2 3-Day Intensive Engineering Delivery (`8 Hours / Day`)

| Day | Time Block | Modules & Lessons | Primary Presentation & Hub Companions |
| :---: | :---: | :--- | :--- |
| **Day 1** | `09:00–10:00` | **Module 00:** Compass, Pre-Flight, Terraform & Studio `:8091` | [Architecture 00](./architectures/00_gold_standard_workshop_blueprint.md), [Deck 01](./slides/01_genai_sql_multimodal_and_rag_deck.md) |
| **Day 1** | `10:00–12:30` | **Module 01:** `01_generative_ai_and_managed_sql` (`01.1`–`01.4`) | [Lecture 01](./lectures/01_generative_ai_and_managed_sql.md), [Cheatsheet 01](./cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) |
| **Day 1** | `13:30–15:30` | **Module 02:** `02_unstructured_and_multimodal_processing` (`02.1`–`02.4`) | [Lecture 02](./lectures/02_unstructured_multimodal_and_document_intelligence.md), [Cheatsheet 02](./cheatsheets/02_unstructured_objectref_and_docai_reference.md) |
| **Day 1** | `15:30–17:30` | **Module 03:** `03_embeddings_vector_search_and_rag` (`03.1`–`03.5`) | [Lecture 03](./lectures/03_embeddings_ai_indexes_vector_search_and_rag.md), [Cheatsheet 03](./cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) |
| **Day 2** | `09:00–12:30` | **Module 04:** `04_bigquery_ml_and_foundation_models` (`04.1`–`04.5`) | [Deck 02](./slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md), [Lecture 04](./lectures/04_bigquery_ml_and_tabfm_foundation_models.md), [Cheatsheet 04](./cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) |
| **Day 2** | `13:30–15:30` | **Module 05:** `05_time_series_forecasting_and_anomalies` (`05.1`–`05.4`) | [Lecture 05](./lectures/05_time_series_timesfm3_and_anomaly_detection.md), [Architecture 05](./architectures/05_timesfm3_multivariate_and_arima_adr.md) |
| **Day 2** | `15:30–17:30` | **Module 06:** `06_bigquery_dataframes_bigframes` (`06.1`–`06.4`) | [Lecture 06](./lectures/06_bigquery_dataframes_bigframes_python.md), [Cheatsheet 05](./cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md) |
| **Day 3** | `09:00–11:15` | **Module 07:** `07_notebooks_lakehouse_and_graph_bridges` (`07.1`–`07.3`) | [Deck 03](./slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md), [Lecture 07](./lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) |
| **Day 3** | `11:15–14:30` | **Module 08:** `08_mlops_governance_and_safety_gates` (`08.1`–`08.4`) | [Lecture 08](./lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md), [Cheatsheet 06](./cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) |
| **Day 3** | `14:30–17:00` | **Module 09:** `09_agentic_bigquery_mcp_and_capstone` (`09.1`–`09.3` + `grade.py`) | [Lecture 09](./lectures/09_agentic_bigquery_mcp_skills_and_capstone.md), [Cheatsheet 07](./cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) |
| **Day 3** | `17:00–17:30` | **Deterministic Zero-Orphan Teardown & Retrospective** | `teardown_bigquery_ai.py --all` -> `remaining_active: 0`, `terraform destroy` |

### 4.3 5-Day Deep-Dive Cohort Delivery (`6 Hours / Day` with Exercise Sprints)

- **Day 1 (`Modules 00–02`):** Bootstrap Terraform + fixtures, complete `01.1`–`01.4` and `02.1`–`02.4` exercises including persistent `LANGUAGE python` UDFs and Document AI `raw-docai` chunking.
- **Day 2 (`Modules 03–04`):** Build `03.1`–`03.5` two-stage multimodal PDF RAG with `AI.RANK`, then complete Classical BQML (`04.1`–`04.2`) and `TabFM 1.1` benchmarking (`04.3`).
- **Day 3 (`Modules 04.4–05`):** Complete XAI, `AI.KEY_DRIVERS`, `AI.CAUSAL_EFFECT`, unsupervised/ONNX import (`04.4`–`04.5`), and full `TimesFM 2.5`/`3.0` + `ARIMA_PLUS_XREG` + `ML.DETECT_CHANGE_POINTS` (`05.1`–`05.4`).
- **Day 4 (`Modules 06–07`):** Complete all `bigframes==2.54.0` labs (`06.1`–`06.4` using `bbq.obj` + `bbq.ai` + `bigframes.ml`) plus Colab Enterprise, BigLake, Spark Stored Procedures, and GraphRAG bridges (`07.1`–`07.3`).
- **Day 5 (`Modules 08–09` & Teardown):** Complete feature serving, Model Registry, skew/drift monitoring, DLP -> Model Armor safety gates (`08.1`–`08.4`), Managed BigQuery MCP + Agent Skills (`09.1`–`09.2`), earn `SCORE: 100/100` on `09.3/grade.py`, and execute zero-orphan teardown.

## 5. Complete Layer-1 Reference Hub Directory

| Hub | Index & Files |
| :--- | :--- |
| **Theoretical Lectures** | [Lectures Hub](./lectures/README.md) · [01](./lectures/01_generative_ai_and_managed_sql.md) · [02](./lectures/02_unstructured_multimodal_and_document_intelligence.md) · [03](./lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [04](./lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [05](./lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [06](./lectures/06_bigquery_dataframes_bigframes_python.md) · [07](./lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [08](./lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [09](./lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) |
| **Architecture ADRs** | [Architectures Hub](./architectures/README.md) · [00](./architectures/00_gold_standard_workshop_blueprint.md) · [01](./architectures/01_genai_sql_and_model_routing_adr.md) · [02](./architectures/02_unstructured_objectref_and_docai_adr.md) · [03](./architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [04](./architectures/04_bqml_transform_and_tabfm_adr.md) · [05](./architectures/05_timesfm3_multivariate_and_arima_adr.md) · [06](./architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [07](./architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [08](./architectures/08_mlops_dlp_before_model_armor_adr.md) · [09](./architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) |
| **Engineering Cheatsheets** | [Cheatsheets Hub](./cheatsheets/README.md) · [01](./cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [02](./cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [03](./cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [04](./cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [05](./cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md) · [06](./cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [07](./cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) |
| **Marp Slide Decks** | [Slides Hub](./slides/README.md) · [Deck 01 (M00–M03)](./slides/01_genai_sql_multimodal_and_rag_deck.md) · [Deck 02 (M04–M06)](./slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md) · [Deck 03 (M07–M09)](./slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md) |
| **Official Documentation Hub** | [Master Reference Index (`references/README.md`)](./references/README.md) covering the complete BigQuery AI, BQML, Vector Search, BigFrames, Lakehouse, and Managed MCP documentation catalog |

## 6. Classroom Troubleshooting Matrix (Empirically Verified Failure Modes)

| Symptom / Error | Root Cause | Immediate Fix |
| :--- | :--- | :--- |
| **`RefreshError` / `invalid_rapt` during preflight** | Expired Google Cloud ADC or Argolis reauthentication token | Run `gcloud auth application-default login` (and `gcloud auth login`), then re-run `verify_gcp_preflight()`. |
| **`connection_id => 'DEFAULT'` rejected** | Forbidden legacy connection literal | Omit `connection_id` for user credentials or pass `'${PROJECT_ID}.US.bq_ai_conn'`. |
| **2-arg `AI.IF('prompt', col)` or `AI.SCORE('rubric', col)` fails** | Managed operators require a single `STRUCT` tuple input | Wrap prompt + column inside parentheses: `AI.IF(('Prompt: ', col))` / `AI.SCORE(('Rubric: ', col))`. |
| **`Named argument query not found` on `AI.RANK`** | `AI.RANK` uses **positional** 2nd & 3rd arguments | Call `AI.RANK(TABLE candidates, 'content', 'query text', top_n => 5)` with `LIMIT <= 50` upstream. |
| **`CREATE TEMP FUNCTION ... LANGUAGE python` fails** | BigQuery does not support temporary Python UDFs | Use persistent dataset-scoped `CREATE OR REPLACE FUNCTION \`project.dataset.fn\`(...) LANGUAGE python ...`. |
| **`No generation expression found for column_to_search` on `AI.SEARCH`** | Target table lacks an autonomous `AI.EMBED` column or `CREATE AI INDEX` | Add `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` or `CREATE AI INDEX`, or use `VECTOR_SEARCH`. |
| **`AI.PARSE_DOCUMENT` unsupported region or `AI.CHUNK_DOCUMENT` schema error** | Region is `europe-west2` / `europe-west6`, or input used default `layout-v1` instead of `raw-docai` | Run in `US` or supported EU region; pass `options => JSON '{"schema": "raw-docai"}'` aliased `AS parsed_document`. |
| **Wrong named argument on `AI.KEY_DRIVERS`, `AI.CAUSAL_EFFECT`, or `ML.DETECT_CHANGE_POINTS`** | Outdated parameter names (`is_test_col`, `intervention_start_time`, `time_series_timestamp_col`) | Use verified locks: `interest_label_col` (`AI.KEY_DRIVERS`), `intervention_timestamp` (`AI.CAUSAL_EFFECT`), `data_col` & `timestamp_col` (`ML.DETECT_CHANGE_POINTS`). |
| **`AttributeError: bigframes.pandas has no attribute BigQueryOptions` or `Series.blob`** | `bigframes==2.54.0` exports `BigQueryOptions` from top-level `bigframes`, and `_BlobAccessor` is internal | Import `from bigframes import BigQueryOptions` and use `bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator`. |
| **MCP `403 PERMISSION_DENIED` or `ModelArmor` endpoint error** | Missing `roles/mcp.toolUser` or calling global Model Armor instead of regional REP | Grant `roles/mcp.toolUser` + `roles/bigquery.jobUser`; target `modelarmor.us-central1.rep.googleapis.com`. |

## 7. Pedagogical Delivery Notes & Teaching the Math

- **Keep Every Formula Tied to an Engineering Knob:** Every lesson `README.md` starts with `## 🧠 Intuition First` (*What it does*, *Why you care*, *Knob to turn*, 1–5 lines of Python/NumPy, and a worked example). Point participants wanting multi-step derivations to [`learning/00-math-for-ai/concept_index.md`](../../learning/00-math-for-ai/concept_index.md) and the companion primers ([`02_calculus_for_learning.ipynb`](../../learning/00-math-for-ai/02_calculus_for_learning.ipynb), [`03_probability_and_information.ipynb`](../../learning/00-math-for-ai/03_probability_and_information.ipynb), [`04_statistics_for_evaluation.ipynb`](../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [`05_linear_algebra_for_embeddings.ipynb`](../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb), [`07_vectorized_vs_row_based_processing.ipynb`](../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [`09_distributed_aggregation_and_parallelism.ipynb`](../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)).
- **Parallel Safety in Classroom Runs:** Remind participants that `demo.py` namespaces live DDL objects with `demo_` and `solution.py` uses `solution_`, preventing collisions when verifying exercises.
- **Anti-Cheater Capstone Briefing (`09.3`):** Explain all five rubric gates (`R1`–`R5`, 20 points each) up front: students must wire a genuine ADK `2.15.0` graph `Workflow` (zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`), enforce **Cloud DLP v2 strictly before Regional Model Armor**, keep read-only MCP allowlists intact, and verify `SCORE: 100/100` via `09.3/grade.py --offline` before running live.

## 8. Deterministic Post-Class Teardown Checklist (`remaining_active: 0`)

Execute this teardown sequence at the end of every cohort so zero cloud resources remain billable:

```bash
# 1. Inspect ledger-tracked active resources offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run

# 2. Tear down all tracked BigQuery tables/models/indexes, GCS prefixes, DLP & Regional Model Armor templates
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py \
  --project my-project-id --all

# 3. Confirm plain-text summary line prints: remaining_active: 0
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run

# 4. Destroy Terraform-managed workshop dataset, bucket, connection, and DLP template
terraform -chdir=workshops/bigquery-ai-ml-bigframes/infra destroy -auto-approve \
  -var="project_id=my-project-id"
```

## 9. Rendering Marp Slide Decks

```bash
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/01_genai_sql_multimodal_and_rag_deck.md -o /tmp/bq_ai_deck01.html
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md -o /tmp/bq_ai_deck02.html
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md -o /tmp/bq_ai_deck03.html
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
