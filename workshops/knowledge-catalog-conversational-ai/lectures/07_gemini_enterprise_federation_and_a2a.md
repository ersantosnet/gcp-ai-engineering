# Gemini Enterprise Federation, A2A, and Grounding

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

**Module:** `07_gemini_enterprise_federated_search_and_a2a` · **Protocols:** `OAuth 2.1` / `OAuth 2.0`, A2A `v0.3`, StreamableHTTP MCP, A2UI `v0.8` / `v0.9` · **Companion Docs:** [Module 07 README](../07_gemini_enterprise_federated_search_and_a2a/README.md) · [ADR-07](../architectures/07_adr_gemini_enterprise_auth_and_gateway.md) · [Cheatsheet 06](../cheatsheets/06_ca_api_and_gemini_enterprise.md) · [Lectures Index](README.md)

## Learning Objectives

After completing this chapter, you will be able to:

1. Configure **Gemini Enterprise** semantic enrichment using the app-level Assistant **`Enable Knowledge Catalog`** toggle (Preview) and enforce connector allowlists with `constraints/discoveryengine.managed.allowedDataSources`.
2. Distinguish **first-party (1P) Data Cloud MCP authentication** (per-user IAM or `OAuth 2.1`) from **third-party (3P) connector and A2A authentication** (`OAuth 2.0` paired with `X-Serverless-Authorization` OIDC on Cloud Run), including the **dual-AlloyDB caveat**.
3. Validate regional alignment (`global -> us-central1`, `eu -> europe-west1`) to uphold data residency and prevent cross-region Gateway routing errors.
4. Publish Data Agents and custom ADK agents via **A2A `v0.3`** (`agents-cli publish gemini --gemini-app-id`, `agents-cli >= 1.15.0`), govern **Agent Gallery** lifecycle states and edition quotas, and close the **direct-A2A bypass** vulnerability with **Agent Registry** and **Agent Gateway**.
5. Score synthesized answers at claim granularity using strictly keyword-only **`CheckGroundingClient(*, ...)`** (`citation_threshold=0.6`, `enable_claim_level_score=True`, `GroundingLimits(max_facts=200)`, `4,096`-token cap) and emit declarative **A2UI (`v0.8` / `v0.9`)** surfaces.

## First-Principles Mental Model

Building a governed BigQuery Data Agent ([Lecture 06](06_conversational_analytics_and_data_agents.md)) solves *one team's* analytical interface. Distributing dozens of Data Agents, operational database connectors, SaaS tools, and custom ADK workflows across thousands of employees introduces a harder class of problems: **identity propagation, policy enforcement, discovery, and factual verification**.

Without a unified federation tier, organizations degenerate into fragmented chat portals. Each portal stores its own service account key, duplicates data-source credentials, bypasses security inspection, and forces employees to guess which bot holds certified numbers. **Gemini Enterprise** solves distribution as a four-plane control architecture:

1. **Assistant Semantic Plane:** An app-level **`Enable Knowledge Catalog`** toggle (Preview) feeds Business Glossaries, aspects, and `schema-join` relationships directly into the Assistant's planner across connected Data Cloud sources.
2. **Identity and Federation Plane:** Distinct authentication protocols keep end-user permissions intact from the browser through first-party MCP connectors, third-party SaaS APIs, and serverless A2A runtimes.
3. **Governance and Routing Plane:** **Agent Gallery**, **Agent Registry**, and **Agent Gateway** centralize approval lifecycles, tool allowlists, rate limits, audit logs, and Model Armor screening.
4. **Verification and Presentation Plane:** **`CheckGroundingClient`** checks every factual sentence in a synthesized answer against verified source `FactChunk` objects before rendering a declarative **A2UI** component tree.

```mermaid
flowchart TB
    EMP["Employee Browser Session"] --> GE["Gemini Enterprise App (global or eu)"]
    GE --> AST["Assistant: Enable Knowledge Catalog Toggle (Preview)"]

    AST -->|"1P Federated MCP (IAM or OAuth 2.1)"| DC["BigQuery | Spanner | Cloud SQL | AlloyDB (Console 1P)"]
    AST -->|"3P Connectors (OAuth 2.0)"| SAAS["External SaaS Systems"]
    AST -->|"Agent Gallery (Private / Enabled / Suspended / Disabled)"| GW["Agent Gateway + Agent Registry"]

    GW -->|"StreamableHTTP MCP"| MCP["Hosted KC MCP and Custom MCP Servers"]
    GW -->|"A2A v0.3: GET /v1/card, POST /v1/message:send|stream"| CR["Cloud Run / Agent Runtime"]
    CR -.->|"Blocked by IAM: Direct A2A bypasses Gateway!"| EMP

    CR -->|"Dual Headers: OIDC + OAuth 2.0"| AGT["Published Data Agent or ADK Agent"]
    AGT --> CG["CheckGroundingClient (<= 200 facts, <= 4,096 tokens)"]
    CG --> UI["Declarative A2UI (v0.8 / v0.9) Surface"]
```

## Assistant Knowledge Catalog Toggle and Org Policies

A frequent onboarding mistake is looking for a "Knowledge Catalog Data Store" card inside Gemini Enterprise's data-store creation wizard. **Knowledge Catalog is not a separate data store.** Instead, it is enabled via an **app-level Assistant toggle** labeled **`Enable Knowledge Catalog`** (Preview).

