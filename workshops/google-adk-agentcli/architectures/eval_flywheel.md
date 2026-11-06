# ⚙️ The Quality Flywheel: Systematic Agent Evaluation

This blueprint details the **Quality Flywheel** implemented by `agents-cli eval`. Moving beyond subjective "vibe checks," the Quality Flywheel provides an empirical, automated feedback loop to systematically evaluate, grade, analyze, and optimize AI agents before deployment.

---

## 🏛️ The 5-Stage Evaluation Flywheel

```mermaid
flowchart TD
    subgraph STAGE1["Stage 1: Prepare Data"]
        D1["Default Path:<br/>Author tests/eval/datasets/basic-dataset.json"]
        D2["Opt-in CLI Path:<br/>agents-cli eval dataset synthesize --count 10<br/>(Simulates multi-turn conversations)"]
        D1 --> DATASET["Canonical EvaluationDataset (JSON)"]
        D2 --> DATASET
    end

    subgraph STAGE2["Stage 2: Run Inference"]
        DATASET --> INF["agents-cli eval generate<br/>(Executes agent turns against dataset cases)"]
        INF --> TRACES["artifacts/traces/traces_&lt;timestamp&gt;.json<br/>(Full event logs, tool calls, and LLM outputs)"]
    end

    subgraph STAGE3["Stage 3: Grade Traces"]
        TRACES --> GRADE["agents-cli eval grade<br/>(Runs LLM-as-Judge & Prebuilt Metrics)"]
        GRADE --> METRICS["Evaluate Metrics:<br/>- Trajectory Match<br/>- Semantic Similarity<br/>- Safety & Hallucination<br/>- Custom Rubric Scoring"]
        METRICS --> RESULTS["artifacts/grade_results/results_&lt;ts&gt;.html & .json"]
    end

    subgraph SHORTCUT["Unified Fast-Track"]
        DATASET -.->|"agents-cli eval run"| RESULTS
    end

    subgraph STAGE4["Stage 4: Analyze Failures"]
        RESULTS --> ANALYZE["inspect HTML scorecard or run:<br/>agents-cli eval analyze"]
        ANALYZE --> CLUSTERS["LLM Failure Clustering:<br/>- Missing tool definitions<br/>- Ambiguous system instructions<br/>- Premature stop sequences"]
    end

    subgraph STAGE5["Stage 5: Optimize & Fix"]
        CLUSTERS --> FIX1["Manual Fix:<br/>Refine instructions, tool schemas, or prompts"]
        CLUSTERS --> FIX2["Automated Fix:<br/>agents-cli eval optimize<br/>(ADK GEPA Prompt Optimization)"]
        FIX1 --> DIFF["agents-cli eval compare baseline.json new.json<br/>(Verify improvement & prevent regressions)"]
        FIX2 --> DIFF
    end

    DIFF -->|"Target Metric Met"| READY["✅ Agent Certified Production-Ready"]
    DIFF -->|"Failures Persist"| INF
```

---

## 📊 Evaluation Flywheel Stage Reference

| Stage | Default Path | Opt-in CLI Command | Output Artifact |
|---|---|---|---|
| **1. Prepare Data** | Hand-edit `basic-dataset.json` | `agents-cli eval dataset synthesize` | `tests/eval/datasets/*.json` |
| **2. Run Inference** | Run `agents-cli eval generate` | (Included if using `synthesize`) | `artifacts/traces/traces_*.json` |
| **3. Grade Traces** | Run `agents-cli eval grade` | `agents-cli eval run` (combines 2 & 3) | `artifacts/grade_results/results_*.html` |
| **4. Analyze** | Open HTML dashboard in browser | `agents-cli eval analyze` | Clustered failure report |
| **5. Optimize** | Refine code / prompts manually | `agents-cli eval optimize` (GEPA) | Optimized system prompt string |
