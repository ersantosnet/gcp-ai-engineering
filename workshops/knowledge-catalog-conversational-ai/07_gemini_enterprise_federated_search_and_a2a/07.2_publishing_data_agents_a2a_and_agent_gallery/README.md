# 07.2 — Publishing Data Agents, A2A (`v0.3` Compat) & Agent Gallery

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [MCP & Agent-to-Agent (A2A) Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)

Building a high-precision BigQuery Data Agent or ADK workflow solves only half the enterprise problem. Business teams still need a single governed place to discover approved agents, authenticate with their own corporate identity, and suspend misbehaving agents without redeploying containers.

This lesson publishes BigQuery/Looker Data Agents and ADK applications into Gemini Enterprise over **A2A (`v0.3` compat)** using **`agents-cli publish gemini --gemini-app-id`** (requiring **`agents-cli >= 1.15.0`**), separates Cloud Run transport authentication (**`X-Serverless-Authorization`** OIDC) from end-user delegated **`OAuth 2.0`**, manages the **Agent Gallery** lifecycle (`Private` / `Enabled` / `Suspended` / `Disabled`), and accounts for daily agent-creation quotas (**`Standard=1`**, **`Plus=10`**, **`Frontline=0`**).

## 🧠 Intuition First

Think of publishing an A2A agent to Gemini Enterprise like listing a vetted internal microservice in an airport terminal with two separate security checkpoints:

1. **Checkpoint 1 — `X-Serverless-Authorization` (OIDC):** Proves to Cloud Run IAM that *Gemini Enterprise's runtime* is allowed to invoke the private container (`roles/run.invoker`). Without this header, Cloud Run drops the packet at the edge before your Python code runs.
2. **Checkpoint 2 — `Authorization: Bearer` (`OAuth 2.0`):** Carries the *signed-in employee's delegated token* into your agent so downstream BigQuery, Looker, or third-party API calls enforce per-user access controls. Putting the OIDC token into `Authorization` overwrites the user's identity and breaks delegated authorization.
3. **Agent Gallery Lifecycle:** Separates deployment from rollout. Every newly published agent starts **`Private`** (visible only to admins and pilot testers), moves to **`Enabled`** for general audience access, pauses cleanly in **`Suspended`** during an incident (preserving configuration and audit history), or retires to **`Disabled`**.

## Publishing, Dual-Header Auth & Gallery Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Private : "agents-cli publish gemini --gemini-app-id"
    Private --> Enabled : "Steward approval & eval pass"
    Enabled --> Suspended : "Incident / DQ regression pause"
    Suspended --> Enabled : "Fix verified & re-approved"
    Private --> Disabled : "Rejected in pilot"
    Enabled --> Disabled : "Planned deprecation"
    Suspended --> Disabled : "Retired after incident"
    Disabled --> [*]
```

```mermaid
sequenceDiagram
    participant User as "Employee (Gemini Enterprise UI)"
    participant GE as "Gemini Enterprise (A2A v0.3 Client)"
    participant CR as "Cloud Run IAM Edge"
    participant ADK as "Published ADK / Data Agent"
    participant BQ as "BigQuery / Looker + Knowledge Catalog"

    User->>GE: Ask Net Realized Margin by region
    GE->>CR: POST /v1/message:stream<br/>X-Serverless-Authorization: Bearer <OIDC><br/>Authorization: Bearer <User OAuth 2.0>
    CR->>CR: Verify OIDC token & roles/run.invoker
    CR->>ADK: Forward request + user OAuth 2.0 header
    ADK->>BQ: Execute governed query with user context
    BQ-->>ADK: Certified rows + Vega-Lite spec
    ADK-->>GE: Stream A2A v0.3 response artifacts
    GE-->>User: Display grounded answer
```

## CLI Publishing Contract (`agents-cli >= 1.15.0`)

Always pin and verify the CLI version before running CI publish steps; versions older than `1.15.0` lack the current Gemini Enterprise A2A `v0.3` compatibility registration flags:

```bash
# Verify CLI version meets minimum 1.15.0 floor
agents-cli --version

