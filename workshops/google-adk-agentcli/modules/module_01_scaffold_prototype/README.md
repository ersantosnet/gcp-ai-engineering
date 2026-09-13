# Module 01: Spec-Driven Design & Prototype Scaffolding

This module covers **Phase 0 (Understand & Spec)** and **Phase 1 (Scaffold)** using the Google Agents CLI.

---

## 🎯 Concepts Covered

1. **The Spec Gate (`.agents-cli-spec.md`)**:
   Before generating code, define the agent's core goal, tool dependencies, security constraints, and deployment preferences.
2. **Prototype-First Scaffolding (`agents-cli create`)**:
   - Starting with `--prototype` creates a lightweight, zero-cloud project for rapid local iteration.
   - Eliminates upfront cloud resource creation, Terraform complexity, and premature cost commitments.
3. **Generated Layout**:
   - `app/agent.py`: Agent logic, tool definitions, and `root_agent` export.
   - `tests/eval/`: Default evaluation datasets and metrics.
   - `GEMINI.md`: Coding assistant instructions automatically discovered by Antigravity CLI.

---

## 🚀 Hands-On Commands

### 1. Scaffold a New Prototype Agent
```bash
agents-cli create invoice-auditor --prototype --yes
```

### 2. Inspect the Specification
Read [.agents-cli-spec.md](file://.agents-cli-spec.md) to see how requirements are documented for both human teams and AI coding assistants.

### 3. Run the Prototype
- Standalone runner: `uv run python agent_noweb.py`
- Web playground: `agents-cli playground`
