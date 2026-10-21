# 16 · Agents and Tool Use

> **Core question:** *How do language models plan, invoke external tools, maintain scoped memory, and coordinate across multi-agent topologies reliably and safely over extended horizons?*

**Status:** ⚡ Express Verified · last verified 2026-10-19 · [roadmap §16](../roadmap.md#suggested-folder-16-agents-and-tool-use-priority-a)

> [!WARNING]
> **NotebookLM Grounding Status:** Grounded in Tier 1 (*Gemini Enterprise Agent Platform — P1* `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` and *Installed Google ADK 2.12* source code), Tier 2 (official Vertex AI documentation, linked inline), and Tier 3 (pre-training memory verified by offline executable unit tests).

## The idea in 60 seconds

Language models without tools are static, stateless sequence predictors.
In production AI engineering, an **agent** is an autonomous system that combines:

1. **The ReAct Agent Loop (`Thought -> Action -> Observation -> FinalAnswer`):** Interleaved internal deliberation and external sensing, governed by strict step budgets (`max_steps`), token budget guards, and duplicate-call loop detectors.
2. **Production Tool Execution:** Strict Pydantic v2 input/output schema validation with structured `ToolErrorResult` self-correction, exponential backoff with full jitter for transient 429/503 errors, cryptographic SHA-256 idempotency keys (`idempotency_key = sha256(session_id + turn_id + tool_name + canonical_args)`) to prevent double-billing on retries, and concurrent batch execution via `ThreadPoolExecutor`.
3. **4-Tier Scoped State Architecture (Google ADK):**
   - `temp:*`: Turn-local scratchpad wiped automatically at turn conclusion.
   - `session:*`: Multi-turn dialogue state bounded to a single conversation.
   - `user:*`: Cross-session tenant-isolated user profile and preferences.
   - `app:*`: Application-wide read-only configuration.
4. **Episodic & Semantic Memory Banks:** Long-term memory retrieval scored by a multi-factor composite:
   $$\text{Score}(M) = w_{\text{sim}} \cdot S_{\text{cos}}(q, M) + w_{\text{rec}} \cdot e^{-\lambda \Delta t} + w_{\text{imp}} \cdot \frac{\text{Importance}(M)}{5.0}$$
   coupled with automatic rolling conversation compaction.
5. **Canonical Multi-Agent Topologies:**
   - **Sequential Pipeline:** `Triage -> Retriever -> Synthesizer` (ADK `AgentNode` chains).
   - **Parallel Fan-Out / Gather:** Concurrent specialist audits combined at a `JoinNode` (ADK `ParallelWorker` + `JoinNode`).
   - **Generator–Critic Loop:** Iterative drafting and rubric evaluation with explicit `exit_loop` thresholds.
   - **Hierarchical Router:** Task delegation with strict sub-agent context isolation to prevent quadratic token growth.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ ReAct Agent Loop<br/>(Thought, Action, Step Budget, Loop Guard)"] --> B["02 ⚡ Production Tool Execution<br/>(Pydantic, Retries, Idempotency, Concurrency)"]
    B --> C["03 Scoped State & Memory<br/>(temp, session, user, app, Semantic Bank)"]
    C --> D["04 Multi-Agent Patterns<br/>(Pipelines, Fan-Out, Critic Loops, Hierarchy)"]
```

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_agent_loop_from_scratch.ipynb`](01_agent_loop_from_scratch.ipynb) | Canonical ReAct agent loop in ~100 lines with deterministic tool registry, hard step budget (`max_steps=5`), token budget guard, and duplicate tool-call loop detector; verified across 20 multi-step support scenarios | 45 min | ≈ 4 s | Python basics |
| 2 ⚡ | [`02_tools_and_function_calling.ipynb`](02_tools_and_function_calling.ipynb) | Production `ToolExecutor` with strict Pydantic input/output schemas, structured `ToolErrorResult` self-correction, exponential backoff with jitter, SHA-256 idempotency keys preventing double-refunds, and parallel tool execution | 50 min | ≈ 5 s | Notebook 01 |
| 3 | [`03_memory_and_state.ipynb`](03_memory_and_state.ipynb) | Google ADK 4-tier scoped state architecture (`temp:*`, `session:*`, `user:*`, `app:*`), long-term semantic memory bank using local MiniLM embeddings with composite scoring ($\text{Sim} + \text{Recency} + \text{Importance}$), and rolling conversation compaction | 55 min | ≈ 21 s | Notebooks 01 & 02 |
| 4 | [`04_multi_agent_patterns.ipynb`](04_multi_agent_patterns.ipynb) | The 4 canonical multi-agent topologies (Sequential Pipeline, Parallel Fan-Out/Gather, Generator–Critic Loop with `exit_loop`, Hierarchical Router with strict context isolation); latency, token, and quality benchmarks | 60 min | ≈ 5 s | Notebooks 01–03 |

