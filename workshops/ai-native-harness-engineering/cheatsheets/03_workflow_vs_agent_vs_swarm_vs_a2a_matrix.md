# Cheatsheet 03 — Orchestration Trade-Off Matrix: Workflow vs. Single Agent vs. Subagent vs. `run_workflow` vs. Swarm vs. A2A

> **Scope:** Quantitative reliability ($p^k$), latency, token cost, and isolation trade-offs across all 6 orchestration patterns.

---

## 1. Compounding Error & Reliability Math ($p^k$)

For an $k$-step task where each LLM step succeeds with probability $p$ and a deterministic harness sensor catches errors with up to $r$ self-correction retries:

$$P_{\text{unverified}}(p, k) = p^k \qquad\text{vs.}\qquad P_{\text{harnessed}}(p, k, r) = \left(1 - (1 - p)^{r+1}\right)^k$$

| Single-Step Accuracy ($p$) | Steps ($k$) | Unverified Agent ($r = 0$) | 1 Sensor Retry ($r = 1$) | 2 Sensor Retries ($r = 2$) |
| :---: | :---: | :---: | :---: | :---: |
| `0.90` | `5` | `59.05%` | `95.10%` | `99.50%` |
| `0.90` | `10` | `34.87%` | `90.44%` | **`99.00%`** |
| `0.95` | `10` | `59.87%` | `97.53%` | **`99.88%`** |

---

## 2. 6-Way Orchestration Comparison Matrix

| Pattern | Control Flow Owner | Context Isolation | Workspace Options | Relative Token Cost | Best Use Case |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **1. ADK 2.x `Workflow` (`FunctionNode` + `AgentNode` + `JoinNode`)** | **Deterministic DAG** | Shared typed state | `inherit` | **`1.0x` (Baseline)** | **80% of production pipelines** where step order is known (`Ingest -> Analyze -> Verify -> Format`). |
| **2. Single Bounded `LlmAgent`** | Probabilistic LLM loop (`max_steps`) | Single context window | `inherit` | `1.5x–2.5x` | Open-ended debugging or exploration within a single cohesive module (`<8` tool calls). |
| **3. Hierarchical Subagents (`invoke_subagent`)** | Parent Agent delegates via Task Mode | **Isolated per subagent** | `inherit`, `share`, `branch` | `1.8x–3.0x` (Saves parent prefix bloat) | Delegating noisy codebase searches (`flash_lite`/`flash`) while keeping parent (`gemini-4-argon`) context clean. |
| **4. Antigravity `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`)** | **Deterministic Python Script** | **Isolated per `agent()` call** | `inherit` | `2.0x–4.0x` (Controlled by `max_concurrency`) | Fanning out across 20 files/modules concurrently, `best_of(n)` synthesis, or adversarial `verify()`. |
| **5. Shared-Board `swarm` + Monitor** | Peer message board (`@mention`) | **Isolated per worker** | `inherit`, `share` (worktree), `branch` (clone) | `3.5x–6.0x` | Multi-author parallel implementation across separate modules with peer review and stall monitoring. |
| **6. Cross-Runtime `A2A` + `A2UI (v0.8/v0.9)`** | Remote `AgentExecutor` over HTTPS | **Process + IAM isolated** | Separate service / cloud project | `1.5x` + network serialization | Cross-team or cross-framework (`ADK <-> LangGraph`) microservices with tiered SPIFFE IAM & declarative UIs. |

---

## 3. Multi-Model "Best of N" Comparison in Google Antigravity

> **Key Distinction (`Intra-Model` vs. `Inter-Model`):**
> - **Intra-Model `best_of(n, prompt, schema, judge_prompt)` (`run_workflow`):** Samples $N$ completions from the **same** inherited model for single-model test-time self-consistency. It does **not** compare different models.
> - **Inter-Model Best-of-N (Cross-Model Comparison):** Evaluates **2 or more distinct models** side-by-side on the same task using the 4 patterns below:

| Antigravity Pattern | Target Model Scope | Workspace Isolation | Judge & Verification Protocol | When to Use |
| :--- | :--- | :--- | :--- | :--- |
| **Pattern 1: Parallel `invoke_subagent` Branch Race** | Antigravity Subagent Model Tiers (`"flash_lite"`, `"flash"`, `"pro"`, `"inherit"`) | `Workspace="branch"` (for mutating tasks) or `Workspace="inherit"` (for read-only reviews) | Stage 1: Deterministic sensors (`pytest` + AST linter) inside each branch.<br>Stage 2: Parent agent scores surviving diffs with position-flipped rubric (`0.5 * (score(A,B) + score(B,A))`). | Single-conversation automated comparison across model tiers (`flash` vs. `pro`) with FinOps cost tie-breaking. |
| **Pattern 2: Reusable `.agents/skills/` Playbook + `.agents/agents/*.md`** | Custom Subagents pinned via YAML frontmatter (`model: flash` vs. `model: pro`) | `Workspace="branch"` or `"share"` | Standardized rubric in `.agents/skills/best-of-models/SKILL.md` + deterministic sensor script. | Team-wide repeatable `/best-of-models` benchmark workflow checked into Git. |
| **Pattern 3: Agent Manager `/fork` + `New Worktree Mode` + `Split View`** | **Any 2 named or cross-provider frontier models** in the Model Selector (e.g., **Gemini 3.1 Pro** vs. **Claude Sonnet 4.6**) | Isolated Git worktrees (`New Worktree Mode` via `Shift+Cmd/Ctrl+Enter`) | Run the workspace verification suite in each worktree and compare diffs side-by-side in **Split View** (each pane preserves its own Model Selector choice). | Comparing cross-family models or specific thinking-effort configurations not addressable by `invoke_subagent` tier aliases. |
| **Pattern 4: Batch AutoSxS Pairwise Evaluation (`PairwiseMetric`)** | Any two deployed model/agent endpoints on Gemini Enterprise Agent Platform | Isolated evaluation dataset run (`N >= 20` prompts) | `PairwiseMetric` returning `PairwiseChoice` (`BASELINE`, `CANDIDATE`, `TIE`) + `confidence` with **`flipEnabled=True`** (`flip_enabled=True` in Python SDK) to eliminate positional bias. | Statistically rigorous pre-production model migration and regression gating. |
