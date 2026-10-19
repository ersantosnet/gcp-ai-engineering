# 18 · Guardrails, Security, and LLMOps

> **Core question:** *How do we run AI systems safely, observably, and reliably in production?*

**Status:** ⚡ Express Verified · last verified 2026-10-19 · [roadmap §18](../roadmap.md#suggested-folder-18-guardrails-security-and-llmops-priority-b)

> [!NOTE]
> **Source Attribution & Grounding:** Grounded in Tier 1 (*Google Cloud Model Armor* `1eea1bff-0654-47ca-8944-b662f612326a` and *Gemini Enterprise Agent Platform — P1* `52c2b8dc-d9f0-430a-8db2-00cf11c6a825`), Tier 2 (OpenTelemetry GenAI Semantic Conventions specification, OWASP Top 10 for LLM Applications, and Google SAIF Framework), and Tier 3 (pre-training memory verified by offline executable unit tests).

---

## The idea in 60 seconds

Deploying Generative AI applications to enterprise production requires moving beyond naive prompt wrapping to a **defense-in-depth security and continuous reliability architecture**:

1. **Threat Modeling & Trust Boundaries (OWASP Top 10 for LLMs):** Identifying untrusted data ingress points (user prompts, web scraping, external tool payloads) and enforcing strict boundaries so untrusted text never flows unchecked into privileged SQL, code execution, or credential sinks.
2. **Prompt Injection & Jailbreak Defense:** Detecting direct instruction overrides, indirect document-based prompt injections, and multi-layer obfuscations (zero-width Unicode, nested Base64/Hex/ROT13 encodings) with cryptographic taint tracking.
3. **Calibrated Guardrail Classifiers:** Implementing input/output classifiers with Scikit-Learn probability calibration (`CalibratedClassifierCV`) and constrained ROC threshold tuning ($\max \text{TPR}$ subject to $\text{FPR} \le 0.02$) to minimize false refusal rates while maintaining high security.
4. **OpenTelemetry GenAI Semantic Conventions:** Standardizing distributed tracing with hierarchical span trees (`gen_ai.operation.name` $\in \{\text{"chat"}, \text{"execute_tool"}, \text{"invoke_agent"}, \text{"embeddings"}\}$, `gen_ai.usage.*`) and privacy-first Opt-In content capture coupled with automated `PIIRedactionSpanProcessor` scrubbing.
5. **Continuous LLMOps Lifecycle:**
   - **Canary Routing & Automated Rollback:** Routing 10% of live traffic to candidate prompt/model `v2.0` with continuous two-proportion $z$-test monitoring to trigger immediate rollbacks upon SLA breaches.
   - **Input Covariate Drift:** Computing Population Stability Index (PSI) and query embedding centroid migration to flag semantic distribution drift before downstream quality suffers.
   - **Multi-Signal Feedback Flywheels:** Merging sparse explicit feedback ($< 2\%$ coverage) with dense implicit user behaviors (prompt rephrasing within 15s, edit distance, tool retries) to curate high-margin preference pairs for Direct Preference Optimization (DPO).
6. **Enterprise Cloud Scale:** Leveraging Google Cloud Model Armor templates and organizational `FloorSetting` (`INSPECT_ONLY` vs `INSPECT_AND_BLOCK`), Sensitive Data Protection (SDP) masking, and Google Cloud Trace telemetry.

---

## Concept map

```mermaid
flowchart LR
    A["01 Threat Model for LLM Apps<br/>(OWASP Top 10, Trust Boundaries, Exfiltration)"] --> B["02 ⚡ Prompt Injection Lab<br/>(Direct/Indirect Injection, Obfuscation, Taint)"]
    B --> C["03 ⚡ Guardrail Classifiers<br/>(Calibration, ROC Tuning, Streaming Guards)"]
    C --> D["04 ⚡ Observability with OpenTelemetry<br/>(GenAI Semantics, Span Trees, PII Redaction)"]
    D --> E["05 Production LLMOps Lifecycle<br/>(Canaries, z-Test Rollback, PSI Drift, DPO)"]
    E --> F["06 ☁️ Scale on GCP: Model Armor<br/>(Templates, Floor Settings, SDP, Cloud Trace)"]
```

---

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | [`01_threat_model_for_llm_apps.ipynb`](01_threat_model_for_llm_apps.ipynb) | OWASP Top 10 for LLM threat modeling engine from scratch; automated architectural graph boundary validator and bidirectional Markdown link/image exfiltration sanitizer | 45 min | ≈ 4 s | Folder 16 |
| 2 ⚡ | [`02_prompt_injection_lab.ipynb`](02_prompt_injection_lab.ipynb) | Direct and indirect prompt injection lab; recursive multi-layer de-obfuscator (Base64, Hex, ROT13, zero-width chars) and token-level information-flow taint tracker | 50 min | ≈ 4 s | Notebook 01 |
| 3 ⚡ | [`03_guardrail_classifiers.ipynb`](03_guardrail_classifiers.ipynb) | Fast input/output guardrail classifiers with Scikit-Learn probability calibration, constrained ROC threshold optimizer ($\text{FPR} \le 0.02$), and asynchronous streaming token output guard | 50 min | ≈ 5 s | Notebooks 01–02 |
| 4 ⚡ | [`04_observability_with_opentelemetry.ipynb`](04_observability_with_opentelemetry.ipynb) | Hierarchical OpenTelemetry GenAI span tracer (`gen_ai.operation.name`, `gen_ai.usage.*`), privacy-by-default Opt-In content capture with automatic `PIIRedactionSpanProcessor`, and Gantt execution waterfall charts | 45 min | ≈ 4 s | Folder 16, Notebook 03 |
| 5 | [`05_llmops_lifecycle.ipynb`](05_llmops_lifecycle.ipynb) | 10% canary traffic router with automated two-proportion $z$-test rollback controller, Population Stability Index (PSI) drift detector, and multi-signal feedback flywheel curating DPO pairs | 55 min | ≈ 4 s | Folder 14, Notebook 04 |
| 6 ☁️ | [`06_scale_on_gcp_model_armor_and_monitoring.ipynb`](06_scale_on_gcp_model_armor_and_monitoring.ipynb) | Enterprise Google Cloud Model Armor integration; templates, organizational `FloorSetting` (`INSPECT_AND_BLOCK`), Sensitive Data Protection (SDP), Vertex AI Agent Gateway, and Cloud Trace | 45 min | Dry-run | Notebooks 01–05 |

---

## How to run

From the repository root:

```bash
cd learning
uv sync
uv run python shared/tools/execute_notebooks.py 18-guardrails-security-and-llmops/*.ipynb
```

---

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **Google Cloud Model Armor** | [Model Armor Documentation](https://cloud.google.com/security/products/model-armor) | Managed templates, organizational Floor Settings (`INSPECT_AND_BLOCK`), `sanitizeUserPrompt`, `sanitizeModelResponse` |
| **OpenTelemetry GenAI** | [OTel GenAI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/) | Standard attributes (`gen_ai.operation.name`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.tool.*`) |
| **Google SAIF** | [Google Secure AI Framework (SAIF)](https://safety.google/cybersecurity-advancements/saif/) | AI supply chain security, defense in depth, automated perimeter controls |
| **OWASP GenAI Security** | [OWASP Top 10 for LLM Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/) | LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure, LLM06 Excessive Agency |
| **Vertex AI Model Monitoring** | [Vertex AI Model Monitoring Overview](https://cloud.google.com/vertex-ai/docs/model-monitoring/overview) | Covariate drift detection, feature skew, Population Stability Index (PSI) alerting |
| **Sensitive Data Protection** | [Cloud SDP / DLP Documentation](https://cloud.google.com/sensitive-data-protection/docs) | Inspection templates, de-identification templates, PII tokenization |
| **Google Cloud Trace** | [Cloud Trace Documentation](https://cloud.google.com/trace/docs) | OpenTelemetry Collector export, distributed trace spans, tail-based sampling |

---

## Source Attribution & Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | *Google Cloud Model Armor Documentation* (`1eea1bff-0654-47ca-8944-b662f612326a`) | Model Armor templates (`projects/{project}/locations/{location}/templates/{template_id}`), `FloorSetting` enforcement, `piAndJailbreakFilterSettings`, `raiSettings`, and `sdpSettings` |
| **Tier 1** | *Gemini Enterprise Agent Platform — P1* (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Agent Gateway security integration, Vertex AI Agent Runtime execution boundaries, and distributed reasoning telemetry |
| **Tier 2** | Official Standards & Specifications (linked above) | OpenTelemetry GenAI Semantic Conventions v1.28.0+, OWASP LLM Top 10 (2025), and Google Secure AI Framework (SAIF) |
| **Tier 3** | Pre-training memory | Statistical two-proportion $z$-test formulations, CUSUM recurrence equations, Population Stability Index (PSI), and Luhn algorithm implementations |
