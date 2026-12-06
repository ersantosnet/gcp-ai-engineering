# Lesson 09.3 — Gemini Enterprise Federated Query Mode, Workflow Builder, `acl_info` & Trace Explorer

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-OPT-IN`
**Module:** [Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../README.md)
**Companions:** [Lecture 09](../../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) · [ADR 09](../../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Every enterprise eventually asks: *"Why copy terabytes of live BigQuery revenue tables into a separate search index just so employees can ask questions in our corporate AI assistant?"* Bulk ingestion duplicates storage, introduces synchronization lag, and forces security teams to mirror row- and document-level access lists into a second system—meaning a revoked permission can stay open until the next batch re-index.

**Gemini Enterprise Federated Query Mode** flips that architecture inside out. Instead of exporting structured warehouse tables, Gemini Enterprise connects to **BigQuery, Spanner, Cloud SQL, and AlloyDB** in place over the **Model Context Protocol (MCP)** using each caller's own credentials. Attaching a Data Cloud connector in federated query mode **automatically enables Knowledge Catalog** (read-only) on the Assistant tab, letting the assistant discover authorized tables and pull business context before issuing a single query.

When you *do* ingest document-style records from BigQuery into a search data store, **Workforce Identity Federation** paired with an `acl_info` column (`user_id` and `group_id`) preserves source access boundaries, while **VPC Service Controls** lock `discoveryengine.googleapis.com` inside your perimeter and **Trace Explorer** exports W3C OpenTelemetry spans across every agent, tool, connector, and Model Armor guardrail hop.

> **Prerequisite Notice (`LIVE-OPT-IN`):** Provisioning live Gemini Enterprise apps, Workforce Identity Pools, Discovery Engine data stores, and VPC Service Controls perimeters requires an active Gemini Enterprise license, `discoveryengine.googleapis.com`, and Organization Policy Administrator permissions. All local contract checks, `acl_info` SQL templates, VPC-SC validation rules, and W3C span-tree diagnostics in this lesson run cleanly offline with zero fabricated cloud responses.

> **Math Intuition & Go Deeper:** Connect access-control set intersection, distributed trace critical-path latency, and MCP tool-calling graphs to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [MCP & A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb), [Human-in-the-Loop & Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb), and [Agent & Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Choose accurately between **Gemini Enterprise Federated Query Mode** (zero-copy Remote MCP + automatic Knowledge Catalog) and **ingested BigQuery data stores** (including the `50`-store blended search cap and unstructured BigQuery import exclusion).
2. Configure **Custom MCP server data stores** (`tools/list` dynamic discovery), honoring the default-deny Organization Policy constraint and central governance through **Agent Registry** (`roles/mcp.toolUser`).
3. Design multi-step automations in **Workflow Builder** (deterministic MCP steps vs. dynamic Gemini Agent tools, connector triggers, conditional branches, human-in-the-loop approvals, and sub-agent handoffs) published to **Agent Gallery**.
4. Model row- and document-level access propagation using **`data_store_access_control_enabled: true`**, `roles/discoveryengine.agentspaceUser`, Workforce Identity Pools, and BigQuery **`acl_info`** (`user_id` / `group_id`, `"aclEnabled": "true"`).
5. Enforce **VPC Service Controls** across `discoveryengine.googleapis.com`, `bigquery.googleapis.com`, `biglake.googleapis.com`, `dataplex.googleapis.com`, and `storage.googleapis.com`, and inspect **Trace Explorer** W3C OpenTelemetry span hierarchies (`/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool federated_search` -> `apply_guardrail`).

## Federated Query, Perimeter & Trace Topology

```mermaid
flowchart TB
    USR["Enterprise User<br/>(Workforce Identity Pool)"] --> GE["Gemini Enterprise Assistant<br/>& Agent Gallery"]
    GE --> WF["Workflow Builder<br/>(gemini-3.8-flash / gemini-4-argon<br/>+ HITL Approval Gates)"]

    subgraph Perimeter["VPC Service Controls Perimeter (us-central1)"]
        DE["discoveryengine.googleapis.com<br/>(data_store_access_control=true)"]
        KC["Knowledge Catalog (Auto-Enabled)<br/>(Read-Only Context Sets & Search)"]
        MCP["Hosted Data Cloud Remote MCP<br/>& Org-Approved Custom MCPs"]
        AR["Agent Registry + Agent Gateway<br/>(DLP v2 -> Regional Model Armor)"]
        SRC["BigQuery / Spanner /<br/>Cloud SQL / AlloyDB (Zero-Copy)"]
        IDX["Ingested BQ Doc Store<br/>(acl_info + aclEnabled=true)"]
    end

    TE["Trace Explorer (W3C OTel, 30d)<br/>StreamAssist -> invoke_agent -><br/>federated_search -> apply_guardrail"]

    WF --> DE
    DE --> KC
    DE --> AR --> MCP --> SRC
    DE --> IDX
    DE -. "Payloads Redacted by Default" .-> TE
    AR -. "SanitizeOperation trace + spanId" .-> TE
