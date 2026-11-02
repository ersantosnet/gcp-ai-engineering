---
marp: true
theme: default
paginate: true
---

# AI-Native Engineering (Part 1)
## Prompt Systems, Agentic Topologies & Progressive Agent Skills (`SKILL.md`)

**Modules 01–03 Executive Slide Deck**
Google Antigravity • Google ADK 2.x • Gemini Enterprise Agent Platform

---

## 1. The Fundamental Equation of AI-Native Reliability

$$\text{Reliable System} = \text{Model} + \text{Progressive Skills} + \text{Harness (Guides + Sensors)} + \text{Bounded Control Flow}$$

- Unverified 10-step agent at $p = 0.91$: **$0.91^{10} = 38.9\%$ pass rate**
- Harnessed 10-step agent with 2 deterministic sensor retries: **$99.27\%$ pass rate**

---

## 2. Module 01: Static-Prefix-First KV Cache Compilation

- Inference engines cache prefix tensors in **64-token SHA-256 chained blocks**.
- **Anti-Pattern:** Dynamic timestamp or UUID in Block 0 $\to$ **`0.0%` KV cache hit rate**.
- **Best Practice:** `Identity -> Always-On Rules -> Sorted Tool Schemas -> Sorted Skill Index -> Dynamic Turn` $\to$ **`>85%` KV cache hit rate** (`75%–90%` input token cost reduction).

---

## 3. Module 02: The Orchestration Spectrum (80/20 Rule)

| Topology | Control Flow | Context Window | Best Fit |
| :--- | :--- | :--- | :--- |
| **Pure Python / SQL** | 100% Code | 0 tokens | Exact math, parsing, CRUD ($0, `<5ms`) |
| **ADK 2.x `Workflow` DAG** | 100% Code DAG | Shared state | **80% of production pipelines** |
| **Bounded `LlmAgent`** | LLM (`max_steps`) | Single window | Dynamic single-domain exploration |
| **Subagent / `run_workflow` / `swarm`** | Delegated / Code DAG | **Isolated per worker** | Parallel fan-out, `best_of`, `verify` |
| **Cross-Runtime `A2A` + `A2UI`** | Remote HTTPS + SPIFFE | Process & IAM isolated | Cross-team microservices & safe UIs |

- **Multi-Model Best-of-N in Antigravity:** Use parallel `invoke_subagent(..., Model="flash"|"pro", Workspace="branch")` for tier races or Agent Manager `/fork` + `New Worktree Mode` + **Split View** for cross-family frontier models, gated by deterministic sensors + `flipEnabled` pairwise judging.

---

## 4. Module 03: Agent Skills (`SKILL.md`) Progressive Disclosure

- **Level 1 (Turn 0 Index):** Only `name` (`<=64` chars) + `description` (`<=1024` chars) loaded (**`~40` tokens/skill**).
- **Level 2 (On-Demand SOP):** `SKILL.md` body loaded via `load_skill` only when triggered.
- **Level 3 (References & Scripts):** `references/*.md` and `scripts/*.py` executed in **Agent Sandbox** microVMs via `run_skill_script`.
- **Result:** **95% startup token reduction** across 40 installed capabilities + taint-aware Policy Engine protection (`DRY_RUN` $\to$ `DENY`).
