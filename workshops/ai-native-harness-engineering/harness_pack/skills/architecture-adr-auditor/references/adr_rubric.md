# AI-Native ADR Quantitative Rubric (100 Points Total)

| Pillar | Weight | Passing Criterion (`20/20`) | Failure Indicator (`0/20`) |
| :--- | :---: | :--- | :--- |
| **1. Determinism Boundary** | `20` | Pure code + `PreToolUse` / `Stop` hooks own validation and safety gates | Prompt-only safety instructions |
| **2. KV Prefix Cache Layout** | `20` | Static prefix (`Identity -> Rules -> Sorted Tools -> Sorted Skills`) before dynamic turns | Top-of-prompt timestamps or unsorted schemas |
| **3. Orchestration Fit** | `20` | Uses DAG `Workflow` for known steps (`80%` case) or sensor-verified bounded agents | Unbounded ReAct or multi-agent swarm on fixed flows |
| **4. Progressive Tooling** | `20` | Combines Sandboxed CLI, progressive `SKILL.md`, and lazy MCP (`call_mcp_tool`) | `>20` eager MCP tools loaded into Turn 0 |
| **5. Enterprise Governance** | `20` | Enforces SPIFFE ABAC, OAuth 2.1 elicitation, capability taint tracking, and Model Armor | Ambient local admin credentials shared across users |
