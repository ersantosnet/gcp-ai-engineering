# 12 · Prompt and Context Engineering

> **Core question:** *How do we give a model exactly the instructions and context it needs — no more, no less — while maximizing cache reuse, guaranteeing tool safety, and minimizing token costs?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#suggested-folder-12-prompt-and-context-engineering-priority-a)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Prompt and context engineering is the highest-leverage, lowest-cost interface for shaping language model behavior.

In modern generative AI applications, prompting is no longer informal prompt crafting; it is a **rigorous systems discipline**:

1. **Prompt Anatomy as Versioned Code:** Production prompts are structured into modular components: Role persona, task directives, negative constraints, tool schemas, and few-shot exemplars.
2. **Deterministic Structured Outputs:** Language models can be constrained to valid JSON or Pydantic schemas via grammar-constrained decoding and function calling modes (`AUTO`, `ANY`, `NONE`, `VALIDATED`), eliminating fragile regex output parsing.
3. **Evaluation-Driven Prompt Optimization:** Prompt changes must be treated as code commits. Iteration is driven by golden benchmark datasets, LLM-as-judge rubrics, and automated instruction optimizers.
4. **Context Window Engineering:** Context windows are finite computational budgets. Context selection, compaction, tool-result clearing, and sub-agent isolation prevent "context rot" and attention degradation.
5. **Prefix Caching & Layout FinOps:** LLM inference engines (vLLM, SGLang, Vertex AI) cache Key-Value (KV) attention blocks sequentially starting from token 0. **Static-prefix-first layouts** achieve $>85\%$ cache hit rates across multi-turn sessions, while dynamic per-request timestamps at line 1 cause catastrophic cache collapse.
6. **Prompt Injection Defense in Depth:** Because LLMs treat instructions and data as the same token modality, untrusted external documents can hijack agent execution. Layered defenses — randomized delimiter spotlighting, canary scanning, and capability-gated tool policies — are mandatory to prevent unauthorized data exfiltration.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Prompt Anatomy & Patterns<br/>(System instructions, constraints, CoT)"] --> B["02 ⚡ Structured Outputs & Tools<br/>(Pydantic schemas, function calling modes)"]
    B --> C["03 Prompt Optimization with Evals<br/>(Golden sets, LLM-as-judge, GEPA search)"]
    C --> D["04 ⚡ Context Engineering<br/>(Budgeting, compaction, context rot)"]
    D --> E["05 Caching Layout & Cost<br/>(Static-prefix-first, break-even math, FinOps)"]
    E --> F["06 Prompt Injection Basics<br/>(Direct vs indirect, spotlighting, tool gates)"]
    F --> G["07 ☁️ Scale on GCP Optimization<br/>(CachedContent, ToolConfig, Model Armor)"]
    E --> H["🎯 Mini-Project: Enterprise Gateway<br/>(FinOps routing, cache optimizer, firewall)"]
    F --> H
    G --> H