```

## Deep-Dive Technical Mechanics

### 1. Federated Query Mode vs. Ingested Data Stores

| Dimension | Federated Query Mode *(Preview)* | Ingested BigQuery Data Store |
| :--- | :--- | :--- |
| **Data Movement** | **Zero copy** — queries run in place via Remote MCP | Copies structured or unstructured rows into managed search index |
| **Supported Data Cloud Sources** | BigQuery, Spanner, Cloud SQL, AlloyDB | BigQuery tables/views (structured or unstructured metadata) |
| **Identity & Permissions** | Executes with **each end user's own credentials** (live IAM, RLS, masking) | Workforce Identity Pool + `acl_info` (`user_id`, `group_id`) + `"aclEnabled": "true"` |
| **Cross-Project Import IAM** | Evaluated against caller's live permissions | Requires granting **Discovery Engine SA** `roles/bigquery.dataViewer` |
| **Knowledge Catalog Integration** | **Automatically enabled** (read-only) on the Assistant tab | Requires explicit catalog linking / context-set URI configuration |
| **Blended Search Limit** | Up to `50` data stores per search app | Up to `50` data stores; **excludes unstructured BigQuery-imported stores** |

### 2. Custom MCP Server Data Stores, Workflow Builder & Agent Gallery

- **Dynamic Tool Discovery:** Connecting a custom MCP server prompts Gemini Enterprise to invoke `tools/list` directly, reading tool names, JSON parameter schemas, and annotations (`readOnlyHint`, `destructiveHint`).
- **Default-Off Org Policy Gate:** Custom MCP data stores are **disabled by default**. An **Organization Policy Administrator** must explicitly remove or scope the organization constraint before teams attach custom endpoints. Register approved servers in **Agent Registry** (covered further in Lesson `10.2`), granting callers `roles/mcp.toolUser` plus underlying data-plane IAM. Developer IDE tools can also declare endpoints under `mcpServers.remote_servers`.
- **Workflow Builder:** Supports attaching MCP servers either as **dedicated deterministic steps** (call a specific tool or list resources) or as **dynamic tools on Gemini Agent steps** (`gemini-3.8-flash` for routing/extraction; `gemini-4-argon` for deep synthesis). Workflows also support connector event triggers, read/write-back connectors, conditional branching, filtering, loops, **human-in-the-loop (HITL) review and approval steps**, and sub-agent handoffs.
- **Agent Gallery:** Users browse under **Agents** filtered by *Made by Google*, *From your organization*, *Your agents*, and *Marketplace* (including requesting access to Google Cloud Marketplace A2A agents), pin recurring workflows, or select **+ New agent** to launch Workflow Builder.

### 3. `acl_info` Workforce Identity & VPC Service Controls

Defense in depth requires two independent checks:

1. **Data-Store IAM:** Set `data_store_access_control_enabled: true` and grant authorized users `roles/discoveryengine.agentspaceUser` (never open broad all-user search bindings over confidential domains).
2. **Row/Document Source ACLs (`acl_info`):** For ingested BigQuery tables, define a nested `acl_info` `STRUCT` carrying `readers` arrays of `principals` (`user_id` and `group_id` matching your Workforce Identity Pool) and configure `"aclEnabled": "true"` on the data store.
3. **VPC Service Controls (VPC-SC):** Include `discoveryengine.googleapis.com`, `bigquery.googleapis.com`, `biglake.googleapis.com`, `dataplex.googleapis.com`, and `storage.googleapis.com` inside the perimeter. Knowledge Catalog requires listing `bigquery.googleapis.com` and `storage.googleapis.com` in **both** `restrictedServices` and `vpcAccessibleServices`.

### 4. W3C OpenTelemetry Spans in Trace Explorer

Enabling OpenTelemetry instrumentation exports W3C-formatted traces viewable in **Trace Explorer** or an agent's **Traces** tab across Core Assistant (`30`-day retention), Workflow Builder agents, and Deep Research agents.

Compute end-to-end critical-path latency across sequential child spans plus parallel tool calls:

$$L_{\text{total}} = L_{\text{stream}} + L_{\text{agent}} + \max_{j \in \text{parallel}} \left(L_{\text{tool}, j} + L_{\text{connector}, j}\right) + L_{\text{guardrail}}$$

Compact Python check on an exported span tree:

```python
total_ms = sum(s["duration_ms"] for s in root_spans)
guardrail_spans = [s for s in spans if s["name"].startswith("apply_guardrail")]
assert all(s["payload_redacted"] for s in spans)
```

Verify three trace invariants in production:

- **Canonical Nesting:** `/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool <tool_name>` (for example, `execute_tool federated_search`) -> `invoke_connector <connector_name>`.
- **Guardrail Correlation:** MCP and external tool traffic routed through Agent Gateway and Model Armor emits `apply_guardrail "Google Cloud Model Armor"` spans linked to `SanitizeOperation` audit logs via shared `trace` and `spanId` identifiers.
- **Default Redaction:** Prompt and response payloads stay **redacted by default** unless sensitive-content logging is explicitly enabled. Keep redaction on for any workspace handling PII or regulated financials.

### 5. Reference VPC-SC Perimeter & Custom MCP Configuration

Enclose Gemini Enterprise alongside the lakehouse storage, catalog, and compute APIs, and dual-list `bigquery.googleapis.com` and `storage.googleapis.com` in `vpcAccessibleServices` so internal Knowledge Catalog pathways succeed without perimeter violations:

```yaml
status:
  restrictedServices:
    - discoveryengine.googleapis.com
    - bigquery.googleapis.com
    - biglake.googleapis.com
    - dataplex.googleapis.com
    - storage.googleapis.com
  vpcAccessibleServices:
    enableRestriction: true
    allowedServices:
      - discoveryengine.googleapis.com
      - bigquery.googleapis.com
      - biglake.googleapis.com
      - dataplex.googleapis.com
      - storage.googleapis.com