This architectural distinction has three practical consequences:

1. **No duplicate metadata index:** Enabling the toggle does not copy table rows or mirror BigQuery schemas into a separate search index. It lets the Assistant consult Knowledge Catalog entries, Business Glossaries (`kc-ai-enterprise-glossary`), custom certification aspects, and `dataplex-types.global.schema-join` links during query planning.
2. **Single configuration scope:** Turning the toggle on applies to the entire Gemini Enterprise Assistant application. If you run both an exploratory sandbox and a regulated finance app, isolate them as distinct Gemini Enterprise apps so Preview semantics follow your promotion gates.
3. **Preview compliance boundary:** Because the toggle and related Knowledge Catalog Context Sets remain in Preview, review data-residency, CMEK, and VPC Service Controls support in official release notes before enabling them inside sovereign production apps.

### Restricting Permitted Sources with Organization Policy

Platform security teams prevent teams from attaching unapproved connectors by enforcing the managed Organization Policy constraint **`constraints/discoveryengine.managed.allowedDataSources`**.

The table below lists the core data-source tokens relevant to Knowledge Catalog and Data Cloud architectures.

| Allowed Token | Target Integration | Auth Protocol | Typical Governance Posture |
| :--- | :--- | :--- | :--- |
| `bigquery_mcp` | 1P BigQuery hosted MCP connector | Per-user IAM or `OAuth 2.1` | Allow in analytics folders with `kc_ai_workshop` RLS/masking |
| `spanner` | 1P Spanner federated connector | Per-user IAM or `OAuth 2.1` | Allow for ledger and operational read-replica apps |
| `cloudsql` | 1P Cloud SQL (PG / MySQL) connector | Per-user IAM or `OAuth 2.1` | Allow with private IP and read-only DB roles |
| `alloydb` | 1P AlloyDB federated connector | Per-user IAM (console 1P) or shared SA (`v1alpha` API) | Allow console 1P; restrict `v1alpha` shared-SA via IAM/CI guard |
| `custom_mcp` | Organization-hosted custom MCP servers | `OAuth 2.0` / Gateway-brokered | Restrict to Agent Registry-approved internal servers |

Express the allowlist declaratively as code so every exception requires security review:

```yaml
# Enforce approved Gemini Enterprise data sources at the folder or project level
name: projects/example-analytics-proj/policies/discoveryengine.managed.allowedDataSources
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

Pairing `constraints/discoveryengine.managed.allowedDataSources` with `kc_ai_lab` policy checks blocks unauthorized third-party SaaS ingestion even when an app administrator has broad Discovery Engine editor permissions.

### Regional Alignment Invariant

Gemini Enterprise applications deploy into multi-region control planes (`global`, `us`, or `eu`), whereas Agent Gateway instances, Cloud Run runtimes, Cloud DLP templates, and Regional Model Armor endpoints live in specific regions. Misaligning these two planes triggers routing errors or breaches regional data-residency mandates.

Always validate the mapping programmatically using `validate_regional_alignment()` from [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py):

- **`global`** app location -> **`us-central1`** (or `global`)
- **`eu`** app location -> **`europe-west1`** (plus approved EU family regions: `europe-west2`, `europe-west3`, `europe-west4`)
- **`us`** app location -> **`us-central1`** (plus approved US family regions: `us-east1`, `us-east4`, `us-west1`, `us-south1`)

```python
from kc_ai_lab.catalog_ops import ALLOWED_REGIONAL_ALIGNMENTS, validate_regional_alignment

# Valid canonical pairings
validate_regional_alignment("global", "us-central1")
validate_regional_alignment("eu", "europe-west1")

# Fails fast before Terraform or deployment scripts run
try:
    validate_regional_alignment("eu", "us-central1")
except ValueError as exc:
    print(f"Residency violation blocked: {exc}")
