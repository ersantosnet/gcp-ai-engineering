# Architecture 01 — The 4-Plane AI-Native Application & Antigravity Harness Stack

> **Scope:** Reference architecture separating the **Experience Plane**, **Harness Engineering Plane (Guides + Sensors)**, **Orchestration & Context Plane**, and **Tool / Protocol / Governance Plane**.

---

## 1. Architectural Blueprint

$$\text{Reliable AI-Native Application} = \text{Model} + \text{Progressive Skills} + \text{Cybernetic Harness (Guides + Sensors)} + \text{Bounded Orchestration and Governed Tools}$$

```mermaid
flowchart TB
    subgraph P1["Plane 1: AI-Native Experience & Review Plane"]
        IDE["Editor View & CLI (agy Inline Fast Mode <2s)"]
        MGR["Manager View (Parallel Subagents, Workflows & Swarms)"]
        UI["AuxPane UI Sidecars (sidecar.json + agentapi) & A2UI (v0.8 / v0.9)"]
        ART["Reviewable Artifacts (Plans, Diffs, Task Lists & Walkthroughs)"]
    end

    subgraph P2["Plane 2: Cybernetic Harness Plane (Feed-Forward Guides + Feedback Sensors)"]
        RULES["7-Level Rules Hierarchy (AGENTS.md & rules/*.md | <=24KB/file, 20k Token Budget)"]
        SKILLS["Progressive Agent Skills (SKILL.md -> references/ -> scripts/ | ~40 tok Startup)"]
        PRE["PreInvocation & PreToolUse Hooks (injectSteps, allow / deny / ask / force_ask / overwrite)"]
        POST["PostToolUse (overwriteResult Linter Sensor) & Stop (decision: continue DoD Gate)"]
    end

    subgraph P3["Plane 3: Orchestration & Context Plane"]
        CACHE["Static-Prefix-First Prompt Compiler (64-Token KV Block Alignment >85% Hit Rate)"]
        ROUTER["Tiered Router (gemini-3.5-flash-lite -> gemini-3.8-flash -> gemini-4-argon)"]
        EXEC["Execution Topology (Pure Code -> DAG Workflow -> Bounded LlmAgent -> run_workflow / swarm / A2A)"]
        COMP["Context Compaction (EventsCompactionConfig, Artifact Offloading & Capability Taint Tracking)"]
    end

    subgraph P4["Plane 4: Tool, Protocol & Enterprise Governance Plane"]
        CLI["Sandboxed CLI & Unix Pipes (Prefix-Matchable Commands + Agent Sandbox MicroVMs)"]
        MCP["Dual-Transport MCP (Local Stdio & Stateless Streamable HTTP /mcp — Eager vs Lazy)"]
        GW["Agent Gateway + SPIFFE Identity + OAuth 2.1 + Federated Query + Model Armor"]
    end

    P1 --> P2
    P2 --> P3
    P3 --> P4
    POST -. "Deterministic Self-Correction Loop" .-> P3
    GW -. "ABAC, NLC & Taint Enforcement" .-> P4
```

---

## 2. Plane-by-Plane Engineering Contracts

| Architectural Plane | Primary Responsibility | Determinism Boundary | Failure Mode When Omitted |
| :--- | :--- | :--- | :--- |
| **1. Experience & Review Plane** | Synchronizes human intent (`<2s` inline actions vs. `10s–10m` background loops) via structured Artifacts, AuxPane Sidecars, and A2UI (`v0.8`/`v0.9`). | Human-on-the-Loop approval gates (`RequestInput`, `Approval`, Artifact feedback). | Opaque wall-of-text chat loops that mutate production state without reviewable diffs. |
| **2. Cybernetic Harness Plane** | Shapes action space *before* inference (**Guides**: Rules, Skills, `PreInvocation`/`PreToolUse`) and verifies state *after* execution (**Sensors**: `PostToolUse` linters, `Stop` gates). | **100% Deterministic** hook interception and automated AST/test verification. | Instruction decay over multi-turn trajectories; agent stops early with broken tests or leaked secrets. |
| **3. Orchestration & Context Plane** | Compiles KV-cache-stable prefixes, routes across model tiers, enforces DAG workflows over open loops where possible, and compacts context without losing authoritative state. | Deterministic DAG transitions (`Workflow`, `run_workflow`) + bounded `max_steps`. | Compounding error ($p^k \to 0$), quadratic multi-turn token burn, and `0%` KV prefix cache hits. |
| **4. Tool, Protocol & Governance Plane** | Executes side-effecting operations via Sandboxed CLI, `SkillToolset` scripts, or MCP servers behind Agent Gateway SPIFFE ABAC, OAuth 2.1, and Model Armor. | **100% Deterministic** schema validation, microVM sandboxing, and IAM policy enforcement. | Context bloat from 50+ eager MCP schemas, confused-deputy privilege escalation, and tool poisoning. |

---

## 3. Related References
- [Cheatsheet 01: Master 8-Primitive Decision Matrix](../cheatsheets/01_master_8_primitive_decision_matrix.md)
- [Module 06.1: AI-Native 4-Plane Architecture & Boundaries](../06-ai-native-architecture-tradeoffs-and-capstone/01_ai_native_four_plane_architecture_and_boundaries/README.md)