```

For developer IDE tooling connecting to the same approved remote MCP fleet, declare servers explicitly under `mcpServers.remote_servers` (after Agent Registry governance review and `roles/mcp.toolUser` binding):

```json
{
  "mcpServers": {
    "remote_servers": {
      "bigquery": { "url": "https://bigquery.googleapis.com/mcp" },
      "knowledge_catalog": { "url": "https://dataplex.googleapis.com/mcp" }
    }
  }
}
```

### 6. Least-Privilege IAM & Operational Troubleshooting Matrix

| Role / Setting | Principal / Scope | Purpose & Common Failure Mode |
| :--- | :--- | :--- |
| `roles/discoveryengine.agentspaceUser` | Authorized enterprise users/groups | Required when `data_store_access_control_enabled: true`; missing binding hides the data store cleanly |
| `roles/bigquery.dataViewer` | Discovery Engine Service Account | Required on source dataset for **cross-project ingested** BigQuery imports (not needed to share credentials in Federated Query Mode) |
| `roles/mcp.toolUser` | End users / agent principals | Required alongside underlying data-plane IAM roles to call Google-managed remote MCP tools |
| `"aclEnabled": "true"` + `acl_info` | Ingested BigQuery document store | Enforces Workforce Identity Pool `user_id`/`group_id` checks; omit empty-reader rows fail-closed |
| Custom MCP Org Policy | Organization Policy Administrator | Custom MCP data stores are **disabled by default**; adding a custom endpoint fails until the org constraint is lifted |
| Blended Search Unstructured Error | Search app (`<= 50` stores) | Remove unstructured BigQuery-imported stores from blended search apps or isolate them in a dedicated app |

## Hands-On Lab Files & Execution

| File | Purpose | Offline / Live Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge `LIVE-OPT-IN` notebook validating Federated Query config, `acl_info` filtering, VPC-SC dual-listing, Workflow Builder JSON, and W3C Trace Explorer span trees (with clean `[PREREQUISITE NOTICE]` for opt-in mutations) | Open in Jupyter, Colab, Colab Enterprise, Workbench, or BigQuery Studio |
| [`demo.sql`](./demo.sql) | BigQuery `acl_info` structured view contract (`readers` array with `user_id`/`group_id`) plus caller-principal visibility query and `INFORMATION_SCHEMA`-free metadata check | `tools/.venv/bin/python tools/bq_dry_run.py .../demo.sql` |
| [`demo.py`](./demo.py) | Local contract validator for Federated Query Mode, blended search (`<= 50`, no unstructured BQ imports), Custom MCP org-policy gate, VPC-SC service list, and W3C span tree + guardrail correlation | `python demo.py --print-plan` / `python demo.py` |
| [`exercise.py`](./exercise.py) & [`exercise.sql`](./exercise.sql) | Implement `validate_vpc_sc_ge_perimeter()` and `audit_trace_spans()` (verifying hierarchy, `apply_guardrail` correlation, and payload redaction), plus `acl_info` row filter SQL | `python exercise.py --print-plan` (default raises `NotImplementedError`) |
| [`solution.py`](./solution.py) & [`solution.sql`](./solution.sql) | Complete reference contract validator and `acl_info` SQL query | `python solution.py --print-plan` / `python solution.py` |

## Official Documentation Links

- [Gemini Enterprise Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview)
- [Connect BigQuery to Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery)
- [Import & Govern Custom MCP Servers via Agent Registry](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [Knowledge Studio Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)
- [Model Armor Sanitize Prompts & Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
