# Lesson 05.4 — Looker Core Auto-Sync, LookML AI Curation & Explore Data Agents

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Agentic RAG](../../../../learning/13-retrieval-augmented-generation/06_agentic_rag.ipynb)

This lesson bridges **Looker Core**'s governed LookML semantic layer into **Google Cloud Knowledge Catalog** (`~4h` automated metadata sync cadence) and **Conversational Analytics (`geminidataanalytics` v1)**. You will parse real LookML files (`data/lookml_sample/*.lkml`), score AI-readiness curation signals (`label`, `description`, `synonyms`, `hidden`, `allowed_value`, `filters`), build a typed Looker **Explore Data Agent** (`<= 5` Explores recommended) with verified `LookerGoldenQuery` entries, validate the LookML Dashboard `agent:` binding (`executive_margin.dashboard.lkml`), and inspect **Advanced Analytics** sandbox and **Gemini Enterprise** publishing guardrails. When `LOOKER_INSTANCE_URI` is unset, every check runs deterministically and exits `0`.

## 🧠 Intuition First

Why do many direct-to-SQL AI agents disagree with a company's executive dashboard by 10%–20%? Because the dashboard does not query raw SQL memorized by a prompt—it queries a **LookML semantic layer** where finance and analytics engineers already codified joins, primary keys, hidden surrogate keys, enum values, and measure filters (such as `filters: [status: "-Cancelled, -Returned"]` on `net_realized_margin`).

Without bridging Looker Core and Knowledge Catalog, you end up with two broken worlds:

1. **Duplicate metric logic:** An agent talking directly to raw BigQuery tables guesses its own `SUM(gross_margin_usd)` without the `status` exclusion filter, diverging from the Looker board deck.
2. **Orphan BI lineage:** A data engineer modifies `retail_fct_orders_certified` in BigQuery with no visibility into which Looker Explores, LookML views, or executive dashboards depend on that column.

**Looker Core Metadata Auto-Sync** connects both layers automatically on roughly a **`4`-hour (`~4h`) cadence**, publishing Looker instances, projects, models, Explores, views, folders, Looks, and dashboards into Knowledge Catalog with **bidirectional BigQuery lineage** (upstream BigQuery table -> LookML view -> Explore -> dashboard, and reverse impact tracing back to BigQuery). When you pair that synced catalog graph with a curated **Looker Explore Data Agent** (`DataChatService.Chat` v1), natural-language questions compile into governed Looker queries instead of free-form unverified SQL!

## Looker Core, Knowledge Catalog & Explore Agent Architecture

BigQuery stays the compute engine, LookML stays the single metric definition layer, Knowledge Catalog captures automatic `~4h` metadata and bidirectional lineage, and `DataChatService.Chat` (v1) executes governed Looker queries inside dashboards and Gemini Enterprise.

```mermaid
flowchart LR
    BQ["BigQuery (kc_ai_workshop.retail_fct_orders_certified)"] <-->|"Bidirectional Lineage"| LK["Looker Core (retail_analytics.model.lkml + retail_orders.view.lkml)"]
    LK -->|"Auto-Sync (~4h cadence)"| KC["Knowledge Catalog (Looker Entries + Lineage Graph)"]
    LK -->|"<= 5 Curated Explores + Golden Queries"| AGENT["Explore Data Agent (retail_margin_data_agent)"]
    KC -->|"Enterprise Discovery & Impact Analysis"| GE["Gemini Enterprise (Regional Alignment)"]
    AGENT -->|"DataChatService.Chat (v1)"| DASH["LookML Dashboard (agent: retail_margin_data_agent)"]
    AGENT -->|"OAuth Caller Identity"| GE
    AGENT -.->|"Optional Ephemeral Python Sandbox"| ADV["Advanced Analytics (Looker Query Results Only)"]
```

## AI-Readiness Curation Metrics & Explore Cap

Two lightweight metrics keep Looker Explore Data Agents accurate and fast: **visible-field curation coverage** (`C_lookml`, counting *only* non-hidden fields that have at least one business annotation such as `label`, `description`, `synonyms`, `allowed_value`, or `filters`) and the **Explore count ceiling** (`<= 5` Explores recommended per agent).

