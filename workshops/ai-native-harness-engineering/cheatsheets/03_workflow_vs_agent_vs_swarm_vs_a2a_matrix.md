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
