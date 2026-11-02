# 📦 Module 04 — Harness Engineering & Google Antigravity Internals

> **Executive References:** [Synthesis Lecture](../lectures/04_harness_engineering_and_antigravity_internals.md) • [Architecture Blueprint](../architectures/02_antigravity_harness_guides_and_sensors_loop.md) • [Decision Matrix Cheatsheet](../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md) • [Foundational Applied AI Track](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["04.1: Cybernetic Harness Engineering: Feed-F"] --> L2["04.2: Antigravity 7-Level Rules Hierarchy, `"]
    L2 --> L3["04.3: Executable Lifecycle Hooks (`hooks.jso"]
    L3 --> L4["04.4: Custom Agents, Plugin Bundles (`plugin"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`04.1`** | [`01_cybernetic_harness_guides_and_sensors`](01_cybernetic_harness_guides_and_sensors/README.md) | Implementing Martin Fowler & OpenAI's **Guides + Sensors** loop: turning recurring agent mistakes into fast (`<50ms`) custom AST/architectural linters that emit actionable self-healing remediation hints. | Soft prompt reminders ('please follow conventions' — decays over turns) vs. deterministic environmental sensors (`100%` detection + closed-loop self-repair). |
| **`04.2`** | [`02_antigravity_rules_hierarchy_and_20k_budget`](02_antigravity_rules_hierarchy_and_20k_budget/README.md) | Simulating Antigravity's exact 7-level discovery order (`Personal Repo Override -> Workspace .agents/ walk-up -> Repo Shared .agents/ -> .agents/rules.json -> Global ~/.gemini/config/`), `.agents/` vs. `.gemini/` scope separation, `always_on` vs. `model_decision`, the `24,000`-byte file cap, and automatic pointer demotion when `always_on` rules exceed `20,000` tokens. | `always_on` rules (guaranteed Turn-0 visibility, consumes `20k` budget) vs. directory-scoped `AGENTS.md` and `model_decision` rules (`~35` index tokens); `.agents/` workspace discovery vs. `.agents/rules.json` cross-tool bridging. |
| **`04.3`** | [`03_lifecycle_hooks_deterministic_guardrails`](03_lifecycle_hooks_deterministic_guardrails/README.md) | Building and testing real protojson camelCase handlers for `SessionStart`, `PreInvocation`, `PreToolUse` (`allow`/`deny`/`ask`/`force_ask`/`overwrite`), `PostToolUse` (`overwriteResult`), `PostInvocation`, and `Stop` (`decision: continue` DoD gate) + prefix-matchable command lints. | Cross-harness hook schema differences (Antigravity `overwriteResult` vs. Claude Code `additionalContext`) and shell `$(...)` chains breaking sandbox prefix-matching. |
| **`04.4`** | [`04_custom_agents_plugins_sidecars_and_agentapi`](04_custom_agents_plugins_sidecars_and_agentapi/README.md) | Authoring Markdown custom agents (`# ` H1 section splitting) vs. declarative `config.yaml`, enforcing `plugin.json` collision rules, and launching runnable AuxPane **UI Sidecars** (`sidecar.json` + `ANTIGRAVITY_SIDECAR_WEB_PORT` + `agentapi`). | Markdown custom agents (fast authoring) vs. declarative `config.yaml` (strict tool/MCP wiring); AuxPane Sidecar vs. standalone web app. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 04
for d in 04-harness-engineering-and-antigravity/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