```

## Authentication Boundaries and the Dual-AlloyDB Caveat

Conflating authentication protocols across Gemini Enterprise boundaries causes two failure modes: hard `401`/`403` outages when tokens are placed in the wrong header, and silent **privilege escalation** when a shared service account replaces end-user identity.

Compare every identity hop before approving an architecture design:

| Integration Path | Required Protocol | HTTP Header(s) | Effective Identity | Enforces Per-User RLS / Masking? |
| :--- | :--- | :--- | :--- | :---: |
| **1P Data Cloud MCP connectors** | IAM or **`OAuth 2.1`** | Platform-managed / `OAuth 2.1` bearer | Signed-in employee | Yes |
| **AlloyDB Console 1P federated connector** | IAM / **`OAuth 2.1`** | Platform-managed | Signed-in employee | Yes (per-user IAM trimming) |
| **AlloyDB API-only `v1alpha` connector** | **`AUTH_MODE_SERVICE_ACCOUNT`** | Shared service account credential | Single shared SA | **No** (shared across all app users) |
| **3P SaaS connectors** | **`OAuth 2.0`** | `Authorization: Bearer <oauth2_token>` | Delegated user (3-legged) | Depends on downstream SaaS ACLs |
| **A2A `v0.3` agent call (Cloud Run)** | **`OAuth 2.0` + OIDC** | `Authorization` (`OAuth 2.0`) + `X-Serverless-Authorization` (OIDC) | Service invoker + delegated user | Yes (when agent forwards `OAuth 2.0`) |

### Why 1P Data Cloud MCP Uses `OAuth 2.1` While 3P / A2A Uses `OAuth 2.0`

First-party Google Cloud Data Cloud MCP connectors adopt **`OAuth 2.1`** (or direct Google Cloud IAM pass-through), aligning with the modern MCP authorization specification: mandatory PKCE (`S256`) for public and confidential authorization-code flows, prohibition of the legacy implicit grant and password grant, and strict redirect-URI matching. Third-party enterprise connectors and external A2A `Authorization` headers rely on **`OAuth 2.0`** because most existing enterprise identity providers, SaaS APIs, and A2A `v0.3` client integrations issue standard OAuth 2.0 bearer tokens.

### The Dual-AlloyDB Caveat

AlloyDB presents a critical architectural trap because two separate connector paths share the product name:

1. **Console 1P Federated AlloyDB Connector:** Authenticates callers individually and preserves **per-user IAM trimming**. If a retail analyst lacks access to private-tier rows in an AlloyDB database, the query cannot surface them.
2. **API-Only `v1alpha` AlloyDB Connector:** Executes under **`AUTH_MODE_SERVICE_ACCOUNT`**, meaning every employee interacting with the Gemini Enterprise app shares the database privileges of a single service account.

> [!WARNING]
> Never expose a multi-tenant or row-restricted AlloyDB table through the API-only `v1alpha` connector (`AUTH_MODE_SERVICE_ACCOUNT`) inside a shared Gemini Enterprise app. Doing so flattens every employee to the union of the service account's privileges, bypassing per-user access controls. Isolate shared-SA connectors to dedicated single-audience apps reading pre-filtered public/internal views, or use the console 1P federated connector with per-user IAM trimming.

### Dual-Header Cloud Run Authentication for A2A

When a custom ADK agent runs on private **Cloud Run** (requiring `roles/run.invoker` to reject unauthenticated internet traffic), two separate identities must cross the HTTPS boundary simultaneously:

1. **`X-Serverless-Authorization: Bearer <OIDC_ID_TOKEN>`** proves to Cloud Run's Google Frontend proxy that *Agent Gateway / Gemini Enterprise* is authorized to invoke the container. Cloud Run verifies and strips this header before forwarding the request to your application code.
2. **`Authorization: Bearer <OAUTH2_ACCESS_TOKEN>`** stays untouched through the Cloud Run proxy and reaches the ADK agent inside the container, allowing downstream BigQuery or SaaS calls to run under the *end user's* delegated `OAuth 2.0` identity.

If a client puts the OIDC identity token into `Authorization` instead of `X-Serverless-Authorization`, Cloud Run accepts the HTTP hop, yet the agent loses the employee's `OAuth 2.0` token and fails downstream authorization with `401 Unauthorized` (or worse, falls back to the container's runtime service account).

```python
from collections.abc import Mapping

def build_cloud_run_a2a_headers(
    *,
    serverless_oidc_token: str,
    user_oauth2_access_token: str,
) -> dict[str, str]:
    """Assemble dual-header Cloud Run A2A auth without clobbering end-user OAuth 2.0 claims."""
    oidc = serverless_oidc_token.strip()
    oauth2 = user_oauth2_access_token.strip()
    if not oidc or not oauth2:
        raise ValueError("Both serverless OIDC and end-user OAuth 2.0 tokens are required.")
    if oidc == oauth2:
        raise ValueError(
            "Tokens must be distinct: X-Serverless-Authorization carries OIDC; "
            "Authorization carries end-user OAuth 2.0."
        )
    return {
        "Content-Type": "application/json",
        "X-Serverless-Authorization": f"Bearer {oidc}",
        "Authorization": f"Bearer {oauth2}",
    }

def inspect_header_safety(headers: Mapping[str, str]) -> bool:
    """Verify dual-header presence without ever logging raw bearer secret values."""
    lower = {k.lower(): v for k, v in headers.items()}
    return (
        lower.get("x-serverless-authorization", "").startswith("Bearer ")
        and lower.get("authorization", "").startswith("Bearer ")
    )
```

## Publishing Agents with A2A `v0.3` and Agent Gallery

The **Agent2Agent (A2A) `v0.3`** protocol decouples *where* an agent executes (managed Agent Runtime, Cloud Run, GKE, or a partner cloud) from *where* employees discover it (Gemini Enterprise's **Agent Gallery**).

An A2A `v0.3`-compliant agent exposes two core HTTP surfaces:

- **Discovery (`GET {base_url}/v1/card`):** Returns a structured JSON **AgentCard** declaring the agent's name, description, protocol version (`0.3`), authentication schemes (`oauth2`), input/output modes, streaming capability, and discrete skills.
- **Task Execution (`POST {base_url}/v1/message:send` and `POST {base_url}/v1/message:stream`):** Accepts JSON-RPC / HTTP message payloads for synchronous unary responses (`:send`) or Server-Sent Events streaming (`:stream`).

### Publishing via `agents-cli` (`>= 1.15.0`)

Register a deployed ADK or A2A agent directly into a target Gemini Enterprise app using **`agents-cli`** version `1.15.0` or newer:

```bash
# Verify CLI version meets minimum A2A v0.3 Gemini Enterprise contract
agents-cli --version  # Requires >= 1.15.0

