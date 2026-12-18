# Module 07 — Security, Evaluation & Capstone

Module 07 completes **Open Knowledge Format (OKF) v0.3** with production-grade **content safety**, **quantitative ablation evaluation**, **least-privilege Google ADK `2.15.0` agent orchestration**, and the **100-point anti-cheater capstone challenge**. Portable Markdown bundles, third-party Agent Skills, and crawled documentation pages are untrusted inputs that can embed indirect prompt injections (`OWASP ASI01`) or induce unsafe tool escalations (`OWASP ASI02`). Module 07 proves how architectural separation, deterministic fail-closed callbacks, statistical evaluation, and nonce-bearing verification spies turn governance rules into enforceable guarantees.

**Workshop Hub:** [Open Knowledge Format (OKF v0.3) Workshop](../README.md) · **Lecture:** [Lecture 07](../lectures/07_security_evaluation_and_capstone.md) · **ADR:** [ADR-07](../architectures/07_adr_four_package_adk_and_fail_closed_safety.md) · **Cheatsheet:** [Ecosystem, Security & FinOps](../cheatsheets/06_ecosystem_security_and_finops.md)

```mermaid
flowchart LR
    L1["07.1 Prompt Injection and 3-Layer Safety (Trust Gate 0 B -> DLP v2 -> Model Armor REP)"] --> L2["07.2 Paired 4-Tier Ablation (eval_golden_20.jsonl, Bootstrap CI, Dated FinOps)"]
    L2 --> L3["07.3 Four Separated ADK 2.15 Packages (Direct LlmAgent Workflow + WriteMode.BLOCKED)"]
    L3 --> L4["07.4 100-Point Anti-Cheater Capstone (grade.py R1-R5 + NonceDlpSpy + Teardown)"]
```

## Module Learning Objectives

1. **Defend OKF consumers fail-closed (`07.1`):** Wrap untrusted OKF Markdown, YAML, skills, and web payloads in spotlighting delimiters and enforce **Layer 1 Trust/SQL Gate (`0 B` billed) -> Layer 2 Cloud DLP v2 (`okf-workshop-dlp-deid`) -> Layer 3 Regional Model Armor REP (`okf-workshop-ma-guard`)** across both user prompts and serialized non-`dict` Pydantic/dataclass tool outputs.
2. **Prove architectural ROI quantitatively (`07.2`):** Run a paired 4-tier ablation (`T0`–`T3`) over `data/eval_golden_20.jsonl`, compute `accuracy`, `unattested_claim_rate`, `stale_citation_rate`, `avg_prompt_tokens`, deterministic 95% `paired_bootstrap_ci()` intervals, and dated FinOps unit costs (`okf_lab/pricing.json` with `90`-day staleness guard and `thoughts_billed_as: "output"`).
3. **Orchestrate separated least-privilege ADK `2.15.0` agents (`07.3`):** Wire `bundle_navigator` (zero BigQuery execution privilege), `attested_analyst` (`BigQueryToolset(WriteMode.BLOCKED)` + `>= 50 MiB` floor + safety callbacks), `okf_enricher` (`dry_run=True` + non-shrinkage + anti-fabrication), and `okf_capstone_workflow` (direct `LlmAgent` `Workflow` edges with zero `AgentNode` or deprecated loop wrappers).
4. **Pass the 100-point anti-cheater capstone grader (`07.4`):** Implement all five capstone contracts (`build_capstone_tools`, `build_capstone_workflow`, `screen_capstone_turn`, `verify_attested_metric`, `run_capstone`) and verify `07.4/grade.py --offline` scores `100/100` (`rc=0`) while defeating hardcoded, unattested, and ungoverned stubs.

## Lesson Directory

| Lesson | Core APIs & Contracts | Key Fixtures & Artifacts | Files |
| :--- | :--- | :--- | :--- |
| **[07.1 — Prompt Injection & Content Safety for OKF](./07.1_prompt_injection_and_content_safety_for_okf/README.md)** | `spotlight_untrusted_text`, `check_trust_gate`, `serialize_for_screening`, `screen_text_dlp_then_model_armor`, `SafetyVerdict` | `okf-workshop-dlp-deid`, `okf-workshop-ma-guard`, `acme_retail_v03` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[07.2 — Eval Ablation & FinOps Measurement](./07.2_eval_ablation_and_finops_measurement/README.md)** | `load_eval_golden`, `compute_ablation_metrics`, `paired_bootstrap_ci`, `load_pricing`, `check_pricing_staleness`, `estimate_gemini_cost_usd`, `compute_billable_token_usage` | `data/eval_golden_20.jsonl`, `okf_lab/pricing.json` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[07.3 — End-to-End ADK Workflow Consumer](./07.3_end_to_end_adk_workflow_consumer/README.md)** | `Workflow`, `START`, `LlmAgent`, `BigQueryToolset(WriteMode.BLOCKED)`, `InMemoryRunner`, `FunctionTool._get_declaration()`, `adk_agents/*` | 4 separated packages under `adk_agents/` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[07.4 — Capstone Challenge & Anti-Cheater Grader](./07.4_capstone_challenge_and_anti_cheater_grader/README.md)** | `build_capstone_tools`, `build_capstone_workflow`, `screen_capstone_turn`, `verify_attested_metric`, `run_capstone`, `grade.py` (`R1`–`R5`) | `07.4/grade.py`, `tests/fakes.py` (`NonceDlpSpy`, `ScriptedLlm`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py`, `grade.py` |

## Quick Offline Verification Commands

Run all Module 07 scripts and the 100-point capstone grader offline with zero cloud spend and zero residual artifacts:

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.1_prompt_injection_and_content_safety_for_okf/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.2_eval_ablation_and_finops_measurement/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.3_end_to_end_adk_workflow_consumer/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline --target solution
```

## Official Documentation Links

| Topic | Official Reference |
| :--- | :--- |
| OKF v0.3 Specification | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Knowledge Catalog Security & Compliance | [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Knowledge Catalog Remote MCP Reference | [Remote MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) |
| Monitoring Data Insights Token Usage | [Monitor Insights Token Usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
