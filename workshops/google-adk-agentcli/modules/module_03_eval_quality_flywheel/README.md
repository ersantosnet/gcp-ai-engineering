# Module 03: The Quality Flywheel & Systematic Evaluations

This module covers **Phase 4 (Evaluate)**: building automated evaluation suites, running inference traces, grading with LLM-as-a-judge, analyzing failure modes, and optimizing prompts with `agents-cli eval`.

---

## 🎯 Concepts Covered

1. **The 5-Stage Quality Flywheel**:
   `Data` ──> `Inference` ──> `Grade` ──> `Analyze` ──> `Optimize`
2. **Canonical Evaluation Datasets (`tests/eval/datasets/*.json`)**:
   Declaring structured inputs, expected tool trajectories, and golden outputs.
3. **Prebuilt Metrics & LLM-as-a-Judge**:
   Scoring tool arguments, trajectory order, and rubric compliance.
4. **Failure Analysis & Regression Diffing**:
   Comparing candidate scores against baseline results (`agents-cli eval compare`).

---

## 🚀 Hands-On Commands

### 1. Run Complete Evaluation (Generate + Grade)
```bash
agents-cli eval run
```

### 2. Compare Against a Baseline Result
```bash
agents-cli eval compare artifacts/grade_results/baseline.json artifacts/grade_results/candidate.json
```

### 3. Cluster Failure Modes
```bash
agents-cli eval analyze --eval-result artifacts/grade_results/latest.json
```

### 4. Auto-Tune Prompt (ADK GEPA)
```bash
agents-cli eval optimize
```

### 5. Run Offline Evaluation Simulation
```bash
uv run python agent_noweb.py
```