> 🔗 **Production Workshop Extension:** Continue to [`workshops/ai-native-harness-engineering/`](../../workshops/ai-native-harness-engineering/README.md) (Modules 02, 04, 05 & 06) for compounding $p^k$ reliability math, Antigravity `run_workflow` & `swarm`, portable `SKILL.md` bundles, 6-event `hooks.json` guardrails, dual-transport `FastMCP` servers, and the **SpecForge AI-Native Architecture Studio** (`:8088`).

## How to run

```bash
cd learning
uv sync
uv run python -m ipykernel install --user --name python3
```

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **Google Agent Development Kit (ADK)** | [Google Agent Development Kit Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-development-kit/overview) | Agent orchestration, `Workflow`, `ToolContext`, `FunctionNode`, `AgentNode`, `JoinNode`, `ParallelWorker` |
| **ReAct Framework** | [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629) | Interleaved `Thought -> Action -> Observation` loops, stopping conditions, hallucination reduction |
| **Gemini Function Calling** | [Gemini API Function Calling Guide](https://ai.google.dev/gemini-api/docs/function-calling) | Function declarations, Pydantic schemas, `ToolConfig`, structured self-correction |
| **Stripe API Architecture** | [Designing Robust APIs with Idempotency](https://stripe.com/blog/idempotency) | SHA-256 idempotency keys, duplicate mutation prevention, safe retry semantics |
| **AWS Architecture Patterns** | [Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/) | Full jitter vs equal jitter, thundering herd prevention, rate limit mitigation |
| **Generative Agents (Stanford)** | [Generative Agents: Interactive Simulacra of Human Behavior](https://arxiv.org/abs/2304.03442) | Multi-factor memory retrieval (similarity, exponential recency decay, importance weighting) |
| **Anthropic Research** | [Building Effective Agents](https://www.anthropic.com/research/building-effective-agents) | Prompt chaining, routing, parallelization, orchestrator-workers, and evaluator-optimizer loops |

## Source Attribution & Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | *Gemini Enterprise Agent Platform — P1* (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Google ADK 4-tier state scoping (`temp:`, `session:`, `user:`, `app:`), `ToolContext`, graph workflows (`Workflow`, `FunctionNode`, `AgentNode`, `JoinNode`), and Vertex AI Agent Engine |
| **Tier 1** | *Installed Google ADK 2.12 Source* (`google.adk`) | ADK 2.x API layout, workflow graph primitives, deprecated agent classes (`SequentialAgent`, `ParallelAgent`, `LoopAgent`), and execution telemetry |
| **Tier 2** | Official Docs & Papers (linked above) | Yao et al. (ReAct), Park et al. (Generative Agents), Stripe idempotency architecture, Anthropic agent patterns |
| **Tier 3** | Pre-training memory | In-memory thread pools, retry algorithms, deterministic benchmark suites, and unit test assertions |