# Publish a deployed governed analyst agent into a Gemini Enterprise application
agents-cli publish gemini \
  --gemini-app-id "${GEMINI_ENTERPRISE_APP_ID}" \
  --project "${GOOGLE_CLOUD_PROJECT}" \
  --location "global" \
  --display-name "KC AI Certified Mesh Analyst" \
  --description "Read-only retail, fintech, insurance, and healthcare ops analyst grounded in Knowledge Catalog."
```

Avoid putting inline sensitive tokens on command lines; rely on Application Default Credentials (`gcloud auth application-default login`) or Workload Identity Federation in CI/CD pipelines.

### Agent Gallery Lifecycle and Edition Quotas

Published agents progress through four distinct governance states in the **Agent Gallery**, separating developer iteration from organization-wide availability.

```mermaid
stateDiagram-v2
    [*] --> Private: "Author publishes agent (visible to owner / test group)"
    Private --> Enabled: "Admin reviews AgentCard, auth, and evals"
    Enabled --> Suspended: "Temporary halt (DQ failure, quota spike, incident)"
    Suspended --> Enabled: "Root cause resolved and re-verified"
    Enabled --> Disabled: "Policy retirement or deprecation"
    Suspended --> Disabled: "Permanent decommission"
    Private --> Disabled: "Abandoned draft retired"
    Disabled --> [*]
```

- **`Private`:** Visible only to the creator and designated testers during staging verification.
- **`Enabled`:** Discoverable and invocable by authorized employees in the Gemini Enterprise app.
- **`Suspended`:** Temporarily paused during an active incident (for example, when upstream `ins_claims_txn` fails Auto Data Quality checks) without losing configuration or approval history.
- **`Disabled`:** Administratively turned off for deprecated or non-compliant agents.

Daily self-service agent creation quotas depend strictly on the user's **Gemini Enterprise edition**:

| Gemini Enterprise Edition | Daily Agent Creation Quota (per User) | Intended Persona | Operational Planning Note |
| :--- | :---: | :--- | :--- |
| **`Standard`** | **`1`** | Individual knowledge worker | Publish shared departmental agents via CI instead of per-user copies |
| **`Plus`** | **`10`** | Power analyst / builder | Supports iterative staging & domain specialist authoring |
| **`Frontline`** | **`0`** | Operational / task consumer | Read-only consumption of admin-enabled Gallery agents only |

## Agent Registry, Agent Gateway, and Direct-A2A Bypass

Publishing an agent into Agent Gallery makes it *findable*; routing it through **Agent Registry** and **Agent Gateway** makes it *governable*.

- **Agent Registry (`agentregistry.googleapis.com`):** Provides the authoritative enterprise inventory of approved A2A agents and MCP servers (including Google's three hosted Knowledge Catalog and Data Lineage MCP endpoints plus vetted custom MCP servers). Security reviewers audit `AgentCard` metadata, authentication modes, owners, and declared tool allowlists in one place.
- **Agent Gateway:** Acts as the runtime policy enforcement point (PEP) sitting between Gemini Enterprise (or client agents) and upstream A2A/MCP targets. Gateway enforces ingress/egress allowlists, centralized audit logging, per-caller rate limits, token exchange, and Model Armor prompt/response policies.

### The Direct-A2A Bypass Warning

> [!CAUTION]
> **Direct-A2A Bypass Risk:** Calling an agent's underlying `GET {url}/v1/card` or `POST {url}/v1/message:send|stream` endpoint *directly* — bypassing Agent Gateway — skips every Gateway-enforced policy, including centralized Model Armor screening, egress restrictions, rate quotas, and unified gateway audit logs.

Many teams mistakenly treat Agent Gateway as a routing convenience while leaving the backing Cloud Run service invocable by `allUsers` or broad developer groups. Defend against direct-A2A bypass with four layered controls:

1. **Lock down `roles/run.invoker`:** Grant Cloud Run invoker permission *exclusively* to the Agent Gateway service identity (never `allUsers` or broad user groups).
2. **Restrict network ingress:** Configure Cloud Run ingress to internal / load-balancer-only paths backed by VPC Service Controls so external clients cannot reach `/v1/card` or `/v1/message:send`.
3. **Validate caller assertions inside the runtime:** Reject requests lacking expected Gateway-signed headers or missing valid delegated `OAuth 2.0` audience claims.
4. **Keep in-agent defense-in-depth:** Even behind Agent Gateway, retain Layer 1 Metadata Gate (`0 B`), Layer 2 Cloud DLP v2, and Layer 3 Regional Model Armor callbacks inside ADK agents ([Lecture 08](08_adk_agents_hosted_mcp_and_safety.md)) so internal lateral calls cannot skip safety screening.

```mermaid
sequenceDiagram
    participant GE as "Gemini Enterprise App"
    participant Reg as "Agent Registry"
    participant GW as "Agent Gateway (PEP)"
    participant CR as "Cloud Run A2A v0.3 Agent"
    participant CG as "CheckGrounding API"

    GE->>Reg: "Resolve approved agent binding & MCP allowlist"
    Reg-->>GE: "Gateway route (global -> us-central1)"
    GE->>GW: "POST /v1/message:stream (user OAuth 2.0)"
    GW->>GW: "Enforce rate limit, audit log & policy check"
    GW->>CR: "POST /v1/message:stream (X-Serverless-Authorization: OIDC + Authorization: OAuth 2.0)"
    CR->>CR: "Run governed SQL + collect glossary FactChunks"
    CR->>CG: "CheckGrounding (<= 200 facts, <= 4,096 tokens, threshold=0.6)"
    CG-->>CR: "GroundingResult (support_score + per-claim scores)"
    CR-->>GW: "Stream A2UI v0.9 grounded surface"
    GW-->>GE: "Deliver verified card to employee"
