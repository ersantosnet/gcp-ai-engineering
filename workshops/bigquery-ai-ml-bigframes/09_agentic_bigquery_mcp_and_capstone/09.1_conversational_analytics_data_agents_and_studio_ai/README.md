# Lesson 09.1 — Conversational Analytics, Data Agents & BigQuery Studio AI

**Module:** [Module 09 — Agentic BigQuery, Managed MCP & Enterprise Intelligence Capstone](../README.md)
**Industry Vertical:** Cross-Industry Enterprise Analytics (`v_ecommerce_products`, `support_tickets`, `sec_filings_parsed`, `energy_iot_grid_telemetry`, `banking_customer_narratives_pii`)
**Runtime Contract:** BigQuery (`US`), BigQuery Studio AI (Conversational Analytics, Data Agents, Data Engineering Agent, Data Preparation, Data Canvas, Data Insights), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 09](../../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) · [ADR 09](../../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) · [Cheatsheet 07](../../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Enterprise stakeholders want natural-language answers over warehouse tables, yet ad-hoc text-to-SQL fails in production the moment two analysts ask for "quarterly margin" or "active enterprise ARR" and receive conflicting `GROUP BY` definitions. BigQuery Studio's built-in AI suite addresses this gap across the entire analytics lifecycle:

1. **Conversational Analytics & Persistent Data Agents:** Moves beyond single-turn chat by grounding persistent **Data Agents** in a deterministic 3-tier context hierarchy—**Priority 1 Verified Parameterized SQL (`@param`)**, **Priority 2 Knowledge Catalog Glossaries**, and **Priority 3 Agent Instructions**—with configurable `Maximum bytes billed` caps and Agent-to-Agent (**A2A**) JSON export for Gemini Enterprise.
2. **Data Engineering Agent & Pipelines:** Generates and updates governed Dataform `.sqlx` pipeline DAGs from natural language while respecting persistent `GEMINI.MD` workspace coding conventions and previewing node outputs before merge.
3. **Data Preparation, Data Canvas & Data Insights:** Combines visual AI-assisted cleaning (`Data`, `Graph`, and `Schema` views compiled into scheduled Dataform runs), DAG-based exploratory analytics (`Search`, `Table`, `SQL`, `Visualization`, `Destination`, and `Insights` nodes), and automated Table/Dataset Insights (mapping schema-defined, usage-based, and LLM-inferred join graphs).

Mastering these managed surfaces ensures teams deploy curated semantic layers first—and reserve custom Python agents (`09.2`–`09.3`) for multi-system multimodal reasoning.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Architect persistent BigQuery **Data Agents** enforcing the exact 3-tier context priority order (verified `@param` queries -> Knowledge Catalog glossaries -> agent instructions), byte caps, and A2A export metadata.
2. Author curated, parameterized GoogleSQL views and verified queries across retail, support, filings, and IoT tables that pass `bq_ai_lab.sql_guard` read-only checks.
3. Design governed Dataform `.sqlx` pipelines with the **Data Engineering Agent** (`GEMINI.MD` instructions) and compile visual **Data Preparation** steps into versioned pipelines.
4. Combine **Data Canvas** DAG workflows and automated **Table / Dataset Data Insights** with `INFORMATION_SCHEMA` profiling and `AI.GENERATE` executive summaries.

## 🧠 Intuition First

### Semantic Drift vs. Verified Query Hit Rate

- **What it does:** Pins recurring executive KPI questions to Priority 1 **Verified Parameterized Queries** (`@param`) so the Data Agent extracts entity parameters (such as `@customer_tier` or `@min_arr_usd`) and executes vetted SQL verbatim rather than synthesizing ad-hoc joins from scratch.
- **Why you care:** Unverified natural-language SQL drifts subtly across sessions—omitting `WHERE status != 'Cancelled'` or mis-weighting revenue—eroding executive trust. Raising verified-query hit rate shrinks metric variance toward zero while cutting query retries and bytes scanned.
- **Knob to turn:** Cover the top 80% of recurring business questions with Priority 1 verified `@param` queries, bind canonical KPI definitions to Priority 2 Dataplex Knowledge Catalog glossaries, and cap every Data Agent query with `Maximum bytes billed >= 50 MiB`.
- **Formula:**

$$P(\text{metric drift}) = (1 - h_{\text{verified}}) \cdot \epsilon_{\text{synth}} + h_{\text{verified}} \cdot 0$$

- **Python intuition:**

```python
# Compare metric-drift rate across 500 executive turns (8% ad-hoc SQL drift rate)
drift_unverified = 500 * 0.08  # 40 inconsistent KPI answers
h_verified = 0.85  # 85% of turns matched Priority 1 verified @param queries
drift_governed = 500 * (1.0 - h_verified) * 0.08  # drops from 40 to 6 (~85% reduction)
```

- **Worked example:** Across `500` monthly executive questions against `v_ecommerce_products` and `support_tickets`, an uncurated chat interface with an `8%` SQL-definition drift rate produces `40` conflicting KPI answers. Registering verified `@param` SQL templates that cover `85%` of recurring queries drops expected metric drift to `6` edge-case ad-hoc questions—while Knowledge Catalog glossaries and `Maximum bytes billed` protect the remaining `15%`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Agents & Tool Use](../../../../learning/16-agents-and-tool-use/README.md) · [MCP & A2A Protocol (`16/05`)](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [Evaluation & LLM-as-Judge](../../../../learning/14-evaluation-and-llm-as-judge/README.md)

## Architecture & Studio AI Lifecycle

```mermaid
flowchart TB
    subgraph Context["1. 3-Tier Data Agent Context Priority"]
        P1["Priority 1: Verified Parameterized SQL - @param Templates"]
        P2["Priority 2: Dataplex Knowledge Catalog Glossaries"]
        P3["Priority 3: Global Agent Instructions and Byte Cap"]
        P1 --> P2 --> P3
    end

    subgraph Surfaces["2. BigQuery Studio AI Surfaces"]
        CA["Conversational Analytics and Persistent Data Agents"]
        DEA["Data Engineering Agent - Dataform .sqlx and GEMINI.MD"]
        DP["Data Preparation - Data, Graph and Schema Views"]
        DC["Data Canvas - Search, SQL, Chart and Insights DAG"]
        DI["Data Insights - Table Summaries and Dataset Join Graph"]
    end

    subgraph Warehouse["3. Governed Multi-Industry BigQuery Layer"]
        VIEWS["Curated Views: v_ecommerce_products, support_tickets, sec_filings_parsed"]
        META["INFORMATION_SCHEMA.TABLES, COLUMNS and Knowledge Catalog"]
        A2A["A2A Endpoint JSON Export to Gemini Enterprise"]
    end

    Context --> CA
    CA --> A2A
    DEA --> VIEWS
    DP --> VIEWS
    DC --> VIEWS
    DI --> META
    CA --> VIEWS
```

### Data Agent 3-Tier Context Priority Engine

| Priority Tier | Artifact Type | Runtime Behavior | Governance Control |
| :--- | :--- | :--- | :--- |
| **Priority 1** | Verified Queries (`@parameter`) | Agent extracts entities from user prompt and executes vetted parameterized SQL verbatim | Peer-reviewed in Git; zero SQL drift; deterministic `Maximum bytes billed` |
| **Priority 2** | Glossaries (Local or Knowledge Catalog) | Resolves business terms (e.g., *Enterprise ARR*, *Gross Margin*) to exact column expressions | Synchronized with Dataplex Knowledge Catalog stewards across teams |
| **Priority 3** | Agent Instructions | Guides formatting, fiscal calendar cutoffs, default time windows, and escalation disclaimers | Bounded natural-language guidance; never overrides Priority 1 SQL |

### Studio AI Surface Selection Guide

| Analytics Workflow | BigQuery Studio AI Tool | Output Artifact & Automation Path |
| :--- | :--- | :--- |
| Recurring executive Q&A and A2A gallery publishing | **Conversational Analytics + Data Agents** | Persistent Data Agent + A2A endpoint JSON for Gemini Enterprise |
| Natural-language ETL creation and pipeline troubleshooting | **Data Engineering Agent + Pipelines** | Dataform `.sqlx` assertions/tables governed by `GEMINI.MD` conventions |
| Visual schema profiling and cleaning transformations | **Data Preparation** | Synchronized Data/Graph/Schema views compiled into scheduled Dataform tasks |
| Multi-step exploratory SQL, joins, and PNG chart export | **Data Canvas** | Versionable DAG (`Search`, `Table`, `SQL`, `Visualization`, `Insights` nodes) |
| Rapid onboarding to unfamiliar tables and join paths | **Table & Dataset Data Insights** | Automated schema narratives, starter SQL, and inferred relationship graphs |

### Data Engineering Agent (`GEMINI.MD`) & Pipeline Governance Checklist

When adopting the **Data Engineering Agent** alongside **Data Preparation** and **Data Canvas** in BigQuery Studio, commit four lightweight workspace controls before granting teams production deployment rights:

1. **Workspace Style Guide (`GEMINI.MD`):** Pin table naming prefixes (`demo_` vs. `solution_` or `stg_` vs. `mart_`), required partition/cluster keys, and SQL formatting rules inside Dataform repositories so generated `.sqlx` files pass code review on the first draft.
2. **Interactive Node Preview Before Commit:** Always inspect the generated DAG graph and preview dry-run row samples before promoting `.sqlx` assertions or Data Preparation transformations into scheduled pipelines.
3. **Knowledge Catalog Lineage & Glossary Sync:** Register curated views in Dataplex Knowledge Catalog so both Data Canvas `Search` nodes and Conversational Analytics Data Agents discover the same approved semantic layer.
4. **A2A Endpoint & Byte-Cap Policy:** Export Data Agents to Gemini Enterprise via A2A JSON only after attaching a `Maximum bytes billed` guardrail (`>= 50 MiB` floor) and verifying every Priority 1 `@param` query in CI.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Prose-Only Data Agent** | Leaving verified queries empty and relying only on Priority 3 prose instructions | Identical KPI questions produce divergent `WHERE`/`GROUP BY` clauses; register verified `@param` queries for every Tier-1 metric. |
| **Unbounded Ad-Hoc Scan** | Deploying a Data Agent without a `Maximum bytes billed` cap | A broad natural-language prompt scans full raw tables; configure `Maximum bytes billed >= 50 MiB` (`52,428,800` B) on both Data Agents and `bq_ai_lab.sql_runner`. |
| **SQL Injection in Parameter Templates** | Concatenating user filter strings directly into SQL instead of `@param` bindings | Blocked by `bq_ai_lab.sql_guard` (`readonly_only=True`); always pass typed BigQuery `@parameter` values (`ScalarQueryParameter`). |
| **Missing `GEMINI.MD` Pipeline Rules** | Invoking Data Engineering Agent without workspace naming/partitioning standards | Generated `.sqlx` tables miss partitioning or naming prefixes; commit a concise `GEMINI.MD` style guide in the Dataform workspace. |
| **Cross-Region Gemini Location Mismatch** | Enabling Gemini in BigQuery outside supported regional data-processing boundaries | Verify `gemini-locations` and keep BigQuery dataset `bq_ai_workshop` aligned with `US` multi-region governance. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook covering Data Agent 3-tier manifests, live parameterized verified queries, `INFORMATION_SCHEMA` profiling, Data Insights summaries, and Break-It SQL guard checks |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed curated view) covering verified KPI templates, cross-vertical portfolio views, `INFORMATION_SCHEMA` table insights, and `AI.GENERATE` schema summaries |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, and guarded live execution building a governed Data Agent + A2A export descriptor |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to author a verified `@min_arr_usd` / `@tier` support-risk query and curated view for Conversational Analytics |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the verified-query Data Agent manifest and parameterized runner TODOs are completed |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed views so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live parameterized query assertions and verified Data Agent manifest validation |

