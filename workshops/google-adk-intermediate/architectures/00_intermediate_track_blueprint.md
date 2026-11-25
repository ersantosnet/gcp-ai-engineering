# Architecture 00: Google ADK Intermediate Track Blueprint (Stage 2)

This master blueprint defines the end-to-end runtime topology, live-by-default vs. `--offline` isolation contract, Terraform infrastructure boundary, deterministic teardown ledger, and automated verification topology for `workshops/google-adk-intermediate/`.

- **Track position:** Stage 2 of the four-workshop Google ADK track (builds on [`google-adk-basics`](../../google-adk-basics/README.md); feeds [`google-adk-advanced`](../../google-adk-advanced/README.md))
- **Running scenario:** **TheLook Analyst** operating over `bigquery-public-data.thelook_ecommerce` and copied governance tables in `adk_workshop`
- **Companion hubs:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures Index](./README.md) | [References](../references/README.md)

## 1. Stage 2 Architectural Mandate

Stage 1 (`google-adk-basics`) establishes single-agent prompting, structured tools, and basic session state. Stage 2 (`google-adk-intermediate`) transitions that single-agent prototype into a governed, multi-stage **Daily KPI Workflow** with deterministic graph orchestration, bounded concurrency, layered callbacks, human-in-the-loop pauses, and event-driven triage.

Three non-negotiable engineering invariants govern every module in this workshop:

1. **Pure-Python Identifier Layout for `NestedAgentLoader`:** Every curriculum module uses `mNN_slug/lNN_M_slug` (valid Python identifiers, zero notebooks), allowing `adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate` and `NestedAgentLoader` to discover all 25 lessons without import-time GCP credentials.
2. **Live-by-Default Execution with Strict Offline Isolation:** Every `demo.py` connects to live Google Cloud APIs (`Vertex AI`, `BigQuery`, `Cloud DLP`, `Knowledge Catalog`, `Cloud Logging`, `Pub/Sub`, `Eventarc`) unless `--offline` is explicitly passed. Every fake client in `adk_lab.fakes` raises an error if instantiated outside offline mode, preventing silent live-mode fallback.
3. **Zero-Deprecation Core with Isolated Migration Appendix:** All 22 core lessons (`m01`–`m06`) run warning-free on `google-adk==2.15.0` using `google.adk.workflow`, `google.adk.integrations.bigquery`, `App(plugins=[...])`, and `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` + `GOOGLE_GENAI_USE_VERTEXAI=TRUE`. Deprecated 1.x workflow agents (`SequentialAgent`, `ParallelAgent`, `LoopAgent`) live strictly inside `m90_appendix_legacy_agent_migration/`.

## 2. End-to-End Stage 2 System Topology

The diagram below traces how developer CLIs, the shared `adk_lab` runtime package, ADK `2.15.0` orchestration primitives, and Google Cloud services connect across all seven modules.

```mermaid
flowchart TB
    subgraph DEV["Developer & CI Entry Points"]
        CLI["demo.py / solution.py / grade.py"]
        WEB["adk web --host 127.0.0.1 --port 8000"]
        TEST["pytest & verify_workshop.py"]
    end

    subgraph LAB["Shared Runtime Layer (adk_lab)"]
        CFG["AdkLabConfig + preflight"]
        HARNESS["6-Stage Demo Harness<br/>RunConfig(max_llm_calls=12)"]
        OFF["ScriptedLlm v2 + adk_lab.fakes<br/>(--offline only)"]
        LEDGER["fcntl.flock Resource Ledger<br/>.adk_lab_state.json"]
    end

    subgraph ADK["ADK 2.15.0 Orchestration & Guardrail Engine"]
        WF["google.adk.workflow.Workflow<br/>START, JoinNode, RoutingMap, @node"]
        DEL["Multi-Agent Delegation<br/>transfer_to_agent, mode='task', NodeTool"]
        CB["8-Callback Interceptor Chain<br/>before/after agent, model, tool"]
        HITL["ResumabilityConfig<br/>RequestInput, adk_request_confirmation, LRO"]
    end

    subgraph GCP["Google Cloud Data, Governance & Event Plane"]
        VAI["Vertex AI Gemini<br/>gemini-3.8-flash / gemini-3.5-flash-lite"]
        BQ["BigQuery<br/>thelook_ecommerce + adk_workshop copies"]
        KC["Knowledge Catalog<br/>adk-data-sensitivity aspect"]
        DLP["Sensitive Data Protection (Cloud DLP)<br/>adk-thelook-pii-deid (Repo DLP-First Rule)"]
        LOG["Cloud Logging<br/>adk_thelook_lifecycle structured logs"]
        EVT["Pub/Sub + Eventarc<br/>pipeline-alerts -> triage-bus"]
    end

    CLI --> CFG
    WEB --> ADK
    TEST --> HARNESS
    CFG --> HARNESS
    HARNESS -->|"live default"| ADK
    HARNESS -->|"--offline flag"| OFF
    OFF --> ADK
    HARNESS --> LEDGER
    ADK --> WF
    ADK --> DEL
    ADK --> CB
    ADK --> HITL
    WF --> VAI
    WF --> BQ
    CB --> KC
    CB --> DLP
    CB --> LOG
    HITL --> EVT
```

