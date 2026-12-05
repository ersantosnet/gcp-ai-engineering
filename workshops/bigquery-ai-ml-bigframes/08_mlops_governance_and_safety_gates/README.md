# Module 08 — MLOps, Governance, Monitoring & Safety Gates

**Industry Vertical:** Regulated Banking & Platform Engineering (`bq_ai_workshop.fintech_credit_applications`, `bq_ai_workshop.banking_customer_narratives_pii`, timestamped banking feature snapshots, Vertex AI Model Registry)
**Runtime Contract:** Google Cloud BigQuery (`US`), Vertex AI Model Registry & `FeatureOnlineStore`, Cloud DLP v2 (`google-cloud-dlp`, `bq-ai-workshop-dlp-deid`), Regional Model Armor (`google-cloud-modelarmor`, `modelarmor.{region}.rep.googleapis.com`, `bq-ai-workshop-ma-guard`), Dataplex Knowledge Catalog (`google-cloud-dataplex`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 08](../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [ADR 08](../architectures/08_mlops_dlp_before_model_armor_adr.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Slides Deck 03](../slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md) · [References](../references/README.md)

## Overview

Module `08` turns standalone models and generative SQL queries into an auditable, regulated banking MLOps and AI-safety control plane. You build leakage-free point-in-time feature pipelines with Row-Level Security (`08.1`), register and promote BigQuery ML models through Vertex AI Model Registry aliases and portable `EXPORT MODEL` endpoints (`08.2`), detect serving skew, drift, TFDV schema violations, and stale vector/AI indexes (`08.3`), and enforce mandatory **Cloud DLP v2 strictly BEFORE Regional Model Armor** alongside Dataplex Knowledge Catalog lineage and Continuous Training orchestration (`08.4`).

```mermaid
flowchart LR
    L1["08.1 Point-in-Time Features and Online Serving"] --> L2["08.2 Vertex Registry Aliases and Export"]
    L2 --> L3["08.3 Skew, Drift, TFDV and Index Health"]
    L3 --> L4["08.4 DLP Before Model Armor and CT Ops"]
```

## Lesson Progression

| Lesson | Focus & Key MLOps / Governance Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[08.1 — Point-in-Time Features, RLS & Vertex Online Serving](./08.1_point_in_time_features_and_online_serving/README.md)** | `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, Row-Level Security with features, `TRANSFORM_ONLY` models + `ML.TRANSFORM`, Vertex AI `FeatureOnlineStore` sync | `fintech_credit_applications`, timestamped banking feature snapshots |
| **[08.2 — Vertex AI Model Registry, Aliases & Portable Export](./08.2_vertex_model_registry_aliases_and_export/README.md)** | `MODEL_REGISTRY = 'VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES` (`challenger`/`champion`), `ALTER MODEL`, `DROP MODEL`, `EXPORT MODEL` (`/transform`), REST v2 `models`, batch `ML.PREDICT` vs. `ScaleToZeroSpec` / `DeploymentResourcePool` | `fintech_credit_applications`, credit-scoring BQML models |
| **[08.3 — Skew, Drift, TFDV & Vector/AI Index Monitoring](./08.3_skew_drift_tfdv_and_ai_index_monitoring/README.md)** | `ML.VALIDATE_DATA_SKEW` (JSD & Chebyshev distance), `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`, `ML.TFDV_VALIDATE`, `INFORMATION_SCHEMA.VECTOR_INDEXES` / `AI_INDEXES` `coverage_percentage`, `BigQueryAuditMetadata.VectorIndex*`, Dataplex retry + fail-closed guard | Banking training vs. shifted serving snapshots, index metadata |
| **[08.4 — DLP-Before-Model-Armor Safety Gates & CT Orchestration](./08.4_dlp_model_armor_safety_gates_and_ct_orchestration/README.md)** | Mandatory Cloud DLP v2 (`bq-ai-workshop-dlp-deid`) strictly BEFORE Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`, `bq-ai-workshop-ma-guard`), nested `transformation_summaries` counts, non-`dict` tool payload serialization, Knowledge Catalog lineage/aspects, RLS/CLS, CT orchestrators (Scheduled Queries, Dataform `SQLX`, Spark, `KFP v2`) | `banking_customer_narratives_pii` (RFC 2606 `@example.com` emails & `555-01xx` phones only) |

## Execution Quickstart

Every lesson ships an identical cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`):

```bash
# Offline rendered SQL + guardrail inspection (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation (USD 0.00 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py \
  --sql-dry-run

# Guarded live BigQuery execution (maximum_bytes_billed >= 50 MiB)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py
```

## Cross-Workshop & Foundational Engineering Bridges

- [Agent Platform MLOps Workshop (Feature Store, Model Registry & KFP v2)](../../agent-platform-mlops/README.md)
- [Model Armor Workshop (Prompt Defense, Sanitization & Safety Policies)](../../model-armor/README.md)
- [Probability & Information Theory (`learning/00-math-for-ai/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb)
- [Guardrails, Security & LLMOps (`learning/18-guardrails-security-and-llmops`)](../../../learning/18-guardrails-security-and-llmops/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
