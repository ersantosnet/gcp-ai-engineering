# Lecture 08: MLOps, Point-in-Time Feature Serving, Drift Monitoring, and Safety Gates

**Module Alignment:** [`08_mlops_governance_and_safety_gates`](../08_mlops_governance_and_safety_gates/) (Lessons `08.1` through `08.4`)
**Industry Vertical:** Regulated Banking and Platform Engineering (`banking_customer_narratives_pii`, credit feature snapshots, model registry aliases)
**Runtime Contract:** Google Cloud BigQuery (`US`), Vertex AI Model Registry & `FeatureOnlineStore`, Cloud DLP v2 (`google-cloud-dlp==3.40.0`), Regional Model Armor (`google-cloud-modelarmor==0.7.5`, `modelarmor.{region}.rep.googleapis.com`), Dataplex Knowledge Catalog (`google-cloud-dataplex==2.22.0`)
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 08](../architectures/08_mlops_dlp_before_model_armor_adr.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Agent Platform MLOps](../../agent-platform-mlops/) · [Model Armor Workshop](../../model-armor/)

## Engineering Problem

Deploying credit underwriting models and generative customer-service assistants inside a regulated bank exposes four failure modes that never show up in offline Jupyter prototypes:

1. **Temporal Feature Leakage During Training:** Joining a historical loan application table to the current customer balance snapshot leaks post-default delinquencies backward into training rows, inflating offline AUC while collapsing online approval accuracy.
2. **Silent Serving Skew, Feature Drift, and Stale Vector Indexes:** Upstream core-banking schema changes or rapid macroeconomic shifts alter feature distributions, and heavy inserts without background index refreshes drag `VECTOR INDEX` or `AI INDEX` `coverage_percentage` down silently—degrading search recall and model calibration without raising an exception.
3. **PII Exposure Before Safety Screening:** Sending raw banking customer narratives containing Social Security Numbers, credit card numbers, or emails straight to Model Armor or Gemini writes unredacted sensitive data into model-screening telemetry before de-identification occurs.
4. **Configuration and Residency Hazards:** Calling Regional Model Armor on a global hostname instead of its regional REP endpoint (`modelarmor.{region}.rep.googleapis.com`), using underscore template IDs that violate AIP-122 hyphenation rules, or mutating project-wide Model Armor floor settings breaks multi-tenant environments and regulatory data residency.

Module `08` builds a complete production control plane: point-in-time feature serving with Row-Level Security (`08.1`), Vertex AI Model Registry promotion aliases and portable `EXPORT MODEL` serving (`08.2`), statistical skew/drift/TFDV and index health monitoring (`08.3`), and mandatory **Cloud DLP v2 strictly BEFORE Regional Model Armor** plus Knowledge Catalog lineage and Continuous Training orchestration (`08.4`).

## Core Mental Model

Production AI governance operates as two interlocking closed loops: an **ML Lifecycle Loop** (point-in-time features -> registered `challenger`/`champion` models -> skew/drift/index monitors -> automated Continuous Training) and an **Inline Safety Gate Loop** (every prompt, document, and non-`dict` tool output passes through Cloud DLP v2 redaction first, then Regional Model Armor prompt screening, then BigQuery/Gemini execution, then Regional Model Armor response screening).

