# 📦 Module 03 — Agent Skills (`SKILL.md`) & 3-Tier Progressive Disclosure

> **Executive References:** [Synthesis Lecture](../lectures/03_agent_skills_standard_and_progressive_disclosure.md) • [Architecture Blueprint](../architectures/03_skills_progressive_disclosure_vs_mcp_memory_layout.md) • [Decision Matrix Cheatsheet](../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md) • [Foundational Applied AI Track](../../../learning/12-prompt-and-context-engineering/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["03.1: The Open `SKILL.md` Standard, Zip-Bomb"] --> L2["03.2: Authoring `SKILL.md`, Migrating Legacy"]
    L2 --> L3["03.3: Executable Skills (`scripts/`), ADK `S"]
    L3 --> L4["03.4: Governing Skills & Tainted-Context Def"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`03.1`** | [`01_agent_skills_standard_and_progressive_disclosure`](01_agent_skills_standard_and_progressive_disclosure/README.md) | Validating `SKILL.md` frontmatter (`name <= 64`, `description <= 1024`, SPDX `license`), archive security (`.zip < 10 MB`, compression ratio `<= 100`, `<= 8` levels, `0` symlinks), and 3-tier token disclosure (`~40` tok Turn-0 index). | Eagerly pasting 40 runbooks into the system prompt (`65,680` tokens) vs. 3-tier progressive disclosure (`1,680` startup tokens — `95%` reduction). |
| **`03.2`** | [`02_authoring_skill_md_migrating_workflows_and_routing`](02_authoring_skill_md_migrating_workflows_and_routing/README.md) | Idempotent migration from deprecated `.agents/workflows/*.md` to `<workspace>/.agents/skills/<name>/SKILL.md` (and `~/.gemini/config/workflows/*.md` $\to$ `~/.gemini/config/skills/<name>/SKILL.md`) plus evaluating `description` trigger precision/recall (`F1`) across a confusion matrix (within the `20` skills/node quota). | Broad, vague skill descriptions (high false-positive context pollution) vs. overly narrow descriptions (false-negative misses). |
| **`03.3`** | [`03_executable_skills_adk_skill_toolset_and_sandboxing`](03_executable_skills_adk_skill_toolset_and_sandboxing/README.md) | Mounting `harness_pack/skills/` into Google ADK `SkillToolset` (`list_skills`, `load_skill`, `load_skill_resource`, `run_skill_script`), generating `agent_skill` `BUILD` rules, and isolating script execution in **Agent Sandbox** microVMs (`PYTHON_DATA_SCIENCE`, `SHELL`). | Declarative Markdown-only skills (`0` code execution risk) vs. script-backed skills (`100%` deterministic math/validation inside a microVM sandbox). |
| **`03.4`** | [`04_governing_skills_and_tainted_context_defense`](04_governing_skills_and_tainted_context_defense/README.md) | Enforcing **Semantic Governance Policy Engine** Natural Language Constraints (`NLC`) that audit (`DRY_RUN`) and block (`DENY`) dynamic `load_skill` calls whenever conversation history is tainted by untrusted external inputs. | Unrestricted dynamic skill loading vs. taint-aware policy enforcement validated via `DRY_RUN` shadow rollouts. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 03
for d in 03-agent-skills-and-progressive-disclosure/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
