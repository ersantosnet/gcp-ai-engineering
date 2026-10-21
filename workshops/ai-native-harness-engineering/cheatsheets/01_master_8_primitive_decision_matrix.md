# Cheatsheet 01 — The Master 8-Primitive AI-Native Architectural Decision Matrix

> **Rule #1 of AI-Native Engineering:** Never solve with a probabilistic LLM prompt what belongs in a deterministic hook or pure code—and never bloat startup context with what belongs in a progressive `SKILL.md` or lazy MCP schema.

---

## 1. The 8-Primitive Comparison Matrix

| Primitive / Mechanism | Determinism | Startup Token Cost (Turn 0) | Dynamic Turn Token Cost | Primary Architectural Role | Canonical Anti-Pattern / Failure Mode |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **1. System Prompt** | Probabilistic (`~35%`) | High (`800–2,500` tok always in prefix) | `0` | Global persona, core safety invariants, output formatting contract | Stuffing 50 pages of domain runbooks into the system prompt $\to$ instruction decay & "lost in the middle" |
| **2. Workspace Rule (`AGENTS.md`, `rules/*.md`)** | Probabilistic Guided (`~55%`) | Bounded (`<= 20,000` tok budget, `<= 24 KB`/file) | Low (`~35` tok index for `model_decision`) | Repo coding standards, git credential hygiene, directory conventions | Marking massive reference docs `always_on` $\to$ exhausts `20k` budget and auto-demotes critical rules to pointers |
| **3. Agent Skill (`SKILL.md` + `references/` + `scripts/`)** | Hybrid (`~82%`: SOP + deterministic scripts) | Ultra-Low (`~40` tok/skill metadata) | Medium (`600–1,500` tok when loaded on demand) | Reusable domain SOPs, migration playbooks, bundled validation scripts | Vague `description` frontmatter $\to$ false-negative misses or false-positive context pollution |
| **4. Lifecycle Hook (`hooks.json`)** | **100% Deterministic** | **Zero** (`0` LLM tokens) | Low (`overwriteResult` / `injectSteps` on violation) | Hard security gates (`PreToolUse`), AST linters (`PostToolUse`), DoD checks (`Stop`) | Relying on prompt text ("never drop tables") instead of a deterministic `PreToolUse` `"deny"` hook |
| **5. Sandboxed CLI & Unix Pipes** | **100% Deterministic Execution** | Near-Zero (`~140` tok built-in `run_command`) | Command `stdout` / `stderr` | Fast local dev tools (`git`, `uv`, `jq`, `pytest`), Unix pipe composition | Non-prefix-matchable shell chains (`$(...)`, `eval`) breaking sandbox auto-approval |
| **6. MCP Server (`mcp_config.json`)** | **100% Deterministic Execution** | High if Eager (`~800` tok/tool) / Low if Lazy (`call_mcp_tool`) | JSON-RPC call + structured response | Typed $N+M$ enterprise connectors, Federated Query DBs, OAuth 2.1 + Agent Gateway | Mounting 40+ eager MCP tools (`32k+` startup tokens) causing context bloat and tool confusion |
| **7. Subagent / `run_workflow` / `swarm` / `A2A`** | Hybrid (`~88%`: DAG + isolated workers) | **Zero in parent** (Isolated context window) | High aggregate tokens across workers | Cognitive isolation, parallel map-reduce (`parallel`, `best_of`, `verify`), cross-runtime A2A | Spawning multi-agent swarms for sequential tasks where an ADK `Workflow` DAG achieves `>98%` reliability |
| **8. Deterministic Application Code / SQL** | **100% Deterministic** | **Zero** | **Zero** | Exact math, schema validation, parsing, idempotent DB transactions, CI gates | Burning frontier LLM tokens and `1–5s` latency on logic solvable in 10 lines of Python |

---

## 2. Fast Triage Flowchart

1. **Can 10 lines of pure Python or SQL compute the exact answer deterministically?** $\to$ Use **Primitive 8 (Deterministic Code)**.
2. **Must a policy or safety check succeed `100%` of the time with zero exceptions?** $\to$ Use **Primitive 4 (`PreToolUse` / `PostToolUse` / `Stop` Hook)**.
3. **Is it a repo-wide coding invariant needed on every turn (`<1,000` tokens)?** $\to$ Use **Primitive 2 (`AGENTS.md` / `always_on` Rule)**.
4. **Is it a specialized multi-step runbook or domain playbook needed only on matching tasks?** $\to$ Use **Primitive 3 (`SKILL.md` + `references/` + `scripts/`)**.
5. **Does it compose standard local developer CLIs (`git`, `jq`, `pytest`) via pipes?** $\to$ Use **Primitive 5 (Sandboxed CLI)**.
6. **Does it cross organizational/tenant boundaries with OAuth 2.1, SPIFFE ABAC, or Federated Query?** $\to$ Use **Primitive 6 (Lazy Streamable HTTP MCP + Agent Gateway)**.
7. **Would intermediate search/file exploration pollute the parent context window (`>15k` tokens)?** $\to$ Use **Primitive 7 (Subagent / `run_workflow`)**.