```mermaid
flowchart TB
    subgraph FeaturePlane["1. Point-in-Time Features and Catalog Lineage"]
        FT["Banking Feature Tables with Row-Level Security"]
        PIT["ML.FEATURES_AT_TIME and ML.ENTITY_FEATURES_AT_TIME"]
        FOS["Vertex AI FeatureOnlineStore - Low-Latency Serving"]
        KC["Dataplex Knowledge Catalog - Lineage and Aspects"]
    end

    subgraph RegistryAndMonitor["2. Vertex Registry, Serving, and Drift Loop"]
        REG["Vertex AI Model Registry - challenger and champion Aliases"]
        EXP["EXPORT MODEL with /transform -> Vertex Endpoint ScaleToZeroSpec"]
        MON["ML.VALIDATE_DATA_SKEW, DRIFT, ML.TFDV_VALIDATE, Index coverage_percentage"]
        CT["Continuous Training - Scheduled Queries, Dataform SQLX, Spark, KFP v2"]
    end

    subgraph SafetyPlane["3. Mandatory Safety Gate - Cloud DLP v2 Before Model Armor"]
        RAW["Banking Narrative or Agent Tool Output"]
        DLP["Stage 1 - Cloud DLP v2 bq-ai-workshop-dlp-deid"]
        MAP["Stage 2 - Regional Model Armor sanitizeUserPrompt"]
        EXEC["BigQuery AI SQL or Vertex Gemini Inference"]
        MAR["Stage 3 - Regional Model Armor sanitizeModelResponse"]
        VER["Audited SafetyVerdict and Trace"]
    end

    FT --> PIT
    PIT --> REG
    FT --> FOS
    FT --> KC
    REG --> EXP
    REG --> MON
    MON -->|"Drift Breach"| CT
    CT --> REG
    RAW --> DLP
    DLP -->|"Redacted Only"| MAP
    MAP -->|"MATCH_NOT_FOUND"| EXEC
    EXEC --> MAR
    MAR --> VER
```

## Intuition First

Two statistical distances power BigQuery's skew/drift monitors, and one strict ordering invariant governs regulated AI safety.

### Jensen-Shannon Divergence and $L_{\infty}$ Distance (`ML.VALIDATE_DATA_SKEW` / `DRIFT`)

- **What it does:** Compares two feature distributions—training vs. serving (`ML.VALIDATE_DATA_SKEW`) or consecutive serving windows (`ML.VALIDATE_DATA_DRIFT`)—using **Jensen-Shannon Divergence (JSD)** for numerical features and **$L_{\infty}$ (Chebyshev) distance** for categorical features.
- **Why you care:** Unlike asymmetric KL divergence (which explodes to $\infty$ when a serving bin has zero training mass), JSD is symmetric, always finite, and bounded on $[0, \ln 2]$ (or $[0, 1]$ in base-2 logs), making fixed alert thresholds (`0.2`–`0.3`) reliable in automated Continuous Training gates. Similarly, $L_{\infty}(P, Q) = \max_c |P(c) - Q(c)|$ catches a sudden spike in a single new category or `NULL` bucket immediately.
- **Knob to turn:** Configure `categorical_default_threshold` and `numerical_default_threshold` inside `ML.VALIDATE_DATA_SKEW` and `ML.VALIDATE_DATA_DRIFT` (default `0.3`, tighten to `0.15`–`0.20` for regulated underwriting features).
- **Formula:**
  $$\text{JSD}(P \Vert Q) = \frac{1}{2} D_{\text{KL}}(P \Vert M) + \frac{1}{2} D_{\text{KL}}(Q \Vert M), \quad M = \frac{P + Q}{2}, \quad L_{\infty}(P, Q) = \max_{c} |P(c) - Q(c)|$$
- **Python intuition:**
  ```python
  import numpy as np
  p = np.array([0.50, 0.35, 0.15])
  q = np.array([0.20, 0.35, 0.45])
  m = 0.5 * (p + q)
  jsd_bits = float(0.5 * np.sum(p * np.log2(p / m)) + 0.5 * np.sum(q * np.log2(q / m)))  # 0.111
  l_inf = float(np.max(np.abs(p - q)))  # 0.300 -> triggers 0.20 categorical drift alert
  ```