## 3. Live-by-Default vs. `--offline` Execution Contract

Every lesson uses lazy dependency injection (`_CLIENTS` + `configure_clients(...)`) inside `agent.py` so `agent.py` stays free of offline flags and import-time network calls.

| Dimension | Live Default (`python demo.py`) | Offline CI Mode (`python demo.py --offline`) |
| :--- | :--- | :--- |
| **Credential pre-flight** | Verifies `GOOGLE_CLOUD_PROJECT`, ADC, enabled APIs, and GA model; exits with code `2` if missing | Skips cloud ADC; activates `adk_lab.offline.offline_mode_context(True)` |
| **LLM backend** | Vertex AI Gemini (`gemini-3.8-flash` default) via dual enterprise env flags | `adk_lab.offline.ScriptedLlm` v2 (`turns_by_agent`, `cached_content_token_count == 0`) |
| **GCP service clients** | Real `bigquery`, `dlp_v2`, `dataplex_v1`, `logging`, `pubsub_v1`, `eventarc` SDKs | `FakeBigQueryClient`, `FakeDlpClient`, `FakeKnowledgeCatalogClient`, `FakePubSubClient`, `FakeEventarcClient` (each prefixes `[offline]` and refuses live mode) |
| **Billing impact** | `<\$1.50` across full cohort run (`\$0.00` for dry runs) | `\$0.00` deterministic local execution |
| **Trace privacy default** | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |

## 4. Seven-Module Curriculum-to-GCP Service and ADR Map

| Module | Lessons | Core ADK `2.15.0` Primitives | Google Cloud Services | Companion ADR |
| :--- | :---: | :--- | :--- | :--- |
| `m01_workflow_graphs` | `l01_1`–`l01_5` | `Workflow`, `START`, `JoinNode`, `RoutingMap`, `DEFAULT_ROUTE`, `output_key` | Vertex AI, BigQuery (queries & dry-run) | [`01_workflow_graphs_and_state_flow_topology.md`](./01_workflow_graphs_and_state_flow_topology.md) |
| `m02_dynamic_and_resilient_graphs` | `l02_1`–`l02_4` | `ctx.run_node`, `@node(parallel_worker=True)`, `RetryConfig`, `ReflectAndRetryToolPlugin`, `RequestInput` | Vertex AI, BigQuery | [`02_dynamic_resilient_and_resumable_graph_topology.md`](./02_dynamic_resilient_and_resumable_graph_topology.md) |
| `m03_multi_agent_delegation` | `l03_1`–`l03_3` | `transfer_to_agent`, `mode="task"` (`finish_task`), `NodeTool`, `AgentTool` | Vertex AI, BigQuery, optional Vertex AI Search | [`03_multi_agent_delegation_and_node_tool_topology.md`](./03_multi_agent_delegation_and_node_tool_topology.md) |
| `m04_callbacks_and_guardrails` | `l04_1`–`l04_5` | 8 `LlmAgent` callbacks, `EventActions`, `state_delta` | Cloud Logging, BigQuery, Cloud DLP, Knowledge Catalog | [`04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md`](./04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) |
| `m05_hitl_and_async_tools` | `l05_1`–`l05_4` | `FunctionTool(require_confirmation=...)`, `LongRunningFunctionTool`, `async def` tools, `PubSubToolset`, `EventarcToolset` | BigQuery, Cloud Storage, Cloud Monitoring, Pub/Sub, Eventarc | [`05_hitl_resume_lro_and_pubsub_eventarc_topology.md`](./05_hitl_resume_lro_and_pubsub_eventarc_topology.md) |
| `m06_capstone` | `l06_1` (+ `grade.py`) | Resumable Stage 2 Daily KPI `Workflow` uniting all 5 pillars | Vertex AI, BigQuery, Knowledge Catalog, Cloud DLP, Cloud Logging | [`06_daily_kpi_capstone_and_legacy_migration_topology.md`](./06_daily_kpi_capstone_and_legacy_migration_topology.md) |
| `m90_appendix_legacy_agent_migration` | `l90_1`–`l90_3` | Deprecated `SequentialAgent`, `ParallelAgent`, `LoopAgent` (`exit_loop`) | Vertex AI (offline deprecation allowlist) | [`06_daily_kpi_capstone_and_legacy_migration_topology.md`](./06_daily_kpi_capstone_and_legacy_migration_topology.md) |

