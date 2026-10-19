# 🧩 Folder 11 challenges — LLM Internals and Generation

> Every notebook ends with two 🧩 challenges. This is where the folder's tools become *your* tools: each challenge
> asks you to extend something you built, or to point it at data and schemas it has never seen. The folder closes with a
> 🎯 mini-project that strings everything together.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 mini-project](#-mini-project--constrained-long-context-incident-investigation-studio), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :--- | :--- | :--- | :--- | :---: |
| 01 | Analytical Parameter Counting across Architectures | Embedding Budget & Vocabulary Scaling | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 15 s |
| 02 | Residual Stream Cosine Convergence & Entropy | Token Surprisal & Perplexity Diagnostics | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 15 s |
| 03 ⚡ | Min-P vs Top-P Boundary Analysis | Beam Search Length Penalty Alpha Sweep | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 8 s |
| 04 ⚡ | MHA vs GQA vs MQA KV Cache Memory Audit | Prefill vs Decode (TTFT vs TPOT) Roofline Model | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 8 s |
| 05 ⚡ | `NestedSchemaMasker` with sub-objects | `RegexConstrainedDecoder` (`^[A-Z]{3}-\d{4}$`) | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 5 s |
| 06 | YaRN (Yet another RoPE extensioN) | `optimize_prompt_layout()` boundary placer | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 5 s |
| 07 ☁️ | Calibrating token logprobs on edge queries | Thought budget scaling vs latency | hints only (needs a billed project) | — |
| 🎯 | Mini-project: Incident Investigation Studio | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 5 s |

```bash
cd learning
# Run reference solution scripts
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/05_solutions.py
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/06_solutions.py
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/mini_project_reference.py
```

---

## 05 ⚡ · Structured and Constrained Generation

### 🧩 Challenge 1 — NestedSchemaMasker: Hierarchical JSON Objects

Extend the grammar prefix masker to handle nested sub-objects:
```python
class SubsystemMeta(BaseModel):
    region: Literal["us-east", "us-west", "eu-west"]
    cluster_id: Literal[1, 2, 3]

class NestedTicket(BaseModel):
    meta: SubsystemMeta
    tag: Literal["latency", "outage", "security"]
```

<details>
<summary>💡 Hints</summary>

- Track parent-child delimiter transitions: when entering `{"meta": {`, the allowed keys are `"region"` and `"cluster_id"`.
- Closing the sub-object requires `}` followed by `, "tag": "`.
- Validate that all sampled completions satisfy `NestedTicket.model_validate_json()`.

</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- `05_solutions.py` samples 30 nested tickets: 100% pass strict Pydantic validation with zero syntax errors.
</details>

### 🧩 Challenge 2 — RegexConstrainedDecoder: Arbitrary Regex FSM

Build a regex prefix validator that constrains output to match an exact regular expression pattern:
`^[A-Z]{3}-\d{4}$` (representing flight or ticket codes like `SFO-1024` or `JFK-9901`).

<details>
<summary>💡 Hints</summary>

- Write a function `is_valid_regex_prefix(prefix: str) -> bool` that checks if the string prefix can legally be extended into the pattern.
- A character at index 0..2 must be an uppercase letter; index 3 must be `-`; indices 4..7 must be digits. Length must not exceed 8 characters.
- Mask all tokens whose concatenation violates prefix validity.

</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- `05_solutions.py` verifies 30 consecutive samples against `re.fullmatch(r"^[A-Z]{3}-\d{4}$", out)`: 100% match rate.
</details>

---

## 06 · Long Context and Its Limits

### 🧩 Challenge 1 — YaRN (Yet another RoPE extensioN) with Temperature Ramping

Implement YaRN (Peng et al., 2023). Divide RoPE frequencies into three wavelength bands:
1. Short wavelengths ($< L_{\text{train}}$): Unscaled ($\gamma = 0$).
2. Long wavelengths ($> \beta \cdot L_{\text{train}}$): Fully interpolated ($\gamma = 1$).
3. Intermediate wavelengths: Linearly ramped $\gamma \in (0, 1)$.
Add the attention temperature multiplier $\sqrt{t} = 0.1 \ln(s) + 1.0$.

<details>
<summary>💡 Hints</summary>

- Compute base wavelengths $\lambda_i = 2\pi / \theta_i$.
- Clamp $\gamma_i = \text{clip}((\lambda_i - L_{\text{train}}) / (\beta L_{\text{train}} - L_{\text{train}}), 0, 1)$.
- Interpolated frequencies: $\theta_i^{\text{yarn}} = (1 - \gamma_i) \theta_i + \gamma_i (\theta_i / s)$.

</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- `06_solutions.py` measures $4\times$ context retrieval accuracy: YaRN maintains $\ge 90\%$ accuracy on extended sequences, while naive RoPE extrapolation drops to $\le 10\%$.
</details>

### 🧩 Challenge 2 — Boundary-First Prompt Layout Optimizer

Implement `optimize_prompt_layout(documents, relevance_scores)` that counteracts "Lost in the Middle" by placing highest-relevance documents at the recency (end of prompt) and primacy (beginning) boundaries, leaving low-relevance distractors in the middle dead-zone.

<details>
<summary>💡 Hints</summary>

- Sort documents by relevance descending.
- Interleave placements: Rank 1 goes to index $N-1$ (right before user query); Rank 2 goes to index 0 (primacy); Rank 3 goes to $N-2$; Rank 4 goes to index 1.
- Compare retrieval retention between unoptimized middle placement and optimized boundary placement.

</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- `06_solutions.py` proves an immediate $+44.4$ percentage point lift in theoretical retention for needle facts moved from the middle trough to the recency boundary.
</details>

---

## 🎯 Mini-project — Constrained Long-Context Incident Investigation Studio

**Goal:** Build an automated end-to-end incident triage engine that ingests a multi-service telemetry log trace ($2,048+$ tokens), optimizes prompt document layout, applies NTK-aware RoPE context extension, and emits a structured `IncidentTriageReport` guaranteed by grammar-constrained decoding.

### Rubric

| Component | Points | Criteria |
| :--- | :---: | :--- |
| **Strict Schema Contract** | 20 | Pydantic `IncidentTriageReport` with `extra="forbid"`, validated enums for root cause, severity, and remediation action |
| **Grammar Masking Engine** | 25 | Local FSM / prefix token masker setting invalid logits to $-\infty$, achieving 100% schema compliance across 25 trials |
| **Long-Context Extension** | 25 | NTK-aware RoPE base-frequency scaling ($s = 4.0$) supporting multi-service trace ingestion without attention degradation |
| **Empirical Comparison** | 15 | Head-to-head comparison against unconstrained prompt-only generation, plotting compliance rates and decoding latencies |
| **Artifact Generation** | 15 | Headless Matplotlib plot saved under `learning/.cache/artifacts/11/incident_studio.png` |

Run the reference implementation:
```bash
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/mini_project_reference.py
```
