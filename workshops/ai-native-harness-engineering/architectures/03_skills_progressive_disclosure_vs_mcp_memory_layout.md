# Architecture 03 — Agent Skills (`SKILL.md`) 3-Tier Progressive Disclosure vs. Eager MCP Memory Layout

> **Scope:** Context window memory layout comparing **3-Tier Progressive Disclosure (`SKILL.md`)** and **Lazy MCP (`call_mcp_tool`)** against **Eager Full-Schema Injection**.

---

## 1. Context Window Memory & KV-Cache Block Topology

```mermaid
flowchart LR
    subgraph STATIC["KV-Cached Static Prefix (64-Token Blocks — >85% Hit Rate)"]
        B1["Block 0..N: Core System Identity & Safety Contract"]
        B2["Block N+1..M: Active Always-On Rules (<=20,000 Token Budget)"]
        B3["Block M+1..K: Sorted Core Tool Schemas + Lazy MCP Index"]
        B4["Block K+1..P: Sorted Level-1 Skill Index (~40 Tokens / Skill)"]
    end

    subgraph DYNAMIC["Dynamic Session Suffix (On-Demand Progressive Loading)"]
        D1["Turn History & Compacted Event Summaries"]
        D2["Level-2 Skill Body: Loaded ONLY When Triggered (load_skill)"]
        D3["Level-3 Skill Assets: references/*.md & scripts/*.py Output (run_skill_script)"]
        D4["On-Demand Lazy MCP Tool Schema (Read Only Before call_mcp_tool)"]
    end

    B1 --> B2 --> B3 --> B4 --> D1 --> D2 --> D3 --> D4
```

---

## 2. Quantitative Context Footprint Comparison (`40` Installed Capabilities)

| Capability Architecture | Startup Context Tokens (Turn 0) | Active Turn Tokens (1 Capability Used) | Context Savings vs. Eager | Primary Governance Mechanism |
| :--- | :---: | :---: | :---: | :--- |
| **Eager Full-Doc Prompt / 40 Eager MCP Tools** | `32,400–65,680` tokens | `33,100–66,500` tokens | `0.0%` (Baseline Anti-Pattern) | None at startup (all schemas exposed simultaneously). |
| **3-Tier Agent Skills (`SKILL.md` via `SkillToolset`)** | **`~1,680` tokens** (`42` tok $\times 40$) | **`~3,280` tokens** (`1,680 + 680 + 920`) | **`95.0%` reduction** | Semantic Governance Policy Engine (`DRY_RUN` / `DENY` on `load_skill` when session is tainted). |
| **Lazy MCP Server (`call_mcp_tool` Schema on Demand)** | **`~640` tokens** (Server + tool names only) | **`~1,480` tokens** (Single `.json` schema read + call) | **`95.4%` reduction** | Agent Gateway SPIFFE ABAC on `tools/list` and `tools/call`. |

---

## 3. Related References
- [Cheatsheet 02: CLI vs. Skills vs. Eager MCP vs. Lazy MCP Matrix](../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)
- [Module 03.1: Agent Skills Standard & Progressive Disclosure](../03-agent-skills-and-progressive-disclosure/01_agent_skills_standard_and_progressive_disclosure/README.md)