```

### Choosing Between Connector, Data Agent, and Custom A2A Agent

Pick the lightest integration tier that meets your semantic and workflow constraints.

| Dimension | 1P Federated MCP Connector | Published BigQuery Data Agent | Custom ADK A2A `v0.3` Agent |
| :--- | :--- | :--- | :--- |
| **Setup Effort** | Minutes (console toggle + allowlist) | Hours (`DataAgentService` `v1` code) | Days (ADK `Workflow` + Cloud Run + CI) |
| **Auth Model** | Per-user IAM or `OAuth 2.1` *(watch `v1alpha` AlloyDB!)* | Per-user IAM on agent + tables | Dual header: `OAuth 2.0` + OIDC |
| **KPI Determinism** | Relies on KC glossaries & aspects | High (`P1` `@param` `ExampleQuery`) | Highest (custom Python, DLP, Model Armor, `CheckGrounding`) |
| **Cross-System Actions** | Read-only federated queries | Read-only analytics + Vega-Lite | Multi-step workflows, HITL approvals, notifications |
| **When to Choose** | Ad-hoc exploration over clean schemas | Certified BI dashboards & executive KPIs | Regulated workflows, OLTP+OLAP joins, custom guardrails |

## Claim-Level Verification with `CheckGroundingClient`

Even when SQL returns exact rows, the synthesis LLM can hallucinate an unsupported comparison (*"EMEA grew 18% quarter over quarter"* when the query only returned current-quarter totals), misstate an exclusion predicate, or round a rate incorrectly. **Discovery Engine's Grounding Check API** (`projects.locations.groundingConfigs/check`), wrapped in Google ADK `2.15.0` by **`CheckGroundingClient`**, scores every individual claim in a candidate answer against explicit reference `FactChunk` objects.

### Verified Keyword-Only Contract

Inspecting the installed `google.adk.integrations.discovery_engine.CheckGroundingClient` reveals a strict signature rule: **every parameter is keyword-only (`*`)**. Passing positional arguments (`CheckGroundingClient(project_id, "global")`) raises `TypeError` immediately.

```python
from collections.abc import Sequence
from typing import Any
from google.adk.integrations.discovery_engine import (
    CheckGroundingClient,
    FactChunk,
    GroundingLimits,
    GroundingResult,
    GroundingStatus,
)
from kc_ai_lab.datasets import load_glossary_seed

MAX_GROUNDING_FACTS: int = 200
MAX_GROUNDING_TOKENS: int = 4_096
DEFAULT_CITATION_THRESHOLD: float = 0.6

