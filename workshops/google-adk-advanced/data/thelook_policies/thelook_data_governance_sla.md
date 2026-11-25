# TheLook Data Governance and AI Agent Security SLA

**Effective Date:** 2026-01-01 | **Policy ID:** `TL-GOV-2026` | **Owner:** Data Platform Security

## 1. BigQuery Cost and Access Guardrails
- All interactive and agent-driven BigQuery queries against `bigquery-public-data.thelook_ecommerce` or `adk_workshop` must enforce `WriteMode.BLOCKED` (read-only) and `maximum_bytes_billed <= 104857600` (`100 MB`; ADK `BigQueryToolConfig` minimum `10 MB`).
- Agents must execute queries using the active workshop `GOOGLE_CLOUD_PROJECT` as billing `projectId` rather than `bigquery-public-data`.

## 2. PII Redaction and Safety Screening Order
- Raw customer PII (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`) must never be written unmasked to model prompts, conversation responses, or BigQuery `agent_analytics.agent_events` tables.
- Repository Blueprint Rule: Run Cloud DLP de-identification on tool outputs **before** Regional Model Armor screening (`modelarmor.<LOCATION>.rep.googleapis.com`) so sensitive fields are tokenized rather than triggering hard turn failures.

## 3. Trace Privacy and Retention
- Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` by default in all production and workshop configurations.
- Temporary session records, Memory Bank profiles, and sandbox artifacts incur storage billing (`\$0.30/GiB-month` for Sessions and Memory Bank) until purged; teardown routines must remove both compute engines and associated storage.