$$C_{\text{lookml}} = \frac{|\lbrace f \in F_{\text{visible}} : \text{annotated}(f)\rbrace|}{|F_{\text{visible}}|}, \qquad 1 \le |E_{\text{agent}}| \le 5$$

In Python, filtering out `hidden: yes` fields before scoring ensures surrogate keys like `internal_user_surrogate` do not penalize curation or clutter agent prompts:

```python
visible = [f for f in fields if not f["hidden"]]
curation_ratio = sum(1 for f in visible if f["curation_signals"]) / max(1, len(visible))
```

In `data/lookml_sample/retail_orders.view.lkml`, `6` of `7` fields are visible (`internal_user_surrogate` has `hidden: yes`), and all `6` visible fields carry explicit curation signals—though `order_id` and `status` still benefit from adding friendly `label` or `description` text as your model matures.

## LookML Curation Signals Mapped to Agent Behavior

Every LookML parameter in `data/lookml_sample/` serves a concrete disambiguation purpose for Conversational Analytics:

| LookML Parameter | Example in `data/lookml_sample/` | Effect on Looker Explore Data Agent |
| :--- | :--- | :--- |
| `label` | `label: "Sales Region"` (`region`) | Replaces cryptic column identifiers with executive display names |
| `description` | `description: "Total gross margin excluding Cancelled and Returned orders."` | Explains business grain, exclusions, and calculation rules |
| `synonyms` | `synonyms: ["geo", "market", "territory"]` | Maps natural-language user phrasing directly to the governed field |
| `hidden: yes` | `dimension: internal_user_surrogate { hidden: yes }` | Removes internal join/surrogate keys from Explore suggestions |
| `allowed_value` | `Complete`, `Processing`, `Cancelled`, `Returned` (`status`) | Prevents invalid filter literals like `'Completed'` or `'Canceled'` |
| `filters` | `filters: [status: "-Cancelled, -Returned"]` (`net_realized_margin`) | Hard-codes business exclusions inside the measure definition |
| `agent:` (Dashboard) | `agent: retail_margin_data_agent` (`executive_margin.dashboard.lkml`) | Binds a vetted Conversational Analytics agent directly to the dashboard |

### `DataChatService.Chat` (v1) vs. `DataChatService.QueryData` (v1beta)

Remember the strict API routing contract enforced by `kc_ai_lab.ca_client`:

- **Looker and BigQuery MUST call `DataChatService.Chat` (v1)** with `DatasourceReferences(looker=LookerExploreReferences(...))` and optional `LookerGoldenQuery` verified queries inside `Context.looker_golden_queries`.
- **`DataChatService.QueryData` (v1beta) supports only the `6` operational database engines** (AlloyDB, Cloud SQL PostgreSQL/MySQL, Spanner, Bigtable, Firestore MongoDB-compatible) and **explicitly rejects Looker and BigQuery**. Calling `validate_query_data_engine("looker")` fails fast with `ValueError`.

### Advanced Analytics Sandbox Governance Note

Looker Conversational Analytics includes an optional **Advanced Analytics** capability that writes and runs Python scripts (for example, forecasting, anomaly checks, statistical summaries, or custom charts) inside an **isolated, ephemeral sandbox**. Keep three architectural boundaries in mind before enabling it:

1. **Runs post-query, not raw-warehouse:** Python operates strictly on the row set returned by the governed Looker Explore query—so Looker `access_filter`, `access_grant`, and BigQuery IAM policies continue to apply upstream.
2. **Row-cap & latency awareness:** Ephemeral Python execution adds latency and operates over bounded result sets, so keep aggregation in LookML/BigQuery and reserve Python for post-aggregation statistics or multi-step visualization.
3. **Explicit admin opt-in:** Enable Advanced Analytics only for curated agents whose Explores exclude restricted PII columns (`hidden: yes` + access grants) and verify your organization's compliance posture first.

### Publishing Explore Agents to Gemini Enterprise

When publishing a Looker Explore Data Agent into **Gemini Enterprise** (covered deeply in Module 07):

