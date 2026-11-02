# Lecture 02 — Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols (`A2A` / `A2UI`)

> **Module Alignment:** [Module 02: Agentic Workflows, Swarms & Topologies](../02-agentic-workflows-swarms-and-topologies/README.md) | **Cross-Link:** [learning/16-agents-and-tool-use](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. The 80/20 Law: Deterministic Workflows vs. Autonomous Agents

The single most expensive architectural mistake in AI engineering is deploying an open-ended autonomous ReAct loop or multi-agent swarm when the task's control flow is known ahead of time:

- **Deterministic DAG `Workflow` (`FunctionNode` + `AgentNode` + `JoinNode`):** Owns control flow in Python code and invokes LLMs only at bounded reasoning nodes. Captures **80%+ of enterprise use cases** with predictable latency, bounded cost, and `>98%` pass rate.
- **Autonomous `LlmAgent` Loop:** Owns its own control flow (`Thought -> Tool Call -> Observation`). Reserve for the **20%** of tasks where the sequence of steps depends dynamically on unpredictable discoveries (e.g., root-cause debugging across an unfamiliar repository).

---

## 2. Subagent Context Isolation, `run_workflow` & Shared-Board Swarms

1. **Subagent Context Isolation (`invoke_subagent`):** When a parent agent delegates a 15-step codebase search to a `research-google` or custom subagent running on `gemini-3.5-flash-lite` or `gemini-3.8-flash`, the `25,000` tokens of intermediate file reads stay inside the subagent's disposable context window. The parent (`gemini-4-argon`) receives only the `500`-token structured synthesis.
2. **Programmatic `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`):** When the orchestration itself is code—fanning out over 20 files concurrently (`parallel`), racing alternative strategies (`race`), or running adversarial verification (`verify`)—`run_workflow` executes a Python script with schema-validated `finish` outputs and zero interactive user prompts.
3. **Shared-Board `swarm` (`inherit`, `share`, `branch`):** Coordinates peer workers asynchronously via a shared message board, giving concurrent authors isolated working copies (`workspace="share"` or `"branch"`).

### 2.4 Single-Model Test-Time Sampling vs. Cross-Model Best-of-N in Google Antigravity

Engineers frequently conflate **single-model test-time compute** (`best_of(n)` sampling $N$ completions from one model) with **cross-model Best-of-N comparison** (comparing two different models on the same prompt):

1. **Tier Comparison via Parallel `invoke_subagent` (`Workspace="branch"`):**
   - In Google Antigravity, `invoke_subagent` supports `Model` tier overrides (`"flash_lite"`, `"flash"`, `"pro"`, `"inherit"`) and isolated `Workspace="branch"` clones (or `Workspace="inherit"` for read-only architectural reviews).
   - A parent coordinator can launch two subagents in parallel on the identical specification, run deterministic sensors (`pytest` + AST linter) inside each branch, and score surviving candidates.
2. **Cross-Family / Named Model Comparison via Agent Manager (`New Worktree Mode` + `Split View`):**
   - Because `invoke_subagent`'s `Model` argument accepts tier aliases rather than arbitrary third-party model strings, comparing two specific frontier models across families (e.g., **Gemini 3.1 Pro** vs. **Claude Sonnet 4.6**) uses **Agent Manager Conversation Forking (`/fork` / `/branch`)** paired with **`New Worktree Mode`** (`Shift+Cmd/Ctrl+Enter`) and **Split View** (where each pane maintains its own independent Model Selector choice).
3. **Sensor-First Gating & Position-Debiased Pairwise Judging (`flipEnabled` / `flip_enabled=True`):**
   - **Rule 1 (Sensors Before Judges):** Any candidate that fails deterministic unit tests or linter checks is immediately disqualified—an LLM judge must never pick a eloquent diff that breaks the build.
   - **Rule 2 (Position-Bias Elimination):** LLM judges exhibit positional bias toward whichever candidate is presented first. Grounded in Gemini Enterprise Agent Platform's `PairwiseMetric` (`PairwiseChoice`: `BASELINE`, `CANDIDATE`, `TIE` with **`flipEnabled=True`** / `flip_enabled=True`), always average the forward $(A, B)$ and flipped $(B, A)$ rubric scores and apply a **FinOps cost tie-breaker** when candidates finish within the tie margin (`|Δ score| <= 0.015`).
   - **Production ADK 2.x Bridge (`JoinNode`):** When promoting an interactive Antigravity Best-of-N workflow into a production service, map the parallel candidate subagents to `AgentNode` branches, converge their outputs + deterministic test statuses in a **`JoinNode`**, and pass the joined payload to a position-debiased judge node.

---

## 3. Distributed `A2A` (`AgentCard`) & Declarative `A2UI (v0.8 / v0.9)`

When agents cross team, repository, or cloud-project boundaries:
- **A2A Protocol:** Exposes a well-known `AgentCard` JSON contract (`/.well-known/agent.json`), `on_message_send` task lifecycle, and **SPIFFE Agent Identity (`principal://...`)** for zero-trust cross-service calls.
- **A2UI (`v0.8` & `v0.9`):** Separates data from presentation so remote agents return safe, declarative component trees (**Basic Catalog**: `Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`; **Material Catalog**: `MaterialCard`, `MaterialDialog`, `MaterialTable`) rendered natively by the host UI.
