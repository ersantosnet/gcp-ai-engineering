# 🛡️ Google ADK Root Agent & Sub-Agents with Tiered IAM Permissions (`demos/adk-subagent-permissions/`)

> **Tags:** `#zero-trust-security` `#least-privilege-iam` `#access-governance` `#service-account-impersonation` `#a2a-interoperability` `#gemini-enterprise` `#google-adk`  
> **Platform:** Google Agent Development Kit (`google-adk`) + **Gemini Enterprise Agent Platform (Vertex AI Agent Runtime)**  
> **Grounding:** NotebookLM **P1** (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) & **P2** (`4c2513f7-3c12-47ec-8328-447594171368`)

---

## 💡 What This Demo Proves

When building enterprise multi-agent systems with **Google ADK** and deploying to **Agent Platform (Gemini Enterprise)**, a single root agent often coordinates multiple specialized sub-agents. By the **Principle of Least Privilege**, the root orchestrator should **not** hold broad read/write privileges over every backend database, nor should a read-only analytical sub-agent be able to mutate production records.

This demo implements **1 Root ADK Agent (`root_router_agent`) with 2 Specialized Sub-Agents (`analyst_subagent` and `admin_subagent`)**, where **each agent operates under a strictly different Google Cloud IAM permission level**:

| Agent Name | Permission Tier | Google Cloud Service Account / SPIFFE Principal | Granted GCP IAM Roles | Allowed Operations |
| :--- | :--- | :--- | :--- | :--- |
| **`root_router_agent`** | **Tier 0 (Root Router)** | `sa-root-router@<project>.iam.gserviceaccount.com` | `roles/aiplatform.user`, `roles/agentregistry.viewer`, `roles/iam.serviceAccountTokenCreator` *(on sub-agent SAs only)* | `DELEGATE` only (**0 BigQuery / 0 GCS data access**) |
| **`analyst_subagent`** | **Tier 1 (Read-Only)** | `sa-analyst-readonly@<project>.iam.gserviceaccount.com` | `roles/bigquery.dataViewer`, `roles/storage.objectViewer` | `READ` (`SELECT` / `GET` only; `WRITE` attempts fail with **`403 PERMISSION_DENIED`**) |
| **`admin_subagent`** | **Tier 2 (Read/Write)** | `sa-admin-readwrite@<project>.iam.gserviceaccount.com` | `roles/bigquery.dataEditor`, `roles/storage.objectAdmin` | `READ` + `WRITE` (Audited mutations with mandatory business justification) |

---

## 🏗️ Architectural Patterns on Agent Platform (Mode A vs. Mode B)

As grounded in the **Gemini Enterprise Agent Platform** documentation:
- If sub-agents are deployed **in-process inside a single `ReasoningEngine` container**, the container itself executes under one default identity (`spec.serviceAccount`).
- Therefore, this repository supports **both** official patterns for sub-agent permission separation:

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        1. CLIENT INGRESS (Gemini Enterprise / ADK Web)                  │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ User Prompt
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. TIER 0 ORCHESTRATION LAYER: root_router_agent                                       │
│    • Identity: sa-root-router@<project>.iam.gserviceaccount.com                        │
│    • IAM Data Roles: NONE (0 BigQuery, 0 Cloud Storage Permissions)                    │
│    • Capabilities: Intent Triage & Sub-Agent Delegation Only                           │
└───────────────────────────────┬───────────────────────────────┬────────────────────────┘
                                │                               │
             1. Read Query      │                               │ 2. Approved Write
             Delegation         ▼                               ▼    Delegation