# Publish an A2A-enabled ADK or Data Agent app into a target Gemini Enterprise app
agents-cli publish gemini \
  --gemini-app-id "${GEMINI_ENTERPRISE_APP_ID}" \
  --project "${GOOGLE_CLOUD_PROJECT}" \
  --location "${GEMINI_ENTERPRISE_LOCATION:-global}"
```

When publishing a pure BigQuery or Looker Data Agent, pair the A2A Agent Card (`protocolVersion: "0.3"`) with Knowledge Catalog descriptions and owner metadata so the Agent Gallery displays clear certification, domain owner, and supported KPI examples before an employee starts a conversation.

## Agent Gallery States & Edition Daily Quotas

The first table defines the four operational lifecycle states in the Agent Gallery.

| State | Visible to End Users? | Accepts New Turns? | Typical Operational Use |
| :--- | :---: | :---: | :--- |
| **`Private`** | No (admins/testers only) | Test group only | Staging validation, prompt regression, and security review |
| **`Enabled`** | Yes (per IAM/group ACL) | Yes | Approved production distribution in Gemini Enterprise |
| **`Suspended`** | Shown unavailable / paused | No | Emergency circuit-breaker when upstream Auto DQ fails or costs spike |
| **`Disabled`** | No | No | Decommissioned agent retained for governance audit before deletion |

The second table summarizes daily user agent-creation quotas by Gemini Enterprise license tier.

| License Edition | Daily Agent Creation Quota | Capacity Planning Impact |
| :--- | :---: | :--- |
| **`Standard`** | `1` / day | Plan central platform-team publishing rather than ad-hoc end-user spawning |
| **`Plus`** | `10` / day | Supports analyst iteration and domain-steward prototyping |
| **`Frontline`** | `0` / day | Read/consume-only gallery access; users run centrally published `Enabled` agents |

```python
# Simple team creation-capacity check before running a workshop cohort
def cohort_daily_capacity(standard_users: int, plus_users: int, frontline_users: int) -> int:
    return standard_users * 1 + plus_users * 10 + frontline_users * 0
```

## Hands-On Walkthrough

### Pre-Publish Release Gate Checklist

Complete these five checks before moving a published agent from **`Private`** to **`Enabled`** in the Gemini Enterprise Agent Gallery:

1. **CLI floor check:** Confirm `agents-cli --version` reports `1.15.0` or newer so A2A `v0.3` compatibility fields are populated properly.
2. **Cloud Run IAM lockdown:** Confirm `allUsers` and `allAuthenticatedUsers` are absent from `roles/run.invoker`; grant invoker rights strictly to the Agent Gateway or Gemini Enterprise runtime identity.
3. **Dual-header verification:** Inspect staging logs (with zero token values logged!) to verify `X-Serverless-Authorization` carried the OIDC assertion while `Authorization` preserved the employee's `OAuth 2.0` delegated credential.
4. **Steward metadata on the Agent Card:** Confirm `displayName`, `description`, `protocolVersion: "0.3"`, and domain `skills` match the Knowledge Catalog Data Product owner and certified KPI scope.
5. **Incident runbook tested:** Confirm on-call admins know how to flip the Gallery state from **`Enabled`** to **`Suspended`** if an upstream Auto DQ scan fails or BigQuery scan spend exceeds threshold.

### Sample A2A `v0.3` Agent Card Fragment

```json
{
  "name": "kc-ai-certified-analyst",
  "protocolVersion": "0.3",
  "capabilities": {"streaming": true, "stateTransitionHistory": true},
  "authentication": {
    "transport": {"header": "X-Serverless-Authorization", "scheme": "OIDC"},
    "endUser": {"header": "Authorization", "scheme": "OAuth 2.0"}
  }
}
```

### Commands

```bash
# 1. Print A2A v0.3 Agent Card, publish CLI plan, lifecycle transitions, and edition quotas (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.2_publishing_data_agents_a2a_and_agent_gallery/demo.py --print-plan

