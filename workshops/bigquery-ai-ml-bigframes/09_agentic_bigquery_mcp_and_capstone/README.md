# Module 09 — Agentic BigQuery, Managed MCP & Enterprise Intelligence Capstone

**Industry Vertical:** Cross-Industry Enterprise Intelligence Capstone (Retail, Capital Markets, FinTech, Energy IoT & Regulated Banking — `v_ecommerce_products`, `support_tickets`, `sec_filings_parsed`, `fintech_credit_applications`, `energy_iot_grid_telemetry`, `banking_customer_narratives_pii`, `agent_events`)
**Runtime Contract:** Google Cloud BigQuery (`US`), Hosted BigQuery MCP (`https://bigquery.googleapis.com/mcp`), `google-adk==2.15.0` graph-based `Workflow`, Cloud DLP v2 before Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`), `BigQueryAgentAnalyticsPlugin` (`agent_events`), and `BigQuery AI Showcase Studio` (`127.0.0.1:8091`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 09](../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) · [ADR 09](../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Slides Deck 03](../slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md) · [References](../references/README.md)

## Overview

Module `09` brings together every BigQuery AI, multimodal document intelligence, two-stage RAG, tabular/time-series foundation model, and safety engineering capability into production agentic architectures. You begin with BigQuery's managed Studio AI interfaces—Conversational Analytics, persistent Data Agents, Data Engineering Agent, Data Preparation, Data Canvas, and Data Insights—then integrate Google-hosted Managed BigQuery MCP servers, Agent Skills, and BigQuery Agent Analytics (`agent_events`), and finish with a graded, end-to-end ADK 2.x graph-based `Workflow` capstone linked to the interactive 5-tab `BigQuery AI Showcase Studio` (`127.0.0.1:8091`).

```mermaid
flowchart LR
    L1["09.1 Conversational Analytics, Data Agents and Studio AI"] --> L2["09.2 Managed BigQuery MCP, Agent Skills and Analytics"]
    L2 --> L3["09.3 Multimodal Enterprise Intelligence Capstone and grade.py"]
    L3 --> ST["BigQuery AI Showcase Studio on 127.0.0.1:8091"]
```

## Lesson Progression

| Lesson | Focus & Key BigQuery / Agentic Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[09.1 — Conversational Analytics, Data Agents & Studio AI](./09.1_conversational_analytics_data_agents_and_studio_ai/README.md)** | Conversational Analytics & persistent Data Agents (verified `@param` queries -> Knowledge Catalog glossaries -> instructions, A2A JSON export, `Maximum bytes billed`), Data Engineering Agent (`Dataform .sqlx` + `GEMINI.MD`), Data Prep, Data Canvas, Table & Dataset Data Insights, Gemini in BigQuery | `v_ecommerce_products`, `support_tickets`, `sec_filings_parsed`, `INFORMATION_SCHEMA.TABLES` |
| **[09.2 — Managed BigQuery MCP, Agent Skills & Agent Analytics](./09.2_managed_bigquery_mcp_agent_skills_and_analytics/README.md)** | Hosted BigQuery MCP (`https://bigquery.googleapis.com/mcp`, Streamable HTTP, `9` tools with `execute_sql_readonly` allowlist, `3`-min/`3,000`-row/no-Drive/no-GQL caps), Migration MCP (`12` tools) & Data Transfer MCP (`13` tools), MCP Toolbox, Agent Skills (`bigquery-basics`, `bigquery-ai-ml`), Gemini CLI, `BigQueryAgentAnalyticsPlugin` (`agent_events`) | `agent_events`, `support_tickets`, `v_ecommerce_products`, `INFORMATION_SCHEMA.JOBS` |
| **[09.3 — Capstone: Multimodal Enterprise Intelligence Agent](./09.3_capstone_multimodal_enterprise_intelligence_agent/README.md)** | End-to-end **ADK `2.15.0` graph-based `Workflow`** combining GCS `ObjectRef` + `AI.PARSE_DOCUMENT(raw-docai)` + `AI.CHUNK_DOCUMENT`, `VECTOR_SEARCH` + `AI.RANK`, `TabFM 1.1` / `TimesFM 3.0`, mandatory Cloud DLP v2 before Regional Model Armor, Managed MCP read-only filter, `BigQueryAgentAnalyticsPlugin`, anti-cheater `grade.py` (`SCORE: 100/100`), and Showcase Studio (`127.0.0.1:8091`) | Cross-industry multimodal PDFs/PNGs + `sec_filings_parsed`, `fintech_credit_applications`, `energy_iot_grid_telemetry`, `banking_customer_narratives_pii`, `agent_events` |

## Execution Quickstart

Every lesson ships a cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`), and `09.3` adds the 100-point anti-cheater grader `grade.py`:

```bash
# 1. Inspect Lesson 09.1 Data Agent verified SQL plan offline (zero GCP credentials)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.1_conversational_analytics_data_agents_and_studio_ai/demo.py \
  --print-plan

# 2. Estimate Lesson 09.2 MCP & Agent Analytics SQL bytes for USD 0.00 via live dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.2_managed_bigquery_mcp_agent_skills_and_analytics/demo.py \
  --sql-dry-run

# 3. Grade Capstone 09.3 reference solution against the 100-point anti-cheater rubric
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/grade.py \
  --offline --target solution

# 4. Launch the interactive 5-tab BigQuery AI Showcase Studio on loopback 127.0.0.1:8091
workshops/bigquery-ai-ml-bigframes/.venv/bin/python -m studio.app
```

## Foundational Math & Engineering Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [Agents, Tools & Protocols (`learning/16-agents-and-tool-use`)](../../../learning/16-agents-and-tool-use/README.md)
- [Evaluation & Trajectory Grading (`learning/14-evaluation-and-llm-as-judge`)](../../../learning/14-evaluation-and-llm-as-judge/README.md)
- [Guardrails, Security & LLMOps (`learning/18-guardrails-security-and-llmops`)](../../../learning/18-guardrails-security-and-llmops/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
