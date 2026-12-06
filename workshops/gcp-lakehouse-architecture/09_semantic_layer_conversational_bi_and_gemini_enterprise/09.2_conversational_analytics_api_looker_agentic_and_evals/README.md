# Lesson 09.2 — Conversational Analytics API, Looker Agentic Workflows, Evals & Break-It #15a

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#15a`
**Module:** [Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../README.md)
**Companions:** [Lecture 09](../../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) · [ADR 09](../../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Ask a junior analyst who joined yesterday: *"What was Q2 net revenue by customer tier?"* If you hand them raw access to `orders_raw` and `customers` with no data dictionary, they might write a syntactically spotless query that sums every order—including canceled and refunded ones—and accidentally joins both tables on `region` instead of `customer_id`. BigQuery does not reject that query because the SQL is completely valid. It returns `HTTP 200`, completes in `400 ms`, and inflates executive revenue by `4x`.

That failure mode is **Break-It `#15a`**. Large language models produce fluent SQL faster than any human, which turns missing semantic definitions into silent, high-confidence metric errors.

This lesson builds a production **Conversational BI** layer that prevents ungrounded SQL hallucinations across three surfaces:

1. **BigQuery Conversational Analytics API (`geminidataanalytics.googleapis.com`):** Called via lean `AuthorizedSession` REST with `x-goog-user-project` attribution across BigQuery native tables, four-part **Lakehouse Iceberg REST catalog (`P.C.N.T`)** tables, and borderless cross-cloud tables—grounded by Knowledge Studio `Context Sets` and gated by `sql_guard` plus Cloud DLP v2 before Regional Model Armor.
2. **Looker Conversational Analytics & Agentic Workflows:** Explore Data Agents (`<= 5` Explores, verified golden queries), Dashboard Data Agents (`is_dashboard_agent: yes`), and **Triggered / Scheduled Agentic Workflows** with optional Gemini-powered **Key driver analysis** where Looker itself compiles the SQL from LookML.
3. **Accuracy & Faithfulness Evaluation Gate:** Deterministic execution-accuracy scoring, `95%` Wilson confidence bounds, semantic contract verification, and `gemini-4-argon` (`global`) LLM-as-judge faithfulness rubrics paired with fast `gemini-3.8-flash` (`global`) conversational turns.

> **Math Intuition & Go Deeper:** Connect binomial confidence intervals, execution-accuracy evaluation, and LLM-as-judge calibration to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [LLM-as-Judge from Scratch](../../../../learning/14-evaluation-and-llm-as-judge/03_llm_as_judge_from_scratch.ipynb), and [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Build and send authenticated REST requests to **BigQuery Conversational Analytics** (`geminidataanalytics.googleapis.com`) using `google.auth.transport.requests.AuthorizedSession` and `lakehouse_lab.catalog_ops.build_conversational_analytics_headers()` (`x-goog-user-project`) across native, four-part `P.C.N.T` Iceberg, and borderless cross-cloud tables—without requiring an extra preview GAPIC package.
2. Design **Looker Explore Data Agents** (`<= 5` Explores, verified queries, optional Advanced Analytics sandbox), **LookML Dashboard Data Agents** (`agent` / `is_dashboard_agent: yes` / `@{CONSTANT_NAME}`), and **Triggered** plus **Scheduled Agentic Workflows** with opt-in Key driver analysis.
3. Distinguish managed end-user Conversational BI runtimes from **Data Agent Kit (DAK)** developer IDE plugins.
4. Reproduce and remediate **Break-It `#15a`**: detect and block ungrounded Conversational SQL hallucination (gross vs. net revenue missing refund deductions and `status = 'COMPLETED'`, plus many-to-many `region` join fan-out) using semantic contract validation and `lakehouse_lab.sql_guard`.
5. Score conversational agents using deterministic **execution accuracy**, **semantic faithfulness**, and `95%` Wilson lower bounds before releasing prompts or Context Sets to production.

## Conversational Analytics & Break-It `#15a` Guard Flow

```mermaid
flowchart LR
    Q["Business Question<br/>(Net revenue by tier)"] --> SAFE["DLP v2 De-Identify -><br/>Regional Model Armor"]
    SAFE --> CTX["Context Set Grounding<br/>(lookupContext <= 10 assets)"]
    CTX --> GDA["geminidataanalytics.googleapis.com<br/>(AuthorizedSession REST +<br/>x-goog-user-project)"]
    GDA --> SQLG["sql_guard (readonly=True,<br/>>= 50 MiB, No Cross-Loc Join)"]
    SQLG --> SEM["Semantic Contract Gate<br/>(Break-It #15a: Join Key,<br/>Status Filter, Refund Formula)"]
    SEM -- "Violation" --> BLK["Fail-Closed Block<br/>(SemanticHallucinationError)"]
    SEM -- "Pass" --> EXEC["BigQuery Execution<br/>(Native + P.C.N.T + Borderless)"]
    EXEC --> EVAL["Eval Suite<br/>(Exec Accuracy + Wilson CI +<br/>gemini-4-argon Judge)"]
```

## Deep-Dive Technical Mechanics

### 1. `geminidataanalytics.googleapis.com` via `AuthorizedSession` REST

Google Cloud's [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics) extends BigQuery Conversational Analytics across BigQuery native tables, four-part **Lakehouse Iceberg REST catalog (`project.catalog.namespace.table`)** tables, and borderless cross-cloud tables through `https://geminidataanalytics.googleapis.com/v1beta/projects/{project}/locations/global:chat` (and regional/global `dataAgents` resources).

Because our workshop `pyproject.toml` stays lean and JVM-free without pinning a separate preview GAPIC wheel, `lakehouse_lab.catalog_ops.build_conversational_analytics_headers(cfg.project_id)` sets:

- `x-goog-user-project`: bills quota and API usage to the caller's active `GOOGLE_CLOUD_PROJECT`.
- `Content-Type: application/json` and `Accept: application/json`.

Every payload supplies a `datasourceReferences` block targeting BigQuery native tables (`bq.tableReferences`), four-part `P.C.N.T` Lakehouse Iceberg tables, or Looker Explores (`looker.exploreReferences`), paired with `systemInstruction` and published Context Set URIs. Model routing pins `gemini-3.8-flash` (`global`) for interactive turns and `gemini-4-argon` (`global`) for complex reasoning and faithfulness evaluation.

### 2. Looker Conversational Analytics & Agentic Workflows

In **Looker Conversational Analytics**, Gemini inspects LookML metadata—`name`, `label`, `description`, `type`, `dimension_group`, and `synonyms`—while automatically ignoring `hidden` fields. Filter values resolve against `allowed_value`, sample data (up to **`100` values**), or fuzzy lookups via Looker's suggestion API. Rather than authoring raw SQL directly, Gemini outputs structured field, filter, sort, and limit specifications while **Looker composes and runs the SQL**, enforcing join topologies, symmetric aggregates, access grants, and user attributes.

| Looker Capability | Key Configuration & Limits | Notable Operational Constraint |
| :--- | :--- | :--- |
| **Explore Data Agents** | Connect up to **`5` Explores**; custom instructions (persona, glossary, default filters) + **verified ("golden") queries**; publish to Gemini Enterprise (Preview), embed via iframe, or call via API | Optional **Advanced Analytics** executes generated Python inside a Google-managed sandbox. |
| **Dashboard Data Agents** | `1` shared default agent per user-defined or LookML dashboard; LookML uses `agent`, `is_dashboard_agent: yes`, `default_dashboard_agent`, `enabled_dashboard_agent`, and `@{CONSTANT_NAME}` | **LookML dashboard agents do not support verified queries.** |
| **Triggered Agentic Workflows** *(Preview)* | Monitor measures against thresholds every `15m`, `30m`, `hourly`, `daily`, `weekly`, or `monthly`; notify via **email, Slack, or Looker mobile app** (via Firebase) | Optional Gemini **Key driver analysis** is **disabled by default**—enable explicitly when needed. |
| **Scheduled Agentic Workflows** *(Preview)* | Recurring data reports and natural-language summaries delivered to **Slack or email** without a threshold condition | Optional **Key driver analysis** explains period-over-period shifts. |

### 3. Concise Boundary Note: Data Agent Kit (DAK)

**Data Agent Kit (DAK)** is a developer-focused plugin containing agent skills and MCP configurations for local IDE and CLI coding assistants—helping engineers author SQL, debug pipelines, and inspect GCP databases during development. It is **not** a hosted end-user BI product; use **Conversational Analytics API**, **Looker Data Agents**, or **Gemini Enterprise** (`09.3`) for governed business-user serving.

### 4. Break-It `#15a`: Ungrounded vs. Context-Set-Grounded SQL Hallucination

Given the user prompt *"Show net revenue by customer tier"*:

- **Ungrounded SQL (Fails Break-It `#15a`):**
  ```sql
  SELECT c.tier, SUM(o.total_usd) AS net_revenue_usd
  FROM orders_with_refunds AS o
  INNER JOIN customers AS c ON o.region = c.region
  GROUP BY c.tier;
  ```
  Two silent semantic bugs occur simultaneously: (1) `SUM(o.total_usd)` includes `CANCELLED` rows and omits `refund_usd` subtraction, and (2) `ON o.region = c.region` triggers a many-to-many Cartesian fan-out across every customer in the same region.
- **Context-Set-Grounded SQL (Passes Break-It `#15a`):**
  ```sql
  SELECT c.tier, SUM(o.total_usd - COALESCE(o.refund_usd, NUMERIC '0')) AS net_revenue_usd
  FROM orders_with_refunds AS o
  INNER JOIN customers AS c ON o.customer_id = c.customer_id
  WHERE o.status = 'COMPLETED'
  GROUP BY c.tier;
  ```
  In `demo.py` and `demo.ipynb`, `validate_semantic_sql_contract()` pairs `lakehouse_lab.sql_guard.validate_sql_guardrails(..., readonly=True, max_bytes_billed=cfg.max_bytes_billed)` with deterministic checks for certified join keys, forbidden fan-out joins, required status filters, and refund deductions—raising `SemanticHallucinationError` before any bad query executes. (The intentionally raising Break-It cell in `demo.ipynb` carries `tags=["raises-exception"]`.)

### 5. Accuracy & Faithfulness Evaluation Sizing

Measure every candidate agent version on deterministic golden sets using **execution accuracy** ($\hat{p} = k / n$) and the lower `95%` Wilson score bound:

$$p_{\text{low}} = \frac{\hat{p} + \frac{z^2}{2n} - z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$

Quick Python check (`z = 1.96`):

```python
p = k / n
p_low = (p + z**2 / (2 * n) - z * ((p * (1 - p) / n) + z**2 / (4 * n**2)) ** 0.5) / (1 + z**2 / n)
```

Gate CI promotion on three signals: (a) `100%` pass on `sql_guard` read-only + `>= 50 MiB` cap + zero cross-location join checks, (b) `0` semantic-contract hallucinations on certified KPIs, and (c) Wilson lower bound meeting your release threshold (for example, `>= 0.85` on a `50+` question suite), optionally supplemented by `gemini-4-argon` (`global`) faithfulness scoring on prose explanations.

### 6. Reference LookML Dashboard Agent & `AuthorizedSession` REST Pattern

Version-control LookML dashboard agents directly inside your `.dashboard.lookml` files and reuse shared definitions through LookML constants (`@{CONSTANT_NAME}`):

```lookml
- dashboard: executive_revenue_overview
  title: Executive Revenue Overview
  default_dashboard_agent: yes
  enabled_dashboard_agent: yes
  agent:
    is_dashboard_agent: yes
    instructions: "@{REVENUE_DEFINITION_RULES}"
```

For programmatic BigQuery Conversational Analytics calls without installing an extra preview GAPIC package, reuse `lakehouse_lab.catalog_ops.build_conversational_analytics_headers()` with `AuthorizedSession`:

```python
import google.auth
from google.auth.transport.requests import AuthorizedSession
from lakehouse_lab.catalog_ops import build_conversational_analytics_headers

creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
session = AuthorizedSession(creds)
headers = build_conversational_analytics_headers(cfg.project_id)
resp = session.post(chat_url, headers=headers, json=payload, timeout=30.0)
resp.raise_for_status()
```

### 7. Production Security, IAM & Troubleshooting Matrix

| Symptom / Failure Mode | Root Cause | Remediation |
| :--- | :--- | :--- |
| **`HTTP 403 USER_PROJECT_DENIED`** on `geminidataanalytics` | Missing `x-goog-user-project` header or API disabled on billing project | Enable `geminidataanalytics.googleapis.com` and send `build_conversational_analytics_headers(cfg.project_id)` |
| **`4x` inflated revenue (`HTTP 200`)** | Ungrounded model skipped `status = 'COMPLETED'`, omitted `refund_usd`, or joined on `region` (Break-It `#15a`) | Attach Context Set URI, enforce `validate_semantic_sql_contract()`, and add the question to golden CI evals |
| **Verified query rejected on LookML dashboard** | LookML dashboard agents do not support verified ("golden") queries | Move golden-query workflows to an **Explore Data Agent** (`<= 5` Explores) |
| **Triggered alert lacks root-cause summary** | Gemini **Key driver analysis** is disabled by default on Agentic Workflows | Explicitly enable Key driver analysis on the specific Triggered or Scheduled workflow |
| **Cross-location BigQuery error** | Agent joined read-only `US` public dataset against writable `us-central1` table | Run `detect_cross_location_join()` pre-flight and keep `US` vs. `us-central1` in isolated data agents |
| **Sensitive email enters LLM logs** | Model Armor invoked without prior PII de-identification | Route prompts and outputs through `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` (DLP v2 strictly before Regional Model Armor; keep project floor settings untouched) |

## Hands-On Lab Files & Execution

| File | Purpose | Offline / Live Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook with `geminidataanalytics` REST builder, Looker Agentic Workflow validator, Break-It `#15a` (`tags=["raises-exception"]`), remediation, and eval scorecard | Open in Jupyter, Colab, Colab Enterprise, Workbench, or BigQuery Studio |
| [`demo.sql`](./demo.sql) | Side-by-side numeric demonstration of Break-It `#15a` (ungrounded gross/fan-out error vs. Context-Set-grounded net revenue) over deterministic order/refund/customer rows | `tools/.venv/bin/python tools/bq_dry_run.py .../demo.sql` |
| [`demo.py`](./demo.py) | Builds `AuthorizedSession` REST payload (`x-goog-user-project`), validates Looker Explore/Dashboard/Workflow configs, runs Break-It `#15a` catch + grounded pass, computes Wilson CI | `python demo.py --print-plan` / `python demo.py --sql-dry-run` / `python demo.py` |
| [`exercise.py`](./exercise.py) & [`exercise.sql`](./exercise.sql) | Implement `guard_conversational_sql()` (combining `sql_guard` + semantic contract) and `score_eval_suite()` (execution accuracy + faithfulness + Wilson lower bound), plus SQL parity fix | `python exercise.py --print-plan` (default raises `NotImplementedError`) |
| [`solution.py`](./solution.py) & [`solution.sql`](./solution.sql) | Complete reference solution blocking hallucinated SQL and passing eval assertions | `python solution.py --print-plan` / `python solution.py` |

## Official Documentation Links

- [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics)
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Knowledge Studio Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