## 5. Org-Policy-Compliant Terraform Stack (`infra/main.tf`)

`workshops/google-adk-intermediate/infra/main.tf` delegates shared baseline resources to `../../google-adk-shared/infra/modules/base` and adds four Stage 2 governance and messaging resources:

- **Shared Base (`module.base`):** Enforces Uniform Bucket-Level Access (UBLA), Public Access Prevention (PAP), and 7-day lifecycle deletion on `<project>-adk-intermediate`; creates 7-day expiring `adk_workshop` and `agent_analytics` BigQuery datasets; creates a keyless runtime service account `adk-intermediate-rt` with zero exported JSON keys.
- **Copied TheLook Tables (`infra/bootstrap.py --apply`):** Copies 500-row slices of `orders` and `users` into `<project>.adk_workshop.thelook_orders_copy` (`INTERNAL`) and `thelook_users_copy` (`RESTRICTED_PII`) with 7-day table expiration because public datasets cannot store project-owned Knowledge Catalog aspects.
- **Knowledge Catalog Aspect Type:** Creates `google_dataplex_aspect_type.data_sensitivity` (`adk-data-sensitivity`, `location = "global"`) so aspects attach cleanly to multi-region `US` BigQuery table entries.
- **Cloud DLP De-Identify Template:** Provisions `adk-thelook-pii-deid` (`replace_with_info_type_config = true`) supporting the repository's DLP-before-Model-Armor architecture rule.
- **Event Messaging Bus:** Provisions Pub/Sub topic `adk-thelook-pipeline-alerts`, subscription `adk-thelook-pipeline-alerts-sub` (24h retention, 30s ack deadline), and Eventarc message bus `adk-thelook-triage-bus`.

## 6. Resource Ledger (`adk_lab.ledger`) and Teardown Sequence

Every ephemeral live resource created during bootstrap or smoke runs is registered inside `.adk_lab_state.json` under an `fcntl.flock` exclusive lock so concurrent runs never corrupt state and `infra/teardown.py` deletes resources in dependency-safe order.

```mermaid
sequenceDiagram
    participant Dev as Developer / CI
    participant Boot as infra/bootstrap.py
    participant Led as adk_lab.ledger (fcntl.flock)
    participant GCP as Google Cloud APIs
    participant Tear as infra/teardown.py

    Dev->>Boot: python infra/bootstrap.py --apply
    Boot->>GCP: terraform apply + copy 2 TheLook tables + attach aspects
    Boot->>Led: record_resource(kind, resource_id, owner_tag)
    Dev->>GCP: Run live smoke demos (m01..m06)
    Dev->>Tear: python infra/teardown.py
    Tear->>Led: read active entries by priority order
    Tear->>GCP: delete ephemeral sessions, BQ tables, subscriptions, objects
    Tear->>Led: mark entries deleted (active_entries = 0)
    Dev->>Tear: python infra/teardown.py --dry-run
    Tear-->>Dev: JSON summary confirming active_entries == 0
```

`adk_lab.teardown` sweeps ephemeral resources across ten priority categories (agent engines, Cloud Run services, GKE workloads, Pub/Sub subscriptions/topics, Eventarc channels, BigQuery tables/datasets, GCS objects/buckets, DLP templates, sessions, and temporary local artifacts) before optional `terraform destroy`.

## 7. Cost, Quota, and Security Guardrail Matrix

Every lesson in `workshops/google-adk-intermediate/` enforces deterministic runtime caps before any billable Google Cloud call executes. Pricing references below align with `workshops/google-adk-shared/adk_lab/pricing.json` (`90`-day staleness warning enabled).

