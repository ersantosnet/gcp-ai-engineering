# Module 03: Context Engineering, Plugins, Sandboxes, and Consumption Tiers (`m03_context_engineering_and_extensibility`)

> **Track:** Google ADK Advanced (Stage 3 — TheLook Governed Data Agent) | **Estimated time:** 2 h 45 min | **Lessons:** 5 (`l03_1`–`l03_5`) | **Google Cloud services:** Vertex AI Context Cache, BigQuery Agent Analytics, Agent Registry Skills (Preview), Agent Sandbox & Cloud Run Sandbox (Preview), Vertex AI PayGo Consumption Tiers

## Overview

Module 03 equips the **TheLook Stage 3 governed data agent** for sustained production scale: keeping large governance handbooks affordable with explicit **Vertex AI context caching** and **sliding-window event compaction**, streaming structured telemetry into **`agent_analytics.agent_events`** via **`BigQueryAgentAnalyticsPlugin`** while guarding tool calls with **`ToolCallIntegrityPlugin`**, loading modular domain playbooks through **`SkillToolset`** and **`GCPSkillRegistry`**, executing untrusted analytical Python inside isolated **Agent Engine & Cloud Run Sandboxes**, and optimizing spend across **Standard, Flex, and Priority PayGo** consumption tiers.

Every lesson respects strict honesty and hygiene contracts: zero fabricated cache hit counts offline, `App(plugins=[...])` (never deprecated `Runner(plugins=...)`), `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, labeled `[preview-dry-run]` fallbacks for Preview services (`l03_3`, `l03_4`), and explicit `trafficType` verification on Vertex AI `global` Flex PayGo (`l03_5`).

## Module Progression

```mermaid
flowchart LR
    L1["l03_1<br/>Context Caching &<br/>Events Compaction"] --> L2["l03_2<br/>Plugins & BigQuery<br/>Agent Analytics"]
    L2 --> L3["l03_3<br/>SkillToolset &<br/>Skill Registry (Preview)"]
    L3 --> L4["l03_4<br/>Agent & Cloud Run<br/>Sandboxes (Preview)"]
    L4 --> L5["l03_5<br/>PayGo Tiers &<br/>trafficType Verification"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Google Cloud Services | Stage | Live Smoke |
| :--- | :--- | :--- | :--- | :---: | :---: |
| [`l03_1_context_caching_and_compaction`](l03_1_context_caching_and_compaction/README.md) | Prefix caching (`min_tokens=4096`) + sliding-window compaction (`interval=3`) | `ContextCacheConfig`, `EventsCompactionConfig`, `App` | Vertex AI Context Cache | GA | **Yes** |
| [`l03_2_plugins_and_bigquery_agent_analytics`](l03_2_plugins_and_bigquery_agent_analytics/README.md) | Custom `BasePlugin`, `BigQueryAgentAnalyticsPlugin` -> `agent_events`, HMAC integrity | `BasePlugin`, `BigQueryAgentAnalyticsPlugin`, `ToolCallIntegrityPlugin`, `GlobalInstructionPlugin`, `ContextFilterPlugin` | BigQuery | GA | **Yes** |
| [`l03_3_agent_skills_and_skill_registry`](l03_3_agent_skills_and_skill_registry/README.md) | Progressive skill disclosure (`L1`->`L2`->`L3`) + Registry scanning policies | `load_skill_from_dir`, `SkillToolset`, `GCPSkillRegistry` | Agent Registry Skills | **Preview** (`v1alpha`, dry-run) | Dry-run / conditional |
| [`l03_4_agent_sandbox_code_execution`](l03_4_agent_sandbox_code_execution/README.md) | Isolated gVisor microVM & stateless Cloud Run code execution sandboxes | `AgentEngineSandboxCodeExecutor`, `CloudRunSandboxCodeExecutor` | Agent Sandbox, Cloud Run, BigQuery | **Preview** (dry-run) | **Yes** (or dry-run) |
| [`l03_5_consumption_tiers_and_model_routing`](l03_5_consumption_tiers_and_model_routing/README.md) | Standard, Flex (`global`-only, 50% off), and Priority PayGo headers + `trafficType` | `RunConfig`, `ServiceTier`, `types.HttpOptions`, `types.TrafficType`, `before_model_callback` | Vertex AI PayGo | GA | **Yes** |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 03 — Context Engineering, Built-In Plugins, Sandboxes & Consumption Tiers](../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md)
- **Architecture Decision Record:** [Architecture 03 — Context Cache, Plugins, Sandbox, and PayGo Topology](../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md)
- **Quick Reference Cheatsheet:** [Cheatsheet 03 — Context Cache, Consumption Tiers, and Built-In Plugins](../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md)
- **Instructor Slide Deck:** [Deck 02 — Context, Plugins, Sandboxes, and Knowledge Backends](../slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md)