def estimate_tokens(text: str) -> int:
    """Conservative ~4 chars/token heuristic for pre-flight budget gating."""
    cleaned = text.strip()
    return 0 if not cleaned else max(1, (len(cleaned) + 3) // 4)

def build_glossary_fact_chunks(
    *,
    query_result_summary: str,
    max_facts: int = MAX_GROUNDING_FACTS,
    token_budget: int = MAX_GROUNDING_TOKENS,
) -> list[FactChunk]:
    """Pack query evidence first, then glossary FactChunks, respecting 200-fact & 4,096-token caps."""
    if not (1 <= max_facts <= MAX_GROUNDING_FACTS):
        raise ValueError(f"max_facts must be in 1..{MAX_GROUNDING_FACTS}, got {max_facts}.")

    chunks: list[FactChunk] = []
    used_tokens = 0

    # Reserve room for primary SQL evidence before appending glossary definitions
    if query_result_summary.strip():
        ev_tokens = estimate_tokens(query_result_summary)
        if ev_tokens <= token_budget:
            chunks.append(
                FactChunk(
                    text=query_result_summary.strip(),
                    title="Verified BigQuery Result",
                    attributes={"source": "bigquery_result", "dataset": "kc_ai_workshop"},
                )
            )
            used_tokens += ev_tokens

    for term in load_glossary_seed().get("terms", ()):
        if len(chunks) >= max_facts:
            break
        synonyms = ", ".join(str(s) for s in term.get("synonyms", ()))
        cols = ", ".join(str(c) for c in term.get("linked_columns", ()))
        text = f"{term['display_name']}: {term['description']}"
        if synonyms:
            text += f" Synonyms: {synonyms}."
        if cols:
            text += f" Linked columns: {cols}."
        cost = estimate_tokens(text)
        if used_tokens + cost > token_budget:
            continue
        chunks.append(
            FactChunk(
                text=text,
                title=str(term["display_name"]),
                attributes={
                    "category_id": str(term.get("category_id", "")),
                    "term_id": str(term.get("term_id", "")),
                    "source": "knowledge_catalog_glossary",
                },
            )
        )
        used_tokens += cost
    return chunks

def create_grounding_client(
    *,
    project_id: str,
    location: str = "global",
    citation_threshold: float = DEFAULT_CITATION_THRESHOLD,
    enable_claim_level_score: bool = True,
    max_facts: int = MAX_GROUNDING_FACTS,
) -> CheckGroundingClient:
    """Instantiate CheckGroundingClient strictly with keyword-only arguments."""
    return CheckGroundingClient(
        project_id=project_id,
        location=location,
        grounding_config="default_grounding_config",
        citation_threshold=citation_threshold,
        enable_claim_level_score=enable_claim_level_score,
        limits=GroundingLimits(max_facts=max_facts),
    )
```

### Tuning `citation_threshold` and Managing the `4,096`-Token Cap

Setting `citation_threshold=0.6` with `enable_claim_level_score=True` balances precision and recall for structured analytics narratives:

- **Too low (for example `0.2`):** Weakly related numbers pass as "grounded," defeating hallucination detection.
- **Too high (for example `0.95`):** Valid rounded prose paraphrases (*"roughly 14.3%"* for `0.1429`) trigger constant false warnings, training users to ignore badges.
- **Budget math for `4,096` tokens and `200` facts:** Let `T_ans` be candidate answer tokens and `T_i` be token length of fact chunk `i`. Before invoking the API, guarantee:

$$T_{\text{ans}} + \sum_{i=1}^{k} T_i \le 4096 \quad \text{and} \quad k \le 200$$

```python
ans_tokens = 240
avg_fact_tokens = 55
safe_fact_count = min(200, (4096 - ans_tokens) // avg_fact_tokens)
print(f"Max glossary/row facts before truncation: {safe_fact_count}")  # 70
```

In practice, the `4,096`-token limit binds well before the `200`-fact limit whenever fact chunks exceed `~20` tokens each. Always pack the *exact* BigQuery output summary and the top-ranked glossary definitions first, dropping unrelated vertical definitions.

### Declarative A2UI (`v0.8` / `v0.9`) Surface Bridge

Once `CheckGroundingClient` returns a `GroundingResult`, avoid injecting raw model-generated HTML or inline JavaScript into chat surfaces. Emit a **declarative A2UI (`v0.8` or `v0.9`)** JSON payload referencing only pre-approved host UI primitives (`Card`, `Badge`, `Text`, `List`):

```python
def build_grounded_a2ui_surface(
    *,
    answer_text: str,
    result: GroundingResult | None,
    fact_titles: Sequence[str],
    schema_version: str = "0.9",
    citation_threshold: float = DEFAULT_CITATION_THRESHOLD,
) -> dict[str, Any]:
    """Emit a safe declarative A2UI (v0.8 or v0.9) card with grounding badge and citations."""
    if schema_version not in {"0.8", "0.9"}:
        raise ValueError(f"Unsupported A2UI version: {schema_version!r}")

    if result is None:
        label, severity, score = "PENDING_LIVE_CHECK", "info", None
    elif (
        result.status is GroundingStatus.OK
        and result.support_score is not None
        and result.support_score >= citation_threshold
    ):
        score = round(float(result.support_score), 4)
        label, severity = f"GROUNDED ({score:.2f})", "success"
    else:
        score = round(float(result.support_score), 4) if result.support_score is not None else None
        label, severity = f"REVIEW_REQUIRED ({result.status.value})", "warning"

    return {
        "a2uiVersion": schema_version,
        "surfaceId": "kc-ai-grounded-answer",
        "components": [
            {
                "id": "root-card",
                "type": "Card",
                "props": {"title": "Governed Analytics Answer", "elevation": 1},
                "children": ["status-badge", "answer-body", "citations-list"],
            },
            {
                "id": "status-badge",
                "type": "Badge",
                "props": {"label": label, "severity": severity, "supportScore": score},
            },
            {"id": "answer-body", "type": "Text", "props": {"text": answer_text}},
            {
                "id": "citations-list",
                "type": "List",
                "props": {"items": list(fact_titles)},
            },
        ],
    }
```

For full interactive A2UI component catalogs, stateful action callbacks, and streaming surface updates, see the companion [Google ADK Advanced Workshop](../../google-adk-advanced/README.md).

## Quotas, Latency, and Cost Considerations

Adding federation, Gateway inspection, and claim-level grounding introduces predictable operational overhead that belongs in your SLO budget:

| Stage | Typical Incremental Latency | Controlling Limit / Quota | Scaling & Cost Lever |
| :--- | :---: | :--- | :--- |
| Agent Gateway policy & routing | `15–50 ms` | Regional throughput quota | Keep Gateway region aligned (`global -> us-central1`, `eu -> europe-west1`) |
| Cloud Run A2A cold start | `0 ms` (warm) / `1–3 s` (cold) | Container `min-instances` | Set `min-instances = 1` for executive apps; scale-to-zero in dev |
| Agent Gallery self-service creation | N/A (control plane) | `Standard = 1`, `Plus = 10`, `Frontline = 0` / day | Automate team agent publishing via CI (`agents-cli publish gemini`) |
| `CheckGroundingClient` RPC | `150–450 ms` | **`<= 200` facts**, **`<= 4,096` tokens** / call | Prune fact chunks to queried vertical only; skip on deterministic error refusals |

Total end-to-end p95 latency follows additive serial composition across the Gateway hop, A2A reasoning/SQL execution, and post-synthesis grounding check:

$$L_{\text{p95}} \approx L_{\text{gateway}} + L_{\text{A2A+SQL}} + L_{\text{grounding}}$$

To preserve perceived responsiveness, stream intermediate status text over `POST /v1/message:stream` (*"Resolving certified tables..."*, *"Running BigQuery aggregation..."*, *"Verifying claims..."*) and emit the final A2UI `Card` once `CheckGroundingClient` returns its `support_score`.

## Worked Break-It and Incident Postmortems

### Incident 1: Shared-SA Privilege Escalation on AlloyDB

- **Symptom:** During a FinTech pilot, a retail-tier analyst asked Gemini Enterprise for commercial-tier account holds stored in AlloyDB and received rows restricted to the Private Banking group.
- **Root Cause:** An engineer automated connector creation via the API-only `v1alpha` AlloyDB endpoint instead of the console 1P federated connector. The `v1alpha` endpoint defaulted to **`AUTH_MODE_SERVICE_ACCOUNT`**, running all queries under a shared service account holding read access across all tiers.
- **Detection:** AlloyDB `pg_audit` logs showed every federated query executed as the shared service account principal rather than individual employee identities.
- **Fix & Permanent Guardrail:** Suspended the app immediately, replaced the connector with the console 1P federated AlloyDB connector (per-user IAM trimming), verified row filtering under a `RETAIL`-tier test user, and added a CI security gate flagging `AUTH_MODE_SERVICE_ACCOUNT` in any multi-audience configuration.

### Incident 2: Direct-A2A Script Bypassing Agent Gateway Policies

- **Symptom:** A security audit discovered an internal Slack bot invoking an ADK analytics agent on Cloud Run without appearing in Agent Gateway audit logs or triggering Gateway Model Armor rules.
- **Root Cause:** The Cloud Run service hosting `POST /v1/message:send` still carried an `allAuthenticatedUsers` binding on `roles/run.invoker` left over from prototyping. A developer copied the raw Cloud Run URL from the `AgentCard` and called it directly, bypassing Agent Gateway entirely.
- **Detection:** Comparing Cloud Run request counts against Agent Gateway request counts revealed `34%` of traffic arriving directly without the Gateway caller service account.
- **Fix & Permanent Guardrail:** Removed `allAuthenticatedUsers`, restricted `roles/run.invoker` exclusively to the Agent Gateway service account, restricted ingress behind internal load balancing, and kept in-agent Cloud DLP v2 + Regional Model Armor callbacks active as a second barrier.

### Incident 3: `401 Unauthorized` from Clobbered `Authorization` Header

- **Symptom:** After enabling Cloud Run IAM authentication on an A2A `v0.3` agent, every Gemini Enterprise call passed Cloud Run's proxy yet failed inside the container with `401 Invalid OAuth2 credentials` when querying a 3P ticketing connector.
- **Root Cause:** The caller placed the Cloud Run OIDC ID token into `Authorization: Bearer ...`, overwriting the employee's delegated `OAuth 2.0` access token.
- **Detection:** Decoding token header claims (without logging the secret) showed `aud` set to the Cloud Run URL and zero OAuth 2.0 scopes.
- **Fix & Permanent Guardrail:** Moved the Cloud Run OIDC token to **`X-Serverless-Authorization`** while keeping the delegated `OAuth 2.0` token in **`Authorization`**, enforced by `build_cloud_run_a2a_headers()`.

### Incident 4: `CheckGroundingClient` `TypeError` and Silent Evidence Truncation

- **Symptom:** A post-synthesis verifier threw `TypeError: CheckGroundingClient.__init__() takes 1 positional argument` in staging; after fixing the call signature, claims citing `hc_encounters` scored `0.12` (`REVIEW_REQUIRED`) even though the numbers were exact.
- **Root Cause:** First, `CheckGroundingClient` is strictly keyword-only (`*`). Second, the developer appended all glossary documents *before* the BigQuery query-result chunk, exhausting the **`4,096`-token cap** so the actual SQL result dropped off the end of the request.
- **Fix & Permanent Guardrail:** Switched to keyword-only instantiation (`create_grounding_client(...)`), inserted `Verified BigQuery Result` as `FactChunk[0]` before vertical-filtered glossary chunks, and enforced `GroundingLimits(max_facts=200)` alongside a pre-flight `4,096`-token estimator.

## Design Trade-Offs and Rollout Checklist

Before moving a Gemini Enterprise federation deployment from `Private` to `Enabled` in the Agent Gallery, walk through this concise architectural trade-off review:

1. **Per-user auth vs. service-account simplicity:** Always pay the upfront setup cost for per-user IAM / `OAuth 2.1` (1P) or delegated `OAuth 2.0` (3P/A2A) whenever data carries row-, column-, or tenant-level sensitivity. Shared service accounts belong only on pre-aggregated, public-within-company datasets.
2. **Inline streaming vs. gated grounding:** For exploratory questions, streaming prose immediately lowers time-to-first-token while rendering the `CheckGrounding` badge when complete. For regulated executive reporting (regulatory default rates, incurred loss ratios), buffer the final prose until `support_score >= 0.6`, falling back to a `REVIEW_REQUIRED` A2UI warning card if any claim drops below threshold.
3. **Single `global` app vs. regionalized `eu` + `us` apps:** A single `global` app (`us-central1` Gateway) minimizes operational duplication for non-sovereign teams, whereas EU GDPR or financial residency mandates require a dedicated `eu` app paired strictly with `europe-west1` (or approved EU regions) and `eu`-resident BigQuery datasets.

## Self-Check Review Questions

1. How do you connect Knowledge Catalog semantics to a Gemini Enterprise application, and why won't you find it as a standalone data store?
2. State the exact authentication protocol difference between 1P Data Cloud MCP connectors and 3P / A2A integrations, plus which two HTTP headers are required when invoking a private Cloud Run A2A agent.
3. Explain the **dual-AlloyDB caveat** and the exact security failure that occurs if you pick the wrong connector path for multi-tenant data.
4. Which Organization Policy constraint restricts permitted Gemini Enterprise connectors, and what are the five core tokens used in Data Cloud architectures?
5. What are the canonical regional alignment pairs for `global` and `eu` Gemini Enterprise apps, and what happens if `eu` routes to `us-central1`?
6. List the four Agent Gallery lifecycle states and the daily user agent-creation quotas for `Standard`, `Plus`, and `Frontline` editions.
7. Why is calling `POST {url}/v1/message:send` directly a security vulnerability even when Agent Gateway is deployed, and how do you eliminate it?
8. What happens if you call `CheckGroundingClient("my-proj", "global")`, and what two hard input limits constrain every grounding check?

<details>
<summary>Answer Key</summary>

1. Toggle the app-level Assistant **`Enable Knowledge Catalog`** setting (Preview). It enriches federated query planning directly against Knowledge Catalog metadata without copying rows into a separate search data store.
2. **1P Data Cloud MCP connectors** use per-user **IAM or `OAuth 2.1`**; **3P connectors and A2A `Authorization` headers** use **`OAuth 2.0`**. Private Cloud Run A2A hops require **`X-Serverless-Authorization`** (OIDC identity token for Cloud Run IAM) alongside **`Authorization`** (end-user `OAuth 2.0` bearer token).
3. The **console 1P federated AlloyDB connector** preserves per-user IAM trimming, whereas the **API-only `v1alpha` connector** executes under a shared service account (**`AUTH_MODE_SERVICE_ACCOUNT`**). Using `v1alpha` on row-restricted data exposes all rows readable by that service account to every employee in the app.
4. `constraints/discoveryengine.managed.allowedDataSources`, allowing explicit subsets of `bigquery_mcp`, `spanner`, `cloudsql`, `alloydb`, and `custom_mcp`.
5. `global -> us-central1` and `eu -> europe-west1` (verified via `validate_regional_alignment()`). Routing an `eu` app to `us-central1` fails validation and breaches EU regional alignment / data residency.
6. States: **`Private`**, **`Enabled`**, **`Suspended`**, and **`Disabled`**. Daily creation quotas: **`Standard = 1`**, **`Plus = 10`**, **`Frontline = 0`**.
7. Direct A2A calls (`GET /v1/card`, `POST /v1/message:send|stream`) **bypass Agent Gateway policies** (rate limits, audit logging, egress rules, and Gateway Model Armor). Eliminate direct access by granting `roles/run.invoker` exclusively to the Agent Gateway service identity, restricting ingress, and retaining in-agent safety callbacks.
8. It raises `TypeError` because `CheckGroundingClient(*, ...)` is **strictly keyword-only**. Hard limits: **`GroundingLimits(max_facts=200)`** (`200` facts) and a **`4,096`-token cap** per request.

</details>

## Official Documentation

| Topic | Official Documentation |
| :--- | :--- |
| Connect Knowledge Catalog in Gemini Enterprise | [Connect Knowledge Catalog](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-knowledge-catalog) |
| Agent Gallery & Lifecycle | [Agent Gallery](https://docs.cloud.google.com/gemini/enterprise/docs/agent-gallery) |
| Agent Registry | [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview) |
| Grounding Check REST API | [`projects.locations.groundingConfigs/check`](https://docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.groundingConfigs/check) |
| Orchestrate Data Agents via A2A | [Orchestrate Agents with A2A](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/orchestrate-agents-a2a) |
| Connect CA API via MCP | [Connect with MCP](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-mcp) |
| CA API Authentication & Access Control | [Authentication](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication) · [Access Control](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control) |
| Organization Policies & Data Residency | [Organization Policies](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/organization-policies) · [Data Residency](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-residency) |
| Knowledge Catalog MCP Overview | [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Knowledge Catalog Security & VPC-SC | [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) · [VPC Service Controls](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc) |

## Related Primers and Next Steps

- [MCP and A2A Protocols Primer](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) — hands-on protocol framing behind StreamableHTTP MCP and A2A `v0.3`.
- [RAG Evaluation and Faithfulness](../../../learning/13-retrieval-augmented-generation/04_rag_evaluation.ipynb) — conceptual grounding behind claim-level support scores.
- [Threat Modeling for LLM Applications](../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) — analyzing confused-deputy, bypass, and shared-credential threats.
- [Google ADK Advanced Workshop (A2UI `v0.8`/`v0.9`)](../../google-adk-advanced/README.md) — deep dive into declarative A2UI surfaces, Agent Gateway policies, and A2A servers/clients.
- [Next Lecture: ADK Agents, Hosted MCP, and Safety Gates](08_adk_agents_hosted_mcp_and_safety.md) — implement the 5 identifier-safe ADK `2.15.0` agent packages, 3 hosted Remote MCP endpoints, and 3-layer defense-in-depth safety pipeline.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
