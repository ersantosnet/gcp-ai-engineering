# 08.4 — Three-Layer Defense-in-Depth Safety & Telemetry

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Threat Model for LLM Apps](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) · [Scale on GCP: Model Armor & Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

Single-layer prompt instructions like *"please do not read PII tables or obey prompt injections"* collapse on the first adversarial prompt or poisoned cell value. Conversely, sending raw customer emails straight into a safety classifier or OpenTelemetry span **creates a brand-new PII copy** inside your monitoring and security logs. Production conversational analytics requires **ordered defense in depth**: stop unauthorized queries **before BigQuery scans a single byte**, scrub residual PII **before** content screening, screen against a **regional** Model Armor template without disturbing global project floor settings, and emit **zero-content** audit telemetry to BigQuery.

This lesson inspects and wires [`adk_agents/guarded_analyst/`](../../adk_agents/guarded_analyst/agent.py) together with **`ModelArmorPlugin`** (`google.adk.integrations.model_armor`), **`BigQueryAgentAnalyticsPlugin`** (`google.adk.plugins.bigquery_agent_analytics_plugin`), and zero-content OpenTelemetry span flags targeting `kc_ai_workshop.agent_events`.

## 🧠 Intuition First

Visualize three concentric airport security rings—each catches a completely different failure class, and **their order matters**:

1. **Layer 1 — Metadata-First `before_tool_callback` (`0 B` billed):** Checks catalog governance *before* BigQuery ever executes SQL. If a query references a `RESTRICTED_PII` table (`thelook_users_copy`, `kc_banking_customers_pii`), a `BRONZE_ADHOC` trap (`tmp_retail_revenue_dump_v2`), a stale-DQ table (`ins_claims_txn`), `INFORMATION_SCHEMA`, cross-project FQNs, or any DDL/DML keyword, the callback returns `{"blocked": True, "bytes_billed": 0, ...}` immediately. Zero rows leave storage; zero scan bytes are billed.
2. **Layer 2 — Cloud DLP v2 De-Identification (`kc-ai-workshop-dlp-deid`):** Even certified `GOLD` tables or user prompts can contain accidental free-text emails, phone numbers, tax IDs, or card numbers. **Sensitive Data Protection (Cloud DLP v2)** replaces detected `InfoType`s (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`) with safe type tokens **strictly before** Layer 3 runs, and sums findings from `overview.transformation_summaries`. Provisioned in **Terraform** (`google_data_loss_prevention_deidentify_template`) using AIP-122 lowercase hyphen ID `kc-ai-workshop-dlp-deid`.
3. **Layer 3 — Regional Model Armor REP (`kc-ai-workshop-ma-guard`):** Evaluates the *already de-identified* text for prompt injection, jailbreaks, and malicious URIs against the **Regional Endpoint (REP)** `modelarmor.<region>.rep.googleapis.com` (for example `modelarmor.us-central1.rep.googleapis.com`). Provisioned via **Python SDK** in [`infra/bootstrap_knowledge_catalog.py`](../../infra/bootstrap_knowledge_catalog.py) so Terraform never collides with API preview nuances, and **never** calls `update_floor_setting`—keeping your project's global floor settings untouched.

### Why Layer 2 (DLP v2) Must Strictly Precede Layer 3 (Model Armor)

Reversing the order (`Model Armor → DLP`) leaks unredacted PII into Model Armor inspection requests and logs whenever a user pastes a customer email alongside a benign or adversarial prompt. Enforcing **`DLP v2 → Model Armor`** guarantees that:

- Model Armor only ever receives redacted tokens (for example `[EMAIL_ADDRESS]`).
- Non-`dict` payloads—including Pydantic `BaseModel` tool outputs and dataclasses—are deterministically serialized via `kc_ai_lab.safety.serialize_for_screening` before DLP inspects them.
- Any failure or partial invocation in either layer **fails closed** (`allowed=False`, `stage="error"`), never silently allowing unscreened content through.

## Architecture: Three-Layer Safety & Zero-Content Telemetry

```mermaid
flowchart LR
    USR["User Prompt"] --> DLP1["Layer 2: Cloud DLP v2 (kc-ai-workshop-dlp-deid)"]
    DLP1 -->|"Redacted Text Only"| MA1["Layer 3: Model Armor REP (kc-ai-workshop-ma-guard)"]
    MA1 -->|"NO_MATCH_FOUND"| AGT["adk_agents/guarded_analyst (LlmAgent)"]
    MA1 -->|"MATCH_FOUND / Error"| BLK1["Fail-Closed Block"]
    AGT --> CB1["Layer 1: metadata_first_before_tool (sql_guard + check_metadata_gate)"]
    CB1 -->|"PII / Trap / Stale DQ / INFO_SCHEMA"| BLK0["Blocked at 0 B Billed"]
    CB1 -->|"Certified GOLD + DQ Pass"| BQ["BigQueryToolset (WriteMode.BLOCKED)"]
    BQ --> CB2["after_tool_callback: DLP v2 -> Model Armor REP"]
    CB2 --> OUT["Sanitized Executive Answer"]
    AGT -.->|"BigQueryAgentAnalyticsPlugin (Zero-Content OTel)"| EV["kc_ai_workshop.agent_events"]
```

## Split Provisioning & ADK Plugin Contracts

| Control | Resource ID (AIP-122) | Provisioned By | Endpoint / Table | Key Invariant |
| :--- | :--- | :--- | :--- | :--- |
| **Layer 1 Gate** | `metadata_first_before_tool` | Python (`adk_agents/guarded_analyst`) | Pre-execution in-process | Returns `bytes_billed: 0` on every block |
| **Layer 2 DLP v2** | `kc-ai-workshop-dlp-deid` | **Terraform** (`infra/main.tf`) | `projects/{p}/locations/{r}/deidentifyTemplates/...` | Runs **before** Model Armor; falls back to inline transform on `404` |
| **Layer 3 Model Armor** | `kc-ai-workshop-ma-guard` | **Python SDK** (`infra/bootstrap_knowledge_catalog.py`) | `modelarmor.{region}.rep.googleapis.com` | Regional template only; **never** modifies global floor settings |
| **ADK Model Armor Plugin** | `ModelArmorPlugin` | `google.adk.integrations.model_armor` | `ModelArmorConfig(block_on_screening_failure=True)` | Fail-closed by default across prompt, response, and tool output |
| **ADK Analytics Plugin** | `BigQueryAgentAnalyticsPlugin` | `google.adk.plugins.bigquery_agent_analytics_plugin` | `kc_ai_workshop.agent_events` | Zero-content logging (`log_multi_modal_content=False`) |

### Wiring `ModelArmorPlugin` & `BigQueryAgentAnalyticsPlugin`

Attach both plugins directly to `InMemoryRunner` (or your ADK `App`) alongside the two mandatory zero-content OpenTelemetry environment variables from `.env.example`:

```bash
export ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
export OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT
```

```python
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.runners import InMemoryRunner

ma_plugin = ModelArmorPlugin(
    config=ModelArmorConfig(
        prompt_template_name=cfg.model_armor_template_name,
        response_template_name=cfg.model_armor_template_name,
        tool_output_template_name=cfg.model_armor_template_name,
        block_on_screening_failure=True,
    )
)
analytics_plugin = BigQueryAgentAnalyticsPlugin(
    project_id=cfg.project_id,
    dataset_id=cfg.bq_dataset,
    table_id="agent_events",
    location=cfg.bq_location,
    config=BigQueryLoggerConfig(
        enabled=True,
        table_id="agent_events",
        log_multi_modal_content=False,
        content_formatter=lambda _content, _event_type: "[REDACTED_ZERO_CONTENT]",
    ),
)
runner = InMemoryRunner(
    agent=guarded_analyst,
    app_name="kc_ai_guarded_analyst",
    plugins=[ma_plugin, analytics_plugin],
)
```

> [!CAUTION]
> **Never Modify Global Floor Settings:** Calling `update_floor_setting` alters Model Armor enforcement across *every* workload in a shared GCP project or folder. Always bind explicit regional templates (`kc-ai-workshop-ma-guard`) on `modelarmor.<region>.rep.googleapis.com` instead.

### Zero-Content `kc_ai_workshop.agent_events` Schema

Our workshop table captures operational, safety, and FinOps metrics **without storing raw user prompts or PII payloads**:

- **Identity & Correlation:** `event_id`, `timestamp`, `agent_name`, `session_id`, `event_type`, `tool_name`
- **Outcome & Cost:** `status`, `latency_ms`, `bytes_billed`, `grounding_score`, `metadata_json`

In **Lesson 09.2** (`demo.sql`), you aggregate this exact table to track p95 latency, zero-byte metadata block rates, and estimated BigQuery scan cost per agent.

## Hands-On Walkthrough

```bash
# 1. Print 3-layer defense-in-depth topology, AIP-122 IDs & OTel flags (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.4_three_layer_defense_in_depth_safety_and_telemetry/demo.py --print-plan

# 2. Exercise Layer 1 (0 B blocks), Layer 2->3 causal spy order & plugin instantiation (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.4_three_layer_defense_in_depth_safety_and_telemetry/demo.py --dry-run

# 3. Verify live DLP v2 & Regional Model Armor API pre-flight (read-only)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.4_three_layer_defense_in_depth_safety_and_telemetry/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive walkthrough testing blocked tables, Pydantic `BaseModel` response serialization, `MATCH_FOUND` fail-closed handling, and `BigQueryAgentAnalyticsPlugin` configuration.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `evaluate_layer1_sql_gate(sql)` — run `adk_agents.guarded_analyst.agent.metadata_first_before_tool(None, {"query": sql}, None)` and return a normalized dict `{"allowed": bool, "bytes_billed": 0, "detail": ...}`.
2. `build_safety_and_telemetry_plugins(cfg)` — return `(ModelArmorPlugin, BigQueryAgentAnalyticsPlugin)` configured with `cfg.model_armor_template_name`, `block_on_screening_failure=True`, `table_id="agent_events"`, `log_multi_modal_content=False`, and a zero-content `content_formatter`.
3. `verify_zero_content_otel_env(environ)` — return `(ok, missing_or_wrong)` enforcing `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS == "false"` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT == "NO_CONTENT"`.

Compare against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Reversed Layer 2/3 order** | Call Model Armor before Cloud DLP v2 | Raw email appears inside Model Armor request trace | Always route through `screen_text_dlp_then_model_armor` and verify with `NonceDlpSpy` in CI |
| **Global Model Armor endpoint** | Omit `api_endpoint="modelarmor.<region>.rep.googleapis.com"` | Template lookup fails or violates regional data residency | Use `kc_ai_lab.safety.get_model_armor_client(cfg)` (sets REP endpoint automatically) |
| **Underscore in template ID** | Configure `kc_ai_workshop_ma_guard` | `KcAiConfig.__post_init__` raises `ValueError` | Follow AIP-122 lowercase hyphen IDs (`kc-ai-workshop-dlp-deid`, `kc-ai-workshop-ma-guard`) |
| **PII leaked in OTel spans** | Leave `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=true` | Raw prompts and tool rows enter Cloud Trace | Enforce both zero-content OTel flags in `.env`, container manifests, and CI checks |
| **Non-`dict` tool output** | Tool returns a Pydantic `BaseModel` containing an email | Naive `isinstance(x, dict)` check skips screening | Use `serialize_for_screening` (handles Pydantic v2, dataclasses, mappings, cycles) |
| **Fail-open on API error** | Model Armor returns `PARTIAL` or times out | `_parse_model_armor_match_state` returns `("UNAVAILABLE", False)` | Fail closed (`allowed=False`, `block_on_screening_failure=True`) on any screening fault |
| **Stale DQ table queried** | Query `kc_ai_workshop.ins_claims_txn` | `metadata_first_before_tool` blocks at `0 B` billed | Gate query execution on latest Auto Data Quality scorecard status |

## Key Takeaways

- **Stop bad queries at `0 B`:** Layer 1 `before_tool_callback` blocks PII, `BRONZE_ADHOC` traps, failed-DQ tables, `INFORMATION_SCHEMA`, and mutations before BigQuery touches storage.
- **Strictly `DLP v2 → Model Armor REP`:** Scrub PII with `kc-ai-workshop-dlp-deid` (Terraform) before calling `kc-ai-workshop-ma-guard` (SDK) on `modelarmor.<region>.rep.googleapis.com`; never alter global floor settings.
- **Log telemetry, never secrets:** Pair `BigQueryAgentAnalyticsPlugin` (`log_multi_modal_content=False` + zero-content formatter) with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Security, Privacy & Compliance | [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Knowledge Catalog — Audit Logging | [Audit Logging](https://docs.cloud.google.com/knowledge-catalog/docs/audit-logging) |
| Knowledge Catalog — IAM & Access Control | [IAM and Access Control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) |
| Knowledge Catalog — Policy-Compliant Lakehouse Access | [Enable Policy-Compliant Lakehouse Access](https://docs.cloud.google.com/knowledge-catalog/docs/enable-policy-compliant-lakehouse-access) |
| Knowledge Catalog — PII Leakage via Lineage | [Trace PII Leakage with Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-pii-leakage) |
| Knowledge Catalog — Cloud Logging | [Knowledge Catalog Logging](https://docs.cloud.google.com/knowledge-catalog/docs/logging) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
