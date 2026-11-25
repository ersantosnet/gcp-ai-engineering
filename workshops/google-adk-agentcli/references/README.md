# Official Documentation & Reference Catalog — Google ADK Agents CLI

This catalog provides the complete module-grouped official documentation index for **Google ADK Agents CLI** (Stage 4 of the **TheLook analyst** production lifecycle on `google-adk==2.15.0` and `google-agents-cli==1.15.0`). Every link points directly to an authoritative Google Cloud, ADK, or open-standard deep page paired with a concise note explaining when to consult it during the workshop.

- **Quick Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [Infrastructure & Teardown](../infra/README.md)

## Module 01 — Spec-Driven Scaffolding, Agent Skills & Inner Development Loop

| Reference | When to Read It |
| :--- | :--- |
| [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/) | Start here in `l01_1` to install `agents-cli==1.15.0`, initialize Agent Skills, and understand the prototype-first lifecycle. |
| [ADK Runtime Command Line](https://adk.dev/runtime/command-line/) | Consult when comparing `adk run`, `adk eval`, `adk optimize`, and `adk telemetry` (CLI usage metrics) against `agents-cli` wrappers. |
| [ADK Runtime Web Interface](https://adk.dev/runtime/web-interface/) | Read when debugging local event streams in `agents-cli playground` (`127.0.0.1:8080`) or `adk web`. |
| [ADK Agent Skills Guide](https://adk.dev/skills/) | Use in `l01_1` and `l02_3` to understand how ADK loads `SkillToolset` skills and applies progressive disclosure. |
| [Agent Skills Open Standard Home](https://agentskills.io/home) | Read for the open cross-assistant ecosystem overview governing portable coding-agent skills. |
| [Agent Skills Specification](https://agentskills.io/specification) | Check exact `SKILL.md` YAML frontmatter fields, directory conventions, and reference-loading rules. |
| [Agent Skills Best Practices](https://agentskills.io/skill-creation/best-practices) | Apply when authoring concise L1 triggers and L2/L3 skill references that conserve context tokens. |
| [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials) | Follow during `l01_1` preflight to configure keyless local Vertex AI and BigQuery authentication. |
| [Create an ADK Agent on Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent) | Reference when shaping `reference_app/` for seamless deployment to Vertex AI Agent Runtime. |

## Module 02 — The Quality Flywheel, Systematic Evaluation & GEPA Optimization

| Reference | When to Read It |
| :--- | :--- |
| [ADK Evaluation Overview](https://adk.dev/evaluate/) | Start here in `l02_1` for ADK's local and cloud evaluation architecture and canonical `eval_cases` structure. |
| [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/) | Check built-in trajectory, tool-use, and response-quality scoring criteria before authoring `eval_config.yaml`. |
| [ADK Custom Evaluation Metrics](https://adk.dev/evaluate/custom_metrics/) | Read when adding deterministic domain assertions or rubric judges under `custom_metrics`. |
| [ADK User Simulation](https://adk.dev/evaluate/user-sim/) | Consult in `l02_2` when configuring multi-turn user personas for `agents-cli eval dataset synthesize`. |
| [ADK Optimize (GEPA)](https://adk.dev/optimize/) | Read in `l02_3` to compare `adk optimize` / `GEPARootAgentPromptOptimizer` (prompt-only) against Python `GEPARootAgentOptimizer` (prompt + `SkillToolset` skills). |
| [Agent Platform Agent Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation) | Reference for Gen AI Evaluation Service multi-turn AutoRaters (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`) and `--fail-under` quality gates. |
| [Agent Platform Offline Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-offline) | Follow in `l02_2` when staging batch traces to GCS and running `agents-cli eval submit` and `eval results`. |
| [Agent Platform Optimize Agent](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent) | Consult in `l02_3` for loss-cluster analysis (`generate_loss_clusters`) and managed prompt optimization loops. |

## Module 03 — Production Infrastructure, Terraform & Keyless WIF CI/CD

| Reference | When to Read It |
| :--- | :--- |
| [Workload Identity Federation Overview](https://docs.cloud.google.com/iam/docs/workload-identity-federation) | Read in `l03_2` to understand how short-lived OIDC tokens replace static service account JSON keys. |
| [WIF with Deployment Pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) | Follow step-by-step when wiring GitHub Actions or Cloud Build into `google_iam_workload_identity_pool`. |
| [WIF Security Best Practices](https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation) | Use when writing strict CEL `attribute_condition` expressions (`assertion.repository`) to block cross-repository token impersonation. |

## Module 04 — Deployment Targets: Agent Runtime, Cloud Run, GKE & Preview GKE Agent Gateway

| Reference | When to Read It |
| :--- | :--- |
| [ADK Deployment Overview](https://adk.dev/deploy/) | Start here in `l04_1` to compare Vertex AI Agent Runtime, Cloud Run, and GKE deployment paths. |
| [ADK Deploy to Agent Runtime](https://adk.dev/deploy/agent-runtime/) | Read for managed Reasoning Engine architecture, `:streamQuery`, and `VertexAiSessionService` defaults. |
| [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/) | Follow in `l04_1` for `agents-cli deploy`, `agents-cli-manifest.yaml`, `--no-wait`, `--status`, `--key`, and gateway bindings. |
| [ADK Deploy Agent Runtime Reference](https://adk.dev/deploy/agent-runtime/deploy/) | Check `adk deploy agent_engine` flags (`--otel_to_cloud`, `--service_account`, `--extra_packages`). |
| [ADK Test Deployed Agent Runtime](https://adk.dev/deploy/agent-runtime/test/) | Use after deploying `reference_app/` to query remote endpoints and verify session persistence. |
| [ADK Deploy to Cloud Run](https://adk.dev/deploy/cloud-run/) | Reference in `l04_2` for `adk deploy cloud_run`, `--session_service_uri`, and Cloud Run authentication flags. |
| [ADK Deploy to GKE](https://adk.dev/deploy/gke/) | Read in `l04_3` for `adk deploy gke` flags (`--cluster_name`, `--service_type`, `--otel_to_cloud`). |
| [Cloud Run Deploy ADK Agent Guide](https://docs.cloud.google.com/run/docs/ai/build-and-deploy-ai-agents/deploy-adk-agent) | Consult in `l04_2` for production container hardening, `/health` probes, Cloud SQL sessions, and Secret Manager mounts. |
| [Enabling IAP on Cloud Run](https://docs.cloud.google.com/iap/docs/enabling-cloud-run) | Follow when enabling `--iap` zero-trust user authentication in front of a Cloud Run ADK service. |
| [Pub/Sub Push Subscriptions](https://docs.cloud.google.com/pubsub/docs/push) | Read in `l04_2` when configuring Google-signed OIDC push delivery to `/apps/{app}/trigger/pubsub`. |
| [GKE Agent Workloads Concepts](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/machine-learning/agent-workloads) | Review in `l04_3` for GKE Autopilot sizing, Workload Identity, and co-located inference patterns. |
| [GKE Agent Gateway Overview (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/gke-overview) | Start here in `l04_3` for Preview `networking.gke.io/v1` CRDs (`GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding`). |
| [Set Up GKE Agent Gateway Ingress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-ingress) | Follow when reviewing ingress `GCPAgentGateway` and `GCPExtensionBinding` (max 1 `CONTENT_AUTHZ` policy) manifests. |
| [Set Up GKE Agent Gateway Egress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-egress) | Follow when reviewing egress `GCPAuthzPolicy` MCP tool RBAC and up to 4 unordered custom authorization extensions. |

## Module 05A — Gemini Enterprise Publishing & Agent Registry

| Reference | When to Read It |
| :--- | :--- |
| [Register & Manage an ADK Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent) | Follow in `l05_1` for `agents-cli publish gemini --registration-type adk`, `--agent-runtime-id`, and `--gemini-app-id` (hidden legacy alias `--gemini-enterprise-app-id`). |
| [Register & Manage an A2A Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-a2a-agent) | Follow in `l05_1` for `--registration-type a2a`, `--agent-card-url`, and `roles/run.invoker` IAM setup. |
| [Agent Registry Automatic Registration](https://docs.cloud.google.com/agent-registry/automatic-registration) | Check zero-touch Agent Runtime discovery plus Cloud Run (`--functional-type`) and GKE annotations. |
| [Agent Registry Manage Agents](https://docs.cloud.google.com/agent-registry/manage-agents) | Consult for fleet inventory, URN bindings, and lifecycle governance across registered agents. |

## Module 05B — Observability, OpenTelemetry Cloud Trace, BigQuery Analytics & Online Evaluation

| Reference | When to Read It |
| :--- | :--- |
| [ADK Observability Overview](https://adk.dev/observability/) | Start here in `l05_2` to understand ADK's OpenTelemetry architecture and privacy-first content-capture defaults. |
| [ADK Observability Traces](https://adk.dev/observability/traces/) | Reference ADK `2.15.0` OpenTelemetry GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`) and `TelemetryConfig`. |
| [ADK Observability Logging](https://adk.dev/observability/logging/) | Read when pairing structured Cloud Logging events with `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`. |
| [ADK Observability Metrics](https://adk.dev/observability/metrics/) | Check GenAI latency, token, and error metric instruments exported to Cloud Monitoring. |
| [ADK Cloud Trace Integration](https://adk.dev/integrations/cloud-trace/) | Follow when enabling `--otel_to_cloud` and inspecting end-to-end distributed waterfalls in Cloud Trace. |
| [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/) | Read in `l05_2` to configure `BigQueryAgentAnalyticsPlugin`, `BigQueryLoggerConfig`, `enable_otel_correlation=True`, and the `agent_events` table. |
| [BigQuery Agent Analytics SDK (GitHub)](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK) | Use for the read-only consumer SDK, `agent_events` DDL, `APPROX_QUANTILES` SQL, and Looker Studio dashboard templates. |
| [Agent Platform Observability Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/overview) | Consult for console Overview, Models, Tools, Usage, and Logs dashboards on deployed Agent Runtimes. |
| [Agent Platform Trace Explorer](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/traces) | Read when correlating sessions, traces, spans, and GCS-offloaded multimodal payloads in production. |
| [Agent Platform Online Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-online) | Follow in `l05_3` to configure scheduled 10-minute `OnlineEvaluatorService` sampling over live traffic. |
| [Agent Platform Quality Alerts](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/quality-alerts) | Use in `l05_3` to build Cloud Monitoring alert policies on `aiplatform.googleapis.com/online_evaluator/scores`. |

## Module 05C — FinOps, Budgets, Quotas & Cloud Billing Exports

| Reference | When to Read It |
| :--- | :--- |
| [Agent Platform Pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing) | Verify Agent Compute (`\$0.085/vCPU-hr`), Memory (`\$0.009/GiB-hr`), Storage (`\$0.30/GiB-mo`), and Gateway metering. |
| [Agent Platform Quotas & Limits](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-quotas) | Check standard (`90 QPM`) vs. Express (`10 QPM`) query, session-write, and sandbox ceilings before load tests. |
| [Cloud Billing Budgets & Alerts](https://docs.cloud.google.com/billing/docs/how-to/budgets) | Follow in `l05_4` to configure 50%/80%/100% project budgets and programmatic Pub/Sub spend alerts. |
| [Export Cloud Billing Data to BigQuery](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery) | Read for IAM prerequisites, dataset setup, and multi-region backfill timing before querying spend. |
| [Detailed Usage Cost Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/detailed-usage) | Use in `l05_4` and `console/` when querying `gcp_billing_export_resource_v1_*` with `LEFT JOIN UNNEST(labels)`. |
| [FOCUS Usage Cost Export Schema (Preview)](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) | Reference for optional normalized FinOps `gcp_billing_export_focus_*` (`x_Labels`, 2-year free storage TTL). |

## Repository Companion Guides & Cross-Links

- **Previous Track Stages:** [Google ADK Basics](../../google-adk-basics/README.md) · [Google ADK Intermediate](../../google-adk-intermediate/README.md) · [Google ADK Advanced](../../google-adk-advanced/README.md) · [Shared `adk_lab` Package](../../google-adk-shared/README.md)
- **Standalone ADK Demos:** [Context Caching](../../../demos/adk-context-caching/README.md) · [LangChain & A2A](../../../demos/adk-langchain-a2a/README.md) · [Model Routing](../../../demos/adk-model-routing/README.md) · [Subagent Permissions](../../../demos/adk-subagent-permissions/README.md) · [Tools Showcase](../../../demos/adk-tools-showcase/README.md) · [Vertex Consumption Options](../../../demos/vertex-consumption-options/README.md)
- **First-Principles Learning Track:** [Agent & Trajectory Evals](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [Regression Evals in CI](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) · [Error Analysis & Loss Clusters](../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb) · [Scale on GCP Gen AI Evaluation](../../../learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb) · [Scale on GCP ADK & Agent Runtime](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) · [Serving Economics Simulator](../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) · [Scale on GCP Serving & Consumption](../../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb) · [Observability with OpenTelemetry](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) · [LLMOps Lifecycle](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) · [Scale on GCP Model Armor & Monitoring](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
