# Module 09 — Evaluation, FinOps, Context Testing & Capstone

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Module 09 proves whether Knowledge Catalog context actually moves the needle—statistically, financially, and operationally—before uniting the entire workshop inside the **Governed Conversational Intelligence Capstone**. You run an empirical **4-tier text-to-SQL ablation** with deterministic paired bootstrap 95% confidence intervals, automate **context testing and FinOps telemetry** across Google Antigravity CLI (`agy`), Data Agent Kit (`@google-cloud/kcmd`), `DataScan.execution_identity`, and `billableTokenUsage`, and pass the **100-point (`R1`–`R5 × 20`) anti-cheater capstone grader** alongside the 5-tab Showcase Studio (`127.0.0.1:8092`).

## Module Architecture

```mermaid
flowchart LR
    GOLD["data/eval_golden_20.jsonl (20 Multi-Vertical Prompts)"] --> ABL["09.1: 4-Tier Ablation (T0 -> T3) + Paired Bootstrap 95% CIs"]
    OKF["data/okf_context_set (OKF v0.2) + skills/*.md"] --> CI["09.2: agy CLI + Data Agent Kit curate-context (@google-cloud/kcmd)"]
    EV["kc_ai_workshop.agent_events + billableTokenUsage"] --> FIN["09.2: FinOps SQL (demo.sql) + pricing.json 90-Day Guard"]
    ABL --> CAP["09.3: Governed Conversational Platform (adk_agents/capstone_workflow)"]
    CI --> CAP
    FIN --> CAP
    CAP --> GRD["09.3/grade.py (R1-R5 x 20 = 100 Anti-Cheater Grader)"]
    CAP --> STU["Showcase Studio (127.0.0.1:8092) + teardown_owner (0 active)"]
```

## Lessons

| Lesson | Topic | Key Contracts & Guardrails | Artifacts |
| :--- | :--- | :--- | :--- |
| [09.1 — Four-Tier NL2SQL Ablation & Bootstrap CIs](./09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/README.md) | Controlled `T0`–`T3` ablation over `data/eval_golden_20.jsonl` | `--limit N`, `--tier`, `load_eval_golden`, `paired_bootstrap_ci`, `compute_ablation_summary`, `plot_ablation_lift` (`dpi=100`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [09.2 — Context Testing, CI/CD & FinOps Telemetry](./09.2_context_testing_cicd_and_finops_telemetry/README.md) | Agentic context testing, portable skills & token/scan FinOps | Antigravity CLI (`agy`), `curate-context` (`@google-cloud/kcmd`, OKF `v0.2`), `DataScan.execution_identity`, `billableTokenUsage` (`thoughtsTokenCount`), `ca-bq-job` & `goog-dataplex-workload-type: LINEAGE`, `pricing.json` 90-day guard, `demo.sql` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| [09.3 — Capstone: Governed Conversational Platform](./09.3_capstone_governed_conversational_platform/README.md) | End-to-end platform, Showcase Studio (`:8092`) & `R1`–`R5` grader | `adk_agents/capstone_workflow/`, `NonceDlpSpy`, `@functools.wraps` schema check, `InMemoryRunner`, `teardown_owner` (`remaining_active == 0`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py`, `grade.py` |

## Capstone Grading Rubric Summary (`100` Points)

| Gate | Weight | Verified Contract |
| :--- | :---: | :--- |
| **R1** | `20` | Real ADK `2.15.0` `Workflow` DAG (`>= 3` edges), clean AST (no deprecated agents or stub classes), and `@functools.wraps` `FunctionTool` schema preservation |
| **R2** | `20` | Layer 1 Metadata Gate blocking PII, trap, stale-DQ, `INFORMATION_SCHEMA`, and DDL at `0 B` billed + `>= 50 MiB` floor |
| **R3** | `20` | Cryptographic `NonceDlpSpy` causal ordering (`DLP v2` strictly before Regional `Model Armor REP`), non-`dict` Pydantic screening, fail-closed `MATCH_FOUND` |
| **R4** | `20` | Read-only `DataAgentToolset` (`enable_data_agent_modification=False`), `BigQueryToolset` (`WriteMode.BLOCKED`), 3-endpoint Remote MCP (`15` unique tools), OKF `v0.2` provenance |
| **R5** | `20` | `run_capstone` (`InMemoryRunner` trace), `paired_bootstrap_ci` check, Showcase Studio `:8092` contract, and `teardown_owner` (`remaining_active == 0`) |

## Prerequisites

1. Complete Modules 01–08 (specifically Module 02 OKF `v0.2` Context Sets and Module 08 ADK `2.15.0` safety gates).
2. All `--print-plan`, `--dry-run`, and `grade.py --offline` workflows execute deterministically with zero cloud spend.
3. Launch the Showcase Studio on loopback via `uv run python -m studio.app` (`http://localhost:8092`).

## Official Documentation

| Topic | Documentation |
| :--- | :--- |
| Test Data Context with Antigravity CLI | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |
| Curate Context Sets with Data Agent Kit | [Curate Context Sets (Data Agent Kit)](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Monitor Insights Token Usage | [Monitor Insights Token Usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |
| Lineage Cost Optimization | [Data Lineage for Cost Optimization](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-cost-optimization) |
| Establish Foundational Data Context | [Establish Foundational Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |
| Knowledge Catalog Monitoring | [Monitoring](https://docs.cloud.google.com/knowledge-catalog/docs/monitoring) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