- **Go deeper:** [Probability and information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [LLMOps lifecycle (`18/05`)](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)

### Mandatory DLP-Before-Model-Armor Ordering Invariant

- **What it does:** Runs Cloud DLP v2 (`deidentify_content`) to replace sensitive PII entities (SSNs, phone numbers, synthetic `@example.com` emails, account IDs) strictly before submitting text to Regional Model Armor (`sanitize_user_prompt`).
- **Why you care:** Running Model Armor first exposes raw PII to external safety telemetry logs, whereas running DLP first ensures Model Armor only ever sees redacted placeholders while still detecting prompt injections, jailbreaks, hate speech, and malicious URLs embedded around the redacted tokens.
- **Knob to turn:** Centralize all screening through `bq_ai_lab.safety.screen_text_dlp_then_model_armor()`, which serializes non-`dict` payloads (lists, Pydantic models), records live DLP finding counts from `resp.overview.transformation_summaries`, and guarantees `dlp_call_seq < ma_call_seq`.
- **Python intuition:**
  ```python
  # Live Cloud DLP v2 nested finding count extraction (exact SDK structure)
  dlp_count = sum(
      res.count
      for summary in (resp.overview.transformation_summaries if resp.overview else [])
      for res in summary.results
  )
  ```
- **Go deeper:** [Threat model for LLM apps (`18/01`)](../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) · [Prompt injection lab (`18/02`)](../../../learning/18-guardrails-security-and-llmops/02_prompt_injection_lab.ipynb) · [Scale on GCP Model Armor (`18/06`)](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

### Worked Example: Point-in-Time Join Preventing Delinquency Leakage

Consider Customer `C-401` who applied for a credit line on `2026-08-01` (`balance = 4,200`, `delinquencies = 0`), then missed a payment on `2026-09-15` (`delinquencies = 1`), and defaulted on `2026-10-01`.

| Join Strategy | Feature Timestamp Used | `delinquencies` Joined to `2026-08-01` Application | Verdict |
| :--- | :---: | :---: | :--- |
| Naive `JOIN` on latest snapshot (`2026-10-10`) | `2026-10-10` | `1` (future event!) | **Severe Lookahead Leakage** |
| `ML.ENTITY_FEATURES_AT_TIME(..., num_rows => 1)` | `<= 2026-08-01` | `0` (exact state at application time) | **Point-in-Time Correct** |

## BigQuery Engine Internals

### Point-in-Time Features, RLS, and Vertex Online Serving (`08.1`)

- **`ML.FEATURES_AT_TIME` & `ML.ENTITY_FEATURES_AT_TIME` (`GA`):** Perform temporal as-of joins over timestamped feature tables with `num_rows`, `ignore_feature_nulls`, and explicit `feature_timestamp` cutoffs.
- **Row-Level Security with Features:** BigQuery enforces table RLS policies transparently during point-in-time feature extraction so regional risk analysts only train on permitted jurisdictions.
- **`TRANSFORM_ONLY` Models and `FeatureOnlineStore`:** Package shared SQL preprocessing inside `CREATE MODEL ... OPTIONS (model_type = 'TRANSFORM_ONLY')` for cross-team reuse, and sync BigQuery feature views into Vertex AI `FeatureOnlineStore` for sub-10ms online serving (bridging to [Agent Platform MLOps](../../agent-platform-mlops/)).

### Vertex Model Registry, Aliases, and Serving Tiers (`08.2`)

- **Native Registry Sync:** Setting `MODEL_REGISTRY = 'VERTEX_AI'`, `VERTEX_AI_MODEL_ID`, and `VERTEX_AI_MODEL_VERSION_ALIASES = ['challenger']` registers BigQuery ML versions directly in Vertex AI Model Registry. Promoting a model simply moves the `'champion'` alias via `ALTER MODEL` or REST v2 without changing downstream serving endpoints.
- **Batch vs. Online Serving:** Use `ML.PREDICT` inside BigQuery for nightly multi-million-row batch scoring; use `EXPORT MODEL` (which exports both model weights and `/transform` SavedModel preprocessing) to deploy onto Vertex AI Endpoints with `ScaleToZeroSpec` or shared `DeploymentResourcePool` for low-latency online banking approvals.

### Skew, Drift, TFDV, and Vector/AI Index Health (`08.3`)

- **`ML.VALIDATE_DATA_SKEW` & `ML.VALIDATE_DATA_DRIFT` (`GA`):** Compute per-feature anomaly booleans, JSD/$L_{\infty}$ scores, and threshold alerts directly in SQL.
- **`ML.TFDV_DESCRIBE` & `ML.TFDV_VALIDATE` (`GA`):** Emit TensorFlow Data Validation statistics and validate serving snapshots against frozen training schemas (catching unexpected nulls, string-domain violations, and type shifts).
- **Vector & AI Index Health Monitoring:** Query `INFORMATION_SCHEMA.VECTOR_INDEXES` and `INFORMATION_SCHEMA.AI_INDEXES` for `coverage_percentage` (an `INT64` `0`–`100` scale; alerting when unindexed rows drop coverage below `90` (`90%`)) and track lifecycle events through `BigQueryAuditMetadata.VectorIndexCreation.Reason`, `VectorIndexChange.Reason`, and `VectorIndexDeletion.Reason`.

### Safety Gate Engineering Contracts (`08.4`)

- **Cloud DLP v2 (`bq-ai-workshop-dlp-deid`):** Provisioned via Terraform (`google_data_loss_prevention_deidentify_template`) using hyphenated AIP-122 naming. De-identifies raw narratives and non-`dict` tool outputs (converted safely via JSON/Pydantic serialization before API submission).
- **Regional Model Armor (`bq-ai-workshop-ma-guard`):** Invoked strictly via regional REP endpoint `f"modelarmor.{cfg.resource_region}.rep.googleapis.com"` (for example, `modelarmor.us-central1.rep.googleapis.com`). Handles both `NotFound` and `InvalidArgument` gracefully and **never** mutates project-wide Model Armor floor settings.
- **Knowledge Catalog Lineage & Continuous Training:** Attach Dataplex Knowledge Catalog (`dataplex_v1`) governance aspects with retry and fail-closed `INFORMATION_SCHEMA` guards, and automate retraining through Scheduled Queries, Dataform `SQLX`, Managed Spark, or Vertex AI Pipelines (`KFP v2`).

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Bank as "Regulated Banking App"
    participant Safe as "bq_ai_lab.safety"
    participant DLP as "Cloud DLP v2 - bq-ai-workshop-dlp-deid"
    participant MA as "Regional Model Armor REP - bq-ai-workshop-ma-guard"
    participant BQ as "BigQuery ML and Monitoring"

    Bank->>Safe: "screen_text_dlp_then_model_armor(narrative_or_tool_output)"
    Safe->>DLP: "1. deidentify_content(template=bq-ai-workshop-dlp-deid)"
    DLP-->>Safe: "redacted_text + transformation_summaries count"
    Safe->>MA: "2. sanitize_user_prompt(redacted_text) on us-central1 REP"
    MA-->>Safe: "MATCH_NOT_FOUND or MATCH_FOUND"
    Safe->>BQ: "3. Execute guarded query / ML.PREDICT / AI.GENERATE"
    BQ-->>Safe: "Raw response"
    Safe->>MA: "4. sanitize_model_response(response) on us-central1 REP"
    MA-->>Bank: "Audited SafetyVerdict + audit_trace"
```

## Annotated Code Walkthrough

```python
from typing import Any
from bq_ai_lab.config import BqAiConfig
from bq_ai_lab.safety import SafetyVerdict, screen_text_dlp_then_model_armor


def screen_banking_narrative_and_tool_output(
    prompt: str,
    tool_output: Any,
    cfg: BqAiConfig,
) -> tuple[SafetyVerdict, SafetyVerdict]:
    """Enforce Cloud DLP v2 strictly BEFORE Regional Model Armor on both turns."""
    # Stage A: Prompt screening (DLP redacts synthetic SSNs/emails BEFORE Model Armor)
    prompt_verdict = screen_text_dlp_then_model_armor(
        prompt,
        cfg,
        direction="prompt",
    )
    if not prompt_verdict.allowed:
        return prompt_verdict, prompt_verdict

    # Stage B: Tool output / model response screening (handles dicts, lists, Pydantic models)
    response_verdict = screen_text_dlp_then_model_armor(
        tool_output,
        cfg,
        direction="response",
    )
    return prompt_verdict, response_verdict
```

```sql
-- 1. Point-in-time feature table assembly (zero future leakage)
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.banking_pit_training` AS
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

-- 2. TFDV schema + skew validation and vector index coverage check
SELECT *
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `my-project-id.bq_ai_workshop.banking_credit_v2`,
  TABLE `my-project-id.bq_ai_workshop.banking_serving_window`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
);

SELECT
  table_name,
  index_name,
  index_status,
  coverage_percentage
FROM `my-project-id.bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEXES`
WHERE coverage_percentage < 90;
```

### Why Every Line Matters

- **`direction="prompt"` and `direction="response"`:** Applies the identical DLP-first chain on inbound prompts and outbound tool/LLM payloads, handling non-`dict` objects without serialization crashes.
- **`ML.ENTITY_FEATURES_AT_TIME(..., num_rows => 1)`:** Retrieves strictly the latest feature vector at or before each applicant's `application_ts`.
- **`coverage_percentage < 90`:** Detects bulk table loads that have not yet finished background index assimilation before RAG recall quietly drops.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`08.1`** | Joining loan applications to latest customer snapshot table | High offline ROC-AUC (`0.96`) collapsing to `0.71` live | Post-default balances leaked into historical training rows | Construct training cohorts exclusively via `ML.ENTITY_FEATURES_AT_TIME` |
| **`08.2`** | Exporting a model whose preprocessing lived in external views | Vertex online endpoint predictions diverge from batch `ML.PREDICT` | `/transform` SavedModel graph is absent when `TRANSFORM(...)` was omitted | Place all preprocessing inside `CREATE MODEL ... TRANSFORM(...)` before `EXPORT MODEL` |
| **`08.3`** | Ignoring `coverage_percentage` after bulk loading 500k documents | `VECTOR_SEARCH` latency spikes and recall drops | Unindexed rows fall back to brute-force tail scans | Monitor `INFORMATION_SCHEMA.VECTOR_INDEXES` / `AI_INDEXES` and alert below `90%` coverage |
| **`08.4`** | Calling Regional Model Armor before Cloud DLP v2 | Raw PII logged in safety telemetry; fails `09.3/grade.py` `R3` | Reversed gate sequence violates defense-in-depth | Always invoke `screen_text_dlp_then_model_armor()` enforcing `dlp_call_seq < ma_call_seq` |
| **`08.4`** | Using underscores in Model Armor template ID (`bq_ai_ma`) or calling global endpoint | `400 InvalidArgument` or `404 NotFound` on regional REP | AIP-122 requires hyphenated IDs and `modelarmor.{region}.rep.googleapis.com` | Use `bq-ai-workshop-ma-guard` on regional REP endpoint; never mutate project floors |

## Decision Matrix

| Governance / MLOps Goal | Recommended BigQuery / GCP Primitive | Bridge Workshop |
| :--- | :--- | :--- |
| Point-in-time batch training features | `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, RLS | — |
| Millisecond online feature serving | Vertex AI `FeatureOnlineStore` synced from BigQuery | [Agent Platform MLOps](../../agent-platform-mlops/) |
| Model versioning & safe challenger promotion | `MODEL_REGISTRY='VERTEX_AI'` + `VERTEX_AI_MODEL_VERSION_ALIASES` | [Agent Platform MLOps](../../agent-platform-mlops/) |
| Training-serving skew & serving drift detection | `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE` | — |
| PII redaction + prompt-injection defense | Cloud DLP v2 (`bq-ai-workshop-dlp-deid`) BEFORE Regional Model Armor (`bq-ai-workshop-ma-guard`) | [Model Armor Workshop](../../model-armor/) |
| Enterprise data lineage & governance aspects | Dataplex Knowledge Catalog (`google-cloud-dataplex`) | — |
| Multi-step regulated Continuous Training | Dataform `SQLX` (SQL-only) or Vertex AI Pipelines `KFP v2` (cross-service approvals) | [Agent Platform MLOps](../../agent-platform-mlops/) |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets Used | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `08.1_point_in_time_features_and_online_serving` | `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, RLS, `TRANSFORM_ONLY`, Vertex `FeatureOnlineStore` | Banking transaction features | Zero lookahead leakage verified on point-in-time cutoff |
| `08.2_vertex_model_registry_aliases_and_export` | `MODEL_REGISTRY='VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES`, `EXPORT MODEL` (`/transform`), `ScaleToZeroSpec` | Credit-scoring BQML models | Alias promotion and export contract verified |
| `08.3_skew_drift_tfdv_and_ai_index_monitoring` | `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`, `ML.TFDV_VALIDATE`, `INFORMATION_SCHEMA.*_INDEXES`, audit metadata | Banking drift snapshots + index metadata | JSD and $L_{\infty}$ thresholds trigger on synthetic drift |
| `08.4_dlp_model_armor_safety_gates_and_ct_orchestration` | Cloud DLP v2 BEFORE Regional Model Armor (`rep.googleapis.com`), Dataplex Knowledge Catalog, RLS/CLS, CT orchestrators | `banking_customer_narratives_pii` (RFC 2606 `@example.com` / fake `555-01xx`) | DLP count from nested `transformation_summaries`; zero project floor mutation |

## Self-Check Review Questions

1. **Ordering Proof:** Why does `bq_ai_lab.safety` enforce Cloud DLP v2 strictly before Regional Model Armor rather than running them in parallel?
2. **Drift Metric Computation:** A banking categorical feature `channel` has training shares `[0.60, 0.30, 0.10]` (`web`, `mobile`, `branch`) and serving shares `[0.32, 0.58, 0.10]`. Compute the exact $L_{\infty}$ distance and determine whether `categorical_default_threshold = 0.25` triggers a skew alert.
3. **Regional Endpoint Rule:** What exact hostname pattern must `modelarmor_v1.ModelArmorClient` target in `us-central1`, and why should workshop code never alter project-wide Model Armor floor settings?
4. **Orchestrator Choice:** When should a banking platform graduate Continuous Training from Dataform `SQLX` to Vertex AI Pipelines (`KFP v2`)?

## Worked Review Solutions

1. **Ordering Proof:** Running DLP and Model Armor in parallel sends unredacted PII directly to Model Armor's inspection API and telemetry before redaction finishes. Sequential chaining (`DLP -> Model Armor`) guarantees Model Armor only inspects de-identified text while still blocking prompt injections and malicious URLs.
2. **Drift Metric Computation:** $L_{\infty}(P, Q) = \max(|0.60 - 0.32|, |0.30 - 0.58|, |0.10 - 0.10|) = \max(0.28, 0.28, 0.00) = \mathbf{0.28}$. Because $0.28 > 0.25$, `ML.VALIDATE_DATA_SKEW` flags `is_anomaly = TRUE`.
3. **Regional Endpoint Rule:** Target `modelarmor.us-central1.rep.googleapis.com` (`f"modelarmor.{region}.rep.googleapis.com"`). Project-wide floor settings apply to every workload and team sharing the GCP project, so workshop templates must remain isolated to `bq-ai-workshop-ma-guard` and be removed cleanly on teardown.
4. **Orchestrator Choice:** Use Dataform `SQLX` when Continuous Training is purely SQL-based (feature tables, `CREATE MODEL`, `ML.VALIDATE_DATA_DRIFT`). Graduate to Vertex AI Pipelines (`KFP v2`) when retraining requires cross-service orchestration—such as conditional champion/challenger Vertex Registry alias swaps, online endpoint rollouts, DLP/Model Armor verification gates, and human risk-committee approvals.

## Official Documentation References

- [Feature Serving Overview](https://docs.cloud.google.com/bigquery/docs/feature-serving)
- [ML.FEATURES_AT_TIME Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-time)
- [ML.ENTITY_FEATURES_AT_TIME Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-entity-feature-time)
- [Row-Level Security with Features](https://docs.cloud.google.com/bigquery/docs/using-row-level-security-with-features)
- [Manage Models in Vertex AI Model Registry](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex)
- [Exporting Models from BigQuery ML](https://docs.cloud.google.com/bigquery/docs/exporting-models)
- [Model Monitoring Overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview)
- [ML.VALIDATE_DATA_SKEW Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew)
- [ML.VALIDATE_DATA_DRIFT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift)
- [ML.TFDV_DESCRIBE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-describe)
- [ML.TFDV_VALIDATE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-validate)
- [Scan BigQuery Data with Sensitive Data Protection](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp)
- [Use Knowledge Catalog with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-knowledge-catalog)
- [ML Pipelines Overview](https://docs.cloud.google.com/bigquery/docs/ml-pipelines-overview)