## Key Intuitions and Production Guardrails

| Capability | Operational Rule | Why It Matters in Production |
| :--- | :--- | :--- |
| **Honest Cache Measurement (`l03_1`)** | Keep prompt prefixes byte-identical (`>= 4,096` tokens) and NEVER fabricate cached token counts offline (`cached=0` offline; real measured `> 0` live). | Cuts cached input spend by 90% on PayGo and lowers PT burndown 10:1 (`0.1`) on Gemini 3.x and 20:1 (`0.05`) on Gemini 4. |
| **Plugin Registration Order (`l03_2`)** | Attach plugins via `App(plugins=[...])`, register `BigQueryAgentAnalyticsPlugin` FIRST, set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and call `await bq_plugin.close(close_background_transport=True)`. | Ensures downstream plugins cannot swallow events before analytics logging, protects PII in traces, and flushes Storage Write API streams cleanly. |
| **Progressive Skill Disclosure (`l03_3`)** | Package skills with root `SKILL.md` frontmatter (`name`, `description`), use `private-` IDs, and enforce `ENABLED_BLOCKING` scanning in Skill Registry. | Keeps prompt context lean until a playbook is needed and blocks malicious skill payloads prior to publication. |
| **Isolated Sandboxes (`l03_4`)** | Use `AgentEngineSandboxCodeExecutor()` (omitting static `sandbox_resource_name`) for stateful sessions and `CloudRunSandboxCodeExecutor(allow_egress=False)` for stateless Cloud Run (`--with_cloud_run_sandbox`). | Prevents cross-tenant state bleed and replaces deprecated `VertexAiCodeExecutor` without local host execution risk. |
| **PayGo Header Contract (`l03_5`)** | Use `X-Vertex-AI-LLM-Request-Type: shared` + `X-Vertex-AI-LLM-Shared-Request-Type` (`flex` or `priority`) on `generate_content` (never rely on `RunConfig.service_tier`), pin Flex to `global` + Gemini 3.x (not `gemini-4-argon`), and assert `usage_metadata.traffic_type`. | `generate_content` silently ignores `RunConfig.service_tier` (interactions API only), and checking `trafficType` catches silent downgrades to `ON_DEMAND`. |

## Quickstart Commands

```bash
# Run Module 03 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/demo.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/demo.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/demo.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/demo.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/demo.py --offline

# Run curated live Vertex AI / BigQuery smoke lessons (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/demo.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/demo.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/demo.py
```

## TheLook Stage 3 Role

Module 03 transforms the Stage 3 TheLook analyst from a working protocol-connected agent into a cost-optimized, observable, and safely extensible enterprise runtime:

| Stage 3 Requirement | Module 03 Lesson | Production Guarantee |
| :--- | :--- | :--- |
| Bounded prompt cost on large handbooks | `l03_1_context_caching_and_compaction` | Explicit Vertex AI prefix caching (`min_tokens=4096`) + sliding-window compaction (`interval=3`) with zero fabricated cache hits offline |
| Auditable fleet telemetry & tool integrity | `l03_2_plugins_and_bigquery_agent_analytics` | `BigQueryAgentAnalyticsPlugin` first in `App(plugins=[...])` -> `agent_events`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and `ToolCallIntegrityPlugin` HMAC verification |
| Governed domain SOPs without prompt bloat | `l03_3_agent_skills_and_skill_registry` | `SkillToolset` L1->L2->L3 progressive disclosure + Preview `GCPSkillRegistry` (`ENABLED_BLOCKING` scan & labeled `[preview-dry-run]` manifest) |
| Zero-trust analytical Python execution | `l03_4_agent_sandbox_code_execution` | Per-session `AgentEngineSandboxCodeExecutor` (Preview gVisor) and stateless `CloudRunSandboxCodeExecutor(allow_egress=False)` |
| Workload-aware Vertex AI spend control | `l03_5_consumption_tiers_and_model_routing` | Explicit `X-Vertex-AI-LLM-*` headers on `generate_content`, `global`-only Flex eligibility (`gemini-3.8-flash`), and `trafficType` downgrade checks |

## Common Pitfalls and Remediation

- **Prepending timestamps or UUIDs to system instructions (`l03_1`):** Breaks byte-identical prefix matching and drops Vertex AI context cache hits to 0%. Keep static handbooks first and pass per-turn metadata in user content or session state.
- **Passing `plugins=[...]` on `Runner(...)` or placing analytics last (`l03_2`):** `Runner(plugins=...)` is deprecated in ADK `2.15`, and short-circuiting plugins placed ahead of `BigQueryAgentAnalyticsPlugin` hide blocked tool calls. Always attach via `App(plugins=[bq_analytics_plugin, ...])`.
- **Setting static `sandbox_resource_name` or `CloudRunSandboxCodeExecutor(stateful=True)` (`l03_4`):** Static sandbox IDs risk cross-tenant state bleed (emitting a `UserWarning`), while Cloud Run Sandbox strictly enforces `stateful=False` and `optimize_data_file=False`.
- **Relying on `RunConfig(service_tier="flex")` on `generate_content` (`l03_5`):** `service_tier` applies exclusively to the interactions API; `generate_content` requires `X-Vertex-AI-LLM-Request-Type: shared` and `X-Vertex-AI-LLM-Shared-Request-Type: flex` on the `global` endpoint with Gemini 3.x models.

## Verification Quickstart

```bash
# Run offline unit solutions across all five Module 03 lessons
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/solution.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/solution.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/solution.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/solution.py --offline
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/solution.py --offline

# Confirm zero orphaned cloud resources in the teardown ledger
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` for `l03_1` through `l03_5` with zero errors and zero deprecation warnings.
- [ ] Verified real sliding-window compaction (`l03_1`), `ToolCallIntegrityPlugin` HMAC tamper detection (`l03_2`), Skill Registry `[preview-dry-run]` scanning (`l03_3`), `CloudRunSandboxCodeExecutor(stateful=True)` guard (`l03_4`), and Flex/Priority header + `trafficType` checks (`l03_5`).
- [ ] Completed `exercise.py` in all five lessons and verified parity with `solution.py`.
- [ ] Proceeded to [Module 04: State, Memory, and Knowledge Backends](../m04_state_memory_and_knowledge/README.md).

## Official Documentation

- [ADK Context Caching](https://adk.dev/context/caching/)
- [ADK Events Compaction](https://adk.dev/context/compaction/)
- [ADK Plugins Overview](https://adk.dev/plugins/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [ADK Skills & SkillToolset](https://adk.dev/skills/)
- [ADK Code Execution on Agent Runtime](https://adk.dev/integrations/code-exec-agent-runtime/)
- [Vertex AI Consumption Options](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deploy/consumption-options)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