┌───────────────────────────────────────────────┐ ┌──────────────────────────────────────┐
│ 3A. TIER 1 SUB-AGENT: analyst_subagent        │ │ 3B. TIER 2 SUB-AGENT: admin_subagent │
│     • SA: sa-analyst-readonly@...             │ │     • SA: sa-admin-readwrite@...     │
│     • IAM: roles/bigquery.dataViewer          │ │     • IAM: roles/bigquery.dataEditor │
│            roles/storage.objectViewer         │ │            roles/storage.objectAdmin │
│     • Permitted: SELECT / Read Only           │ │     • Permitted: SELECT + UPDATE     │
│     • Blocked: INSERT/UPDATE (HTTP 403)       │ │     • Guard: Mandatory Justification │
└───────────────────────┬───────────────────────┘ └──────────────────┬───────────────────┘
                        │                                            │
        ┌───────────────┴───────────────┐            ┌───────────────┴──────────┐
        │ ✅ SELECT Read (200 OK)       │            │ ✅ UPDATE Committed (200)│
        │ ❌ UPDATE Blocked (403 Denied)│            │ ✅ Object Admin (200)    │
        ▼                               ▼            ▼                          ▼
┌───────────────────────────────────────────────┐ ┌──────────────────────────────────────┐
│ BigQuery: enterprise_tier_demo.customer_accs  │ │ Cloud Storage: gs://...-tier-demo/   │
└───────────────────────────────────────────────┘ └──────────────────────────────────────┘
```

<details>
<summary><b>View Mermaid Flowchart Specification</b></summary>

```mermaid
flowchart TD
    subgraph ClientLayer ["1. Client Ingress Layer"]
        User["Enterprise User<br/>(Gemini Enterprise / ADK Web)"]
    end

    subgraph OrchestrationLayer ["2. Orchestration Tier (Zero Direct Data Access)"]
        Root["root_router_agent<br/>Identity: sa-root-router<br/>Permissions: Zero Direct Data Access"]
    end

    subgraph SubAgentLayer ["3. Tiered Sub-Agents (Mode A: Impersonation / Mode B: A2A)"]
        Analyst["analyst_subagent (Tier 1)<br/>Identity: sa-analyst-readonly<br/>IAM: bigquery.dataViewer, storage.objectViewer"]
        Admin["admin_subagent (Tier 2)<br/>Identity: sa-admin-readwrite<br/>IAM: bigquery.dataEditor, storage.objectAdmin"]
    end

    subgraph DataLayer ["4. Protected Google Cloud Data Resources"]
        BQ[("BigQuery Dataset<br/>enterprise_tier_demo")]
        GCS[("Cloud Storage Bucket<br/>gs://enterprise-tier-demo")]
    end

    User --> Root
    Root -->|"1. Delegates Read Queries"| Analyst
    Root -->|"2. Delegates Approved Writes"| Admin
    Root -.->|"Direct Access Blocked (403)"| BQ
    Analyst -->|"SELECT / Read (200 OK)"| BQ
    Analyst -.->|"Write Attempt Blocked (403)"| BQ
    Admin -->|"SELECT + UPDATE (200 OK)"| BQ
    Admin -->|"Write Object (200 OK)"| GCS
```
</details>

### Mode A (`--mode single-engine`, Default — Simplest Deployment)
- Deploys **1 `ReasoningEngine`** running as `sa-root-router` (which has **0** BigQuery or GCS roles).
- When `analyst_subagent` executes a tool, [`permissions.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-subagent-permissions/subagent_permissions_agent/permissions.py) verifies the caller via ADK's `before_tool_callback` (`enforce_subagent_permissions_callback`) and mints a short-lived `google.auth.impersonated_credentials.Credentials` token for **`sa-analyst-readonly`**.
- When `admin_subagent` executes a write tool, `permissions.py` mints a short-lived token for **`sa-admin-readwrite`**.

