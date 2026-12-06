# ADR-08 — Identifier-Safe `adk_agents/`, Remote MCP & Safety Provisioning Split

**Status:** Accepted · **Module:** `08_adk_agents_hosted_mcp_and_safety_gates`

## Context

Hybrid notebook workshops use numbered lesson directories (`08.2_*`) that fail Python package identifier checks inside Google ADK `2.15.0` `NestedAgentLoader` (`adk web`). Separately, managing Regional Model Armor templates inside Terraform creates drift/provider-endpoint issues and risks accidental edits to project-wide floor settings, while invoking Model Armor before Cloud DLP v2 exposes raw PII to security logs.

## Decision

1. **Five Identifier-Safe `adk_agents/*` Packages:** Place `discovery_agent`, `enrichment_agent`, `conversational_analyst`, `guarded_analyst`, and `capstone_workflow` under `adk_agents/` (`<= 60` logical lines per lesson agent, `<= 150` capstone, zero `try/except`, zero offline branching, canonical `google.adk.integrations.*` imports, direct `LlmAgent` edges inside `Workflow` with zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`).
2. **Allowlisted Remote MCP & Toolbox:** Pin the **3 official hosted Remote MCP endpoints (15 unique tools)** in `kc_ai_lab.catalog_ops.HOSTED_MCP_ENDPOINTS` plus local MCP Toolbox (`google-adk[toolbox]` / `toolbox-adk==1.4.0`, prebuilt `search_aspect_types`). Enforce read-only toolsets (`WriteMode.BLOCKED`, `enable_data_agent_modification=False`).
3. **Ordered 3-Layer Safety & IaC Split:**
   - **Layer 1:** Metadata-First `before_tool_callback` + linear-time ReDoS-safe `sql_guard` (`0 B` billed on block).
   - **Layer 2:** Regional Cloud DLP v2 (`kc-ai-workshop-dlp-deid`) managed in **Terraform**, counting findings strictly from `overview.transformation_summaries`.
   - **Layer 3:** Regional Model Armor (`kc-ai-workshop-ma-guard`) provisioned via **Python SDK** targeting `modelarmor.<region>.rep.googleapis.com` inside `infra/bootstrap_knowledge_catalog.py` (tracked in `kc_ai_lab.ledger`, global floor settings never modified).
4. **Zero-Content Observability:** Emit metadata-only spans to `kc_ai_workshop.agent_events` via `BigQueryAgentAnalyticsPlugin` with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.

## Consequences

- **Positive:** Clean `adk web` discovery, zero raw PII reaching Model Armor logs, and deterministic owner-scoped teardown.
- **Trade-off:** Learners maintain Terraform for Cloud DLP v2 and Python bootstrap for Regional Model Armor rather than a single IaC graph.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