# 2. Verify agents-cli >= 1.15.0 check, dual-header auth guard, state machine, and quotas (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.2_publishing_data_agents_a2a_and_agent_gallery/demo.py --dry-run

# 3. Check local agents-cli binary & GEMINI_ENTERPRISE_APP_ID readiness (safe on unlicensed projects)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.2_publishing_data_agents_a2a_and_agent_gallery/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `check_agents_cli_version(version_str)` — parse `major.minor.patch` (handling an optional leading `v` or tool prefix) and raise `ValueError` if below `(1, 15, 0)`.
2. `validate_dual_auth_headers(headers)` — require **both** `X-Serverless-Authorization` (OIDC transport) and `Authorization` (`OAuth 2.0` user context) with distinct `Bearer ` values so OIDC never overwrites delegated user identity.
3. `can_create_agent(edition, created_today)` & `validate_gallery_transition(current_state, target_state)` — enforce `Standard=1`, `Plus=10`, `Frontline=0` and valid transitions across `Private`, `Enabled`, `Suspended`, and `Disabled`.

Compare against [`solution.py`](./solution.py) and run `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Outdated `agents-cli`** | Run publish plan with version `1.14.9` | `check_agents_cli_version` raises `ValueError` (`>= 1.15.0` required) | Pin `agents-cli>=1.15.0` in CI images and check version pre-publish |
| **Missing `X-Serverless-Authorization`** | Send only `Authorization: Bearer` to private Cloud Run | Cloud Run returns `401`/`403` before reaching ADK code | Configure Gemini Enterprise A2A target with OIDC invoker SA on `X-Serverless-Authorization` |
| **Overwritten user token** | Pass identical token in both auth headers | `validate_dual_auth_headers` raises `ValueError` | Keep OIDC invoker token separate from end-user `OAuth 2.0` access token |
| **Invalid Gallery jump** | Attempt `Disabled -> Enabled` directly | `validate_gallery_transition` raises `ValueError` | Require re-publishing through `Private` pilot review after decommissioning |
| **Frontline quota surprise** | Expect `Frontline` users to create personal agents (`0/day`) | `can_create_agent("Frontline", 0)` returns `False` | Publish shared curated domain agents centrally with `Enabled` status |
| **Public unauthenticated Cloud Run** | Grant `allUsers` `roles/run.invoker` to avoid OIDC setup | Direct internet exposure bypassing Gemini Enterprise auth | Never allow unauthenticated invokers on enterprise data agents; enforce IAM + Agent Gateway |

## Key Takeaways

- **Pin `agents-cli >= 1.15.0`:** Publish BigQuery/Looker Data Agents and ADK apps via `agents-cli publish gemini --gemini-app-id` targeting A2A `v0.3` compatibility.
- **Keep both auth headers distinct:** Use `X-Serverless-Authorization` for Cloud Run OIDC transport auth and `Authorization` for end-user `OAuth 2.0` delegation.
- **Govern rollout and capacity:** Promote agents `Private -> Enabled` (pausing via `Suspended`), and size publishing workflows around `Standard=1`, `Plus=10`, and `Frontline=0` daily creation quotas.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Data Products Overview | [Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) |
| Knowledge Catalog — About Context | [About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Conversational Analytics — Orchestrate Agents with A2A | [Orchestrate Agents with A2A](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/orchestrate-agents-a2a) |
| Gemini Enterprise — Agents Overview | [Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview) |
| Gemini Enterprise — Agent Gallery | [Agent Gallery](https://docs.cloud.google.com/gemini/enterprise/docs/agent-gallery) |
| Gemini Enterprise — Invoke an Agent via A2A | [Invoke an Agent with A2A](https://docs.cloud.google.com/gemini/enterprise/docs/invoke-agent-a2a) |
| Gemini Enterprise — Quotas & Overages | [Quotas and Overages](https://docs.cloud.google.com/gemini/enterprise/docs/quotas-and-overages) |
| Google ADK — A2A Integration | [ADK A2A Documentation](https://adk.dev/a2a/) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