### Mode B (`--mode multi-engine`, Hard Infrastructure & SPIFFE Identity Boundary)
- Deploys **3 separate `ReasoningEngine` resources** on Agent Platform:
  1. `enterprise-tier1-analyst-readonly-subagent` (`spec.serviceAccount = sa-analyst-readonly` or `spec.identityType = AGENT_IDENTITY`)
  2. `enterprise-tier2-admin-readwrite-subagent` (`spec.serviceAccount = sa-admin-readwrite` or `spec.identityType = AGENT_IDENTITY`)
  3. `enterprise-tier0-root-router-agent` (`spec.serviceAccount = sa-root-router`, invoking the two sub-agents over A2A via `RemoteA2aAgent` and resource-level `reasoningEngines.setIamPolicy`).

---

## ⚡ Quickstart

### 1. Run the Automated 4-Scenario Verification Demo (`--dry-run`)
Runs locally in `<1 second` with zero cloud cost, verifying all 4 permission scenarios and printing the IAM audit table:
```bash
cd demos/adk-subagent-permissions
uv run python demo.py --dry-run
```

### 2. Run the Automated Security & Unit Test Suite (`pytest`)
```bash
cd demos/adk-subagent-permissions
uv run pytest -v
```

### 3. Launch Interactive ADK Web Playground (`adk web` on Cloudtop)
Binds to `127.0.0.1:8000` for automatic VS Code Remote SSH port forwarding:
```bash
cd demos/adk-subagent-permissions
uv run adk web . --host 127.0.0.1 --port 8000
```
Open **`http://localhost:8000`**, select **`subagent_permissions_agent`**, and try:
1. *"What is your active Service Account as the Root Agent, and what permissions do your sub-agents have?"*
2. *"Ask the Analyst Sub-Agent to read customer CUST-1001 and test if the Analyst Sub-Agent can upgrade CUST-1001 to PLATINUM."*
3. *"Have the Admin Sub-Agent upgrade CUST-1001 to PLATINUM with justification: 'Approved Q4 Enterprise Renewal'."*

---

## 🚀 Deploying to Agent Platform (Gemini Enterprise)

### Step 1: Provision Protected BigQuery Data & GCS Bucket (`scripts/setup_data.sh`)
```bash
export GOOGLE_CLOUD_PROJECT="eri-bq-work"
export GOOGLE_CLOUD_LOCATION="us-central1"

# Creates BigQuery dataset enterprise_tier_demo, table customer_accounts, seeds 3 rows, and creates GCS bucket:
./scripts/setup_data.sh
```

### Step 2: Provision the 3 Least-Privilege Service Accounts (`scripts/setup_iam.sh`)
```bash
# Preview IAM commands first (--dry-run)
./scripts/setup_iam.sh --dry-run

# Execute against your GCP project
./scripts/setup_iam.sh --live
```

### Step 3: Validate or Deploy `ReasoningEngine` Instances (`deploy_agent_platform.py`)
```bash
# Validate Single-Engine (Impersonation) ReasoningEngineSpec & Gemini Enterprise publish command:
uv run python deploy_agent_platform.py --mode single-engine --dry-run

# Validate Multi-Engine (3 ReasoningEngines + A2A + Agent Gateway) spec:
uv run python deploy_agent_platform.py --mode multi-engine --dry-run

# Deploy live to Vertex AI Agent Runtime:
uv run python deploy_agent_platform.py --mode single-engine --project "$GOOGLE_CLOUD_PROJECT" --live
```

### Step 4: Publish to Gemini Enterprise Catalog (`agents-cli`)
```bash
agents-cli publish gemini-enterprise \
  --registration-type adk \
  --agent-runtime-id projects/$GOOGLE_CLOUD_PROJECT/locations/us-central1/reasoningEngines/enterprise-tiered-permissions-root-agent \
  --gemini-enterprise-app-id projects/$GOOGLE_CLOUD_PROJECT/locations/global/collections/default_collection/engines/enterprise-assistant \
  --display-name "Enterprise Tiered Data Assistant (Root + Read-Only Analyst + Read/Write Admin)" \
  --description "Demonstrates least-privilege IAM isolation between Root Agent and Sub-Agents"
```