```

## Why an AI engineer cares

1. **Prompt layout dictates KV cache hits and inference latency.**
   - Computing attention over long prompts has $O(L^2)$ computational complexity during prefill.
   - Modern engines hash token blocks sequentially from token 0. Placing static instructions and tool declarations before dynamic history and queries enables $>85\%$ cache hit rates, reducing TTFT and cutting input token bills by up to 75%–90% (Tier 1).
2. **Function calling governance prevents tool hallucinations.**
   - Leaving tool calling on `AUTO` invites unnecessary tool invocations. Configuring explicit tool modes (`ANY` with allowed function subsets, or `NONE` during text summarization) enforces least-privilege operational safety.
3. **Prompt injection is the OWASP #1 risk for LLM applications.**
   - When agents ingest third-party emails, PDFs, or web scrapes, attackers plant malicious instructions. Blindly concatenating data strings into prompt templates allows indirect injection to hijack execution and trigger privileged side-effect tools (`send_email`, `export_database`).
4. **Context window limits require active budgeting, not passive accumulation.**
   - While modern models advertise large context windows, needle-in-a-haystack retrieval degradations ("lost in the middle") and quadratic attention memory growth require active history compaction, sliding-window eviction, and sub-agent isolation.
5. **Consumption tier routing delivers massive FinOps savings.**
   - Asynchronous batch tasks, synthetic data generation, and offline evals can be routed to Batch Prediction for an immediate 50% discount on input and output tokens (Tier 1).

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 01 → 02 → 04, ~2.5 hours):** Master production prompt anatomy and versioned prompts, configure Pydantic structured outputs and governed tool calling modes, and implement a production `ContextBudgetManager` with active compaction and context rot mitigation.
- **Full Track (Notebooks 01–07 + Mini-Project, ~5.5 hours):** Complete journey from core prompt anatomy and automated evaluation-driven prompt optimization to KV block prefix cache simulators, break-even caching FinOps math, multi-vector prompt injection defenses, and enterprise Google Cloud deployment with `google.genai` `CachedContent` and Model Armor.
- **Production Workshop Extension:** See [`workshops/ai-native-harness-engineering/`](../../workshops/ai-native-harness-engineering/README.md) (Modules 01, 03 & 04) for production Antigravity `20,000`-token rule budgeting, 3-tier `SKILL.md` progressive disclosure, and 6-event lifecycle hooks.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_prompt_anatomy_and_patterns.ipynb`](01_prompt_anatomy_and_patterns.ipynb) | System instructions, role personas, behavioral constraints, few-shot exemplar formatting; chain-of-thought elicitation; prompt versioning and templating best practices | 45 min | ≈ 15 s | Python basics |
| 2 ⚡ | [`02_structured_outputs_and_function_calling.ipynb`](02_structured_outputs_and_function_calling.ipynb) | Pydantic schema-constrained decoding; Gemini `response_schema`; function calling modes (`AUTO`, `ANY` with `allowed_function_names`, `NONE`, `VALIDATED`); tool docstrings as prompts | 50 min | ≈ 20 s | Notebook 01 |
| 3 | `03_prompt_optimization_with_evals.ipynb` | Golden benchmark datasets; automated prompt optimization loops (GEPA-style reflective search); LLM-as-judge rubric scoring; A/B comparison with bootstrap confidence intervals | 55 min | ≈ 25 s | Notebooks 01 & 02 |
| 4 ⚡ | `04_context_engineering.ipynb` | The context window as a finite budget; dynamic context selection, recursive summarization/compaction, tool-result clearing, and sub-agent context isolation; context rot experiments | 50 min | ≈ 20 s | Notebooks 01 & 02 |
| 5 | [`05_caching_layout_and_cost.ipynb`](05_caching_layout_and_cost.ipynb) | 64-token block KV prefix cache simulator with SHA-256 rolling block hashes; static-prefix-first vs dynamic-first layout benchmarks; exact analytical break-even $N_{\text{min}}(\text{TTL})$ formula; multi-tier consumption routing (Standard, Batch, Flex, Priority) | 45 min | ≈ 5 s | Notebook 01, Folder 11 |
| 6 | [`06_prompt_injection_basics.ipynb`](06_prompt_injection_basics.ipynb) | Direct vs indirect prompt injection attack taxonomy; randomized delimiter spotlighting (`<untrusted_data_NONCE>`) with tag escaping; pre-flight heuristic injection scanners; capability-gated tool sandboxes with HMAC authorization | 45 min | ≈ 4 s | Notebook 02, basic security |
| 7 ☁️ | [`07_scale_on_gcp_prompt_optimization.ipynb`](07_scale_on_gcp_prompt_optimization.ipynb) | Vertex AI `google.genai` SDK; explicit `CachedContent` lifecycle management with TTL; governed `ToolConfig` function calling policies; `agents-cli eval` prompt refinement; Google Cloud Model Armor gateway sanitization | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Enterprise Prompt Gateway & Security Firewall":** Build a production prompt middleware that reorganizes application prompts into static-prefix-first layouts (achieving $\ge 85\%$ prefix cache hit rates), dynamically routes requests across Standard PayGo, Batch, Flex, and Priority tiers (achieving $\ge 20\%$ cost savings), applies randomized delimiter spotlighting, and enforces capability-gated tool sandboxing to block 100% of indirect injection attacks. Full brief and rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group llm --group security
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **Vertex AI Context Caching** | [Vertex AI Context Caching Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/context-cache/context-cache-overview) | Explicit `CachedContent`, TTL lifecycle, minimum token thresholds, 75%–90% cached token discount |
| **Google GenAI Function Calling** | [Gemini API Function Calling Guide](https://ai.google.dev/gemini-api/docs/function-calling) | `ToolConfig`, `FunctionCallingConfig.Mode` (`AUTO`, `ANY`, `NONE`), tool declarations, docstring engineering |
| **Vertex AI Batch Prediction** | [Batch Prediction on Gemini in Vertex AI](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/batch-prediction-gemini) | Asynchronous batch job submission, 50% discount on input and output token rates |
| **Google Cloud Model Armor** | [Google Cloud Model Armor Documentation](https://cloud.google.com/security/products/model-armor) | Prompt sanitization, jailbreak prevention, exclusion rules, template policies, security floor settings |
| **OWASP Top 10 for LLMs** | [OWASP Top 10 for Large Language Models](https://owasp.org/www-project-top-10-for-large-language-model-applications/) | LLM01: Prompt Injection, LLM02: Sensitive Information Disclosure, LLM07: System Information Leakage |
| **Google Agent Development Kit (ADK)** | [Google Agent Development Kit Documentation](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-development-kit/overview) | Agent orchestration, `Workflow`, `ToolContext`, `before_model_callback`, evaluation pipelines |
| **vLLM Automatic Prefix Caching** | [vLLM Prefix Caching Architecture](https://docs.vllm.ai/en/latest/features/automatic_prefix_caching.html) | PagedAttention block hash trees, prefix matching, KV cache sharing across requests |
| **SGLang RadixAttention** | [SGLang RadixAttention Documentation](https://sgl-project.github.io/) | Radix tree KV cache management, dynamic prefix matching, multi-turn chat acceleration |

## Source Attribution & Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | *Gemini Enterprise Agent Platform — P1* (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Core ADK prompt patterns, tool definitions, `ToolConfig` function calling modes (`AUTO`, `ANY`, `NONE`), `before_model_callback` for prompt sanitization, explicit context cache lifecycle |
| **Tier 1** | *Google Cloud Model Armor* (`1eea1bff-0654-47ca-8944-b662f612326a`) | Model Armor prompt sanitization templates, jailbreak detection filters, floor settings, and gateway integration rules |
| **Tier 1** | *Google ADK + AI Engineering* (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Gemini explicit context caching thresholds ($\ge 32,768$ tokens for Gemini Pro, $\ge 1,024$ tokens for certain endpoints), up to 90% cached input discount, Batch API 50% discount |
| **Tier 2** | Official Docs & Papers (linked above) | Vertex AI Context Caching, Google GenAI SDK, OWASP LLM01 Prompt Injection, vLLM PagedAttention, SGLang RadixAttention |
| **Tier 3** | Pre-training memory | Pedagogical flow, KV prefix cache simulator algorithms, synthetic benchmark datasets, and executable security assertions |

## Go deeper in this repository

- [`demos/vertex-consumption-options/`](../../demos/vertex-consumption-options/) — Interactive simulator and FinOps calculator for Vertex AI consumption options (Standard PayGo, Batch, Flex, Priority).
- [`demos/adk-context-caching/`](../../demos/adk-context-caching/) — Full production implementation of implicit vs explicit context caching in Google ADK with live token metering.
- [`demos/adk-tools-showcase/`](../../demos/adk-tools-showcase/) — Side-by-side showcase of Google ADK's core tool paradigms, stateful `ToolContext`, and human confirmation gates.