1. **Enforce regional alignment:** Validate the Gemini Enterprise app location against the serving/gateway region with `kc_ai_lab.catalog_ops.validate_regional_alignment()` (for example, `global -> us-central1` or `eu -> europe-west1`).
2. **Preserve per-user OAuth identity:** Pass caller identity via OAuth so Looker evaluates each employee's personal model sets, folder permissions, and row-level `access_filter` rules rather than running under one over-privileged shared service account.
3. **Bind `<= 5` Explores and attach verified queries:** Pair each published agent with tested `LookerGoldenQuery` examples matching the top executive questions on `executive_retail_margin`.

### Example `geminidataanalytics` (v1) Looker Explore Context

Lesson `05.4` validates this exact proto hierarchy against the installed `google-cloud-geminidataanalytics` SDK:

```python
from google.cloud import geminidataanalytics as gda

ref = gda.LookerExploreReference(
    looker_instance_uri="https://<instance>.cloud.looker.com",
    lookml_model="retail_analytics",
    explore="retail_fct_orders_certified",
)
golden = gda.LookerGoldenQuery(
    natural_language_questions=["What is Net Realized Margin by sales region?"],
    looker_query=gda.LookerQuery(
        model="retail_analytics",
        explore="retail_fct_orders_certified",
        fields=["retail_fct_orders_certified.region", "retail_fct_orders_certified.net_realized_margin"],
        sorts=["retail_fct_orders_certified.net_realized_margin desc"],
        limit="10",
    ),
)
```

### Looker Core Auto-Sync Readiness & Troubleshooting Checklist

| Symptom | Root Cause | Actionable Check |
| :--- | :--- | :--- |
| Newly merged LookML Explore missing in catalog | Auto-sync runs on a `~4h` cadence | Wait for next sync window; alert only when lag exceeds `6–8` hours |
| Agent suggests raw `user_id` surrogate key | Missing `hidden: yes` in `.view.lkml` | Run `score_lookml_ai_curation()` in CI and mark internal keys hidden |
| `ValueError` / `400` on Looker query API call | Looker routed to `v1beta` `QueryData` | Route Looker exclusively through `DataChatService.Chat` (`v1`) |
| Dashboard chat fails to load embedded agent | Renamed or missing `agent:` ID in `.dashboard.lkml` | Verify `agent:` matches a published agent ID in CI before merging |
| Gemini Enterprise publish rejected | App location / gateway region mismatch | Check alignment with `kc_ai_lab.catalog_ops.validate_regional_alignment()` |

## Key Files in This Lesson

| File | Purpose |
| :--- | :--- |
| [`demo.py`](demo.py) | Deterministic LookML parser over `data/lookml_sample/*.lkml`, AI-curation scorecard, real `geminidataanalytics` v1 Looker proto construction (`LookerExploreReference`, `LookerGoldenQuery`, `Context`), `Chat` vs `QueryData` guard, bidirectional lineage summary, Gemini Enterprise regional alignment check, and `LOOKER_INSTANCE_URI` gating |
| [`demo.ipynb`](demo.ipynb) | Interactive 5-runtime notebook with LookML inspection, field curation heatmap/bar chart, verified query proto display, dashboard `agent:` check, and deterministic Looker tenant gating |
| [`exercise.py`](exercise.py) | Hands-on learner stubs (`NotImplementedError`) covering LookML view/model/dashboard parsing, AI curation scoring, and Explore Data Agent spec building (`<= 5` Explores) |
| [`solution.py`](solution.py) | Complete self-contained reference solution with positive and negative guardrail checks (`--print-plan`, `--dry-run`) |

## Running the Lesson

Execute offline LookML parsing and `geminidataanalytics` v1 proto verification from `workshops/knowledge-catalog-conversational-ai/`:

```bash
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.4_looker_core_lookml_autosync_and_explore_agents/demo.py --print-plan
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.4_looker_core_lookml_autosync_and_explore_agents/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.4_looker_core_lookml_autosync_and_explore_agents/solution.py --dry-run
```