```bash
# 1. Inspect Data Agent manifest, rendered SQL, and guardrails offline (zero credentials)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.1_conversational_analytics_data_agents_and_studio_ai/demo.py \
  --print-plan

# 2. Estimate bytes scanned and billing floor for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.1_conversational_analytics_data_agents_and_studio_ai/demo.py \
  --sql-dry-run

# 3. Execute live against BigQuery with >= 50 MiB byte guardrail
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/09_agentic_bigquery_mcp_and_capstone/09.1_conversational_analytics_data_agents_and_studio_ai/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Conversational Analytics | [Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics) |
| Persistent Data Agents & A2A | [Create Data Agents in BigQuery](https://docs.cloud.google.com/bigquery/docs/create-data-agents) |
| Data Engineering Agent | [Build and Modify Pipelines with Data Engineering Agent](https://docs.cloud.google.com/bigquery/docs/data-engineering-agent-pipelines) |
| BigQuery Pipelines Overview | [Introduction to BigQuery Pipelines](https://docs.cloud.google.com/bigquery/docs/pipelines-introduction) |
| Creating Pipelines | [Create BigQuery Pipelines](https://docs.cloud.google.com/bigquery/docs/create-pipelines) |
| Managing Pipelines | [Manage BigQuery Pipelines](https://docs.cloud.google.com/bigquery/docs/manage-pipelines) |
| Data Preparation Overview | [Introduction to BigQuery Data Preparation](https://docs.cloud.google.com/bigquery/docs/data-prep-introduction) |
| Managing Data Preparations | [Manage Data Preparations](https://docs.cloud.google.com/bigquery/docs/manage-data-preparations) |
| BigQuery Data Canvas | [Analyze Data with BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas) |
| Data Insights Overview | [BigQuery Data Insights Overview](https://docs.cloud.google.com/bigquery/docs/data-insights) |
| Table Insights | [Generate Table Data Insights](https://docs.cloud.google.com/bigquery/docs/generate-table-insights) |
| Dataset Insights | [Generate Dataset Data Insights](https://docs.cloud.google.com/bigquery/docs/generate-dataset-insights) |
| Gemini in BigQuery Overview | [Gemini in BigQuery Overview](https://docs.cloud.google.com/bigquery/docs/gemini-overview) |
| Gemini in BigQuery Setup | [Set Up Gemini in BigQuery](https://docs.cloud.google.com/bigquery/docs/gemini-set-up) |
| Gemini Processing Locations | [Gemini in BigQuery Locations](https://docs.cloud.google.com/bigquery/docs/gemini-locations) |
| Gemini Data Analysis | [Analyze Data with Gemini Assistance](https://docs.cloud.google.com/bigquery/docs/gemini-analyze-data) |
| Gemini SQL Generation | [Write SQL with Gemini Assistance](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) |
