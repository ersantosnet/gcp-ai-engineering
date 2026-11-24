# TheLook Data Governance and Classification Policy

> **Document ID:** `TLK-POL-004` | **Effective:** 2026-01-01 | **Classification:** `INTERNAL` | **Enforcement:** Dataplex Knowledge Catalog, BigQuery IAM, and GCS Lifecycle Rules

## 1. Data Sensitivity Classification Tiers

TheLook classifies analytical assets into three governance tiers recorded as Knowledge Catalog aspects (`data_governance.sensitivity`):

| Tier | Description | Default LLM Access (`allowed_for_llm`) | Representative Tables / Assets |
| :--- | :--- | :---: | :--- |
| **`PUBLIC`** | Publicly distributable catalog benchmarks and non-sensitive docs | `true` | Published retail category taxonomies |
| **`INTERNAL`** | Business operational records without direct customer identifiers | `true` (read-only) | `orders`, `order_items`, `products`, `adk_workshop.thelook_orders_copy` |
| **`CONFIDENTIAL_PII`** | Records containing direct customer contact or location PII | **`false`** (block raw access) | `users`, `adk_workshop.thelook_users_copy` |

## 2. Query Hygiene and Column Restrictions

1. **No Raw `SELECT *` Against `users`:** Analyst agents must never issue `SELECT * FROM ...users`. Queries touching customer geography or acquisition channels must list approved non-PII columns explicitly (`country`, `traffic_source`).
2. **Catalog Discovery First:** When using `BigQueryToolset` with `search_catalog`, check table governance metadata before running ad-hoc SQL over unfamiliar workshop tables.
3. **Parameterized Queries:** Python function tools wrapping the BigQuery SDK must bind user-supplied filters via `bigquery.ScalarQueryParameter` (for example `@row_limit`, `@category`) rather than string interpolation.

## 3. Mandatory Billing Attribution Labels

All Vertex AI `GenerateContentConfig.labels` and BigQuery `job_labels` in workshop environments must use lowercase GCP-compliant label keys (`^[a-z][a-z0-9_-]{0,62}$`) including:

- `workshop`: `"google-adk"`
- `module`: module identifier (for example `"m01"`, `"m03"`)
- `lesson`: lesson identifier (for example `"l01_3"`, `"l03_2"`)
- `scenario`: `"thelook_analyst"`

## 4. Ephemeral Retention and Zero-Key Hygiene

- **7-Day Expiration:** Workshop scratch BigQuery datasets (`adk_workshop`, `agent_analytics`) and Cloud Storage artifact buckets (`<project>-adk-basics`) enforce a **7-day automatic expiration / lifecycle deletion rule**.
- **Org-Policy Storage Posture:** All GCS buckets enforce Uniform Bucket-Level Access (UBLA) and Public Access Prevention (`enforced`).
- **Keyless Authentication:** Local development uses Application Default Credentials (`gcloud auth application-default login`) and deployed runtimes attach least-privilege service accounts without downloadable JSON key files.
