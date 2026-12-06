# 07.1 — Assistant Knowledge Catalog Toggle & Federated Auth

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Scale on GCP — RAG Engine & BigQuery](../../../../learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb)

Architects frequently search the Gemini Enterprise connector catalog looking for a *"Knowledge Catalog Data Store"* — and assume the integration is missing. In Gemini Enterprise, Knowledge Catalog is **not** created as a separate indexed data store. Instead, you enable it via the app-level Assistant **`Enable Knowledge Catalog`** toggle (Preview), which supplies live catalog metadata directly to federated queries without duplicating warehouse tables into a search index.

This lesson configures that app-level Assistant toggle contract, distinguishes **1P Data Cloud MCP per-user auth (`IAM` or `OAuth 2.1`)** from **3P connectors and A2A `OAuth 2.0`**, highlights the **dual-AlloyDB security caveat**, writes an Organization Policy for **`constraints/discoveryengine.managed.allowedDataSources`**, and enforces regional alignment (`validate_regional_alignment`: `global -> us-central1`, `eu -> europe-west1`).

## 🧠 Intuition First

Copying petabytes of governed BigQuery, Spanner, or AlloyDB rows into a secondary search index creates three immediate failures: stale numbers, doubled storage costs, and broken row-level permissions. **Federated query mode** solves all three by leaving data in place and querying the source at request time under the caller's own identity.

Enabling the Assistant-level **`Enable Knowledge Catalog`** toggle works like handing the librarian the live master card catalog rather than photocopying every book in the building:

1. **No separate data store:** Toggling Knowledge Catalog on the Gemini Enterprise Assistant attaches live metadata discovery (descriptions, aspects, glossaries, certification labels, and lineage) across connected Data Cloud sources.
2. **Auth protocol split matters:** First-party Data Cloud MCP connectors enforce **per-user** authorization via **IAM pass-through or `OAuth 2.1`** (mandatory PKCE and strict redirect/resource binding). Third-party connectors and A2A `Authorization` headers use **`OAuth 2.0`** delegated user tokens.
3. **Never assume two connectors for the same database share the same auth model:** AlloyDB exposes **two** distinct connector paths — the console **1P federated connector** inherits per-user IAM trimming, whereas the **API-only `v1alpha` connector** executes with a shared service account (`AUTH_MODE_SERVICE_ACCOUNT`). Picking the wrong one silently collapses per-user row security.

## Federated Query & Identity Flow

```mermaid
flowchart TD
    USR["Signed-in Employee"] --> APP["Gemini Enterprise App (location: global | eu | us)"]
    APP --> TOG["Assistant Setting: Enable Knowledge Catalog (Preview, NOT a Data Store)"]
    APP --> POL["Org Policy: constraints/discoveryengine.managed.allowedDataSources"]
    POL --> REG{"Regional Alignment Check"}
    REG -->|"global -> us-central1 | eu -> europe-west1"| P1["1P Data Cloud MCP (IAM or OAuth 2.1, Per-User)"]
    REG -->|"global -> europe-west1"| BLK["ValueError: Regional Misalignment"]
    POL --> P3["3P Connectors & A2A (Authorization: OAuth 2.0)"]
    P1 --> BQ["bigquery_mcp / spanner / cloudsql"]
    P1 --> ADB1["AlloyDB Console 1P Federated (Per-User IAM Trimming)"]
    POL -.->|"CAUTION: Shared SA"| ADB2["AlloyDB API-only v1alpha (AUTH_MODE_SERVICE_ACCOUNT)"]
```

## Authentication & Dual-AlloyDB Comparison

Use this table during security reviews to audit every connector registered under a Gemini Enterprise application.

| Integration Surface | Auth Protocol | Execution Identity | Per-User IAM Trimming? | Review Decision |
| :--- | :--- | :--- | :---: | :--- |
| **Assistant Knowledge Catalog Toggle** | Native 1P App Setting (Preview) | End-user IAM | Yes | Enable at Assistant level; do not create a separate data store |
| **1P Data Cloud MCP (`bigquery_mcp`, `spanner`, `cloudsql`)** | IAM or `OAuth 2.1` | Per-user caller | Yes | Approved default for governed federated queries |
| **AlloyDB — Console 1P Federated Connector** | IAM or `OAuth 2.1` | Per-user caller | **Yes** | Preferred path for multi-team analytical access |
| **AlloyDB — API-only `v1alpha` Connector** | `AUTH_MODE_SERVICE_ACCOUNT` | **Shared service account** | **No** | Restrict to single-audience non-sensitive datasets or require explicit security exception |
| **3P Connectors (`custom_mcp`, SaaS)** | `OAuth 2.0` (`Authorization`) | Per-user delegated token | Source ACLs | Require least-privilege OAuth scopes and Agent Registry approval |
| **A2A Agent Invocations** | `OAuth 2.0` (`Authorization`) | Per-user delegated token | Agent + source IAM | Pair with `X-Serverless-Authorization` OIDC on Cloud Run (Lesson 07.2) |