If you have a live Looker Core instance with Knowledge Catalog auto-sync enabled, export `LOOKER_INSTANCE_URI=https://<your-instance>.cloud.looker.com` (and optionally `GEMINI_ENTERPRISE_APP_ID` / `GEMINI_ENTERPRISE_LOCATION`). When `LOOKER_INSTANCE_URI` is empty, `demo.py` validates the local LookML bundle and SDK protos deterministically and exits `0`.

## Hands-On Exercise

Open [`exercise.py`](exercise.py) and implement the five functions raising `NotImplementedError`:

1. `parse_lookml_view`: Extract `view` name, `sql_table_name`, `label`, `description`, dimensions, and measures (including nested `allowed_value: { ... }` blocks, `synonyms`, `hidden`, and `filters`).
2. `parse_lookml_model`: Extract `connection`, `include`, and declared `explore` blocks (`name`, `label`, `description`).
3. `parse_lookml_dashboard`: Parse YAML LookML dashboard definitions and extract `dashboard`, `title`, `agent`, and referenced `(model, explore, fields)` elements.
4. `score_lookml_ai_curation`: Exclude `hidden: yes` fields and compute per-field and overall curation coverage plus actionable recommendations.
5. `build_looker_explore_agent_spec`: Enforce `1 <= len(explores) <= 5`, validate `"looker"` for `Chat` (not `QueryData`), construct `geminidataanalytics.Context` with `LookerExploreReferences` and `LookerGoldenQuery`, and validate dashboard `agent:` alignment.

Verify your implementation against [`solution.py`](solution.py).

## 💥 Break-It & Production Guardrails

Avoid these common failures when deploying Looker Core auto-sync and Explore Data Agents:

1. **Overstuffed Explore Data Agents (`> 5` Explores):** Binding 15 or 20 overlapping Looker Explores to a single Data Agent floods the prompt with near-duplicate measures, increases token costs (scaling linearly per added Explore schema), and drops Explore-selection precision. *Guardrail:* Split agents by business domain and enforce the `<= 5` Explores recommendation in CI.
2. **Expecting instant Looker-to-Catalog sync:** Deploying a new LookML model and immediately failing a CI integration test because the entry is absent from Knowledge Catalog ignores the **`~4h` Looker Core auto-sync cadence**. *Guardrail:* Decouple LookML deployment pipelines from catalog freshness checks and alert only when sync lag exceeds `> 6–8` hours.
3. **Leaking surrogate or PII fields via omitted `hidden: yes`:** Leaving raw `user_id`, internal ETL hashes, or sensitive attributes visible in an Explore lets Conversational Analytics suggest or group by them. *Guardrail:* Audit every visible field with `score_lookml_ai_curation()` and mark internal keys `hidden: yes`.
4. **Routing Looker to `DataChatService.QueryData`:** Calling `v1beta` `QueryData` against a Looker Explore fails because `QueryData` serves only the `6` operational database engines. *Guardrail:* Always route Looker agents through `DataChatService.Chat` (`v1`) and guard configs with `kc_ai_lab.ca_client.validate_chat_datasources()`.
5. **Dangling dashboard `agent:` references & unmanaged costs:** Renaming or deleting `retail_margin_data_agent` without updating `executive_margin.dashboard.lkml` breaks embedded dashboard chat, while uncached ad-hoc Explores over huge unpartitioned tables inflate BigQuery bills (at \$6.25 per TiB on-demand). *Guardrail:* Cross-check dashboard `agent:` IDs against registered Data Agents in Git CI and apply Looker datagroups + BigQuery `maximum_bytes_billed`.

## Official Documentation Links

| Topic | Official Google Cloud Documentation |
| :--- | :--- |
| Looker Core Auto-Sync in Knowledge Catalog | [Manage Looker Core metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata) |
| Data Lineage Overview | [About data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) |
| Lineage Graph Views | [View data lineage graphs](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-views) |
| Catalog Context Model | [About context in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Retrieving Data Context | [Retrieve data context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Connect Conversational Analytics to Looker | [Connect to Looker data sources](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-looker) |
| Authored Context for Looker Data Agents | [Author context for Looker data agents](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker) |
| Rendering Looker Data & Charts | [Render Looker data responses](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data) |

## License

Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.