| Control Surface | Concrete Guardrail Value | Enforcement Layer | Failure Behavior When Triggered |
| :--- | :--- | :--- | :--- |
| **LLM turn budget** | `RunConfig(max_llm_calls=12)` | `adk_lab.demo` Stage 3 runner | Halts runaway loops cleanly before exceeding per-demo token budget |
| **BigQuery byte cap** | `maximum_bytes_billed = 100_000_000` (floor `10_485_760` B) | `BigQueryToolConfig` & `QueryJobConfig` | BigQuery aborts scan pre-execution with `0` bytes billed |
| **BigQuery dry-run check** | `dry_run=True`, `use_query_cache=False` (`\$0.00` billed) | `l01_5` critic & `l05_1` `exceeds_byte_threshold` | Routes `"revise"` or triggers `adk_request_confirmation` when `> 50 MB` |
| **Trace payload privacy** | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` | `.env.example` & `cfg.apply_warning_free_env()` | Prevents raw user prompts and SQL rows from leaking into trace spans |
| **PII de-identification** | Cloud DLP `adk-thelook-pii-deid` before Model Armor / synthesis | `after_tool_callback` (`l04_2`, `l06_1`) | Masks PII infoTypes (`[EMAIL_ADDRESS]`) per repository DLP-first rule |
| **Storage lifecycle** | GCS 7-day lifecycle + BQ 7-day table expiration + UBLA/PAP | `infra/modules/base` & `infra/bootstrap.py` | Automatically expires workshop scratch artifacts even if teardown is skipped |
| **Local UI binding** | `adk web --host 127.0.0.1 --port 8000` | Root README & lesson Run It blocks | Restricts local dev UI to Cloudtop loopback for safe VS Code port forwarding |

## 8. Reference Hub Inventory and Six-Gate Verification Topology

This workshop integrates five Reference Hubs (`lectures/`, `architectures/`, `cheatsheets/`, `slides/`, `references/`), `INSTRUCTOR_GUIDE.md`, headless chart assets (`assets/generate_charts.py` and six rendered PNGs), and an automated test suite (`tests/`). Quality enforcement runs across six verification gates via `tools/verify_workshop.py`, `tools/check_markdown.py`, `tools/check_retired_models.py`, `tools/run_workshop_scripts.py`, and `tests/test_repo_boundary.py`:

1. **Gate 1 — Static Hygiene & Retired Models:** Blocks corporate hostnames, hardcoded 12-digit project numbers, personal project IDs, non-personal vendor copyright headers, prose URL tallies, and retired legacy model families (both IDs and case-insensitive display names).
2. **Gate 2 — Structural & Hub Depth:** Enforces all five hub index READMEs, line floors across lectures, architectures, cheatsheets, slides (`>= 10` slides with Marp YAML frontmatter), and `INSTRUCTOR_GUIDE.md`.
3. **Gate 3 — Python AST & Simplicity Budgets:** Verifies `agent.py` logical-line budgets (`<= 60` standard, `<= 150` capstone), zero `try/except`, zero offline tokens in `agent.py`, zero uncalled `event.is_final_response`, and Eri Santos Apache-2.0 headers on every `.py` file.
4. **Gate 4 — `NestedAgentLoader` & Stub Integrity:** Confirms all 25 lessons load cleanly with zero GCP credentials, and all 15 moved-to legacy stub folders contain strictly `README.md`.
5. **Gate 5 — Strict Markdown, Mermaid, Links & Manifest Coverage:** Checks every GFM table, Mermaid diagram, LaTeX span, relative link, and complete `data/adk_docs_urls.json` coverage inside `references/README.md`.
6. **Gate 6 — Offline Script Execution & Deprecation Exclusivity:** Verifies `0` failures and `0` `DeprecationWarning`s across `m01`–`m06`, while verifying allowlisted `DeprecationWarning`s inside `m90_`.

## 9. Track Progression and Cross-Repository Integration

Stage 2 bridges single-agent foundations (`google-adk-basics`) to enterprise governance and deployment (`google-adk-advanced` and `google-adk-agentcli`), with companion notebooks in `learning/` and standalone reference apps in `demos/`:

| Track Stage / Companion | Path | Capabilities Handed Off |
| :--- | :--- | :--- |
| **Stage 1 (Prerequisite)** | [`../../google-adk-basics/README.md`](../../google-adk-basics/README.md) | Single `LlmAgent`, `FunctionTool`, `BigQueryToolset`, structured schemas, basic session state |
| **Stage 2 (This Workshop)** | [`../README.md`](../README.md) | `Workflow` graphs, dynamic parallel workers, retries, `mode="task"`, 8 callbacks, Cloud DLP, Knowledge Catalog, HITL/LRO, Pub/Sub & Eventarc |
| **Stage 3 (Next Track)** | [`../../google-adk-advanced/README.md`](../../google-adk-advanced/README.md) | Plugins, Vertex Context Caching, Regional Model Armor (after DLP), Agent Identity, A2A/MCP, Governance Studio (`127.0.0.1:8086`) |
| **Learning Curriculum** | [`../../../learning/16-agents-and-tool-use/README.md`](../../../learning/16-agents-and-tool-use/README.md) | First-principles notebooks on agent loops, memory/state, multi-agent patterns, HITL permissions, and guardrails |
| **Standalone Demos** | [`../../../demos/adk-subagent-permissions/README.md`](../../../demos/adk-subagent-permissions/README.md) | Focused reference apps for sub-agent permissions, model routing, tool showcases, and context caching |

## Official Documentation

- [ADK 2.0 Architecture Overview](https://adk.dev/2.0/)
- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)
- [Sensitive Data Protection De-Identify Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [Cloud Pub/Sub Overview](https://docs.cloud.google.com/pubsub/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