> [!WARNING]
> **Dual-AlloyDB Caveat:** Always verify whether an AlloyDB integration uses the console 1P federated connector or the API-only `v1alpha` connector. With `AUTH_MODE_SERVICE_ACCOUNT`, every employee with access to the Gemini Enterprise app inherits the shared service account's database grants.

## Organization Policy Allowlist

Governance teams block unapproved shadow connectors across folders and projects using the managed Organization Policy constraint **`constraints/discoveryengine.managed.allowedDataSources`**. The canonical workshop allowlist restricts federated sources to five explicit values:

```yaml
name: projects/PROJECT_ID/policies/discoveryengine.managed.allowedDataSources
spec:
  rules:
    - values:
        allowedValues:
          - bigquery_mcp
          - spanner
          - cloudsql
          - alloydb
          - custom_mcp
```

Notice why `bigquery_mcp` is listed explicitly: blocking unlisted sources forces teams to register custom servers under governed `custom_mcp` policies (Lesson 07.3) rather than attaching unmanaged external exports.

## Regional Alignment Rules

Data residency and Agent Gateway routing require strict alignment between the Gemini Enterprise app location and the downstream regional gateway/runtime (`kc_ai_lab.catalog_ops.validate_regional_alignment`):

1. **`global`** app location aligns with **`global`** or **`us-central1`**.
2. **`eu`** multi-region app location aligns with **`eu`** or approved EU regions such as **`europe-west1`** (as well as `europe-west2`, `europe-west3`, `europe-west4`).
3. **`us`** multi-region app location aligns with **`us`** or approved US regions (`us-central1`, `us-east1`, `us-east4`, `us-west1`, `us-south1`).

Cross-boundary routing (such as `eu -> us-central1` or `global -> europe-west1`) fails closed with `ValueError`.

## Hands-On Walkthrough

### Console & API Verification Checklist

When configuring a licensed Gemini Enterprise project, verify these four settings in order before granting employee access:

1. **Enable Assistant toggle (Preview):** Open the target Gemini Enterprise app -> **Assistant** settings -> toggle **Enable Knowledge Catalog** on. Confirm you did **not** create a duplicate Knowledge Catalog data store under **Data Stores**.
2. **Enforce Organization Policy:** Apply `constraints/discoveryengine.managed.allowedDataSources` at the folder or project level listing only approved values (`bigquery_mcp`, `spanner`, `cloudsql`, `alloydb`, `custom_mcp`).
3. **Audit AlloyDB connector path:** For multi-user workspaces, confirm AlloyDB uses the **console 1P federated connector** (IAM or `OAuth 2.1`, per-user trimming). Any API-only `v1alpha` connector using `AUTH_MODE_SERVICE_ACCOUNT` must have a written single-audience exception.
4. **Verify regional co-location:** Confirm `global` apps route to `global` or `us-central1`, and `eu` apps route to `eu` or an approved EU region such as `europe-west1`.

### Applying the Organization Policy via `gcloud`

After inspecting the YAML printed by `demo.py`, a project or folder Organization Policy administrator applies it with:

```bash
gcloud org-policies set-policy allowed_data_sources_policy.yaml
```

### Expected `--dry-run` Output Highlights

```json
{
  "lesson": "07.1",
  "assistant_toggle": {
    "is_separate_data_store": false,
    "enable_knowledge_catalog": true,
    "release_stage": "Preview",
    "query_mode": "FEDERATED_LIVE"
  },
  "dual_alloydb_audit": [
    {"connector_mode": "console_1p_federated", "per_user_iam_trimming": true, "risk_level": "LOW"},
    {"connector_mode": "api_v1alpha", "auth_mode": "AUTH_MODE_SERVICE_ACCOUNT", "per_user_iam_trimming": false, "risk_level": "HIGH"}
  ]
}
```

### Commands

