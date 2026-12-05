# ADR 08: Regulated MLOps, Point-in-Time Feature Serving, Drift Monitoring, and DLP-Before-Model-Armor Safety Gates

**Status:** Accepted
**Module Scope:** [`08_mlops_governance_and_safety_gates`](../08_mlops_governance_and_safety_gates/) (`08.1`–`08.4`) — Regulated Banking and Platform Engineering
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 08](../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) | [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md)

## Context and Architectural Problem

Regulated banking institutions deploying credit models and generative AI assistants face strict audit requirements from risk committees and regulators. Four failure modes routinely block production sign-off:

1. **Point-in-Time Feature Leakage:** Joining a loan application table to the latest customer balance snapshot instead of the exact historical feature state at application time leaks post-default balances into training features.
2. **Silent Serving Skew, Feature Drift, and Stale Vector Indexes:** Upstream schema changes, macroeconomic shifts, or bulk table inserts drop `VECTOR INDEX` / `AI INDEX` `coverage_percentage` silently unless automated validation (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`, and index metadata queries) triggers continuous retraining.
3. **Safety Gate Inversion (Model Armor Before Cloud DLP):** Sending raw customer narratives containing SSNs, account numbers, or emails directly to Model Armor or Gemini logs raw PII into safety telemetry before redaction.
4. **Global Endpoint and Project Floor Mutations:** Calling Regional Model Armor without its regional REP endpoint (`modelarmor.{region}.rep.googleapis.com`) fails regional residency rules, while mutating project-wide Model Armor floor settings breaks unrelated workloads sharing the GCP project.

## Decision

Standardize Module `08` on point-in-time feature governance, Vertex AI Model Registry lifecycle management, quantitative TFDV/index monitoring, and an invariant **Cloud DLP v2 strictly BEFORE Regional Model Armor** defense-in-depth pipeline:

1. **Point-in-Time Feature Serving and RLS:** Construct training sets strictly with `ML.FEATURES_AT_TIME` and `ML.ENTITY_FEATURES_AT_TIME` over timestamped banking feature tables, enforce BigQuery Row-Level Security (RLS) on feature tables (`using-row-level-security-with-features`), share reusable preprocessing via `TRANSFORM_ONLY` models, and sync BigQuery feature views to Vertex AI `FeatureOnlineStore` for millisecond online lookup (bridging to [Agent Platform MLOps](../../agent-platform-mlops/)).
2. **Vertex Model Registry Aliases and Portable Export:** Register production BQML models with `MODEL_REGISTRY = 'VERTEX_AI'` and immutable promotion aliases (`VERTEX_AI_MODEL_VERSION_ALIASES = ['challenger']` -> `['champion']`). Support both batch `ML.PREDICT` inside BigQuery and low-latency online serving via `EXPORT MODEL` (preserving `/transform` SavedModel preprocessing) on Vertex AI Endpoints with `ScaleToZeroSpec` or shared `DeploymentResourcePool`.
3. **Skew, Drift, TFDV, and Index Health Monitoring:** Run `ML.VALIDATE_DATA_SKEW` (training vs. serving), `ML.VALIDATE_DATA_DRIFT` (serving window $t-1$ vs. $t$), `ML.TFDV_DESCRIBE`, and `ML.TFDV_VALIDATE` on scheduled windows (see [probability and divergence foundations](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) and [guardrails and LLMOps](../../../learning/18-guardrails-security-and-llmops/)), and alert on `INFORMATION_SCHEMA.VECTOR_INDEXES` / `AI_INDEXES` `coverage_percentage` drops and `BigQueryAuditMetadata.VectorIndex*` audit events.
4. **Mandatory Safety Gate Ordering (Cloud DLP v2 BEFORE Regional Model Armor):**
   - **Stage 1 — Cloud DLP v2 (`google-cloud-dlp`):** Inspect and de-identify user prompts, unstructured documents, and non-`dict` tool outputs (serialized safely before screening) using regional template `bq-ai-workshop-dlp-deid`. Count findings strictly via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`.
   - **Stage 2 — Regional Model Armor (`google-cloud-modelarmor`):** Route the already-redacted payload to `modelarmor.{region}.rep.googleapis.com` using hyphenated AIP-122 template `bq-ai-workshop-ma-guard` for both `sanitizeUserPrompt` and `sanitizeModelResponse`. Handle `NotFound` and `InvalidArgument` gracefully without ever mutating project-wide floor settings (bridging to [Model Armor Workshop](../../model-armor/)).
5. **Knowledge Catalog Governance and Continuous Training:** Attach Dataplex Knowledge Catalog lineage and governance aspects (`google-cloud-dataplex`) with retry + `INFORMATION_SCHEMA` fail-closed guards, and select the right Continuous Training orchestrator (Scheduled Queries vs. Dataform `SQLX` vs. Spark vs. Vertex AI Pipelines KFP v2).

## Mandatory Safety Gate and MLOps Control Topology

```mermaid
flowchart TB
    subgraph Features["1. Point-in-Time Features and Governance"]
        FT["Timestamped Banking Feature Tables plus RLS"]
        PIT["ML.FEATURES_AT_TIME and ML.ENTITY_FEATURES_AT_TIME"]
        FOS["Vertex AI FeatureOnlineStore - Online Millisecond Lookup"]
        KC["Dataplex Knowledge Catalog - Lineage and Aspects"]
    end

    subgraph Lifecycle["2. Model Registry and Drift Monitoring"]
        MR["Vertex AI Model Registry - champion and challenger Aliases"]
        EX["EXPORT MODEL with /transform -> Vertex Endpoint ScaleToZeroSpec"]
        MON["ML.VALIDATE_DATA_SKEW, DRIFT, TFDV, and Index coverage_percentage"]
        CT["Continuous Training - Scheduled Queries, Dataform SQLX, or KFP v2"]
    end

    subgraph Safety["3. Mandatory Safety Gate Order - DLP Before Model Armor"]
        IN["Prompt or Unstructured Banking Narrative"]
        DLP["Stage 1 - Cloud DLP v2 bq-ai-workshop-dlp-deid"]
        MAP["Stage 2 - Regional Model Armor sanitizeUserPrompt"]
        LLM["BigQuery AI SQL or Vertex Gemini Model"]
        MAR["Stage 3 - Regional Model Armor sanitizeModelResponse"]
        OUT["Audited SafetyVerdict and Response"]
    end

    FT --> PIT
    PIT --> MR
    FT --> FOS
    FT --> KC
    MR --> EX
    MR --> MON
    MON -->|"Threshold Breach"| CT
    CT --> MR
    IN --> DLP
    DLP -->|"Redacted Text Only"| MAP
    MAP -->|"MATCH_NOT_FOUND"| LLM
    LLM --> MAR
    MAR --> OUT
```

## Safety Gate Sequence (Prompt + Non-Dict Tool Output)

```mermaid
sequenceDiagram
    autonumber
    participant App as "Banking AI Service or Agent"
    participant Safe as "bq_ai_lab.safety.screen_text_dlp_then_model_armor"
    participant DLP as "Cloud DLP v2 - bq-ai-workshop-dlp-deid"
    participant MA as "Regional Model Armor REP - bq-ai-workshop-ma-guard"
    participant BQ as "BigQuery AI / Gemini"

    App->>Safe: "Submit user prompt or Pydantic/list tool output"
    Safe->>Safe: "Serialize non-dict payloads deterministically"
    Safe->>DLP: "deidentify_content(template=bq-ai-workshop-dlp-deid)"
    DLP-->>Safe: "redacted_text + nested transformation_summaries count"
    Safe->>MA: "sanitize_user_prompt(redacted_text) at modelarmor.us-central1.rep.googleapis.com"
    alt MATCH_FOUND
        MA-->>Safe: "Block prompt injection or jailbreak"
        Safe-->>App: "SafetyVerdict(allowed=False, stage='model_armor_block')"
    else MATCH_NOT_FOUND
        MA-->>Safe: "Allow sanitized text"
        Safe->>BQ: "Execute guarded query or generation"
        BQ-->>Safe: "Raw model output"
        Safe->>MA: "sanitize_model_response(model_output)"
        MA-->>Safe: "Response verdict"
        Safe-->>App: "SafetyVerdict(allowed=True, audit_trace=[...])"
    end
```

## Continuous Training Orchestration Decision Matrix

The table compares the four Continuous Training (CT) orchestrators covered in Lesson `08.4`.

| Orchestrator | Primary Authoring Surface | Dependency Graph and Testing | Cross-Service Steps (Vertex/DLP/GCS) | Best Production Fit |
| :--- | :--- | :--- | :--- | :--- |
| **BigQuery Scheduled Queries** | Single SQL script + cron schedule | None (single-step script) | Limited to SQL statements | Lightweight nightly `ML.VALIDATE_DATA_DRIFT` checks or view refreshes |
| **Dataform (`SQLX`)** | Version-controlled SQLX assertions and incremental tables | Full SQL DAG, built-in assertions, git CI/CD | BigQuery SQL + BQML `CREATE MODEL` + `ML.EVALUATE` | SQL-centric BQML feature tables, skew checks, and scheduled retraining |
| **Managed Spark / Spark Procedures** | PySpark / Scala jobs | Job-level orchestration | Lakehouse Iceberg/Delta + BigQuery + GCS | Heavy feature engineering or distributed GPU training feeding BQML/Vertex |
| **Vertex AI Pipelines (`KFP v2`)** | Typed Python components | Full multi-cloud DAG, artifact lineage, conditional gates | BQML, Vertex Registry aliases, Endpoints, DLP, Model Armor, alerts | Regulated banking CT requiring champion/challenger promotion approvals |

## Reference SQL Patterns (Point-in-Time Features, Registry, Drift)

```sql
-- 1. Point-in-time feature join preventing lookahead leakage
SELECT *
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `my-project-id.bq_ai_workshop.banking_customer_features`,
  (
    SELECT customer_id AS entity_id, application_ts AS feature_timestamp, default_flag
    FROM `my-project-id.bq_ai_workshop.banking_loan_applications`
  ),
  num_rows => 1,
  ignore_feature_nulls => TRUE
);

-- 2. Register BQML model in Vertex AI Model Registry with version alias
CREATE OR REPLACE MODEL `my-project-id.bq_ai_workshop.banking_credit_v2`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['default_flag'],
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq-ai-banking-credit',
  vertex_ai_model_version_aliases = ['challenger']
) AS
SELECT * FROM `my-project-id.bq_ai_workshop.banking_training_pit`;

-- 3. Detect training-serving skew and serving-to-serving drift
SELECT *
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `my-project-id.bq_ai_workshop.banking_credit_v2`,
  TABLE `my-project-id.bq_ai_workshop.banking_serving_window`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
);
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Running Model Armor Before Cloud DLP v2:** Leaks raw SSNs and account numbers into Model Armor inspection logs before de-identification. Always invoke `bq_ai_lab.safety.screen_text_dlp_then_model_armor()`, which enforces `dlp_call_seq < ma_call_seq`.
2. **Anti-Pattern — Using Underscores in Regional Model Armor or DLP Template IDs:** Violates AIP-122 naming conventions and triggers `InvalidArgument` errors on regional endpoints. Use lowercase hyphenated IDs (`bq-ai-workshop-dlp-deid`, `bq-ai-workshop-ma-guard`).
3. **Anti-Pattern — Mutating Project-Wide Model Armor Floor Settings During Tests:** Alters safety enforcement for every service in the GCP project. Scope all workshop policies strictly to dedicated regional templates and clean them up through `bq_ai_lab.teardown`.

## Module 08 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `08.1_point_in_time_features_and_online_serving` | `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, RLS with features, `TRANSFORM_ONLY`, Vertex `FeatureOnlineStore` |
| `08.2_vertex_model_registry_aliases_and_export` | `MODEL_REGISTRY='VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES`, `EXPORT MODEL` (`/transform`), batch vs. online endpoints |
| `08.3_skew_drift_tfdv_and_ai_index_monitoring` | `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`/`VALIDATE`, vector/AI index `coverage_percentage` and audit logs |
| `08.4_dlp_model_armor_safety_gates_and_ct_orchestration` | Mandatory Cloud DLP v2 -> Regional Model Armor pipeline, Knowledge Catalog lineage, RLS/CLS, CT orchestration |

## Official Documentation References

- [Feature Serving and Point-in-Time Lookups](https://docs.cloud.google.com/bigquery/docs/feature-serving)
- [ML.FEATURES_AT_TIME Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-time)
- [ML.ENTITY_FEATURES_AT_TIME Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-entity-feature-time)
- [Row-Level Security with Feature Serving](https://docs.cloud.google.com/bigquery/docs/using-row-level-security-with-features)
- [Manage BigQuery ML Models in Vertex AI Model Registry](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex)
- [Export Models from BigQuery ML](https://docs.cloud.google.com/bigquery/docs/exporting-models)
- [Model Monitoring Overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview)
- [ML.VALIDATE_DATA_SKEW Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew)
- [ML.VALIDATE_DATA_DRIFT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift)
- [Scan BigQuery Data with Sensitive Data Protection (DLP)](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp)
- [Use Knowledge Catalog with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-knowledge-catalog)
- [ML Pipelines Overview](https://docs.cloud.google.com/bigquery/docs/ml-pipelines-overview)