```bash
# 1. Print Assistant toggle, auth matrix, Org Policy YAML, and regional checks (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.1_assistant_knowledge_catalog_toggle_and_federated_auth/demo.py --print-plan

# 2. Validate dual-AlloyDB audit, Org Policy allowlist, and misaligned region rejection (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.1_assistant_knowledge_catalog_toggle_and_federated_auth/demo.py --dry-run

# 3. Run live Knowledge Catalog entry/context probe + guarded GEMINI_ENTERPRISE_APP_ID check
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.1_assistant_knowledge_catalog_toggle_and_federated_auth/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough. Unlicensed environments without `GEMINI_ENTERPRISE_APP_ID` receive an explicit diagnostic notice while still exercising live config, policy generation, and Knowledge Catalog SDK checks when ADC is present.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `audit_connector_auth(connector_spec)` — classify 1P vs. 3P auth (`IAM`/`OAuth 2.1` vs. `OAuth 2.0`), flag the API-only AlloyDB `v1alpha` shared-SA mode (`AUTH_MODE_SERVICE_ACCOUNT`) as `high_risk=True` unless `allow_shared_sa_exception=True`, and reject attempts to model Knowledge Catalog as `kind="data_store"`.
2. `build_allowed_datasources_org_policy(project_id, allowed_sources)` — validate every entry against the canonical set `{"bigquery_mcp", "spanner", "cloudsql", "alloydb", "custom_mcp"}` and emit the Organization Policy dict for `constraints/discoveryengine.managed.allowedDataSources`.
3. `check_deployment_topology(app_location, gateway_region)` — wrap `validate_regional_alignment` to return a structured `{"aligned": bool, "app_location": ..., "gateway_region": ..., "error": ...}` report.

Compare against [`solution.py`](./solution.py) and run `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Creating a separate KC data store** | Pass `kind="data_store"` for Knowledge Catalog | `audit_connector_auth` raises `ValueError` | Flip the app-level Assistant `Enable Knowledge Catalog` toggle instead |
| **AlloyDB privilege escalation** | Deploy API-only `v1alpha` connector with `AUTH_MODE_SERVICE_ACCOUNT` | Security audit flags `high_risk=True` (no per-user IAM trimming) | Use the console 1P federated AlloyDB connector for multi-user workspaces |
| **Protocol mismatch (`OAuth 2.0` vs `2.1`)** | Configure 1P Data Cloud MCP assuming static `OAuth 2.0` implicit flow | Rejected by 1P auth validator | Require IAM or `OAuth 2.1` (PKCE) for 1P Data Cloud MCP; reserve `OAuth 2.0` for 3P/A2A |
| **EU-to-US residency leak** | Pair `app_location="eu"` with `gateway_region="us-central1"` | `validate_regional_alignment` raises `ValueError` | Enforce `eu -> europe-west1` and `global -> us-central1` in Terraform and CI |
| **Shadow data source** | Add unlisted connector `unapproved_export` to Org Policy | Rejected by allowlist validator | Enforce `constraints/discoveryengine.managed.allowedDataSources` at the folder/org node |
| **Unlicensed tenant in CI** | Run live check with empty `GEMINI_ENTERPRISE_APP_ID` | Clean diagnostic notice; no opaque stack trace | Guard Gemini Enterprise app calls behind explicit `GEMINI_ENTERPRISE_APP_ID` presence |

## Key Takeaways

- **Toggle, not data store:** Activate Knowledge Catalog inside the Gemini Enterprise Assistant settings (`Enable Knowledge Catalog`, Preview) so metadata feeds federated queries live.
- **Know your auth split and AlloyDB path:** 1P Data Cloud MCP uses per-user IAM or `OAuth 2.1`, while 3P connectors and A2A use `OAuth 2.0`; never confuse the console 1P AlloyDB federated connector with API-only `v1alpha` `AUTH_MODE_SERVICE_ACCOUNT`.
- **Lock down sources and regions early:** Pair `constraints/discoveryengine.managed.allowedDataSources` with `validate_regional_alignment` (`global -> us-central1`, `eu -> europe-west1`).

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — IAM & Access Control | [IAM and Access Control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) |
| Knowledge Catalog — About Search | [About Search](https://docs.cloud.google.com/knowledge-catalog/docs/about-search) |
| Knowledge Catalog — Locations | [Knowledge Catalog Locations](https://docs.cloud.google.com/knowledge-catalog/docs/locations) |
| Gemini Enterprise — Connect Knowledge Catalog | [Connect Knowledge Catalog](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-knowledge-catalog) |
| Gemini Enterprise — Connect BigQuery | [Connect BigQuery](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery) |
| Gemini Enterprise — Connect AlloyDB (Federated) | [Connect AlloyDB](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-alloydb) |
| Gemini Enterprise — Connect AlloyDB Data (API) | [Connect AlloyDB Data](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-alloydb-data) |
| Gemini Enterprise — Locations | [Gemini Enterprise Locations](https://docs.cloud.google.com/gemini/enterprise/docs/locations) |
| Gemini Enterprise — Organization Policies | [Organization Policy Constraints](https://docs.cloud.google.com/gemini/enterprise/docs/org-policy-custom-constraints) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
